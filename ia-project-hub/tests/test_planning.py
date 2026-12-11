"""Les ateliers d'un projet et le planning du tech admin (26/10/2026, Bruno : « un module de suivi des workshops avec
l'ensemble des transcripts », « une vue planning des projets avec les dates, l'état, les dernières livraisons sur GitHub
pour transfert côté BNP et des statuts que je pourrais mettre à jour »)."""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from tests.tech import TECH, nommer_tech

from bnp_shared.db import make_engine, make_session_factory
from ia_project_hub import access, jobs, langue, planning
from ia_project_hub.access import AdminError
from ia_project_hub.models import BankTransfer, ProjectNote
from ia_project_hub.pages import Site
from ia_project_hub.settings import Settings
from ia_project_hub.site import SITE
from ia_project_hub.ui_web.app import create_app

MOI = access.User("TECH", "Morgan Petit", role=access.TECH_ADMIN)
SURVEY = planning.surveyed(SITE)
NAMES = Site.read(SITE).projects
# un projet relevé qui a des ateliers avec transcript, et l'un de ses dépôts avec au moins deux livraisons
AVEC_TRANSCRIPT = next(
    (k for k, p in dict(SURVEY.get("projets", {})).items() if any(a.get("transcript") for a in p.get("ateliers", []))), ""
)
AVEC_LIVRAISONS = next(
    ((k, r) for k, p in dict(SURVEY.get("projets", {})).items() for r in p.get("depots", []) if len(r.get("livraisons", [])) >= 2), ("", {})
)
pytestmark = pytest.mark.skipif(not AVEC_TRANSCRIPT or not AVEC_LIVRAISONS[0], reason="site/ sans relevé d'ateliers")


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0 and jobs.main(["seed-demo"]) == 0
    nommer_tech(url)  # le tech admin vient de TECH_ADMINS seul (30/11/2026)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path))


def navigateur(settings: Settings, qui: str = "TECH") -> TestClient:
    client = TestClient(create_app(settings))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    client.post("/view-as", data={"login": qui, "csrf": jeton(client.get("/index.html").text)})
    return client


def jeton(page: str) -> str:
    return page.split('name="csrf" value="', 1)[1].split('"', 1)[0]


def base(settings: Settings):
    return make_session_factory(make_engine(settings.database_url))()


@pytest.mark.exigence("EX-094")
def test_l_onglet_ateliers_et_la_page_d_un_transcript(settings: Settings):
    client = navigateur(settings, "READER")  # tout le monde lit les ateliers
    page = client.get("/projets/%s-ateliers.html" % AVEC_TRANSCRIPT)
    assert page.status_code == 200
    assert 'class="card atelier"' in page.text and "Lire le transcript" in page.text
    assert ">Ateliers</a>" in page.text  # dans le menu Spécifications
    lien = re.search(r'href="(%s-transcript-[\w-]+\.html)"' % AVEC_TRANSCRIPT, page.text).group(1)
    transcript = client.get("/projets/" + lien)
    assert transcript.status_code == 200
    assert transcript.text.count('class="replique"') > 10
    assert 'class="replique-quand">00:0' in transcript.text  # chaque réplique avec son moment, tel qu'enregistré
    assert "Retour aux ateliers" in transcript.text


@pytest.mark.exigence("EX-095")
def test_en_ligne_ni_transcript_ni_lien(settings: Settings):
    en_ligne = TestClient(create_app(replace(settings, env="demo", liens_en_ligne="govco=https://x.example/")))
    en_ligne.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    page = en_ligne.get("/projets/%s-ateliers.html" % AVEC_TRANSCRIPT).text
    assert 'class="card atelier"' in page and "-transcript-" not in page and "Lire le transcript" not in page
    nom = next((SITE / "projets").glob("%s-transcript-*.html" % AVEC_TRANSCRIPT)).name
    assert en_ligne.get("/projets/" + nom).status_code == 404
    assert navigateur(settings).get("/projets/" + nom).status_code == 200  # sur le poste et le serveur de la banque


@pytest.mark.exigence("EX-096")
def test_le_planning_au_tech_admin_seul(settings: Settings):
    client = navigateur(settings)
    page = client.get("/admin/planning")
    assert page.status_code == 200
    assert page.text.count('class="planning-piste"') == len(NAMES)  # une piste par projet
    assert "planning-jour" in page.text and "planning-atelier" in page.text and "planning-livraison" in page.text
    assert '<a href="/admin/planning">Pilotage</a>' in client.get("/index.html").text  # menu Tech admin : sa famille
    for qui in ("READER", "PO-TPRM"):
        assert navigateur(settings, qui).get("/admin/planning").status_code == 403
        assert navigateur(settings, qui).get("/admin/planning/%s" % AVEC_TRANSCRIPT).status_code == 403
    en_ligne = TestClient(create_app(replace(settings, env="demo", liens_en_ligne="govco=https://x.example/")))
    assert en_ligne.get("/admin/planning").status_code == 404
    assert "/admin/planning" not in en_ligne.get("/index.html").text
    assert client.get("/admin/planning/inconnu").status_code == 404
    assert client.get("/planning.json").status_code == 404  # jamais servi


@pytest.mark.exigence("EX-097")
def test_le_suivi_d_un_projet_et_son_journal(settings: Settings):
    client = navigateur(settings)
    cle = AVEC_TRANSCRIPT
    page = client.get("/admin/planning/%s" % cle).text
    bientot = (date.today() + timedelta(days=3)).isoformat()
    retour = client.post(
        "/admin/planning/%s" % cle,
        data={
            "csrf": jeton(page),
            "etat": "bloque",
            "etape": "Relire la V0.6  avec la finance",
            "echeance": bientot,
            "prochain": "2026-11-04",
        },
        follow_redirects=False,
    )
    assert retour.status_code == 303 and "message=" in retour.headers["location"]
    client.post("/admin/planning/%s/note" % cle, data={"csrf": jeton(page), "texte": "Appeler la finance"})
    page = client.get("/admin/planning/%s" % cle).text
    assert 'value="bloque" selected' in page and "Relire la V0.6 avec la finance" in page  # espaces resserrés
    assert "Appeler la finance" in page and "État : Non renseigné" not in page
    assert "État : vide → Bloqué" in page and "Prochain atelier : vide → 4 novembre 2026" in page
    vue = client.get("/admin/planning").text
    assert "Dans 3 jour(s)" in vue and "Appeler la finance" in vue and "planning-echeance" in vue
    assert re.search(r"Bloqués ou en attente</span><span class=\"tile-value\">1<", vue)
    # le même suivi enregistré deux fois : rien de plus au journal
    with base(settings) as db:
        avant = db.query(ProjectNote).count()
        assert not planning.save(db, cle, NAMES, "bloque", "Relire la V0.6 avec la finance", bientot, "2026-11-04", MOI, datetime.now())
        assert db.query(ProjectNote).count() == avant
    anglais = navigateur(settings)
    anglais.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert "Status: empty → Blocked" in anglais.get("/admin/planning/%s" % cle).text


@pytest.mark.exigence("EX-097")
def test_les_refus_du_suivi(settings: Settings):
    with base(settings) as db:
        for valeurs, refus in (
            (("inconnu", "", "", ""), "Projet inconnu : %s"),
            ((AVEC_TRANSCRIPT, "autre", "", ""), "État inconnu : %s"),
            ((AVEC_TRANSCRIPT, "", "31/12/2026", ""), "Échéance illisible : %s"),
            ((AVEC_TRANSCRIPT, "", "", "demain"), "Date du prochain atelier illisible : %s"),
        ):
            projet, etat, echeance, prochain = valeurs
            with pytest.raises(AdminError) as exc:
                planning.save(db, projet, NAMES, etat, "", echeance, prochain, MOI, datetime.now())
            assert exc.value.text == refus
        with pytest.raises(AdminError):
            planning.save(db, AVEC_TRANSCRIPT, NAMES, "", "x" * (planning.MAX_STEP + 1), "", "", MOI, datetime.now())
        with pytest.raises(AdminError):
            planning.note(db, AVEC_TRANSCRIPT, NAMES, "   ", MOI, datetime.now())
        with pytest.raises(AdminError):
            planning.note(db, AVEC_TRANSCRIPT, NAMES, "x" * (planning.MAX_NOTE + 1), MOI, datetime.now())
    client = navigateur(settings)
    page = client.get("/admin/planning/%s" % AVEC_TRANSCRIPT).text
    refus = client.post("/admin/planning/%s" % AVEC_TRANSCRIPT, data={"csrf": jeton(page), "etat": "autre"})
    assert "État inconnu : autre" in refus.text and "alert-danger" in refus.text
    assert client.post("/admin/planning/%s" % AVEC_TRANSCRIPT, data={"csrf": "faux"}).status_code == 403


@pytest.mark.exigence("EX-098")
def test_les_livraisons_transferees_a_la_banque(settings: Settings):
    cle, depot = AVEC_LIVRAISONS
    numeros = [int(x[0]) for x in depot["livraisons"]]
    client = navigateur(settings)
    page = client.get("/admin/planning/%s" % cle).text
    assert "Non noté" in page  # jamais noté : rien à transférer, pas tout le passé
    hier = (date.today() - timedelta(days=1)).isoformat()
    retour = client.post(
        "/admin/planning/%s/transfert" % cle,
        data={"csrf": jeton(page), "depot": depot["depot"], "livraison": str(numeros[-2]), "jour": hier},
        follow_redirects=False,
    )
    assert retour.status_code == 303 and "message=" in retour.headers["location"]
    page = client.get("/admin/planning/%s" % cle).text
    attente = len([n for n in numeros if n > numeros[-2]])
    assert ("%d à transférer" % attente) in page
    assert "transférée à la banque le" in page  # au journal
    vue = client.get("/admin/planning").text
    assert re.search(r"Livraisons à transférer à la banque</span>\s*<span class=\"tile-value\">%d<" % attente, vue)
    # la dernière notée : à jour
    client.post(
        "/admin/planning/%s/transfert" % cle, data={"csrf": jeton(page), "depot": depot["depot"], "livraison": str(numeros[-1]), "jour": ""}
    )
    assert "Banque à jour" in client.get("/admin/planning").text
    with base(settings) as db:
        assert db.query(BankTransfer).count() == 2  # rien ne s'efface
        for valeurs, refus in (
            ((depot["depot"], "999999", ""), "Livraison inconnue pour %s : %s"),
            (("autre-depot", str(numeros[-1]), ""), "Ce dépôt n'est pas un dépôt du projet : %s"),
            (
                (depot["depot"], str(numeros[-1]), (date.today() + timedelta(days=2)).isoformat()),
                "Un transfert ne se note pas dans le futur.",
            ),
            ((depot["depot"], str(numeros[-1]), "hier"), "Date du transfert illisible : %s"),
        ):
            with pytest.raises(AdminError) as exc:
                planning.hand_over(db, cle, NAMES, SURVEY, *valeurs, MOI, datetime.now())
            assert exc.value.text == refus


def test_le_graphe_place_chaque_repere_sur_l_axe():
    rows = [
        planning.Row(
            "a",
            "A",
            "prototypage",
            date(2026, 9, 10),
            [planning.Workshop(date(2026, 9, 20), "1", "Atelier", True)],
            [
                planning.Repository(
                    "a-proto",
                    "A Proto",
                    "prototype",
                    [planning.Delivery(1, date(2026, 9, 21), "metier", ""), planning.Delivery(2, date(2026, 9, 21), "technique", "")],
                )
            ],
        )
    ]
    graphe = planning.chart(
        rows,
        date(2026, 10, 1),
        lambda d: str(d),
        lambda x: x,
        lambda x, n: x % n,
        lambda d, first: "%d/%d" % (d.month, d.year) if first else str(d.month),
    )
    assert graphe.months[0].title == "9/2026" and graphe.months[0].left == 0
    ligne = graphe.lines[0]
    assert ligne.bar and 0 < ligne.bar[0] < graphe.today
    assert len(ligne.deliveries) == 1 and ligne.deliveries[0].count == 2  # deux livraisons le même jour : un repère
    assert ligne.deliveries[0].kind == "metier" and "2 livraison(s)" in ligne.deliveries[0].title
    assert ligne.workshops[0].left < ligne.deliveries[0].left
