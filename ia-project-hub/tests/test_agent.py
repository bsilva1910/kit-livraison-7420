"""Le bonhomme du hub (Bruno, 18/11/2026) : Ctrl+Shift+B ouvre un entretien mené par le modèle de langage de la banque,
qui, si la demande est valide, crée un projet en cadrage ; sa page recueille le besoin et les transcripts, et assemble
le prompt pour le prototype. Ici, les tests répondent à la place du modèle."""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import List

import pytest
from fastapi.testclient import TestClient
from tests.tech import TECH, nommer_tech

from ia_project_hub import agent, jobs, statuts
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

TOUS = ["usage", "users", "today", "data", "result", "owner", "timing"]
VALIDE = {
    "say": "Bonne idée, je la valide !",
    "done": True,
    "valid": True,
    "covered": TOUS,
    "project": {
        "name": "Purchase Order Tracker",
        "subject": "Suivre les bons de commande.",
        "need": "## Le besoin\nSuivre les **bons** <de> commande.\n- un\n- deux",
        "personas": ["Acheteur", "Valideur"],
    },
}
QUESTION = {"say": "Qui l'utiliserait ?", "done": False, "covered": ["usage"]}
REFUS = {"say": "Ça ressemble à TPRM, qui existe déjà.", "done": True, "valid": False, "reason": "Doublon de TPRM.", "project": None}


class Modele:
    def __init__(self, *reponses: object) -> None:
        self.reponses: List[object] = list(reponses)
        self.appels: List[str] = []

    async def __call__(self, system: str, prompt: str) -> object:
        self.appels.append(prompt)
        reponse = self.reponses.pop(0)
        if isinstance(reponse, Exception):
            raise reponse
        return json.dumps(reponse)


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)  # le tech admin vient de TECH_ADMINS seul (30/11/2026)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path), llm_enabled=True)


def navigateur(settings: Settings, modele: Modele | None) -> TestClient:
    client = TestClient(create_app(settings, llm_call=modele))
    client.cookies.set("hub-langue", "fr")
    return client


def jeton(client: TestClient) -> str:
    found = re.search(r'data-agent="[^"]*/agent" data-agent-csrf="([^"]+)"', client.get("/index.html").text)
    assert found, "le raccourci n'est pas dans la page"
    return found.group(1)


def entretien(client: TestClient, token: str) -> str:
    page = client.post("/agent", data={"csrf": token})
    assert page.status_code == 200
    return re.search(r'action="[^"]*/agent/(\d+)"', page.text).group(1)


def projet_cree(client: TestClient, validee: bool = True) -> str:
    token = jeton(client)
    numero = entretien(client, token)
    client.post("/agent/" + numero, data={"csrf": token, "message": "Suivre les bons de commande"})
    page = client.post("/agent/%s/creer" % numero, data={"csrf": token})
    assert "/cadrage/purchase-order-tracker" in page.text
    if validee:
        page = client.post("/cadrage/purchase-order-tracker/valider", data={"csrf": token})
        assert page.status_code == 200 and "Demande validée" in page.text
    return token


@pytest.mark.exigence("EX-147")
def test_le_bonhomme_se_presente(settings: Settings) -> None:
    client = navigateur(settings, Modele())
    page = client.post("/agent", data={"csrf": jeton(client)})
    assert "Salut ! Moi c&#39;est Bruno" in page.text and agent.FIRST_QUESTION in page.text
    assert all("assets/bonhomme-%s.png" % p in page.text for p in ("tete", "buste", "bras", "jambe-g", "jambe-d"))
    client.cookies.set("hub-langue", "en")
    assert "pocket edition" in client.post("/agent", data={"csrf": jeton(client)}).text


@pytest.mark.exigence("EX-160")
def test_dictee_cachee_tant_que_le_poste_ne_l_a_pas(settings: Settings) -> None:
    # Le navigateur la montre s'il a la dictée sur le poste (hub.js) : la page la pose cachée
    client = navigateur(settings, Modele())
    page = client.post("/agent", data={"csrf": jeton(client)}).text
    assert "data-agent-voix" not in page  # la voix est retirée (Bruno, 03/12/2026)
    assert re.search(r'<button type="button" class="btn btn-secondary btn-sm" data-agent-micro hidden', page)
    assert "le son ne quitte pas le poste" in page and "écris ta réponse" in page
    client.cookies.set("hub-langue", "en")
    anglais = client.post("/agent", data={"csrf": jeton(client)}).text
    assert ">Speak</button>" in anglais and "type your answer" in anglais
    script = (Path(__file__).resolve().parents[1] / "site" / "assets" / "hub.js").read_text(encoding="utf-8")
    assert "speechSynthesis" not in script and "processLocally: true" in script and "r.processLocally = true" in script


@pytest.mark.exigence("EX-147")
def test_sans_modele_ni_en_ligne_il_ne_s_ouvre_pas(settings: Settings) -> None:
    eteint = Settings(tech_admins_raw=TECH, env="dev", database_url=settings.database_url, secret_key="test", data_dir=settings.data_dir)
    client = navigateur(eteint, None)
    accueil = client.get("/index.html").text
    assert "data-agent=" not in accueil
    # le raccourci dit pourquoi au lieu de ne rien faire (« il ne se passe rien », 18/11/2026)
    assert 'data-agent-off="Bruno n&#x27;est pas disponible ici : le modèle de langage est éteint (LLM_ENABLED)."' in accueil
    client.cookies.set("hub-langue", "en")
    assert "the language model is switched off" in client.get("/index.html").text
    assert client.post("/agent", data={"csrf": "x"}).status_code == 404
    # le modèle allumé mais la doublure du poste (ou rien) : pas de Bruno, et la raison
    accueil = navigateur(settings, None).get("/index.html").text
    assert "data-agent=" not in accueil and "data-agent-off=" in accueil
    en_ligne = Settings(
        env="demo",
        database_url=settings.database_url,
        secret_key="test",
        data_dir=settings.data_dir,
        llm_enabled=True,
        liens_en_ligne="tprm-platform=https://exemple.test",
    )
    assert not agent.available(en_ligne, Modele())
    client = navigateur(en_ligne, Modele())
    assert "data-agent" not in client.get("/index.html").text  # en ligne, il reste un secret : rien n'est dit
    assert client.get("/cadrage/quelconque").status_code == 404


@pytest.mark.exigence("EX-148")
def test_une_question_a_la_fois_puis_le_verdict(settings: Settings) -> None:
    modele = Modele(QUESTION, VALIDE)
    client = navigateur(settings, modele)
    token = jeton(client)
    numero = entretien(client, token)
    page = client.post("/agent/" + numero, data={"csrf": token, "message": "Suivre les bons de commande"})
    assert "Qui l&#39;utiliserait ?" in page.text and "Répondre" in page.text
    page = client.post("/agent/" + numero, data={"csrf": token, "message": "Les acheteurs"})
    assert "Envoyer la demande" in page.text and "Purchase Order Tracker" in page.text and "Valideur" in page.text
    # le modèle a reçu les projets du portail et tout l'entretien
    assert "TPRM" in modele.appels[-1] and '{"from": "colleague", "text": "Les acheteurs"}' in modele.appels[-1]


@pytest.mark.exigence("EX-148")
def test_refus_et_modele_muet(settings: Settings) -> None:
    client = navigateur(settings, Modele(RuntimeError("panne"), REFUS))
    token = jeton(client)
    numero = entretien(client, token)
    page = client.post("/agent/" + numero, data={"csrf": token, "message": "Refaire TPRM"})
    assert "pas à réfléchir" in page.text and "Répondre" in page.text  # l'entretien continue
    page = client.post("/agent/" + numero, data={"csrf": token, "message": "Refaire TPRM"})
    assert "Recommencer avec une autre idée" in page.text and "Envoyer la demande" not in page.text
    assert "n&#39;existe plus" in client.post("/agent/%s/creer" % numero, data={"csrf": token}).text  # refusé : clos


def test_lecture_du_modele() -> None:
    assert agent.read("pas du json") is None
    assert agent.read({"say": "", "done": False}) is None
    assert agent.read({"say": "ok", "done": True, "valid": True, "project": {"name": ""}}).valid is False
    tour = agent.read("```json\n%s\n```" % json.dumps(VALIDE))
    assert tour.valid and tour.project["personas"] == ["Acheteur", "Valideur"]
    assert agent.slug("Gestion des Écarts !", ["gestion-des-ecarts"]) == "gestion-des-ecarts-2"
    assert asyncio.run(
        agent.reply(Settings(env="dev", database_url="sqlite://", secret_key="t", data_dir="."), [], [], "fr", actor="x")
    ).failure


@pytest.mark.exigence("EX-149")
def test_le_projet_parait_a_l_accueil_en_cadrage(settings: Settings) -> None:
    client = navigateur(settings, Modele(VALIDE))
    projet_cree(client)
    accueil = client.get("/index.html").text
    assert '<article class="projet" data-statut="cadrage" data-projet="purchase-order-tracker">' in accueil
    assert 'for="filtre-statut-cadrage"' in accueil and "En cadrage" in accueil
    assert statuts.tuiles({statuts.PROTOTYPAGE: 1}, lambda x: x).count("tile-label") == 5  # sans cadrage, pas de tuile


@pytest.mark.exigence("EX-150")
def test_besoin_et_transcripts(settings: Settings) -> None:
    client = navigateur(settings, Modele(VALIDE))
    token = projet_cree(client)
    page = client.get("/cadrage/purchase-order-tracker").text
    assert "<strong>bons</strong> &lt;de&gt; commande" in page and "<li>un</li>" in page
    page = client.post(
        "/cadrage/purchase-order-tracker/transcripts",
        data={"csrf": token, "nom": "WS1"},
        files={"fichier": ("ws1.txt", "00:00:01 Speaker 1\nBonjour".encode("cp1252"))},
        follow_redirects=True,
    ).text
    assert "Transcript ajouté" in page and "WS1" in page
    refus = client.post("/cadrage/purchase-order-tracker/transcripts", data={"csrf": token}, files={"fichier": ("ws1.pdf", b"%PDF")})
    assert refus.status_code == 400 and ".txt ou .md" in refus.text
    page = client.post(
        "/cadrage/purchase-order-tracker",
        data={"csrf": token, "nom": "PO Tracker", "sujet": "S", "besoin": "Nouveau besoin"},
        follow_redirects=True,
    ).text
    assert "PO Tracker" in page and "Nouveau besoin" in page
    # un lecteur lit, ne modifie pas
    client.cookies.clear()
    client.cookies.set("hub-langue", "fr")
    lecteur = navigateur(settings, Modele())
    from bnp_shared.auth import session_value

    lecteur.cookies.set(settings.session_cookie, session_value(settings, "READER"))
    page = lecteur.get("/cadrage/purchase-order-tracker").text
    assert "PO Tracker" in page and "Ajouter le transcript" not in page
    refus = lecteur.post("/cadrage/purchase-order-tracker", data={"csrf": jeton(lecteur), "nom": "X"})
    assert refus.status_code == 400 and "créateur" in refus.text
    assert lecteur.get("/cadrage/inconnu").status_code == 404


@pytest.mark.exigence("EX-151")
def test_le_prompt_pour_le_prototype(settings: Settings, tmp_path: Path) -> None:
    client = navigateur(settings, Modele(VALIDE))
    token = projet_cree(client)
    client.post("/cadrage/purchase-order-tracker/transcripts", data={"csrf": token, "nom": "WS1", "texte": "00:00:01 Speaker 1\nBonjour"})
    texte = client.get("/cadrage/purchase-order-tracker/prompt.md").text
    assert "## Le besoin recueilli par IA Project Hub" in texte and "### WS1" in texte
    assert agent.PLACEHOLDER not in texte and texte.index("Le besoin recueilli") < texte.index("### WS1")
    assert client.get("/prompts/01-transcript-vers-proto.md.gz").status_code == 404  # jamais servi tel quel
    # posé compressé : l'installeur ne remplit jamais les noms de réglages que le prompt cite
    assert "__%s__" % "PYPI_MIRROR" in texte and not list((Path(__file__).parents[1] / "site" / "prompts").glob("*.md"))
    carte = agent.Card("k", "Nom", "Sujet", "Besoin")
    (tmp_path / "prompts").mkdir()
    (tmp_path / "prompts" / agent.PROMPT_FILE).write_text("# P\n\n## Le transcript de l'atelier\n\n%s\n" % agent.PLACEHOLDER)
    assert agent.PLACEHOLDER in agent.dev_prompt(tmp_path, carte, [])  # sans transcript, la place reste à remplir
    assert agent.dev_prompt(tmp_path / "rien", carte, []) == ""


@pytest.mark.exigence("EX-148")
def test_le_modele_mene_et_ne_conclut_pas_trop_tot(settings: Settings) -> None:
    trop_tot = dict(VALIDE, covered=["usage"])
    relance = {"say": "Et aujourd'hui, comment faites-vous, avec quel fichier ?", "done": False, "covered": ["usage", "users"]}
    modele = Modele(trop_tot, relance)
    client = navigateur(settings, modele)
    token = jeton(client)
    numero = entretien(client, token)
    page = client.post("/agent/" + numero, data={"csrf": token, "message": "Suivre les bons de commande, pour les acheteurs"})
    # le portail a renvoyé le verdict au modèle : il manque aujourd'hui, les données, le résultat attendu
    assert "Envoyer la demande" not in page.text and "avec quel fichier" in page.text
    assert "too early" in modele.appels[-1] and "today, data, result" in modele.appels[-1]
    assert page.text.count("agent-couvert") == 2 and "Sujets abordés" in page.text
    # les sujets couverts passent au tour suivant ; « J'ai tout dit » fait conclure sans renvoi
    modele.reponses.append(dict(VALIDE, covered=["today"]))
    page = client.post("/agent/" + numero, data={"csrf": token, "message": "", "fin": "1"})
    assert "Envoyer la demande" in page.text and "J&#39;ai tout dit, tu peux conclure." in page.text
    assert "Covered so far: usage, users" in modele.appels[-1] and "conclude now" in modele.appels[-1]
    assert len(modele.appels) == 3


@pytest.mark.exigence("EX-153")
def test_le_createur_supprime_son_projet(settings: Settings) -> None:
    client = navigateur(settings, Modele(VALIDE))
    token = projet_cree(client)
    assert "Supprimer le projet" in client.get("/cadrage/purchase-order-tracker").text
    lecteur = navigateur(settings, Modele())
    from bnp_shared.auth import session_value

    lecteur.cookies.set(settings.session_cookie, session_value(settings, "READER"))
    assert "Supprimer le projet" not in lecteur.get("/cadrage/purchase-order-tracker").text
    refus = lecteur.post("/cadrage/purchase-order-tracker/supprimer", data={"csrf": jeton(lecteur)})
    assert refus.status_code == 400 and "suppriment" in refus.text
    page = client.post("/cadrage/purchase-order-tracker/supprimer", data={"csrf": token}, follow_redirects=False)
    assert page.status_code == 303 and page.headers["location"].endswith("/index.html")
    assert 'data-projet="purchase-order-tracker"' not in client.get("/index.html").text
    assert client.get("/cadrage/purchase-order-tracker").status_code == 404
    assert client.post("/cadrage/purchase-order-tracker/supprimer", data={"csrf": token}).status_code == 404
