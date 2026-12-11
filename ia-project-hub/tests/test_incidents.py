"""Les incidents (23/11/2026, Bruno : « des trucs sont tombés sans qu'on le sache ») : ce que le hub donne au veilleur
lancé par Jenkins (la liste à contrôler, les maintenances, les livraisons en cours) et ce qu'il garde de ses passages,
montré sur l'écran Tech admin > Incidents."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from ia_project_hub import access, incidents, jobs, langue
from ia_project_hub.models import Incident, Release, ReleaseEvent
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

TOKEN = "k" * 32
HEADERS = {"X-Monitoring-Token": TOKEN}


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    return Settings(
        env="dev",
        database_url=url,
        secret_key="test",
        tech_admins_raw="TECH",
        data_dir=str(tmp_path),
        monitoring_token=TOKEN,
        monitoring="Snow=http://snow/web/",
    )


@pytest.fixture()
def client(settings: Settings) -> TestClient:
    found = TestClient(create_app(settings), follow_redirects=False)
    found.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    return found


def csrf(client: TestClient) -> str:
    page = client.get("/admin/incidents").text
    return page.split('name="csrf" value="', 1)[1].split('"', 1)[0]


def passage(at: str, *sent: dict) -> dict:
    return {"passage": {"le": at, "controles": 7, "version": "1"}, "incidents": list(sent)}


TPRM = {
    "cle": "tprm:prod",
    "nom": "TPRM",
    "env": "prod",
    "nature": "appli",
    "cause": "pas-demarre",
    "detail": "ValueError: OIDC_CLIENT_ID",
    "debut": "2026-11-22T03:10:00",
    "fin": None,
    "vu_le": "2026-11-22T03:40:00",
    "actions": [
        {"le": "2026-11-22T03:40:00", "quoi": "restart", "ok": False, "detail": "<b>non</b>"},
        {"le": "x", "quoi": "rm -rf", "ok": True},
    ],
    "teams": [{"le": "2026-11-22T03:40:00", "quoi": "ouverture"}],
}


@pytest.mark.exigence("EX-158")
def test_the_watchdog_reads_what_to_check_at_the_monitoring_token_only(client: TestClient, settings: Settings):
    assert client.get("/health/flotte").status_code == 403
    assert client.get("/health/flotte", headers={"X-Monitoring-Token": "x" * 32}).status_code == 403
    found = client.get("/health/flotte", headers=HEADERS).json()
    cles = {a["cle"]: a for a in found["applis"]}
    assert cles["tprm:dev"]["depot"] == "tprm-platform" and cles["tprm:dev"]["url"] == "http://localhost:8797"
    assert cles["Snow"]["url"] == "http://snow/web/" and cles["Snow"]["env"] == ""
    assert found["maintenances"] == [] and found["livraisons"] == []
    assert client.post("/health/incidents", json=passage("2026-11-22T03:40:00")).status_code == 403
    online = TestClient(create_app(replace(settings, liens_en_ligne="a=https://x/a/")))
    assert online.get("/health/flotte", headers=HEADERS).status_code == 403


@pytest.mark.exigence("EX-158")
def test_a_delivery_under_way_or_just_done_is_in_the_list(client: TestClient, settings: Settings):
    now = datetime.now()
    with Session(create_engine(settings.database_url)) as db:
        asked = Release(
            project="tprm",
            depot="tprm-platform",
            version="0.9.0",
            filename="a.zip",
            size=1,
            sha256="0" * 64,
            uploaded_by="x",
            uploaded_at=now,
            dev_asked_at=now - timedelta(minutes=2),
        )
        done = Release(
            project="govco",
            depot="govco",
            version="0.4.0",
            filename="b.zip",
            size=1,
            sha256="1" * 64,
            uploaded_by="x",
            uploaded_at=now,
            prod_asked_at=now - timedelta(hours=1),
        )
        db.add_all([asked, done])
        db.flush()
        db.add_all(
            [
                ReleaseEvent(release_id=asked.id, action="dev", by="x", at=now - timedelta(minutes=2)),
                ReleaseEvent(release_id=done.id, action="prod", by="x", at=now - timedelta(hours=1)),
                ReleaseEvent(release_id=done.id, action="prod-livree", by="Jenkins", at=now - timedelta(minutes=5)),
            ]
        )
        db.commit()
    found = client.get("/health/flotte", headers=HEADERS).json()["livraisons"]
    assert {(x["depot"], x["env"], bool(x["demandee_le"]), bool(x["livree_le"])) for x in found} == {
        ("tprm-platform", "dev", True, False),
        ("govco", "prod", False, True),
    }


@pytest.mark.exigence("EX-156")
def test_the_passes_of_the_watchdog_open_follow_and_close_an_incident(client: TestClient, settings: Settings):
    assert client.post("/health/incidents", headers=HEADERS, json=passage("2026-11-22T03:40:00", TPRM)).json() == {"recus": 1}
    assert client.post("/health/incidents", headers=HEADERS, json=passage("2026-11-22T03:45:00", TPRM)).status_code == 200
    page = client.get("/admin/incidents").text
    assert '<a href="/admin/incidents" class="active" aria-current="page">Incidents' in page
    assert "TPRM" in page and "N&#39;a pas démarré" in page and "/admin/incidents/1" in page
    page = client.get("/admin/incidents/1").text  # since 07/12/2026 what it did is on the card of the incident
    assert "ValueError: OIDC_CLIENT_ID" in page
    assert "Redémarrage du conteneur" in page and "rm -rf" not in page
    assert "Équipe prévenue" in page
    with Session(create_engine(settings.database_url)) as db:
        assert db.query(Incident).count() == 1  # the same start: the same incident
    back = dict(TPRM, fin="2026-11-22T04:05:00")
    client.post("/health/incidents", headers=HEADERS, json=passage("2026-11-22T04:05:00", back))
    with Session(create_engine(settings.database_url)) as db:
        row = db.query(Incident).one()
        assert row.ended_at == datetime(2026, 11, 22, 4, 5) and row.closed_by == "veilleur"
    # one it no longer sends is closed as of its pass (its memory lost, Jenkins rebuilt)
    other = dict(TPRM, cle="govco:dev", nom="GovCo", debut="2026-11-23T09:00:00")
    client.post("/health/incidents", headers=HEADERS, json=passage("2026-11-23T09:05:00", other))
    client.post("/health/incidents", headers=HEADERS, json=passage("2026-11-23T09:10:00"))
    with Session(create_engine(settings.database_url)) as db:
        assert db.query(Incident).filter(Incident.ended_at.is_(None)).count() == 0
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    english = client.get("/admin/incidents").text
    assert "Did not start" in english and "Container restarted" in english and "Mean time to recover" in english
    assert "&lt;b&gt;non&lt;/b&gt;" in english  # the history keeps what it did, escaped


@pytest.mark.exigence("EX-272")
def test_un_passage_du_veilleur_laisse_ouvert_l_incident_d_un_modele_ouvert_par_le_hub(client: TestClient, settings: Settings):
    with Session(create_engine(settings.database_url)) as db:
        quand = datetime(2026, 12, 7, 10, 0)
        db.add(
            Incident(
                key="modele:m",
                name="m",
                env="prod",
                kind="modele",
                cause="injoignable",
                started_at=quand,
                seen_at=quand,
                closed_by="",
                note="",
            )
        )
        db.commit()
    client.post("/health/incidents", headers=HEADERS, json=passage("2026-12-07T10:05:00"))
    with Session(create_engine(settings.database_url)) as db:
        row = db.query(Incident).one()
        assert row.ended_at is None and row.closed_by == ""


@pytest.mark.exigence("EX-156")
def test_an_unreadable_pass_is_refused(client: TestClient):
    for body in (
        {"incidents": "x"},
        passage("x", TPRM),
        passage("2026-11-22T03:40:00", dict(TPRM, cause="boum")),
        passage("2026-11-22T03:40:00", dict(TPRM, debut=None)),
        passage("2026-11-22T03:40:00", "x"),
    ):
        assert client.post("/health/incidents", headers=HEADERS, json=body).status_code == 400
    assert client.post("/health/incidents", headers=HEADERS, content=b"{").status_code == 400


@pytest.mark.exigence("EX-156")
def test_the_tech_admin_closes_an_incident_and_sees_a_late_watchdog(client: TestClient, settings: Settings):
    assert "Jamais" in client.get("/admin/incidents").text
    fresh = datetime.now().replace(microsecond=0).isoformat()
    client.post("/health/incidents", headers=HEADERS, json=passage(fresh))
    assert "7 application(s) contrôlée(s)" in client.get("/admin/incidents").text
    client.post("/health/incidents", headers=HEADERS, json=passage("2026-11-22T03:40:00", TPRM))
    page = client.get("/admin/incidents").text
    assert "En retard : Jenkins tourne-t-il ?" in page
    done = client.post("/admin/incidents/1/clore", data={"csrf": csrf(client), "note": "Relancé à la main"})
    assert done.status_code == 303 and "Incident+r%C3%A9solu" in done.headers["location"]
    page = client.get("/admin/incidents").text
    assert "Corrigé" in page.split('id="historique"', 1)[1]
    assert "Relancé à la main" in page
    again = client.post("/admin/incidents/1/clore", data={"csrf": csrf(client)})
    assert "erreur=" in again.headers["location"]


@pytest.mark.exigence("EX-157")
def test_a_maintenance_window_keeps_the_watchdog_quiet(client: TestClient):
    start = datetime.now().replace(second=0, microsecond=0)
    form = {
        "csrf": csrf(client),
        "appli": "tprm",
        "env": "prod",
        "debut": start.strftime("%Y-%m-%dT%H:%M"),
        "fin": (start + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M"),
        "raison": "Patch du serveur",
    }
    assert "Maintenance+enregistr" in client.post("/admin/incidents/maintenance", data=form).headers["location"]
    found = client.get("/health/flotte", headers=HEADERS).json()["maintenances"]
    assert found == [
        {
            "cle": "tprm",
            "env": "prod",
            "debut": start.isoformat(timespec="seconds"),
            "fin": (start + timedelta(hours=2)).isoformat(timespec="seconds"),
            "raison": "Patch du serveur",
        }
    ]
    page = client.get("/admin/incidents").text
    assert "Patch du serveur" in page and "/admin/incidents/maintenance/1/annuler" in page
    for wrong in (
        {"appli": "inconnue"},
        {"env": "lune"},
        {"fin": form["debut"]},
        {"debut": "x"},
        {"debut": "2020-01-01T00:00", "fin": "2020-01-02T00:00"},
    ):
        assert "erreur=" in client.post("/admin/incidents/maintenance", data=dict(form, csrf=csrf(client), **wrong)).headers["location"]
    assert "Maintenance+annul" in client.post("/admin/incidents/maintenance/1/annuler", data={"csrf": csrf(client)}).headers["location"]
    assert client.get("/health/flotte", headers=HEADERS).json()["maintenances"] == []
    assert "erreur=" in client.post("/admin/incidents/maintenance/1/annuler", data={"csrf": csrf(client)}).headers["location"]
    every = dict(form, csrf=csrf(client), appli="*", env="")
    client.post("/admin/incidents/maintenance", data=every)
    assert client.get("/health/flotte", headers=HEADERS).json()["maintenances"][0]["cle"] == "*"


@pytest.mark.exigence("EX-156")
def test_the_screen_is_for_the_tech_admin_and_not_online(settings: Settings):
    reading = TestClient(create_app(replace(settings, tech_admins_raw="")))
    assert reading.get("/admin/incidents").status_code == 403
    assert reading.post("/admin/incidents/maintenance", data={"csrf": "x"}).status_code == 403
    online = TestClient(create_app(replace(settings, liens_en_ligne="a=https://x/a/")))
    assert online.get("/admin/incidents").status_code == 404
    assert online.post("/admin/incidents/maintenance", data={}).status_code == 404


def test_the_words_of_the_screen():
    now = datetime(2026, 11, 23, 12, 0)
    assert incidents.said_duration(12, False) == "12 min" and incidents.said_duration(65, False) == "1 h 05"
    assert incidents.said_duration(24 * 60 + 180, True) == "1 d 3 h"
    assert incidents.duration(now - timedelta(minutes=30), None, now) == 30
    assert incidents.entries("pas du json") == [] and incidents.entries('{"a": 1}') == []
    rows = [
        Incident(started_at=now - timedelta(hours=2), ended_at=now - timedelta(hours=1), state="resolu"),
        Incident(started_at=now - timedelta(minutes=10), ended_at=None, state="nouveau"),
        Incident(started_at=now - timedelta(days=40), ended_at=now - timedelta(days=40), state="resolu"),
    ]
    assert incidents.tiles(rows, now) == {"ouverts": 1, "mois": 2, "retablissement": 60}
    assert access.TECH_ADMIN  # the screen is for them


# Le veilleur ouvre ou propose (07/12/2026) ------------------------------------------------------------------------------


def une(settings: Settings, cle: str) -> Incident:
    with Session(create_engine(settings.database_url)) as db:
        return db.query(Incident).filter(Incident.key == cle).one()


@pytest.mark.exigence("EX-286")
def test_une_panne_franche_en_prod_s_ouvre_et_en_dev_se_propose(client: TestClient, settings: Settings):
    dev = dict(TPRM, cle="tprm:dev", env="dev")
    lente = dict(TPRM, cle="govco:prod", nom="GovCo", cause="lente")
    client.post("/health/incidents", headers=HEADERS, json=passage("2026-11-22T03:40:00", TPRM, dev, lente))
    prod = une(settings, "tprm:prod")
    assert (prod.state, prod.priority, prod.category, prod.origin, prod.title) == ("nouveau", 1, "disponibilite", "veilleur", "TPRM")
    assert (prod.opened_by, prod.impact, prod.urgency) == ("veilleur", 1, 1)
    assert (une(settings, "tprm:dev").state, une(settings, "tprm:dev").priority) == ("propose", 3)
    assert (une(settings, "govco:prod").state, une(settings, "govco:prod").category) == ("propose", "performance")


@pytest.mark.exigence("EX-286")
def test_le_veilleur_ne_rouvre_pas_un_pas_un_incident(client: TestClient, settings: Settings):
    client.post("/health/incidents", headers=HEADERS, json=passage("2026-11-22T03:40:00", TPRM))
    with Session(create_engine(settings.database_url)) as db:
        row = db.query(Incident).one()
        row.state, row.category = "pas_un_incident", "acces"
        db.commit()
    client.post("/health/incidents", headers=HEADERS, json=passage("2026-11-22T03:50:00", dict(TPRM, vu_le="2026-11-22T03:50:00")))
    row = une(settings, "tprm:prod")
    assert (row.state, row.category, row.seen_at) == ("pas_un_incident", "acces", datetime(2026, 11, 22, 3, 50))
    client.post("/health/incidents", headers=HEADERS, json=passage("2026-11-22T04:00:00"))
    row = une(settings, "tprm:prod")
    assert (row.state, row.ended_at) == ("pas_un_incident", datetime(2026, 11, 22, 4, 0))


@pytest.mark.exigence("EX-286")
def test_le_veilleur_ne_ferme_pas_un_incident_d_utilisateur(client: TestClient, settings: Settings):
    quand = datetime(2026, 12, 7, 10, 0)
    with Session(create_engine(settings.database_url)) as db:
        db.add(
            Incident(key="hc:prod", name="HC", env="prod", kind="appli", cause="", origin="utilisateur", started_at=quand, seen_at=quand)
        )
        db.commit()
    client.post("/health/incidents", headers=HEADERS, json=passage("2026-12-07T10:05:00"))
    row = une(settings, "hc:prod")
    assert (row.state, row.ended_at) == ("nouveau", None)


@pytest.mark.exigence("EX-286")
def test_revenu_seul_quand_le_veilleur_ne_l_envoie_plus(client: TestClient, settings: Settings):
    client.post("/health/incidents", headers=HEADERS, json=passage("2026-11-22T03:40:00", TPRM))
    client.post("/health/incidents", headers=HEADERS, json=passage("2026-11-22T03:45:00"))
    row = une(settings, "tprm:prod")
    assert (row.state, row.resolution_code, row.resolved_by) == ("resolu", "revenu_seul", "veilleur")
    assert row.resolved_at == datetime(2026, 11, 22, 3, 45) and row.project == "tprm"


def test_le_projet_se_deduit_de_la_cle():
    assert incidents.project_of_key("tprm:prod", ["tprm", "hub"]) == "tprm"
    assert incidents.project_of_key("hub", ["tprm", "hub"]) == ""  # le hub : au tech admin seul
    assert incidents.project_of_key("serveur:dev", ["tprm"]) == ""
    assert incidents.project_of_key("Snow:prod", ["tprm"]) == ""
