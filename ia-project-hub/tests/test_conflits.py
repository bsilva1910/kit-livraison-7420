"""Une nouvelle exigence challengée par le modèle de langage de la banque avec les specs et les exigences de son projet
(Bruno, 19 et 20/10/2026), pour pouvoir la développer sans se poser de questions : elle existe déjà, elle s'oppose à une
autre, ou il faut la compléter. Garder la nouvelle (les existantes cochées sont annulées), garder l'existante (rien n'est
enregistré), réécrire ou compléter (la proposition du modèle est dans le formulaire). Le modèle est celui de GovCo, par
cto-office ; ici, les tests répondent à sa place."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import List, Tuple

import pytest
from fastapi.testclient import TestClient
from tests.tech import TECH, nommer_tech

from bnp_shared.auth import session_value
from ia_project_hub import diagnostics, exigences, jobs, langue, llm, modifications
from ia_project_hub.settings import Settings, load_settings
from ia_project_hub.site import SITE
from ia_project_hub.ui_web.app import create_app
from test_exigences_portail import BASE, jeton, liste, valeurs

ACTIVES = [x for x in BASE if x["etat"] != "annulee"]
EXISTANTE = ACTIVES[0]
NUMERO = str(EXISTANTE["numero"])
PROPOSITION = {
    "want": "exporter la liste en PDF signé",
    "so_that": "la joindre au comité",
    "expected": "Étant donné une liste, quand je l'exporte, alors un PDF signé est produit",
}


class Modele:
    """Répond à la place du modèle de la banque et garde ce qu'on lui a envoyé."""

    def __init__(self, reponse: object = None, erreur: Exception | None = None) -> None:
        self.reponse, self.erreur = reponse, erreur
        self.appels: List[Tuple[str, str]] = []

    async def __call__(self, system: str, prompt: str) -> object:
        self.appels.append((system, prompt))
        if self.erreur:
            raise self.erreur
        return self.reponse


def opposition(numero: str = NUMERO, proposition: dict | None = PROPOSITION) -> dict:
    return {"conflicts": [{"number": numero, "reason": "elle interdit ce que l'autre demande"}], "proposal": proposition}


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)  # le tech admin vient de TECH_ADMINS seul (30/11/2026)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path), llm_enabled=True)


def navigateur(settings: Settings, modele: Modele | None = None) -> TestClient:
    """Le PO de TPRM (seed-demo), seul à modifier ses exigences avec le tech admin passé PO (20/10/2026)."""
    client = TestClient(create_app(settings, llm_call=modele))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    client.cookies.set(settings.session_cookie, session_value(settings, "PO-TPRM"), domain="testserver.local")
    return client


def nouvelle(client: TestClient, **autres: str) -> dict:
    formulaire = client.get("/exigences/tprm/ajouter").text
    return valeurs(
        EXISTANTE, **dict({"veux": "exporter la liste en PDF", "pour": "la joindre au comité", "csrf": jeton(formulaire)}, **autres)
    )


def run(coro):  # type: ignore[no-untyped-def]
    return asyncio.run(coro)


# --- le modèle : ce qu'on lui envoie, ce qu'on lit de sa réponse


def test_la_reponse_du_modele_est_lue_et_bornee_a_la_liste():
    connus = ["EX-001", "EX-002"]
    verdict = llm.read(opposition("EX-001"), connus)
    assert verdict == llm.Verdict(
        conflicts=[("EX-001", "elle interdit ce que l'autre demande")],
        proposal={"veux": "exporter la liste en PDF signé", "pour": "la joindre au comité", "attendu": PROPOSITION["expected"]},
        expected=PROPOSITION["expected"],
    )
    texte = "```json\n%s\n```" % json.dumps(
        {
            "conflicts": [
                {"number": "EX-999", "reason": "x"},
                {"number": "EX-002", "reason": " deux\n mots "},
                {"number": "EX-002", "reason": "encore"},
                "rien",
            ],
            "proposal": {"want": "", "so_that": "p"},
        }
    )
    assert llm.read(texte, connus) == llm.Verdict(conflicts=[("EX-002", "deux mots")])  # proposition incomplète : aucune
    # rien à redire : pas de proposition, mais le cas de test qu'elle donne sert à qui n'en a pas écrit (00:32:48)
    assert llm.read({"conflicts": [], "proposal": PROPOSITION}, connus) == llm.Verdict(expected=PROPOSITION["expected"])
    assert llm.read({"conflicts": [], "proposal": PROPOSITION}, connus).clear
    assert llm.read("pas du JSON", connus) is None and llm.read({"autre": 1}, connus) is None


def test_doublons_et_questions():
    connus = ["EX-001", "EX-002"]
    verdict = llm.read(
        {
            "duplicates": [{"number": "EX-001", "reason": "même export"}, {"number": "EX-002", "reason": "x"}],
            "conflicts": [{"number": "EX-002", "reason": "contraire"}],
            "questions": ["Quel format ?", " ", 3] + ["Q%d ?" % n for n in range(9)],
            "proposal": PROPOSITION,
        },
        connus,
    )
    assert verdict.conflicts == [("EX-002", "contraire")]  # doublon et opposition : une opposition
    assert verdict.duplicates == [("EX-001", "même export")]
    assert verdict.questions == ["Quel format ?", "Q0 ?", "Q1 ?", "Q2 ?", "Q3 ?"]  # cinq au plus
    assert verdict.proposal is not None and not verdict.clear
    seul_doublon = llm.read({"duplicates": [{"number": "EX-001", "reason": "r"}], "proposal": PROPOSITION}, connus)
    assert seul_doublon is not None and seul_doublon.proposal is None  # un doublon ne se réécrit pas
    a_completer = llm.read({"questions": ["Qui valide ?"], "proposal": PROPOSITION}, connus)
    assert a_completer is not None and a_completer.proposal is not None


@pytest.mark.exigence("EX-025")
def test_le_contexte_du_projet_tient_dans_la_limite():
    donnees = {
        "besoin": "Suivre les tiers.",
        "documents": [
            {"titre": "Spec", "version": "0.5", "date": "2026-10-15", "texte": "A" * 50},
            {"titre": "Atelier 2", "version": "", "date": "2026-10-01", "texte": "B" * 50},
            {"titre": "Atelier 1", "version": "", "date": "", "texte": "C" * 10},
        ],
    }
    tout = llm.context(donnees)
    assert tout.documents == 3 and tout.left_out == []
    assert tout.text.startswith("# Initial need of the project\n\nSuivre les tiers.")
    assert "## Spec (version 0.5, 2026-10-15)\n\n" + "A" * 50 in tout.text and "## Atelier 1\n\nCCC" in tout.text
    court = llm.context(donnees, limit=110)
    assert court.documents == 2 and court.left_out == ["Atelier 2"] and "BBB" not in court.text
    assert llm.context({}) == llm.Context("", 0, [])


def test_le_contexte_ecrit_par_build_py():
    contexte = json.loads((SITE / "contexte-ia.json").read_text(encoding="utf-8"))
    tprm = contexte["tprm"]
    assert tprm["besoin"] and tprm["documents"]
    versionnes = [d["titre"] for d in tprm["documents"] if d["version"]]
    assert versionnes and len(versionnes) == len(set(versionnes))  # d'un document versionné, la dernière version seule
    assert llm.context(tprm).left_out == []


def test_le_prompt_porte_les_exigences_et_la_langue_des_raisons():
    texte = llm.prompt(
        {"persona": "PO", "fonction": "Export", "role": "r", "veux": "v", "pour": "p"},
        ACTIVES[:2],
        "fr",
        llm.context({"besoin": "Le besoin."}),
    )
    assert texte.startswith("Write the reasons and the questions in French.\n\n# Initial need of the project")
    assert "%s [%s / screen %s]" % (NUMERO, EXISTANTE["persona"], EXISTANTE["fonction"]) in texte
    assert texte.endswith("# New requirement\n\nNEW [PO / screen Export] role: r | want: v | so that: p")
    assert "# Existing requirements\n\n(none)" in llm.prompt({}, [], "en")


@pytest.mark.exigence("EX-027")
def test_sans_modele_l_ecran_dit_pourquoi(monkeypatch):
    nouvelle_ = {"role": "r", "veux": "v", "pour": "p"}
    eteint = Settings(env="dev", llm_enabled=False)
    assert run(llm.review(eteint, nouvelle_, [], "fr", actor="a", about="b")).failure.startswith("La vérification")
    allume = Settings(env="dev", llm_enabled=True)
    monkeypatch.setattr(llm, "library", lambda: llm.STANDIN)
    assert run(llm.review(allume, nouvelle_, [], "fr", actor="a", about="b")).failure == ("Le modèle de langage n'est pas joignable d'ici.")
    panne = Modele(erreur=RuntimeError("401"))
    assert run(llm.review(allume, nouvelle_, [], "fr", actor="a", about="b", call=panne)).failure == (
        "Le modèle de langage n'a pas répondu."
    )
    assert run(llm.review(allume, nouvelle_, [], "fr", actor="a", about="b", call=Modele("bavard"))).failure == (
        "La réponse du modèle de langage est illisible."
    )

    async def lent(system: str, prompt: str) -> object:
        await asyncio.sleep(1)
        return {}

    monkeypatch.setattr(llm, "TIMEOUT", -4.95)
    assert run(llm.review(allume, nouvelle_, [], "fr", actor="a", about="b", call=lent)).failure == (
        "Le modèle de langage n'a pas répondu à temps."
    )


def test_la_librairie_du_poste_est_la_doublure_ou_rien():
    assert llm.library() in (llm.ABSENT, llm.STANDIN)
    # préfixées LLM_CIB_ depuis le 21/10/2026 (CTO Office) ; les anciens noms ne comptent plus
    assert llm.missing_variables({"LLM_CIB_API_URL": "x", "LLM_CIB_MODEL": " ", "TOKEN_URL": "y"}) == [
        "LLM_CIB_MODEL",
        "LLM_CIB_TOKEN_URL",
        "LLM_CIB_CLIENT_ID",
        "LLM_CIB_CLIENT_SECRET",
        "LLM_CIB_CERT_FILE_PATH",
        "LLM_CIB_TLS_PRIVATE_KEY",
    ]


def test_le_reglage_et_le_diagnostic(tmp_path: Path):
    assert load_settings({"LLM_ENABLED": "true"}, tmp_path / "absent").llm_enabled
    assert not load_settings({}, tmp_path / "absent").llm_enabled
    eteint = Settings(env="dev")
    assert diagnostics.language_model(eteint).state == diagnostics.OK
    assert diagnostics.language_model(eteint) in diagnostics.run_checks(eteint, tmp_path)
    allume = Settings(env="dev", llm_enabled=True)
    assert diagnostics.language_model(allume, library=llm.ABSENT).state == diagnostics.FAIL
    assert diagnostics.language_model(allume, library=llm.STANDIN).state == diagnostics.WARN
    certificat = tmp_path / "cert.pem"
    certificat.write_text("x", encoding="utf-8")
    env = dict(dict.fromkeys(llm.REQUIRED, "x"), **dict.fromkeys(llm.CERTIFICATES, str(certificat)))
    manque = diagnostics.language_model(allume, environ={}, library=llm.REAL)
    assert manque.state == diagnostics.FAIL and "LLM_CIB_API_URL" in manque.detail
    # un certificat dont le chemin ne mène à rien : dit par check, pas au premier appel du modèle
    sans_fichier = diagnostics.language_model(allume, environ=dict(env, LLM_CIB_TLS_PRIVATE_KEY=str(tmp_path / "non")), library=llm.REAL)
    assert sans_fichier.state == diagnostics.FAIL and sans_fichier.detail.endswith("LLM_CIB_TLS_PRIVATE_KEY")
    assert str(tmp_path) not in sans_fichier.detail  # le nom, jamais le chemin

    async def modeles() -> List[str]:
        return ["x", "y"]

    async def panne() -> List[str]:
        raise OSError("proxy")

    assert diagnostics.language_model(allume, environ=env, library=llm.REAL, reach=modeles).state == diagnostics.OK
    assert (
        diagnostics.language_model(allume, environ=dict(env, LLM_CIB_MODEL="z"), library=llm.REAL, reach=modeles).state == diagnostics.WARN
    )
    echec = diagnostics.language_model(allume, environ=env, library=llm.REAL, reach=panne)
    assert echec.state == diagnostics.FAIL and "OSError" in echec.detail


@pytest.mark.exigence("EX-125")
def test_le_monitoring_dit_si_le_modele_est_pret_sans_l_appeler(tmp_path: Path):
    """/health/details (call=False) : éteint, allumé avec la doublure ou un réglage manquant, ou prêt ; le service
    n'est jamais appelé (30/10/2026)."""

    async def jamais() -> List[str]:
        raise AssertionError("le modèle ne doit pas être appelé")

    eteint = diagnostics.language_model(Settings(env="dev"), call=False)
    assert eteint.state == diagnostics.OK and eteint.detail.startswith("LLM_ENABLED off")
    allume = Settings(env="dev", llm_enabled=True)
    assert diagnostics.language_model(allume, library=llm.STANDIN, call=False).state == diagnostics.WARN
    assert diagnostics.language_model(allume, environ={}, library=llm.REAL, call=False).state == diagnostics.FAIL
    certificat = tmp_path / "cert.pem"
    certificat.write_text("x", encoding="utf-8")
    env = dict(dict.fromkeys(llm.REQUIRED, "x"), **dict.fromkeys(llm.CERTIFICATES, str(certificat)))
    pret = diagnostics.language_model(allume, environ=env, library=llm.REAL, reach=jamais, call=False)
    assert pret.state == diagnostics.OK and pret.detail.startswith("LLM_ENABLED on") and "not called" in pret.detail
    lignes = {c.name: c for c in diagnostics.run_checks(allume, tmp_path, model=False)}
    assert lignes["Language model"].state == diagnostics.WARN  # la doublure du poste de développement


def test_la_phrase_d_une_exigence():
    x = {"role": "administrateur", "veux": "voir", "pour": "savoir"}
    assert exigences.phrase(x, False) == "En tant qu'administrateur, je veux voir, pour savoir."
    assert exigences.phrase(dict(x, role="user", pour="so that I know"), True) == "As a user, I want voir, so that I know."


# --- l'écran


def test_le_bouton_n_existe_que_si_le_modele_est_allume(settings: Settings):
    page = navigateur(settings).get("/exigences/tprm/ajouter").text
    assert ">Proposer<" in page and "Enregistrer sans vérifier" in page  # « Proposer » fait vérifier d'abord (21/10/2026)
    eteint = Settings(env="dev", database_url=settings.database_url, secret_key="test", data_dir=settings.data_dir)
    client = navigateur(eteint)
    assert "/verifier" not in client.get("/exigences/tprm/ajouter").text
    assert "/verifier" not in client.get("/exigences/tprm/%s" % NUMERO).text  # une modification ne se vérifie pas


@pytest.mark.exigence("EX-025")
@pytest.mark.exigence("EX-076")
def test_aucune_opposition_elle_est_postee(settings: Settings):
    """Atelier du 21/10/2026, 00:36:20 : ni opposition ni rapport, « ça poste » sans un clic de plus."""
    modele = Modele({"conflicts": [], "proposal": None})
    client = navigateur(settings, modele)
    reponse = client.post("/exigences/tprm/ajouter/verifier", data=nouvelle(client), follow_redirects=False)
    assert reponse.status_code == 303
    with create_app(settings).state.session_factory() as db:
        ajoutees = [n for n, r in modifications.changes(db, "tprm").items() if r.added]
    assert len(ajoutees) == 1
    assert reponse.headers["location"] == "/projets/tprm-exigences.html?etat=verifiee#%s" % ajoutees[0]
    page = client.get(reponse.headers["location"]).text
    assert "L&#x27;IA n&#x27;a rien à redire : l&#x27;exigence est enregistrée." in page
    _, prompt = modele.appels[0]
    contexte = llm.context(json.loads((SITE / "contexte-ia.json").read_text(encoding="utf-8"))["tprm"])
    assert "exporter la liste en PDF" in prompt and contexte.text in prompt  # les specs du projet partent avec elle
    assert len([ligne for ligne in prompt.splitlines() if ligne.startswith("EX-")]) == len(ACTIVES)
    for annulee in (x for x in BASE if x["etat"] == "annulee"):
        assert "%s [" % annulee["numero"] not in prompt


@pytest.mark.exigence("EX-082")
def test_sans_resultat_attendu_celui_de_l_ia_est_garde(settings: Settings):
    """Atelier du 21/10/2026, 00:32:48 - 00:33:15 : sans cas de test, l'IA en propose un, que l'on peut modifier après ;
    celui qu'a écrit le PO n'est jamais remplacé."""
    reponse_ia = {"conflicts": [], "proposal": {"want": "exporter la liste en PDF", "expected": PROPOSITION["expected"]}}
    client = navigateur(settings, Modele(reponse_ia))
    reponse = client.post("/exigences/tprm/ajouter/verifier", data=nouvelle(client, attendu=""), follow_redirects=False)
    assert "etat=verifiee-attendu" in reponse.headers["location"]
    assert "avec le résultat attendu qu&#x27;elle propose, à relire." in client.get(reponse.headers["location"]).text
    with create_app(settings).state.session_factory() as db:
        ajoutee = [r for r in modifications.changes(db, "tprm").values() if r.added][0]
        assert ajoutee.expected == PROPOSITION["expected"]
    client = navigateur(settings, Modele(reponse_ia))
    ecrit = client.post("/exigences/tprm/ajouter/verifier", data=nouvelle(client, attendu="Le PDF porte la date"), follow_redirects=False)
    assert ecrit.headers["location"].split("?")[1].startswith("etat=verifiee#")
    with create_app(settings).state.session_factory() as db:
        assert "Le PDF porte la date" in [r.expected for r in modifications.changes(db, "tprm").values()]


@pytest.mark.exigence("EX-082")
def test_avec_des_questions_le_cas_de_test_de_l_ia_est_dans_le_formulaire(settings: Settings):
    reponse_ia = {"questions": ["Quel format ?"], "proposal": {"want": "exporter la liste en PDF", "expected": PROPOSITION["expected"]}}
    client = navigateur(settings, Modele(reponse_ia))
    page = client.post("/exigences/tprm/ajouter/verifier", data=nouvelle(client, attendu="")).text
    assert "alors un PDF signé est produit</textarea>" in page


@pytest.mark.exigence("EX-025")
def test_avec_des_questions_rien_n_est_enregistre(settings: Settings):
    client = navigateur(settings, Modele({"questions": ["Quel format ?"], "proposal": None}))
    page = client.post("/exigences/tprm/ajouter/verifier", data=nouvelle(client)).text
    contexte = llm.context(json.loads((SITE / "contexte-ia.json").read_text(encoding="utf-8"))["tprm"])
    assert "Relue avec %d document(s) de spécification et %d exigence(s) active(s)." % (contexte.documents, len(ACTIVES)) in page
    assert "À compléter : 1 question(s)" in page and "exporter la liste en PDF</textarea>" in page
    assert "Garder la nouvelle" not in page and "Enregistrer la nouvelle" not in page
    with create_app(settings).state.session_factory() as db:
        assert modifications.changes(db, "tprm") == {}  # vérifier n'enregistre rien


@pytest.mark.exigence("EX-026")
@pytest.mark.exigence("EX-083")
def test_opposition_les_trois_choix_et_la_proposition_dans_le_formulaire(settings: Settings):
    client = navigateur(settings, Modele(opposition()))
    page = client.post("/exigences/tprm/ajouter/verifier", data=nouvelle(client)).text
    assert "En opposition avec 1 exigence(s) existante(s)" in page
    assert "<strong>%s</strong> %s" % (NUMERO, exigences.phrase(EXISTANTE, False).replace("'", "&#39;")) in page
    assert "elle interdit ce que l&#39;autre demande" in page
    for choix in ("Garder la nouvelle", "Garder l&#39;existante", "Réécrire", "Proposition de l&#39;IA"):
        assert choix in page
    assert 'href="/projets/tprm-exigences.html#%s"' % NUMERO in page
    assert 'name="annuler" value="%s" checked' % NUMERO in page and "data-confirm=" not in page
    # ou modifier l'existante (atelier du 21/10/2026, 00:36:06), dans un autre onglet
    assert (
        '<a class="btn btn-secondary btn-sm" href="/exigences/tprm/%s" target="_blank" rel="noopener">Modifier %s</a>' % (NUMERO, NUMERO)
        in page
    )
    assert "required>exporter la liste en PDF signé</textarea>" in page  # la proposition, dans le formulaire
    assert '<input type="hidden" name="veux" value="exporter la liste en PDF">' in page  # la nouvelle, telle quelle


@pytest.mark.exigence("EX-026")
def test_garder_la_nouvelle_annule_l_existante(settings: Settings):
    client = navigateur(settings, Modele(opposition()))
    donnees = nouvelle(client)
    suivant = modifications.next_number(BASE, {})
    reponse = client.post("/exigences/tprm/ajouter/garder", data=dict(donnees, annuler=[NUMERO, NUMERO]))
    assert reponse.status_code == 200 and reponse.url.fragment == suivant
    assert "annulée le %s par Camille Durand : En opposition avec %s" % (datetime.now().strftime("%d/%m/%Y"), suivant) in reponse.text
    sans = client.post("/exigences/tprm/ajouter/garder", data=nouvelle(client))  # rien de coché : seulement ajoutée
    assert sans.status_code == 200
    with create_app(settings).state.session_factory() as db:
        lignes = modifications.changes(db, "tprm")
        assert lignes[suivant].added and lignes[NUMERO].cancelled_reason == "En opposition avec %s" % suivant
        assert len(lignes) == 3


@pytest.mark.exigence("EX-026")
def test_existe_deja_garder_l_existante_ou_remplacer(settings: Settings):
    autre = str(ACTIVES[1]["numero"])
    client = navigateur(
        settings,
        Modele(
            {
                "duplicates": [{"number": NUMERO, "reason": "le même export"}],
                "conflicts": [{"number": autre, "reason": "contraire"}],
                "questions": [],
            }
        ),
    )
    page = client.post("/exigences/tprm/ajouter/verifier", data=nouvelle(client)).text
    assert "Existe déjà : 1 exigence(s)" in page and "le même export" in page
    assert 'name="remplacer" value="%s">' % NUMERO in page and "Remplacer %s" % NUMERO in page  # pas coché d'office
    assert 'href="/projets/tprm-exigences.html#%s"' % autre in page  # garder l'existante : la première citée
    suivant = modifications.next_number(BASE, {})
    client.post("/exigences/tprm/ajouter/garder", data=dict(nouvelle(client), annuler=autre, remplacer=[NUMERO, autre]))
    with create_app(settings).state.session_factory() as db:
        lignes = modifications.changes(db, "tprm")
        assert lignes[NUMERO].cancelled_reason == "Remplacée par %s" % suivant
        assert lignes[autre].cancelled_reason == "En opposition avec %s" % suivant  # une seule raison par exigence
    client = navigateur(settings, Modele({"duplicates": [{"number": NUMERO, "reason": "r"}], "proposal": PROPOSITION}))
    page = client.post("/exigences/tprm/ajouter/verifier", data=nouvelle(client)).text
    assert "Proposition de l" not in page and ">Réécrire<" not in page and ">Compléter<" not in page


def test_a_completer_les_questions_et_la_proposition(settings: Settings):
    client = navigateur(
        settings,
        Modele({"duplicates": [], "conflicts": [], "questions": ["Quel format de PDF ?", "Qui peut exporter ?"], "proposal": PROPOSITION}),
    )
    page = client.post("/exigences/tprm/ajouter/verifier", data=nouvelle(client)).text
    assert "À compléter : 2 question(s)" in page
    assert "<li>Quel format de PDF ?</li><li>Qui peut exporter ?</li>" in page
    assert "Rien à redire" not in page and "Garder la nouvelle" not in page  # rien d'existant à garder
    assert "Proposition de l&#39;IA" in page and "required>exporter la liste en PDF signé</textarea>" in page
    client = navigateur(settings, Modele({"conflicts": [{"number": NUMERO, "reason": "r"}], "questions": ["Quand ?"]}))
    page = client.post("/exigences/tprm/ajouter/verifier", data=nouvelle(client)).text
    assert "Répondre aux questions dans le formulaire." in page and ">Réécrire<" in page
    client = navigateur(settings, Modele({"duplicates": [{"number": NUMERO, "reason": "r"}], "questions": ["Quand ?"]}))
    page = client.post("/exigences/tprm/ajouter/verifier", data=nouvelle(client)).text
    assert ">Compléter<" in page


def test_le_contexte_n_est_jamais_servi(settings: Settings):
    assert navigateur(settings).get("/contexte-ia.json").status_code == 404


def test_garder_la_nouvelle_supprime_une_exigence_ajoutee_ici_apres_confirmation(settings: Settings):
    client = navigateur(settings)
    premiere = modifications.next_number(BASE, {})
    client.post("/exigences/tprm/ajouter", data=nouvelle(client))
    client = navigateur(settings, Modele(opposition(premiere, None)))
    page = client.post("/exigences/tprm/ajouter/verifier", data=nouvelle(client, veux="ne jamais exporter")).text
    assert "Supprimer %s" % premiere in page and "data-confirm=" in page
    assert "Réécrire la nouvelle exigence dans le formulaire." in page and "Proposition de l" not in page
    client.post("/exigences/tprm/ajouter/garder", data=dict(nouvelle(client, veux="ne jamais exporter"), annuler=premiere))
    texte = liste(client)
    assert "ne jamais exporter" in texte and 'id="%s"' % premiere not in texte
    with create_app(settings).state.session_factory() as db:
        assert premiere not in modifications.changes(db, "tprm")


def test_garder_la_nouvelle_refuse_une_exigence_deja_annulee_et_un_jeton_perime(settings: Settings):
    client = navigateur(settings)
    annulee = next((x for x in BASE if x["etat"] == "annulee"), None)
    if annulee is not None:
        page = client.post("/exigences/tprm/ajouter/garder", data=dict(nouvelle(client), annuler=annulee["numero"])).text
        assert "%s est déjà annulée." % annulee["numero"] in page
        with create_app(settings).state.session_factory() as db:
            assert modifications.changes(db, "tprm") == {}  # tout ou rien
    assert client.post("/exigences/tprm/ajouter/garder", data=dict(nouvelle(client), csrf="vieux")).status_code == 403
    assert client.post("/exigences/tprm/ajouter/garder", data=dict(nouvelle(client), veux=" ")).status_code == 200


@pytest.mark.exigence("EX-027")
def test_un_modele_en_panne_laisse_enregistrer(settings: Settings):
    client = navigateur(settings, Modele(erreur=RuntimeError("panne")))
    page = client.post("/exigences/tprm/ajouter/verifier", data=nouvelle(client)).text
    assert "Le modèle de langage n&#39;a pas répondu." in page and "exporter la liste en PDF</textarea>" in page
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert "The language model did not answer." in client.post("/exigences/tprm/ajouter/verifier", data=nouvelle(client)).text


def test_verifier_refuse_un_champ_manquant_un_jeton_perime_un_projet_inconnu(settings: Settings):
    modele = Modele(opposition())
    client = navigateur(settings, modele)
    assert "sont nécessaires" in client.post("/exigences/tprm/ajouter/verifier", data=nouvelle(client, veux=" ")).text
    assert client.post("/exigences/tprm/ajouter/verifier", data=dict(nouvelle(client), csrf="vieux")).status_code == 403
    assert client.post("/exigences/inconnu/ajouter/verifier", data=nouvelle(client)).status_code == 403
    assert modele.appels == []
