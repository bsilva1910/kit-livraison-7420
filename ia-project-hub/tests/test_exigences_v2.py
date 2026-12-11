"""Les exigences saisies sur le portail depuis le 21/10/2026 (Bruno, puis l'atelier du même jour) : un persona ou
plusieurs, un écran, des sous-écrans, « je veux », « pour » facultatif et le résultat attendu ; traduites à
l'enregistrement par le modèle de la banque ; leur historique ; la validation en masse par le PO ; « en production »
quand la release qui les a livrées y est passée ; la grille du kit."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import List, Tuple

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from tests.tech import TECH, nommer_tech

from bnp_shared.auth import session_value
from bnp_shared.db import make_engine
from ia_project_hub import exigences, jobs, langue, modifications
from ia_project_hub.models import Release, RequirementChange, RequirementVersion
from ia_project_hub.settings import Settings
from ia_project_hub.site import SITE
from ia_project_hub.ui_web.app import create_app

FR = modifications.surveyed(SITE)["tprm"]
EN = modifications.surveyed(SITE / "en")["tprm"]
PREMIERE = FR[0]
LIVREE = next(x for x in FR if x["etat"] == "a-valider" and x.get("livraison"))
AUJOURDHUI = datetime.now().strftime("%d/%m/%Y")


class Traducteur:
    """Répond à la place du modèle : la traduction d'un champ est son texte entre crochets."""

    def __init__(self) -> None:
        self.appels: List[Tuple[str, str]] = []

    async def __call__(self, system: str, prompt: str) -> object:
        self.appels.append((system, prompt))
        if system.startswith("You translate"):
            return {k: "[%s]" % v for k, v in json.loads(prompt).items()}
        return {"duplicates": [], "conflicts": [], "questions": [], "related": [{"number": PREMIERE["numero"], "reason": "même écran"}]}


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)  # le tech admin vient de TECH_ADMINS seul (30/11/2026)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path), llm_enabled=True)


def navigateur(settings: Settings, modele: object = None, langue_choisie: str = "fr", qui: str = "PO-TPRM") -> TestClient:
    client = TestClient(create_app(settings, llm_call=modele))  # type: ignore[arg-type]
    client.cookies.set(langue.COOKIE, langue_choisie, domain="testserver.local")
    client.cookies.set(settings.session_cookie, session_value(settings, qui), domain="testserver.local")
    return client


def jeton(page: str) -> str:
    return page.split('name="csrf" value="', 1)[1].split('"', 1)[0]


def ajouter(client: TestClient, **champs: object):
    formulaire = client.get("/exigences/tprm/ajouter").text
    donnees = dict(
        {"persona": [PREMIERE["persona"]], "fonction": PREMIERE["fonction"], "veux": "exporter la liste", "csrf": jeton(formulaire)},
        **champs,
    )
    return client.post("/exigences/tprm/ajouter", data=donnees)


def liste(client: TestClient) -> str:
    return client.get("/projets/tprm-exigences.html").text


@pytest.mark.exigence("EX-062")
def test_le_formulaire_propose_personas_ecrans_et_exigences_voisines(settings: Settings):
    page = navigateur(settings).get("/exigences/tprm/ajouter").text
    # des listes seulement (atelier du 21/10/2026) : un nouveau persona se décide en atelier, pas dans le formulaire
    assert 'name="persona" value="%s"' % PREMIERE["persona"] in page and 'name="persona_autre"' not in page
    assert '<select class="input" name="fonction" required>' in page
    assert '<option value="%s">' % PREMIERE["fonction"] in page and 'id="exig-ecrans-json"' in page
    ecrans = json.loads(page.split('id="exig-ecrans-json">', 1)[1].split("</script>", 1)[0])
    assert PREMIERE["fonction"] in ecrans["ecrans"][PREMIERE["persona"]]
    avec = next(x for x in FR if x["ecran"] and not str(x["ecran"]).startswith("/"))
    assert str(avec["ecran"]).split(",")[0].strip() in ecrans["sous"][avec["fonction"]]  # les sous-écrans de l'écran
    assert 'name="attendu"' in page and 'name="role"' not in page  # plus de rôle à saisir (atelier du 21/10/2026)
    assert '<li data-persona="%s" data-ecran="%s" data-sous="%s" hidden>' % (
        PREMIERE["persona"],
        PREMIERE["fonction"],
        PREMIERE["ecran"] or "",
    ) in page.replace("&#39;", "'")
    assert "Résultat attendu (cas de test)" in page


@pytest.mark.exigence("EX-062", "EX-063", "EX-064")
def test_plusieurs_personas_traduite_a_l_enregistrement_et_son_historique(settings: Settings):
    modele = Traducteur()
    po = navigateur(settings, modele)
    autre = next(x["persona"] for x in FR if x["persona"] != PREMIERE["persona"])
    reponse = ajouter(
        po, persona=[PREMIERE["persona"], autre], pour="", attendu="Étant donné une liste, alors un fichier", ecran=["Liste", "Export"]
    )
    numero = reponse.url.fragment
    page = reponse.text
    ligne = page.split('id="%s">' % numero, 1)[1].split("</tr>", 1)[0]
    assert "%s, %s" % (PREMIERE["persona"], autre) in ligne and " data-many" in ligne
    assert "Liste, Export" in ligne  # deux sous-écrans cochés
    assert "je veux exporter la liste." in ligne  # « pour » est facultatif
    assert "Résultat attendu :</strong> Étant donné une liste, alors un fichier" in ligne
    assert "Ajoutée le %s par Camille Durand" % AUJOURDHUI in ligne
    # les libellés des listes ne partent pas au modèle : la liste anglaise les dit
    envoye = json.loads(next(p for s, p in modele.appels if s.startswith("You translate")))
    assert "persona" not in envoye and envoye["veux"] == "exporter la liste"
    po.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    anglais = liste(po).split('id="%s">' % numero, 1)[1].split("</tr>", 1)[0]
    assert "[exporter la liste]" in anglais and "Translated from French on" in anglais
    assert EN[0]["persona"] in anglais  # le persona de la liste, dit par la liste anglaise
    # modifiée : une nouvelle version dans l'historique, signée
    po.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    formulaire = po.get("/exigences/tprm/%s/modifier" % numero).text
    assert 'name="persona" value="%s" checked' % PREMIERE["persona"] in formulaire
    page = po.post(
        "/exigences/tprm/%s" % numero,
        data={
            "persona": [PREMIERE["persona"]],
            "fonction": PREMIERE["fonction"],
            "veux": "exporter la liste en PDF",
            "csrf": jeton(formulaire),
        },
    ).text
    assert "Exigence enregistrée." in page  # back on its card (30/10/2026)
    ligne = liste(po).split('id="%s">' % numero, 1)[1].split("</tr>", 1)[0]
    assert "Historique (2)" in ligne and "Ajoutée le %s par Camille Durand" % AUJOURDHUI in ligne
    assert "Modifiée le %s par Camille Durand" % AUJOURDHUI in ligne and "exporter la liste en PDF" in ligne


@pytest.mark.exigence("EX-063", "EX-069")
def test_saisie_en_anglais_traduite_en_francais_et_sans_modele_pas_encore_traduite(settings: Settings):
    po = navigateur(settings, Traducteur(), "en")
    numero = ajouter(po, persona=[EN[0]["persona"]], fonction=EN[0]["fonction"], veux="export the list").url.fragment
    po.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    ligne = liste(po).split('id="%s">' % numero, 1)[1].split("</tr>", 1)[0]
    assert "[export the list]" in ligne and "Traduite de l&#x27;anglais le %s" % AUJOURDHUI in ligne
    assert PREMIERE["persona"] in ligne

    eteint = Settings(env="dev", database_url=settings.database_url, secret_key="test", data_dir=settings.data_dir)
    po = navigateur(eteint)
    numero = ajouter(po, veux="filtrer la liste").url.fragment
    po.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    ligne = liste(po).split('id="%s">' % numero, 1)[1].split("</tr>", 1)[0]
    assert "filtrer la liste" in ligne and "Not translated yet" in ligne and EN[0]["persona"] in ligne
    # rattrapée plus tard par la commande, quand le modèle répond
    assert jobs.translate_pending(settings, Traducteur()) == 1
    assert "[filtrer la liste]" in liste(po)


@pytest.mark.exigence("EX-063")
def test_saisie_en_francais_depuis_la_page_anglaise(settings: Settings):
    """Le portail s'ouvre en anglais : une exigence écrite en français y reste française, ses libellés pris dans les
    listes anglaises dits en français, et c'est la page anglaise qui montre la traduction (21/10/2026)."""
    po = navigateur(settings, Traducteur(), "en")
    numero = ajouter(
        po, persona=[EN[0]["persona"]], fonction=EN[0]["fonction"], veux="exporter la liste pour la partager avec le comité"
    ).url.fragment
    ligne = liste(po).split('id="%s">' % numero, 1)[1].split("</tr>", 1)[0]
    assert "[exporter la liste pour la partager avec le comité]" in ligne and "Translated from French on" in ligne
    po.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    ligne = liste(po).split('id="%s">' % numero, 1)[1].split("</tr>", 1)[0]
    assert "je veux exporter la liste pour la partager avec le comité" in ligne and "traduite" not in ligne.lower()
    assert PREMIERE["persona"] in ligne and PREMIERE["fonction"] in ligne


@pytest.mark.exigence("EX-065")
def test_le_po_valide_en_masse_les_exigences_livrees_en_dev(settings: Settings):
    po = navigateur(settings)
    page = liste(po)
    assert 'name="numeros" value="%s" form="valider-tprm"' % LIVREE["numero"] in page
    assert ">Valider la sélection<" in page
    autre = next(x for x in FR if x["etat"] == "a-valider" and x["numero"] != LIVREE["numero"])
    reponse = po.post("/exigences/tprm/valider", data={"csrf": jeton(page), "numeros": [LIVREE["numero"], autre["numero"]]})
    assert "Exigences validées." in reponse.text
    ligne = reponse.text.split('id="%s">' % LIVREE["numero"], 1)[1].split("</tr>", 1)[0]
    assert '<span class="badge badge-info" title="validée le %s par Camille Durand">Validée</span>' % AUJOURDHUI in ligne
    assert "Validée le %s par Camille Durand" % AUJOURDHUI in ligne  # dans l'historique
    assert '<span class="small muted">validée le %s par Camille Durand</span>' % AUJOURDHUI in ligne  # dans la ligne
    assert "## Validées" in po.get("/exigences/tprm/export.md").text
    assert "Aucune exigence cochée." in po.post("/exigences/tprm/valider", data={"csrf": jeton(page)}).text
    # une exigence qui n'est plus à valider (validée juste au-dessus : le relevé n'a pas toujours d'exigence à faire)
    refus = po.post("/exigences/tprm/valider", data={"csrf": jeton(page), "numeros": [LIVREE["numero"]]})
    assert refus.status_code == 400 and "n&#39;est pas à valider" in refus.text
    lecteur = navigateur(settings, qui="READER")
    assert lecteur.post("/exigences/tprm/valider", data={"csrf": jeton(page)}).status_code == 403
    assert "Valider la sélection" not in liste(lecteur)


@pytest.mark.exigence("EX-066")
def test_en_production_quand_la_release_qui_l_a_livree_y_est_passee(settings: Settings):
    with Session(make_engine(settings.database_url)) as db:
        db.add(
            Release(
                project="tprm",
                depot="tprm-platform",
                version="0.%d.0" % LIVREE["livraison"],
                filename="z.zip",
                size=1,
                sha256="0" * 64,
                uploaded_by="Morgan Petit",
                uploaded_at=datetime.now(),
                dev_asked_at=datetime.now(),
                dev_fetched_at=datetime.now(),
                prod_asked_at=datetime.now(),
                prod_fetched_at=datetime.now(),
            )
        )
        db.commit()
    po = navigateur(settings)
    page = liste(po)
    ligne = page.split('id="%s">' % LIVREE["numero"], 1)[1].split("</tr>", 1)[0]
    # fonctionnelle : elle n'y passe qu'une fois validée par le PO (atelier du 21/10/2026)
    assert ">À valider</span>" in ligne and ">En production</span>" not in ligne
    po.post("/exigences/tprm/valider", data={"csrf": jeton(page), "numeros": [LIVREE["numero"]]})
    ligne = liste(po).split('id="%s">' % LIVREE["numero"], 1)[1].split("</tr>", 1)[0]
    assert ">En production</span>" in ligne and "Livrée en production (livraison %d)" % LIVREE["livraison"] in ligne
    resume = navigateur(settings).get("/projets/tprm.html").text
    assert '<span class="badge badge-success statut">En production</span>' in resume


@pytest.mark.exigence("EX-067")
def test_la_grille_du_kit_trie_filtre_et_regroupe(settings: Settings):
    page = liste(navigateur(settings))
    assert (
        '<table class="table datagrid exigences" id="exig-tprm" data-datagrid="full -move -pin -columns -density" '
        'data-groupe-defaut="1"' in page
    )
    assert 'data-datagrid-filter="exig-tprm" data-col="*" placeholder="Rechercher : n°, texte, personne"' in page
    # les états du filtre : le kit les lit dans la colonne, la page n'en écrit aucun (sinon chacun deux fois)
    assert 'aria-label="État"><option value="">Tous les états</option></select>' in page
    assert '<option value="1">Par persona</option>' in page and 'data-replier="exig-tprm" value="1">Tout replier' in page
    outils, grille = page.index('class="form-actions exig-outils"'), page.index('id="exig-tprm"')
    assert outils < grille  # « Ajouter une exigence » hors de la grille
    assert '<th><button type="button" class="datagrid-col" data-col="5" data-kind="list">Type</button></th>' in page


@pytest.mark.exigence("EX-068")
def test_l_ia_cite_les_exigences_liees_et_propose_un_resultat_attendu(settings: Settings):
    po = navigateur(settings, Traducteur())
    formulaire = po.get("/exigences/tprm/ajouter").text
    page = po.post(
        "/exigences/tprm/ajouter/verifier",
        data={"persona": [PREMIERE["persona"]], "fonction": PREMIERE["fonction"], "veux": "exporter la liste", "csrf": jeton(formulaire)},
    ).text
    assert "Liées : 1 exigence(s) que la nouvelle complète ou met à jour" in page
    assert 'href="/exigences/tprm/%s"><strong>%s</strong>' % (PREMIERE["numero"], PREMIERE["numero"]) in page


@pytest.mark.exigence("EX-077")
def test_les_liees_confirmees_partent_avec_la_nouvelle(settings: Settings):
    """Atelier du 21/10/2026, 00:36:10 et 00:36:57 : on confirme celles qui sont en rapport, puis elle est postée."""
    po = navigateur(settings, Traducteur())
    formulaire = po.get("/exigences/tprm/ajouter").text
    saisie = {"persona": [PREMIERE["persona"]], "fonction": PREMIERE["fonction"], "veux": "exporter la liste", "csrf": jeton(formulaire)}
    page = po.post("/exigences/tprm/ajouter/verifier", data=saisie).text
    assert 'name="lier" value="%s" checked> Liée à %s' % (PREMIERE["numero"], PREMIERE["numero"]) in page
    assert "Enregistrer la nouvelle" in page and "Garder l&#39;existante" not in page  # rien à remplacer
    with create_app(settings).state.session_factory() as db:
        assert not modifications.changes(db, "tprm")  # vérifier n'enregistre rien
    garder = dict(saisie, lier=[PREMIERE["numero"], "EX-999"], csrf=jeton(page))  # un numéro inconnu est ignoré
    reponse = po.post("/exigences/tprm/ajouter/garder", data=garder, follow_redirects=False)
    assert reponse.status_code == 303
    with create_app(settings).state.session_factory() as db:
        ajoutee = [r for r in modifications.changes(db, "tprm").values() if r.added][0]
        assert ajoutee.links == PREMIERE["numero"]
    liste = po.get("/projets/tprm-exigences.html").text
    assert "Liée à %s" % PREMIERE["numero"] in liste
    export = po.get("/exigences/tprm/export.md").text
    assert "par Camille Durand ; liée à %s |" % PREMIERE["numero"] in export
    anglais = navigateur(settings, Traducteur(), "en").get("/projets/tprm-exigences.html").text
    assert "Linked to %s" % PREMIERE["numero"] in anglais


@pytest.mark.exigence("EX-078")
def test_les_voisines_portent_leurs_sous_ecrans(settings: Settings):
    """Atelier du 21/10/2026, 00:34:37 : les exigences de ce persona, cet écran et ce sous-écran (hub.js filtre)."""
    page = navigateur(settings).get("/exigences/tprm/ajouter").text
    assert "Du même persona, du même écran et de ses sous-écrans" in page
    avec = [x for x in FR if x.get("ecran") and x["etat"] != "annulee"][0]
    assert 'data-ecran="%s" data-sous="%s" hidden>' % (avec["fonction"], avec["ecran"]) in page.replace("&#39;", "'")


def test_la_langue_d_un_texte_ancien_est_devinee():
    assert modifications.guess_language("I want to export the list so that I can share it") == "en"
    assert modifications.guess_language("je veux exporter la liste pour la partager") == "fr"


def test_la_migration_garde_chaque_modification_comme_premiere_version(tmp_path: Path, monkeypatch):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import text

    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(jobs.ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(jobs.ROOT / "migrations"))
    command.upgrade(config, "0007")
    engine = make_engine(url)
    with engine.begin() as con:
        con.execute(
            text(
                "INSERT INTO hub_requirement_changes (project, number, added, persona, function, role, want, "
                "so_that, changed_by, changed_at) VALUES ('tprm', 'EX-500', 1, 'PO', 'Export', 'PO', 'exporter', "
                "'partager', 'Camille Durand', '2026-10-01 10:00:00')"
            )
        )
    command.upgrade(config, "head")
    with Session(engine) as db:
        versions = modifications.history(db, "tprm")["EX-500"]
        assert [(v.action, v.by, v.want) for v in versions] == [("ajoutee", "Camille Durand", "exporter")]
        row = db.get(RequirementChange, ("tprm", "EX-500"))
        assert row is not None and row.translated_at is None
    command.downgrade(config, "0007")


@pytest.mark.exigence("EX-070")
def test_le_po_renvoie_a_revoir_avec_sa_raison(settings: Settings):
    po = navigateur(settings)
    page = liste(po)
    # plus de renvoi en masse (Bruno, 30/10/2026) : un à la fois, depuis la fiche, avec sa raison
    assert ">Renvoyer à revoir<" not in page and 'name="raison"' not in page
    fiche = po.get("/exigences/tprm/%s" % LIVREE["numero"]).text
    assert 'data-dialog-open="exig-revoir"' in fiche and 'action="/exigences/tprm/%s/revoir"' % LIVREE["numero"] in fiche
    sans_raison = po.post("/exigences/tprm/%s/revoir" % LIVREE["numero"], data={"csrf": jeton(fiche), "raison": " "})
    assert "Une raison est nécessaire" in sans_raison.text
    reponse = po.post(
        "/exigences/tprm/%s/revoir" % LIVREE["numero"], data={"csrf": jeton(fiche), "raison": "le filtre ne garde pas le choix"}
    )
    assert "Exigence renvoyée à revoir." in reponse.text
    assert "Le filtre ne garde pas le choix".lower() in reponse.text  # la raison, sur la fiche
    ligne = liste(po).split('id="%s">' % LIVREE["numero"], 1)[1].split("</tr>", 1)[0]
    assert '<span class="badge badge-danger"' in ligne and ">À revoir</span>" in ligne
    assert "à revoir depuis le %s, renvoyée par Camille Durand : le filtre ne garde pas le choix" % AUJOURDHUI in ligne
    assert "Renvoyée à revoir le %s par Camille Durand" % AUJOURDHUI in ligne  # dans l'historique
    assert '<span class="tile-label">À revoir</span><span class="tile-value">1</span>' in po.get("/projets/tprm.html").text
    assert "## À revoir" in po.get("/exigences/tprm/export.md").text
    # elle ne passe pas en production, même livrée par une release prise pour la prod
    with Session(make_engine(settings.database_url)) as db:
        assert LIVREE["numero"] in modifications.blocking(
            modifications.merged(FR, modifications.changes(db, "tprm"), "fr"), int(LIVREE["livraison"])
        )
    # réécrite, elle n'est plus à revoir ; validée plus tard, non plus
    formulaire = po.get("/exigences/tprm/%s/modifier" % LIVREE["numero"]).text
    po.post(
        "/exigences/tprm/%s" % LIVREE["numero"],
        data={
            "persona": [LIVREE["persona"]],
            "fonction": LIVREE["fonction"],
            "veux": "le filtre garde le choix",
            "csrf": jeton(formulaire),
        },
    )
    ligne = liste(po).split('id="%s">' % LIVREE["numero"], 1)[1].split("</tr>", 1)[0]
    assert ">À revoir</span>" not in ligne and ">À valider</span>" in ligne


@pytest.mark.exigence("EX-072", "EX-011")
def test_le_po_valide_depuis_la_livraison_qui_les_a_apportees(settings: Settings):
    po = navigateur(settings)
    page = po.get("/projets/tprm-livraisons.html").text
    assert '<input type="radio" class="env-dev" name="env-tprm" id="env-tprm-dev" checked>' in page
    assert '<div class="env-partie env-proto">' in page and '<div class="env-partie env-prod">' in page
    assert 'id="valider-livraisons-tprm"' in page and '<input type="hidden" name="retour" value="livraisons">' in page
    assert 'name="numeros" value="%s" form="valider-livraisons-tprm"' % LIVREE["numero"] in page
    assert "Aucune mise en production enregistrée." in page and "<!--hub:livrees" not in page
    reponse = po.post("/exigences/tprm/valider", data={"csrf": jeton(page), "numeros": [LIVREE["numero"]], "retour": "livraisons"})
    assert str(reponse.url).split("?")[0].endswith("/projets/tprm-livraisons.html")
    assert "Exigences validées." in reponse.text
    livree = reponse.text.split(
        'href="tprm-exigences.html#%s" data-fiche="/exigences/tprm/%s/fiche">' % (LIVREE["numero"], LIVREE["numero"]), 1
    )[1].split("</li>", 1)[0]
    assert ">Validée</span>" in livree
    lecteur = navigateur(settings, qui="READER").get("/projets/tprm-livraisons.html").text
    assert 'id="valider-livraisons-tprm"' not in lecteur and 'form="valider-livraisons-tprm"' not in lecteur
    assert ">Validée</span>" in lecteur  # l'état de chacune, pour tous


@pytest.mark.exigence("EX-074")
def test_l_historique_dit_quelle_version_est_en_production_et_laquelle_en_dev():
    def version(action: str, jour: str) -> RequirementVersion:
        return RequirementVersion(
            project="tprm",
            number="EX-900",
            action=action,
            by="Camille Durand",
            at=datetime.fromisoformat(jour),
            persona="PO",
            role="PO",
            want=action,
        )

    lignes = [
        version("ajoutee", "2026-10-01"),
        version("validee", "2026-10-03"),
        version("modifiee", "2026-10-10"),
        version("modifiee", "2026-10-15"),
    ]
    dites = modifications._versions(lignes, "fr", [[100, "2026-10-02"], [110, "2026-10-12"]], in_prod=105)
    assert [v["ou"] for v in dites] == ["En production", "", "En dev", "Pas encore livrée"]
    assert dites[0]["ton"] == "success" and dites[2]["ton"] == "warning"
    assert [v["ou"] for v in modifications._versions(lignes, "fr", [[100, "2026-10-02"]], in_prod=0)] == [
        "En dev",
        "",
        "",
        "Pas encore livrée",
    ]


@pytest.mark.exigence("EX-071")
def test_seules_les_fonctionnelles_attendent_le_po():
    livrees = [
        {"numero": "EX-1", "livraison": 5, "etat": "a-valider", "persona": "PO", "role": "PO"},
        {"numero": "EX-2", "livraison": 5, "etat": "a-valider", "persona": "intégrateur", "role": "intégrateur"},
        {"numero": "EX-3", "livraison": 9, "etat": "a-revoir", "persona": "PO", "role": "PO"},
        {"numero": "EX-4", "livraison": 5, "etat": "validee", "persona": "PO", "role": "PO"},
    ]
    assert modifications.blocking(livrees, 5) == ["EX-1"]  # la technique passe par ses tests
    assert modifications.blocking(livrees, 9) == ["EX-1", "EX-3"]


@pytest.mark.exigence("EX-079")
def test_une_exigence_saisie_par_le_po_est_fonctionnelle(settings: Settings):
    """Atelier du 21/10/2026, 00:40:35 : « tout ce qui est requirement saisi par le PO est forcément fonctionnel » ; elle
    attend donc la validation du PO avant la production, quel que soit son persona."""
    technique = next(x for x in FR if exigences.type_exigence(x) == "technique")
    po = navigateur(settings, Traducteur())
    numero = ajouter(po, persona=[technique["persona"]], fonction=technique["fonction"]).url.fragment
    ligne = liste(po).split('id="%s"' % numero)[1].split("</tr>")[0]
    assert ">Fonctionnelle<" in ligne


@pytest.mark.exigence("EX-080")
def test_mes_exigences_a_valider_tous_mes_projets(settings: Settings):
    """Atelier du 21/10/2026, 00:37:16 : le PO voit tous les requirements à valider par lui (« my requirements »), et les
    valide ou les renvoie de là."""
    po = navigateur(settings)
    assert 'href="/exigences/a-valider">Mes exigences à valider</a>' in po.get("/index.html").text  # menu du compte
    page = po.get("/exigences/a-valider").text
    assert '<a href="/projets/tprm-exigences.html">TPRM</a>' in page
    assert "govco-exigences.html" not in page  # les projets d'un autre PO n'y sont pas
    assert 'form="valider-tprm"' in page and 'name="retour" value="mes"' in page
    metier = next(x for x in FR if x["etat"] == "a-valider" and exigences.type_exigence(x) == "fonctionnelle")
    technique = next(x for x in FR if x["etat"] == "a-valider" and exigences.type_exigence(x) == "technique")
    assert (
        'href="/exigences/tprm/%s" data-fiche="/exigences/tprm/%s/fiche">%s</a>' % (metier["numero"], metier["numero"], metier["numero"])
        in page
    )
    # une technique passe en production sur ses tests (00:16:33) : elle n'attend pas le PO
    assert 'href="/exigences/tprm/%s"' % technique["numero"] not in page
    reponse = po.post(
        "/exigences/tprm/valider",
        data={"numeros": [metier["numero"]], "decision": "valider", "retour": "mes", "csrf": jeton(page)},
        follow_redirects=False,
    )
    assert reponse.headers["location"] == "/exigences/a-valider?etat=valide"
    apres = po.get(reponse.headers["location"]).text
    assert "Exigences validées." in apres
    assert 'href="/exigences/tprm/%s"' % metier["numero"] not in apres  # validée : elle n'attend plus
    anglais = navigateur(settings, langue_choisie="en").get("/exigences/a-valider").text
    assert "My requirements to validate" in anglais


@pytest.mark.exigence("EX-101")
def test_l_avant_apres_la_ou_le_po_valide(settings: Settings):
    """Damien, PO (26/10/2026) : « une image des écrans avant / après pour validation », que seul l'onglet Livraisons
    montrait : sous l'exigence dans l'onglet Exigences et dans Mes exigences à valider, et les images servies."""
    photographiee = next(x for x in FR if x.get("captures") and x["etat"] == "a-valider" and exigences.type_exigence(x) == "fonctionnelle")
    image = photographiee["captures"][0]["apres"]
    po = navigateur(settings)
    onglet = po.get("/projets/tprm-exigences.html").text
    ligne = onglet.split('id="%s"' % photographiee["numero"], 1)[1].split("</tr>", 1)[0]
    assert '<details class="captures">' in ligne and 'src="../captures/%s"' % image in ligne
    mes = po.get("/exigences/a-valider").text
    item = mes.split('href="/exigences/tprm/%s"' % photographiee["numero"], 1)[1].split("</tr>", 1)[0]
    assert 'src="/captures/%s"' % image in item and "Avant / après" in item
    assert po.get("/captures/%s" % image).status_code == 200
    anglais = navigateur(settings, langue_choisie="en").get("/exigences/a-valider").text
    assert "Before / after: " in anglais


@pytest.mark.exigence("EX-080")
def test_mes_exigences_a_valider_refusees_au_lecteur(settings: Settings):
    lecteur = navigateur(settings, qui="READER")
    assert lecteur.get("/exigences/a-valider").status_code == 403
    assert "/exigences/a-valider" not in lecteur.get("/index.html").text
    tech = navigateur(settings, qui="TECH").get("/exigences/a-valider").text  # PO de tous les projets
    assert "tprm-exigences.html" in tech and "govco-exigences.html" in tech


@pytest.mark.exigence("EX-084")
def test_le_resume_dit_combien_d_exigences_sont_metier(settings: Settings):
    """Atelier du 21/10/2026, 00:13:45 : « le nombre de requirements dont on parle, de requirements métier »."""
    actives = [x for x in FR if x["etat"] != "annulee"]
    metier = sum(1 for x in actives if exigences.type_exigence(x) == "fonctionnelle")
    assert 0 < metier < len(actives)
    resume = navigateur(settings).get("/projets/tprm.html").text
    assert '<span class="tile-label">Dont métier</span><span class="tile-value">%d</span>' % metier in resume
    po = navigateur(settings, Traducteur())
    ajouter(po)  # saisie par le PO : métier
    resume = po.get("/projets/tprm.html").text
    assert '<span class="tile-label">Dont métier</span><span class="tile-value">%d</span>' % (metier + 1) in resume


@pytest.mark.exigence("EX-085")
def test_le_role_d_un_persona_de_groupe_est_celui_de_ses_exigences(settings: Settings):
    """« En tant que tous les utilisateurs », « As an all users » (recette du 22/10/2026) : le rôle d'une exigence
    saisie est celui que disent les exigences de son persona, chacun joint par « ou »."""
    groupe = next(x for x in FR if x["persona"].startswith("Tous les"))
    autre = next(x for x in FR if x["persona"] == "Contract Owner")
    roles = [
        max(sorted({y["role"] for y in FR if y["persona"] == p}), key=[y["role"] for y in FR if y["persona"] == p].count)
        for p in (groupe["persona"], autre["persona"])
    ]
    assert roles[0] != modifications.role_of(groupe["persona"])  # « utilisateur métier », pas « tous les ... »
    po = navigateur(settings, Traducteur())
    reponse = ajouter(po, persona=[groupe["persona"], autre["persona"]], fonction=groupe["fonction"])
    numero = reponse.url.fragment
    ligne = reponse.text.split('id="%s">' % numero, 1)[1].split("</tr>", 1)[0]
    assert "<strong>%s ou %s</strong>, je veux exporter la liste." % tuple(roles) in ligne.replace("&#39;", "'")
    po.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    anglais = liste(po).split('id="%s">' % numero, 1)[1].split("</tr>", 1)[0]
    en = {str(x["numero"]): x for x in EN}
    roles_en = [en[str(x["numero"])]["role"] for x in FR for r in roles if x["role"] == r][:1]
    assert " or " in anglais and roles_en[0] in anglais and "[" not in anglais.split("I want", 1)[0]


def test_les_deux_jauges_implementation_puis_validation_de_ce_qui_est_implemente():
    """Bruno, 02/11/2026 : les annulées hors du total, et on ne valide pas ce qui n'est pas fait."""
    liste_ = [{"etat": etat} for etat in ("a-faire", "a-faire", "a-valider", "a-revoir", "validee", "en-prod", "annulee")]
    n = exigences.compter(liste_)  # type: ignore[arg-type]
    assert (n["total"], n["couvertes"], n["validees"]) == (6, 4, 2)
    dessin = exigences.jauges(n, lambda x: x)
    assert "Implémentation" in dessin and "<strong>66 %</strong> 4 / 6" in dessin
    assert "Validation de la version" in dessin and "<strong>50 %</strong> 2 / 4" in dessin
    # rien d'implémenté : 0 %, pas une division par zéro ; 100 % seulement si tout y est
    assert "<strong>0 %</strong> 0 / 0" in exigences.jauges(exigences.compter([{"etat": "a-faire"}]), lambda x: x)  # type: ignore[list-item]
    assert exigences.part(199, 200) == 99


@pytest.mark.exigence("EX-010")
def test_l_onglet_exigences_montre_les_deux_nouvelles_jauges(settings: Settings):
    page = liste(navigateur(settings))
    assert "Validation de la version" in page and "Couvertes par un test" not in page
    assert '<span class="jauge-nom">Implémentation</span>' in page


@pytest.mark.exigence("EX-126")
def test_la_recherche_libre_lit_toutes_les_personnes_que_la_ligne_nomme():
    """« damien » répondait, son nom de famille non : la recherche ne lisait que la phrase, pas les notes de la ligne."""
    x = {
        "note": "Ajoutée le 02/11/2026 par Damien DUPONT",
        "attendu": "Le fichier part",
        "etat": "validee",
        "detail": "validée le 03/11/2026 par Sophie BERNARD",
        "historique": [{"par": "Camille DURAND"}],
    }
    lu = exigences.recherche(x)  # type: ignore[arg-type]
    assert all(mot in lu for mot in ("DUPONT", "Le fichier part", "BERNARD", "DURAND"))
    # « 5 test(s) la prouvent » n'est pas lu : chercher « test » ne doit pas tout ramener
    assert "test" not in exigences.recherche({"etat": "a-valider", "detail": "5 test(s) la prouvent"})  # type: ignore[arg-type]


@pytest.mark.exigence("EX-126")
def test_une_exigence_saisie_se_trouve_par_le_nom_de_son_auteur(settings: Settings):
    po = navigateur(settings)
    ajouter(po)
    ligne = next(r for r in liste(po).split("<tr ") if "je veux exporter la liste" in r)
    assert re.match(r'data-search="[^"]*Camille Durand', ligne)


@pytest.mark.exigence("EX-127")
def test_le_createur_et_la_date_d_ajout_se_filtrent_et_se_trient(settings: Settings):
    po = navigateur(settings)
    ajouter(po)
    page = liste(po)
    assert 'data-col="7" aria-label="Ajoutée par"><option value="">Tous les créateurs' in page
    assert 'data-recentes="exig-tprm" data-col="8">Les plus récentes d&#x27;abord' in page
    assert 'data-col="8" data-kind="text" data-type="date">Ajoutée le' in page
    ligne = next(r for r in page.split("<tr ") if "je veux exporter la liste" in r)
    aujourdhui = datetime.now().strftime("%Y-%m-%d")
    assert '<td class="small">Camille Durand</td><td class="nowrap small muted" data-sort="%s">%s</td>' % (aujourdhui, AUJOURDHUI) in ligne


def test_le_createur_se_lit_dans_l_origine():
    lu = exigences.createur_de
    assert lu("ajoutée le 21/10/2026 par Claude") == "Claude"
    assert lu("ajoutée le 21/10/2026 par bruno (retour d'un développeur), mise à jour le 22/10/2026") == "Bruno"
    assert lu("ajoutée le 21/10/2026 par le responsable du kit") == "Le responsable du kit"
    assert lu("prototype") == "Prototype" and lu("prototype, mise à jour du 28/10/2026") == "Prototype"
    assert lu("atelier du 12/10/2026") == "Atelier" and lu("") == ""


@pytest.mark.exigence("EX-128")
def test_la_case_dit_ce_qu_elle_fait(settings: Settings):
    po = navigateur(settings)
    page = liste(po)
    assert re.search(
        r'<label class="exig-coche" title="Cocher pour valider[^"]*"><input type="checkbox" name="numeros" '
        r'value="%s" form="valider-tprm" aria-label="Valider %s"><span>Valider</span></label>' % (LIVREE["numero"], LIVREE["numero"]),
        page,
    )
    assert 'class="exig-coche"' in po.get("/exigences/a-valider").text
    assert 'class="exig-coche"' in po.get("/projets/tprm-livraisons.html").text


@pytest.mark.exigence("EX-172")
def test_valider_tout_avec_les_filtres(settings: Settings):
    po = navigateur(settings)
    assert '<button type="button" class="btn btn-secondary" data-valider-tout="valider-tprm">Valider tout</button>' in liste(po)
    assert 'data-valider-tout="valider-livraisons-tprm"' in po.get("/projets/tprm-livraisons.html").text
    assert "data-valider-tout" not in liste(navigateur(settings, qui="READER"))
    hub = (Path(__file__).resolve().parents[1] / "site" / "assets" / "hub.js").read_text(encoding="utf-8")
    assert "[data-valider-tout]" in hub and "getClientRects" in hub  # ce que les filtres laissent


def ajoutee_puis_reportee(settings: Settings, x: dict, texte: str = "") -> None:
    """Saisie sur le portail, puis reportée dans la liste du dépôt sous le même numéro et prouvée par un test."""
    with Session(make_engine(settings.database_url)) as db:
        champs = dict(persona=x["persona"], function=x["fonction"], role=x["role"], want=texte or x["veux"])
        db.add(
            RequirementChange(
                project="tprm", number=x["numero"], added=True, changed_by="Damien DUPONT", changed_at=datetime(2026, 10, 26), **champs
            )
        )
        db.add(
            RequirementVersion(
                project="tprm", number=x["numero"], action="ajoutee", by="Damien DUPONT", at=datetime(2026, 10, 26), **champs
            )
        )
        db.commit()


@pytest.mark.exigence("EX-129")
def test_une_exigence_reportee_dans_le_depot_ne_parait_qu_une_fois_et_se_valide(settings: Settings):
    """Bruno, 02/11/2026 : 4 exigences avec un historique refusaient la validation (« n'est pas à valider »)."""
    ajoutee_puis_reportee(settings, LIVREE)
    po = navigateur(settings)
    page = liste(po)
    assert page.count('id="%s"' % LIVREE["numero"]) == 1
    assert '<input type="checkbox" name="numeros" value="%s"' % LIVREE["numero"] in page
    assert "Damien DUPONT" in page  # son historique reste
    reponse = po.post("/exigences/tprm/valider", data={"csrf": jeton(page), "numeros": [LIVREE["numero"]]})
    assert reponse.status_code == 200 and "Exigences validées." in reponse.text
    ligne = reponse.text.split('id="%s">' % LIVREE["numero"], 1)[1].split("</tr>", 1)[0]
    assert ">Validée</span>" in ligne
    export = po.get("/exigences/tprm/export.md").text
    assert "## Validées" in export and "## Ajoutées" not in export and "## Modifiées" not in export


@pytest.mark.exigence("EX-129")
def test_une_exigence_reportee_se_modifie_et_s_annule_comme_une_exigence_du_depot(settings: Settings):
    ajoutee_puis_reportee(settings, LIVREE)
    po = navigateur(settings)
    formulaire = po.get("/exigences/tprm/%s/modifier" % LIVREE["numero"]).text
    reponse = po.post(
        "/exigences/tprm/%s" % LIVREE["numero"],
        data={
            "csrf": jeton(formulaire),
            "persona": [LIVREE["persona"]],
            "fonction": LIVREE["fonction"],
            "veux": "un texte réécrit",
            "pour": LIVREE["pour"],
            "ecran": [LIVREE["ecran"]],
            "role": LIVREE["role"],
        },
    )
    assert reponse.status_code == 200
    page = liste(po)
    assert page.count('id="%s"' % LIVREE["numero"]) == 1 and "un texte réécrit" in page
    # supprimer ne la retire pas : un numéro du dépôt s'annule, avec sa raison
    page = po.post("/exigences/tprm/%s/supprimer" % LIVREE["numero"], data={"csrf": jeton(page), "raison": "doublon"}).text
    ligne = page.split('id="%s">' % LIVREE["numero"], 1)[1].split("</tr>", 1)[0]
    assert ">Annulée</span>" in ligne and "doublon" in ligne


@pytest.mark.exigence("EX-129")
def test_un_numero_repris_par_le_depot_avec_un_autre_texte_le_dit(settings: Settings):
    ajoutee_puis_reportee(settings, LIVREE, "un tout autre besoin saisi par un PO")
    page = liste(navigateur(settings))
    ligne = page.split('id="%s">' % LIVREE["numero"], 1)[1].split("</tr>", 1)[0]
    assert "voir l&#x27;historique" in ligne and "un tout autre besoin" in ligne and page.count('id="%s"' % LIVREE["numero"]) == 1
