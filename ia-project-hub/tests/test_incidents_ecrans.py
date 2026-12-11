"""Les écrans du suivi des incidents (07/12/2026) : la liste et la fiche du tech admin, qui gère ; ce que voit le PO."""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from ia_project_hub import jobs, langue
from ia_project_hub.models import Incident, IncidentNote
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app
from tech import TECH, nommer_tech

NOW = datetime.now().replace(second=0, microsecond=0)


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path))


def navigateur(settings: Settings, qui: str = "") -> TestClient:
    client = TestClient(create_app(settings), follow_redirects=False)
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    if qui:
        assert client.post("/view-as", data={"login": qui, "csrf": jeton(client)}).status_code == 303
    return client


def jeton(client: TestClient) -> str:
    found = re.search(r'name="csrf" value="([0-9a-f]+)"', client.get("/projets/tprm.html").text)
    assert found
    return found.group(1)


def ajoute(settings: Settings, **fields) -> int:
    values = {
        "key": "tprm:prod",
        "name": "TPRM",
        "env": "prod",
        "kind": "appli",
        "cause": "",
        "started_at": NOW - timedelta(hours=1),
        "seen_at": NOW,
        "state": "nouveau",
        "category": "disponibilite",
        "title": "TPRM ne répond plus",
        "project": "tprm",
        "origin": "veilleur",
    }
    values.update(fields)
    with Session(create_engine(settings.database_url)) as db:
        row = Incident(**values)
        db.add(row)
        db.commit()
        return row.id


def lire(settings: Settings, number: int) -> Incident:
    with Session(create_engine(settings.database_url)) as db:
        return db.get(Incident, number)


@pytest.mark.exigence("EX-287")
def test_ouvrir_un_incident_mene_a_sa_fiche(settings: Settings):
    client = navigateur(settings)
    page = client.get("/admin/incidents").text
    assert "Ouvrir un incident" in page and 'action="/admin/incidents/ouvrir"' in page
    form = {"csrf": jeton(client), "appli": "tprm", "env": "prod", "categorie": "acces", "impact": "2", "urgence": "1",
            "titre": "Vanessa n'entre pas sur HC", "detail": "OK en dev", "debut": ""}  # fmt: skip
    found = client.post("/admin/incidents/ouvrir", data=form)
    assert found.status_code == 303 and re.search(r"/admin/incidents/\d+\?", found.headers["location"])
    number = int(re.search(r"/admin/incidents/(\d+)", found.headers["location"]).group(1))
    row = lire(settings, number)
    assert (row.key, row.project, row.origin, row.priority, row.assigned_to) == ("tprm:prod", "tprm", "tech_admin", 2, TECH)
    fiche = client.get("/admin/incidents/%d" % number).text
    assert "Vanessa n&#39;entre pas sur HC" in fiche and "P2" in fiche and "Accès" in fiche and "Morgan Petit" in fiche
    refus = client.post("/admin/incidents/ouvrir", data=dict(form, titre=" "))
    assert refus.status_code == 303 and "erreur=" in refus.headers["location"]


@pytest.mark.exigence("EX-287")
def test_valider_ecarter_reclasser_une_proposition(settings: Settings):
    client = navigateur(settings)
    a = ajoute(settings, state="propose", category="acces", key="acces:hc:123456", project="hc", origin="hub", title="Accès refusé")
    b = ajoute(settings, state="propose", category="erreur", key="erreurs:tprm:prod", origin="hub", title="Erreurs en prod")
    c = ajoute(settings, state="propose", category="erreur", key="lent:tprm:prod", origin="hub", title="Lenteur")
    page = client.get("/admin/incidents").text
    assert 'id="propositions"' in page and "Propositions à valider" in page
    assert "/admin/acces?declarer" not in page  # un accès refusé se suit dans les droits d'accès, pas ici
    csrf = jeton(client)
    assert client.post("/admin/incidents/%d/valider" % a, data={"csrf": csrf, "categorie": "acces"}).status_code == 303
    assert client.post("/admin/incidents/%d/reclasser" % c, data={"csrf": csrf, "categorie": "performance"}).status_code == 303
    ecart = client.post("/admin/incidents/%d/ecarter" % b, data={"csrf": csrf, "code": "fausse_alerte", "note": "Erreurs connues"})
    assert ecart.status_code == 303
    assert (lire(settings, a).state, lire(settings, b).state, lire(settings, c).category) == ("nouveau", "pas_un_incident", "performance")
    vide = client.post("/admin/incidents/%d/ecarter" % c, data={"csrf": csrf, "code": "fausse_alerte", "note": ""})
    assert "erreur=" in vide.headers["location"] and lire(settings, c).state == "propose"


@pytest.mark.exigence("EX-287")
def test_les_gestes_de_la_fiche(settings: Settings):
    client = navigateur(settings)
    n = ajoute(settings)
    csrf = jeton(client)
    base = "/admin/incidents/%d" % n
    for path, data in (
        ("/champs", {"impact": "1", "urgence": "2", "assigne": TECH}),
        ("/etat", {"etat": "en_cours"}),
        ("/note", {"texte": "Redémarrage demandé à l'intégrateur"}),
        ("/resoudre", {"code": "corrige", "note": "Redémarré"}),
    ):
        found = client.post(base + path, data={"csrf": csrf, **data})
        assert found.status_code == 303 and found.headers["location"].startswith(base + "?"), path
    row = lire(settings, n)
    assert (row.state, row.priority, row.assigned_name, row.resolution_code) == ("resolu", 2, "Morgan Petit", "corrige")
    fiche = client.get(base).text
    assert "Redémarrage demandé à l&#39;intégrateur" in fiche and "Résolu" in fiche and "Corrigé" in fiche
    found = client.post(base + "/pas-un-incident", data={"csrf": csrf, "code": "question", "note": "Une question"})
    assert found.status_code == 303 and lire(settings, n).state == "pas_un_incident"
    with Session(create_engine(settings.database_url)) as db:
        assert db.query(IncidentNote).filter(IncidentNote.incident_id == n).count() >= 5
    assert client.get("/admin/incidents/999").status_code == 404


@pytest.mark.exigence("EX-287")
def test_clore_depuis_la_liste_resout(settings: Settings):
    client = navigateur(settings)
    n = ajoute(settings)
    client.post("/admin/incidents/%d/clore" % n, data={"csrf": jeton(client), "note": "Fait"})
    row = lire(settings, n)
    assert (row.state, row.resolution_code, row.resolution_note) == ("resolu", "corrige", "Fait")


@pytest.mark.exigence("EX-287")
def test_un_po_ne_gere_pas(settings: Settings):
    n = ajoute(settings)
    po = navigateur(settings, "PO-TPRM")
    csrf = jeton(po)
    assert po.get("/admin/incidents/%d" % n).status_code == 403
    for path in ("/ouvrir", "/%d/valider" % n, "/%d/ecarter" % n, "/%d/etat" % n, "/%d/note" % n, "/%d/resoudre" % n):
        assert po.post("/admin/incidents" + path, data={"csrf": csrf}).status_code == 403, path
    assert lire(settings, n).state == "nouveau"


@pytest.mark.exigence("EX-287")
def test_en_ligne_404(settings: Settings):
    n = ajoute(settings)
    online = TestClient(create_app(replace(settings, liens_en_ligne="a=https://x/a/")))
    assert online.get("/admin/incidents/%d" % n).status_code == 404
    assert online.post("/admin/incidents/ouvrir", data={}).status_code == 404
    assert online.get("/incidents/%d" % n).status_code == 404


@pytest.mark.exigence("EX-287")
def test_la_liste_range_les_incidents(settings: Settings):
    ajoute(settings, title="Une proposition", state="propose", origin="hub", key="lent:tprm:prod")
    ajoute(settings, title="Un incident P1", priority=1)
    ajoute(settings, title="Pas un incident", state="pas_un_incident", ended_at=NOW)
    page = navigateur(settings).get("/admin/incidents").text
    propositions, reste = page.split('id="propositions"', 1)[1].split('id="en-cours"', 1)
    assert "Une proposition" in propositions and "Un incident P1" not in propositions
    en_cours, historique = reste.split('id="historique"', 1)
    assert "Un incident P1" in en_cours and "Pas un incident" not in en_cours
    assert "Pas un incident" in historique
    navigateur_en = navigateur(settings)
    navigateur_en.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    english = navigateur_en.get("/admin/incidents").text
    assert "Proposals to validate" in english and "Open an incident" in english and "Not an incident" in english


# Ce que voit le PO : les incidents de son projet, en lecture (EX-290) ------------------------------------------------------


@pytest.mark.exigence("EX-290")
def test_le_po_voit_les_incidents_de_son_projet_sur_le_resume(settings: Settings):
    n = ajoute(settings, title="TPRM ne répond plus")
    ajoute(settings, title="Ancien incident TPRM", state="resolu", resolved_at=NOW - timedelta(days=2), ended_at=NOW)
    ajoute(settings, title="Incident GovCo", project="govco", key="govco:prod")
    page = navigateur(settings, "PO-TPRM").get("/projets/tprm.html").text
    assert "TPRM ne répond plus" in page and "Ancien incident TPRM" in page and "Incident GovCo" not in page
    assert 'href="../incidents/%d"' % n in page
    tech = navigateur(settings).get("/projets/tprm.html").text
    assert 'href="../admin/incidents/%d"' % n in tech


@pytest.mark.exigence("EX-290")
def test_le_po_d_un_autre_projet_recoit_404(settings: Settings):
    n = ajoute(settings)
    autre = navigateur(settings, "PO-OPS")
    assert autre.get("/incidents/%d" % n).status_code == 404
    assert "TPRM ne répond plus" not in autre.get("/projets/tprm.html").text
    assert navigateur(settings, "PO-TPRM").get("/incidents/%d" % n).status_code == 200


@pytest.mark.exigence("EX-290")
def test_un_incident_sans_projet_n_est_vu_que_du_tech_admin(settings: Settings):
    n = ajoute(settings, project="", key="inconnue:prod")
    assert navigateur(settings, "PO-TPRM").get("/incidents/%d" % n).status_code == 404
    found = navigateur(settings).get("/incidents/%d" % n)
    assert found.status_code == 303 and found.headers["location"].endswith("/admin/incidents/%d" % n)
    assert navigateur(settings, "PO-TPRM").get("/incidents/999").status_code == 404


@pytest.mark.exigence("EX-290")
def test_la_fiche_du_po_n_a_aucun_formulaire(settings: Settings):
    n = ajoute(settings, detail="Le conteneur ne répond plus")
    fiche = navigateur(settings, "PO-TPRM").get("/incidents/%d" % n).text
    assert "TPRM ne répond plus" in fiche and "Le conteneur ne répond plus" in fiche
    assert 'action="/admin/incidents' not in fiche and "Gérer" not in fiche


@pytest.mark.exigence("EX-290")
def test_un_lecteur_ne_voit_rien(settings: Settings):
    n = ajoute(settings)
    lecteur = navigateur(settings, "READER")
    assert lecteur.get("/incidents/%d" % n).status_code == 404
    assert "TPRM ne répond plus" not in lecteur.get("/projets/tprm.html").text


@pytest.mark.exigence("EX-290")
def test_le_po_ne_lit_ni_proposition_ni_pas_un_incident(settings: Settings):
    a = ajoute(settings, state="propose", origin="hub", key="acces:tprm:123456", category="acces", title="Accès refusé : Vanessa")
    b = ajoute(settings, state="pas_un_incident", ended_at=NOW)
    po = navigateur(settings, "PO-TPRM")
    assert po.get("/incidents/%d" % a).status_code == 404 and po.get("/incidents/%d" % b).status_code == 404


@pytest.mark.exigence("EX-287")
def test_les_ecrans_sont_faits_des_pieces_du_kit(settings: Settings):
    """07/12/2026, Bruno : la page des propositions « ne ressemble à rien ». Chaque proposition est une carte du kit, ses
    gestes de vrais boutons dans son pied ; « Ouvrir un incident » et la fiche rangent leurs champs dans une .form-grid."""
    client = navigateur(settings)
    n = ajoute(
        settings, state="propose", category="erreur", key="erreurs:tprm:prod", origin="hub", title="Erreurs en prod", detail="x" * 900
    )
    page = client.get("/admin/incidents").text
    propositions = page[page.index('id="propositions"') : page.index('id="en-cours"')]
    assert 'class="card-grid"' in propositions and 'class="card incident-carte"' in propositions
    gestes = propositions[propositions.index('class="incident-gestes"') :]
    gestes = gestes[: gestes.index("</form>")]
    pied = gestes[gestes.index('class="card-foot"') :]
    assert pied.count('class="btn') == 3 and 'name="categorie"' in gestes
    assert "x" * 300 not in propositions  # le détail est coupé sur la carte, entier sur la fiche
    ouvrir = page[page.index('id="incident-ouvrir"') :]
    assert 'class="drawer-body form-grid"' in ouvrir[: ouvrir.index("</dialog>")]
    assert "incident-proposition" not in page and 'class="inline-form"' not in propositions
    fiche = client.get("/admin/incidents/%d" % n).text
    assert '<dl class="kv">' in fiche and "x" * 900 in fiche and 'class="form-grid incident-classement"' in fiche


@pytest.mark.exigence("EX-287")
def test_la_qualification_de_la_fiche_change_aussi_la_categorie(settings: Settings):
    client = navigateur(settings)
    n = ajoute(settings)
    data = {"csrf": jeton(client), "categorie": "performance", "impact": "1", "urgence": "1", "assigne": ""}
    assert client.post("/admin/incidents/%d/champs" % n, data=data).status_code == 303
    row = lire(settings, n)
    assert (row.category, row.priority) == ("performance", 1)
