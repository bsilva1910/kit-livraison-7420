"""Le tableau de bord Tech admin (Bruno, 07/12/2026 : « un écran d'accueil tableau de bord pour un pilotage global »,
« les accès, nb de personnes autorisées, personnes non autorisées essayant d'accéder, les dernières releases, les apps
désynchro entre dev et prod, le monitoring de la prod live vue jour (appli et serveur) et à chaque fois la possibilité
d'aller au détail ») et le menu Tech admin rangé par familles."""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Iterator, List, Tuple

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from bnp_shared.auth import session_value
from bnp_shared.monitoring import RemoteLogs
from ia_project_hub import access, adresses, jobs, langue, meteo_heures, refus, releases, tableau_de_bord
from ia_project_hub.models import Incident, Release, ReleaseEvent, WeatherSample
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web import tableau_de_bord_page
from ia_project_hub.ui_web.app import create_app

TOKEN = "k" * 32
LIGNE = "07/12/2026 14:12:03 INFO govco.access Came without rights: Jean Test (UID a12345, user name JTEST) - nobody declared"
JOUR = datetime(2026, 12, 7, 15)


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    return Settings(env="dev", database_url=url, secret_key="test", tech_admins_raw="TECH", data_dir=str(tmp_path), monitoring_token=TOKEN)


@pytest.fixture()
def db(settings: Settings) -> Iterator[Session]:
    with Session(create_engine(settings.database_url)) as session:
        yield session


@pytest.mark.exigence("EX-281")
def test_un_refus_du_journal_est_reconnu():
    autres = ["07/12/2026 14:12:00 INFO app Application started", "07/12/2026 14:12:01 WARNING app Came without rights: x"]
    [r] = refus.parsed("govco", "prod", autres + [LIGNE])
    assert (r.uid, r.login, r.name, r.why, r.rank) == ("a12345", "JTEST", "Jean Test", "nobody declared", 0)
    assert r.at == datetime(2026, 12, 7, 14, 12, 3) and (r.project, r.env) == ("govco", "prod")


@pytest.mark.exigence("EX-281")
def test_relire_les_memes_lignes_ne_double_rien_et_deux_a_la_meme_seconde_comptent_deux(db: Session):
    lignes = [LIGNE, LIGNE]
    assert refus.record(db, refus.parsed("govco", "prod", lignes)) == 2
    assert refus.record(db, refus.parsed("govco", "prod", lignes)) == 0
    db.commit()
    assert refus.counts(db, JOUR) == refus.Counts(today=2, week=2, people=1)
    [ligne] = refus.recent(db, JOUR)
    assert (ligne.uid, ligne.count, ligne.last) == ("a12345", 2, datetime(2026, 12, 7, 14, 12, 3))


@pytest.mark.exigence("EX-281")
def test_les_comptes_de_la_tuile_ne_parlent_que_de_la_prod(db: Session):
    refus.record(db, refus.parsed("govco", "dev", [LIGNE]) + refus.parsed("govco", "prod", [LIGNE.replace("a12345", "b67890")]))
    db.commit()
    assert refus.counts(db, JOUR).today == 1
    assert {x.env for x in refus.recent(db, JOUR)} == {"dev", "prod"}


@pytest.mark.exigence("EX-281")
def test_les_refus_de_plus_de_trente_jours_partent(db: Session):
    refus.record(db, refus.parsed("govco", "prod", [LIGNE.replace("07/12/2026", "01/11/2026")]))
    refus.purge(db, JOUR)
    db.commit()
    assert refus.recent(db, JOUR, days=60) == []


ASKED: List[Tuple[str, str]] = []


def lecteur(url: str, token: str) -> RemoteLogs:
    ASKED.append((url, token))
    if "8797" in url:  # tprm en dev sur le poste
        return RemoteLogs(url, True, (), (datetime.now().strftime("%d/%m/%Y %H:%M:%S") + LIGNE[19:],))
    return RemoteLogs(url, problem="no logs in this version of the application")


@pytest.mark.exigence("EX-281")
def test_les_journaux_des_applications_sont_relus_et_celles_sans_logs_dites_non_lues(settings: Settings, db: Session):
    ASKED.clear()
    app = create_app(settings, logs_reader=lecteur)
    app.state.read_refusals()
    assert ASKED and all(token == TOKEN for _, token in ASKED)
    assert not any(":8801" in url for url, _ in ASKED)  # le journal du hub n'est pas relu
    assert [(x.project, x.env, x.uid) for x in refus.recent(db, datetime.now())] == [("tprm", "dev", "a12345")]
    assert app.state.refusals_unread and all("no logs" in why for why in app.state.refusals_unread.values())


def test_sans_jeton_rien_n_est_relu(settings: Settings):
    ASKED.clear()
    app = create_app(replace(settings, monitoring_token=""), logs_reader=lecteur)
    app.state.read_refusals()
    assert ASKED == []
    # never « no refusal » for what was not read (review of 07/12/2026): every application is said not read
    assert app.state.refusals_unread and set(app.state.refusals_unread.values()) == {"MONITORING_TOKEN"}


@pytest.mark.exigence("EX-281")
def test_un_journal_illisible_n_arrete_pas_les_releves(settings: Settings, db: Session):
    def casse(url: str, token: str) -> RemoteLogs:
        raise TypeError("journal mal formé")

    app = create_app(settings, logs_reader=casse)
    app.state.read_refusals()  # the loop of the background reads goes on
    adresses.save(db, {"prod:tprm-platform": "https://prod.example/tprm"}, access.person(), datetime(2026, 12, 7))
    db.commit()
    app.state.sample_weather()


def _client(settings: Settings) -> TestClient:
    return TestClient(create_app(settings, logs_reader=lecteur))


# La météo de chaque heure (tâche 2)


@pytest.mark.exigence("EX-280")
def test_l_heure_prend_le_pire_etat_de_ses_releves(db: Session):
    meteo_heures.take(db, {"govco": ("disponible", 120, 0)}, datetime(2026, 12, 7, 10, 5))
    meteo_heures.take(db, {"govco": ("perturbee", 1300, 12)}, datetime(2026, 12, 7, 10, 40))
    meteo_heures.take(db, {"govco": ("disponible", 110, 0)}, datetime(2026, 12, 7, 10, 50))
    db.commit()
    assert meteo_heures.day(db, datetime(2026, 12, 7, 11, 2))["govco"][10] == "perturbee"


@pytest.mark.exigence("EX-280")
def test_une_heure_passee_sans_releve_est_non_lue_et_l_avenir_a_venir(db: Session):
    meteo_heures.take(db, {"govco": ("disponible", 120, 0)}, datetime(2026, 12, 7, 10, 5))
    db.commit()
    heures = meteo_heures.day(db, datetime(2026, 12, 7, 10, 30))["govco"]
    assert len(heures) == 24 and heures[9] == "non-lue" and heures[10] == "disponible" and heures[11] == "a-venir"


@pytest.mark.exigence("EX-280")
def test_l_heure_en_cours_sans_releve_est_a_venir_et_la_veille_ne_compte_pas(db: Session):
    meteo_heures.take(db, {"govco": ("indisponible", None, None)}, datetime(2026, 12, 6, 23, 50))
    meteo_heures.take(db, {"govco": ("disponible", 100, 0)}, datetime(2026, 12, 7, 9, 5))
    db.commit()
    heures = meteo_heures.day(db, datetime(2026, 12, 7, 10, 2))["govco"]
    assert heures[0] == "non-lue" and heures[9] == "disponible" and heures[10] == "a-venir"


def test_les_releves_de_plus_de_sept_jours_partent(db: Session):
    meteo_heures.take(db, {"govco": ("disponible", 120, 0)}, datetime(2026, 11, 20, 10, 5))
    meteo_heures.purge(db, JOUR)
    db.commit()
    assert db.query(WeatherSample).count() == 0


@pytest.mark.exigence("EX-280")
def test_le_hub_releve_la_meteo_des_applications_en_prod(settings: Settings, db: Session):
    adresses.save(db, {"prod:tprm-platform": "https://prod.example/tprm"}, access.person(), datetime(2026, 12, 7))
    db.commit()
    app = create_app(settings, logs_reader=lecteur)
    app.state.sample_weather()
    assert "tprm" in {x.project for x in db.query(WeatherSample)}


# Les données du tableau de bord (tâche 3)


def _batir(db: Session, **autres) -> tableau_de_bord.Dashboard:
    valeurs = dict(sso=False, tech_admins=["TECH"], sync=[], live=[], models=None, unread={})
    valeurs.update(autres)
    return tableau_de_bord.build(db, JOUR, **valeurs)


@pytest.mark.exigence("EX-278")
def test_a_traiter_ne_montre_que_ce_qui_compte(db: Session):
    assert _batir(db).todo == []
    db.add(
        Incident(
            key="govco",
            name="GovCo",
            env="prod",
            kind="appli",
            cause="injoignable",
            started_at=datetime(2026, 12, 7, 11),
            seen_at=datetime(2026, 12, 7, 11),
        )
    )
    refus.record(db, refus.parsed("govco", "prod", [LIGNE]))
    db.commit()
    retard = {"cle": "hub", "nom": "IA Project Hub", "retard": "prod", "bloquantes": 3}
    todo = _batir(db, sync=[retard]).todo
    assert [(x.priority, x.count, x.tone, x.href, x.action) for x in todo] == [
        ("haute", 1, "danger", "/admin/incidents", "Voir"),
        ("moyenne", 1, "warning", "#releases", "Mettre à niveau"),
        ("moyenne", 3, "warning", "/exigences/a-valider", "Valider"),
        ("moyenne", 1, "warning", "/admin/droits?vue=demandes", "Vérifier"),  # the refusal is a request to check
    ]
    assert todo[1].why == "IA Project Hub : dev ?, prod ?"


@pytest.mark.exigence("EX-288")
def test_une_proposition_d_incident_est_a_traiter(db: Session):
    db.add(
        Incident(
            key="lent:govco:prod",
            name="GovCo",
            env="prod",
            kind="appli",
            cause="",
            started_at=datetime(2026, 12, 7, 11),
            seen_at=datetime(2026, 12, 7, 11),
            state="propose",
            origin="hub",
            category="performance",
        )
    )
    db.commit()
    todo = _batir(db).todo
    assert [(x.label, x.count, x.tone, x.href) for x in todo] == [
        ("%d proposition(s) d'incident à valider", 1, "danger", "/admin/incidents#propositions")
    ]


@pytest.mark.exigence("EX-279")
def test_les_personnes_autorisees_comptent_les_tech_admins_du_reglage(db: Session):
    access.declare(db, JOUR, "PO1", "Camille Durand", access.PO, ["tprm"], ["tprm"])
    db.commit()
    tuile = _batir(db, tech_admins=["TECH", "Z98765"]).access
    assert tuile.authorised == 3 and tuile.by_role == {access.TECH_ADMIN: 2, access.PO: 1, access.READER: 0}


@pytest.mark.exigence("EX-279")
def test_sans_sso_les_connectes_du_jour_ne_sont_pas_suivis(db: Session):
    assert _batir(db).access.seen_today is None
    assert _batir(db, sso=True).access.seen_today == 0


@pytest.mark.exigence("EX-279")
def test_dernieres_releases_la_plus_recente_d_abord(db: Session):
    vieille = Release(
        project="govco", depot="govco", version="0.1.0", filename="a.zip", size=1, sha256="a", uploaded_by="x", uploaded_at=JOUR
    )
    neuve = Release(
        project="tprm", depot="tprm-platform", version="0.2.0", filename="b.zip", size=1, sha256="b", uploaded_by="x", uploaded_at=JOUR
    )
    db.add_all([vieille, neuve])
    db.flush()
    releases.audit(db, vieille, "dev", "Bruno", datetime(2026, 12, 6, 9))
    releases.audit(db, vieille, "dev-livree", "Jenkins", datetime(2026, 12, 6, 10))
    releases.audit(db, neuve, "prod-en-service", "Monitoring", datetime(2026, 12, 7, 9))
    db.commit()
    lignes = tableau_de_bord.latest_releases(db)
    assert [(x.depot, x.env, x.action, x.by) for x in lignes] == [
        ("tprm-platform", "prod", "prod-en-service", "Monitoring"),
        ("govco", "dev", "dev-livree", "Jenkins"),
    ]
    assert _batir(db).releases_week == {"dev": 1, "prod": 1}


@pytest.mark.exigence("EX-280")
def test_une_application_en_prod_sans_releve_du_jour_a_sa_frise_non_lue(db: Session):
    [ligne] = _batir(db, live=[{"cle": "govco", "nom": "GovCo"}]).live
    assert ligne["heures"][:15] == ["non-lue"] * 15 and ligne["heures"][15:] == ["a-venir"] * 9


# La page /admin (tâche 4)


def navigateur(settings: Settings, login: str = "") -> TestClient:
    client = TestClient(create_app(replace(settings, release_asked=True), logs_reader=lecteur))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    if login:
        client.cookies.set(settings.session_cookie, session_value(settings, login), domain="testserver.local")
    return client


@pytest.mark.exigence("EX-277")
def test_le_tableau_de_bord_est_au_tech_admin_seul(settings: Settings, db: Session):
    access.declare(db, JOUR, "PO1", "Camille Durand", access.PO, ["tprm"], ["tprm"])
    access.declare(db, JOUR, "LEC", "Sophie Bernard", access.READER)
    db.commit()
    tech = navigateur(settings)
    page = tech.get("/admin")
    assert page.status_code == 200 and "Tableau de bord" in page.text
    for login in ("PO1", "LEC"):
        assert navigateur(settings, login).get("/admin").status_code == 404
    jeton = re.search(r'name="csrf" value="([^"]+)"', page.text)[1]  # type: ignore[index]
    tech.post("/role", data={"csrf": jeton, "role": "po", "retour": "/admin"})
    assert tech.get("/admin").status_code == 404
    en_ligne = TestClient(create_app(replace(settings, liens_en_ligne="govco=https://exemple.test/govco")))
    assert en_ligne.get("/admin").status_code == 404


@pytest.mark.exigence("EX-277")
def test_page_vide_sans_erreur(settings: Settings):
    page = navigateur(settings).get("/admin").text
    for vide in ("Rien à traiter.", "Aucune release.", "Aucun accès refusé sur 7 jours.", "Dev et prod synchronisés partout."):
        assert vide in page, vide
    assert 'data-rafraichir="300"' in page


@pytest.mark.exigence("EX-277")
def test_chaque_bloc_mene_a_son_detail(settings: Settings):
    page = navigateur(settings).get("/admin").text
    for lien in ("/admin/acces", "/admin/releases", "/monitoring.html", "/portal/meteo", "/admin/incidents"):
        assert 'href="%s' % lien in page, lien


@pytest.mark.exigence("EX-281")
def test_les_refus_et_les_applis_sans_logs_sont_sur_la_page(settings: Settings, db: Session):
    refus.record(db, refus.parsed("govco", "prod", [LIGNE.replace("07/12/2026", datetime.now().strftime("%d/%m/%Y"))]))
    db.commit()
    client = navigateur(settings)
    client.app.state.refusals_unread = {"GovCo (prod)": "no logs in this version of the application"}  # type: ignore[attr-defined]
    page = client.get("/admin").text
    assert "a12345" in page and "Jean Test" in page and 'href="/admin/acces?declarer=a12345&amp;nom=Jean%20Test"' in page
    assert "Non lus : GovCo (prod)" in page
    assert "<td>GovCo</td>" in page  # the application by its name, not its key


@pytest.mark.exigence("EX-281")
def test_une_prod_non_lue_ne_dit_jamais_zero_refus(settings: Settings):
    client = navigateur(settings)  # the hub in dev: its environment's journals count
    client.app.state.refusals_unread = {"GovCo (dev)": "no logs in this version of the application"}  # type: ignore[attr-defined]
    page = client.get("/admin").text
    usage = page.split('id="tb-usage"', 1)[1].split("</section>", 1)[0]
    assert '<span class="muted small">non lu</span>' in usage
    assert "1 journal(aux) d&#39;application non lu(s)" in page  # in « À traiter »


@pytest.mark.exigence("EX-282")
def test_une_synchro_non_lue_n_est_pas_comptee_synchronisee(db: Session):
    lu = {"cle": "govco", "nom": "GovCo", "dev": "0.1.0", "prod": "0.1.0", "retard": ""}
    non_lu = {"cle": "tprm", "nom": "TPRM", "dev": "0.2.0", "prod": "", "retard": "non-lue"}
    found = _batir(db, sync=[lu, non_lu])
    assert found.behind == [] and found.todo == []
    assert tableau_de_bord_page.in_sync(found.sync) == 1


@pytest.mark.exigence("EX-279")
def test_les_dernieres_releases_ne_lisent_pas_tout_l_audit(db: Session):
    ancienne = Release(
        project="govco", depot="govco", version="0.1.0", filename="a.zip", size=1, sha256="a", uploaded_by="x", uploaded_at=JOUR
    )
    recente = Release(
        project="tprm", depot="tprm-platform", version="0.2.0", filename="b.zip", size=1, sha256="b", uploaded_by="x", uploaded_at=JOUR
    )
    db.add_all([ancienne, recente])
    db.flush()
    db.add(ReleaseEvent(release_id=ancienne.id, action="dev", by="x", at=datetime(2026, 11, 1)))
    db.add_all(
        ReleaseEvent(release_id=recente.id, action="dev", by="x", at=datetime(2026, 12, 1, 0, 0, i % 60))
        for i in range(tableau_de_bord.EVENTS_READ)
    )
    db.commit()
    assert [x.depot for x in tableau_de_bord.latest_releases(db)] == ["tprm-platform"]


@pytest.mark.exigence("EX-280")
def test_la_prod_en_direct_montre_la_frise_de_chaque_application(settings: Settings, db: Session):
    adresses.save(db, {"prod:tprm-platform": "https://prod.example/tprm"}, access.person(), JOUR)
    meteo_heures.take(db, {"tprm": ("perturbee", 1300, 12)}, datetime.now().replace(minute=0, second=1))
    db.commit()
    page = navigateur(settings).get("/admin").text
    assert "TPRM" in page and 'class="tb-heure tb-perturbee"' in page


def test_chaque_texte_du_tableau_de_bord_a_son_anglais(db: Session):
    page = tableau_de_bord_page
    textes = {label for _, label in page.WEATHER.values()} | set(page.HOURS.values()) | set(page.GAUGES.values()) | set(page.ROLES.values())
    source = Path(tableau_de_bord.__file__).read_text(encoding="utf-8")
    textes |= set(re.findall(r'"(%d [^"]+)",', source)) | set(tableau_de_bord.PRIORITY_LABELS.values())
    textes |= {x.label for x in page.pulse(_batir(db))} | {w for _, w in page.SERVER.values()}
    assert len(textes) > 15
    for texte in textes:
        assert texte in langue.EN_TEXTES, texte


def menu_tech_admin(page: str) -> List[Tuple[str, str]]:
    """The Tech admin menu of the header, in order: (« groupe », intertitre) and (« lien », libellé)."""
    bloc = re.search(r"<details><summary[^>]*>Tech admin</summary>(.*?)</details>", page, re.S)
    assert bloc, "pas de menu Tech admin"
    return [
        ("groupe", m[2]) if m[1] else ("lien", re.sub(r"<[^>]+>.*", "", m[3]).strip())
        for m in re.finditer(r'<div class="appbar-menu-group"[^>]*>(([^<]+))</div>|<a [^>]*>(.*?)</a>', bloc[1])
    ]


@pytest.mark.exigence("EX-283")
def test_modeles_ia_une_seule_fois_pour_le_tech_admin(settings: Settings, db: Session):
    access.declare(db, JOUR, "LEC", "Sophie Bernard", access.READER)
    db.commit()
    page = navigateur(settings).get("/admin/acces").text
    assert page.count('href="/passerelle"') == 1  # in the console only (07/12/2026), not in the header
    lecteur_page = navigateur(settings, "LEC").get("/admin/acces").text
    assert lecteur_page.count('href="/passerelle"') == 1


@pytest.mark.exigence("EX-283")
def test_compteurs_sur_incidents_release_et_demandes(settings: Settings, db: Session):
    sans = navigateur(settings).get("/admin").text
    assert not re.search(r'href="/admin/incidents"[^>]*>Incidents <span class="badge', sans)
    db.add(Incident(key="govco", name="GovCo", env="prod", kind="appli", cause="injoignable", started_at=JOUR, seen_at=JOUR))
    db.commit()
    avec = navigateur(settings).get("/admin").text
    assert re.search(r'href="/admin/incidents"[^>]*>Incidents <span class="badge badge-danger"[^>]*>1</span>', avec)


@pytest.mark.exigence("EX-285")
def test_une_proposition_n_est_pas_un_incident_ouvert(settings: Settings, db: Session):
    db.add(Incident(key="hc:prod", name="HC", env="prod", kind="appli", cause="", state="propose", started_at=JOUR, seen_at=JOUR))
    db.commit()
    page = navigateur(settings).get("/admin").text
    assert "incident(s) ouvert(s)" not in page
    assert re.search(r'href="/admin/incidents"[^>]*>Incidents <span class="badge badge-info"[^>]*>1</span>', page)
