"""The Logs page (20/11/2026, Bruno: « j'aimerais qu'on ait les logs par environnement dans le IA hub car tprm ne
démarre pas, et je n'ai aucun dev pour checker, donc je veux être autonome »): the output of the start and the technical
journal of one application in one environment, read at its /health/logs; for the tech admin, not online."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import List, Tuple

import pytest
from fastapi.testclient import TestClient

from bnp_shared.monitoring import RemoteLogs
from ia_project_hub import access, adresses, flotte, jobs, langue
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

TOKEN = "k" * 32
STOPPED = RemoteLogs(
    "http://vm:8797",
    False,
    ("Traceback (most recent call last):", "    raise ValueError(x)", "ValueError: AUTH_MODE=sso needs OIDC_CLIENT_ID"),
    (
        "19/11/2026 18:00:00 INFO app Application started",
        "20/11/2026 08:59:00 WARNING app <b>slow</b>",
        "20/11/2026 09:00:00 ERROR app loading - reference A1B2C3",
        '  File "x.py", line 3',
    ),
    "",
    3,
    "2026-11-20T09:00:05",
)
ASKED: List[Tuple[str, str]] = []


def reader(url: str, token: str) -> RemoteLogs:
    ASKED.append((url, token))
    if "snow" in url:
        return RemoteLogs(url, problem="no logs in this version of the application")
    if "uat" in url:
        return RemoteLogs(url, True, (), ("20/11/2026 09:00:00 INFO app Application started",))
    return STOPPED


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
    found = TestClient(create_app(settings, logs_reader=reader))
    found.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    ASKED.clear()
    return found


@pytest.mark.exigence("EX-154")
def test_the_page_lists_every_application_by_environment_and_reads_none_before_a_choice(client: TestClient):
    page = client.get("/admin/logs").text
    assert 'href="/admin/logs?appli=tprm&amp;env=dev">Dev</a>' in page and 'appli=Snow&amp;env=">Lire</a>' in page
    assert (
        '<a href="/monitoring.html" class="active" aria-current="page">Applications</a>' in page
    )  # the Logs live under Applications and ASKED == [] and 'id="lu"' not in page
    assert 'href="/admin/logs?appli=tprm&amp;env=dev">Logs</a>' in client.get("/monitoring.html").text


@pytest.mark.exigence("EX-154")
def test_an_application_that_did_not_start_shows_the_output_of_its_start_and_its_journal(client: TestClient):
    page = client.get("/admin/logs?appli=tprm&env=dev").text
    assert ASKED == [("http://localhost:8797", TOKEN)] and TOKEN not in page
    assert "N&#39;a pas démarré" in page and "le 20/11/2026 09:00" in page and "(code 3)" in page
    assert "ValueError: AUTH_MODE=sso needs OIDC_CLIENT_ID" in page and "\u00a0\u00a0\u00a0\u00a0raise ValueError(x)" in page
    assert "Application started" not in page  # the journal is apart (03/12/2026)
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert "Did not start" in client.get("/admin/logs?appli=tprm&env=dev").text


@pytest.mark.exigence("EX-203")
def test_the_journal_by_level_and_by_words_apart_from_the_start(client: TestClient):
    here = "/admin/logs?appli=tprm&env=dev&vue=journal"
    page = client.get(here).text
    assert "OIDC_CLIENT_ID" not in page
    assert '<span class="badge badge-danger">ERROR</span>' in page and '<span class="badge badge-warning">WARNING</span>' in page
    assert page.index("reference A1B2C3") < page.index("Application started")  # newest first
    assert "&lt;b&gt;slow&lt;/b&gt;" in page and "<b>slow</b>" not in page
    assert "Tout (3)" in page and "Erreurs (1)" in page and "Avertissements (1)" in page and "Informations (1)" in page
    for old in (here + "&niveau=error", "/admin/logs?appli=tprm&env=dev&vue=journal&erreurs=1"):
        errors = client.get(old).text
        assert "reference A1B2C3" in errors and "line 3" in errors and "slow" not in errors and "Application started" not in errors
    warnings = client.get(here + "&niveau=warning").text
    assert "slow" in warnings and "reference A1B2C3" not in warnings
    found = client.get(here + "&q=LINE+3").text  # the trace is searched too
    assert "reference A1B2C3" in found and "Application started" not in found and 'value="LINE 3"' in found
    assert "Aucune ligne." in client.get(here + "&q=nobody").text


@pytest.mark.exigence("EX-203")
def test_an_application_chosen_in_the_list_opens_on_its_last_environment(client: TestClient, settings: Settings):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    with Session(create_engine(settings.database_url)) as db:
        adresses.save(db, {"uat:tprm-platform": "https://uat.example/tprm"}, access.person(), datetime(2026, 11, 20))
        db.commit()
    client = TestClient(create_app(replace(settings, env="uat"), logs_reader=reader))  # le hub d'UAT lit l'UAT (07/12/2026)
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    page = client.get("/admin/logs?appli=tprm").text
    assert ASKED == [("https://uat.example/tprm", TOKEN)]
    assert '<option value="tprm" selected>' in page  # one environment per hub (07/12/2026): its own


@pytest.mark.exigence("EX-154")
def test_a_running_application_an_unread_one_and_the_link_of_each_environment(client: TestClient, settings: Settings):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    with Session(create_engine(settings.database_url)) as db:
        adresses.save(db, {"uat:tprm-platform": "https://uat.example/tprm"}, access.person(), datetime(2026, 11, 20))
        db.commit()
    client = TestClient(create_app(replace(settings, env="uat"), logs_reader=reader))  # le hub d'UAT lit l'UAT (07/12/2026)
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    page = client.get("/admin/logs?appli=tprm&env=uat").text
    assert ASKED == [("https://uat.example/tprm", TOKEN)] and "En marche" in page and "TPRM" in page and " - UAT" in page
    assert "Application started" in page
    assert "Rien de gardé" in client.get("/admin/logs?appli=tprm&env=uat&vue=demarrage").text
    snow = client.get("/admin/logs?appli=Snow&env=").text
    assert "Logs non lus" in snow and "pas de logs dans cette version de l&#39;application" in snow
    assert 'id="lu"' not in client.get("/admin/logs?appli=tprm&env=prod").text  # no link set: nothing to read


@pytest.mark.exigence("EX-154")
def test_the_logs_are_for_the_tech_admin_and_not_online(settings: Settings):
    reading = TestClient(create_app(replace(settings, tech_admins_raw=""), logs_reader=reader))
    assert reading.get("/admin/logs").status_code == 403
    online = TestClient(create_app(replace(settings, liens_en_ligne="a=https://x/a/"), logs_reader=reader))
    assert online.get("/admin/logs").status_code == 404 and "/admin/logs" not in online.get("/index.html").text


@pytest.mark.exigence("EX-155")
def test_the_hub_gives_its_own_logs_to_the_token_and_to_the_tech_admin_only(settings: Settings):
    tool = TestClient(create_app(replace(settings, tech_admins_raw="")))
    assert tool.get("/health/logs").status_code == 403
    assert tool.get("/health/logs", headers={"X-Monitoring-Token": "x" * 32}).status_code == 403
    found = tool.get("/health/logs", headers={"X-Monitoring-Token": TOKEN}).json()
    assert found["schema"] == 1 and found["running"] is True and TOKEN not in str(found)
    assert any("Application started" in line for line in found["journal"])
    assert TestClient(create_app(settings)).get("/health/logs").json()["running"] is True  # the tech admin, View as
    script = (Path(__file__).resolve().parents[1] / "deploy" / "docker" / "entrypoint.sh").read_text(encoding="utf-8")
    assert "exec python -m bnp_shared.rescue --port 8000 -- sh -c '$PREPARE" in script


def test_the_groups_and_the_lines_of_the_page():
    found = [
        flotte.Target("tprm", "dev", "TPRM", "http://a"),
        flotte.Target("tprm", "prod", "TPRM", "http://b"),
        flotte.Target("", "", "Snow", "http://c"),
    ]
    assert [(x.key, x.envs) for x in flotte.groups(found)] == [("tprm", (("dev", "Dev"), ("prod", "Prod"))), ("Snow", (("", ""),))]
    assert flotte.target_of(found, "tprm", "prod") == found[1] and flotte.target_of(found, "tprm", "uat") is None
    assert flotte.startup_lines(RemoteLogs("x")) == []


@pytest.mark.exigence("EX-181")
def test_the_version_the_last_start_and_the_settings_of_the_container(settings: Settings):
    answering = RemoteLogs(
        "http://vm:8801",
        True,
        ("INFO  [alembic.runtime.migration] Running upgrade 0024 -> 0025",),
        (),
        "",
        None,
        "",
        "2026-12-01T00:13:02",
        "0.454.0",
        "2026-11-30T19:00:41",
        (
            {"name": "AUTH_MODE", "set": True, "secret": False, "value": "sso"},
            {"name": "OIDC_CLIENT_SECRET", "set": True, "secret": True, "value": ""},
            {"name": "HUB_RELEASE", "set": False, "secret": False, "value": ""},
        ),
    )
    found = TestClient(create_app(settings, logs_reader=lambda url, token: answering))
    found.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    page = found.get("/admin/logs?appli=Snow&env=").text
    assert "0.454.0" in page and "30/11/2026 19:00" in page and "01/12/2026 00:13" in page
    assert "Un démarrage plus récent (le 01/12/2026 00:13) n&#39;est pas celui qui répond" in page
    page = found.get("/admin/logs?appli=Snow&env=&vue=reglages").text
    assert "AUTH_MODE" in page and "sso" in page and "Secret, réglé" in page and "Non réglée" in page
    assert flotte.tried_since(replace(answering, startup_at="2026-11-30T19:00:30")) is False  # its own start
    assert flotte.tried_since(replace(answering, startup_at="")) is False
    assert flotte.tried_since(replace(answering, running=False)) is False
    plain = TestClient(create_app(settings, logs_reader=reader))
    plain.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    assert "ne donne pas ses réglages" in plain.get("/admin/logs?appli=tprm&env=dev&vue=reglages").text  # an older socle says nothing


@pytest.mark.exigence("EX-181")
def test_the_hub_gives_its_version_its_start_and_its_settings(settings: Settings):
    found = TestClient(create_app(settings)).get("/health/logs", headers={"X-Monitoring-Token": TOKEN}).json()
    assert found["version"] and found["started_at"] and "startup_at" in found
    names = {x["name"]: x for x in found["variables"]}
    assert names["SECRET_KEY"]["secret"] is True and names["SECRET_KEY"]["value"] == ""
    assert "MONITORING_TOKEN" in names and TOKEN not in str(found)


def _avec_reglages(url: str, token: str) -> RemoteLogs:
    reglages = {
        "dev": (("AUTH_MODE", True, False, "choose"), ("SECRET_KEY", True, True, ""), ("HUB_RELEASE", False, False, "")),
        "prod": (("AUTH_MODE", True, False, "sso"), ("SECRET_KEY", True, True, ""), ("HUB_RELEASE", True, False, "1")),
    }["prod" if "prod" in url else "dev"]
    return RemoteLogs(url, True, (), (), variables=tuple({"name": n, "set": s, "secret": c, "value": v} for n, s, c, v in reglages))


@pytest.mark.exigence("EX-184")
def test_the_settings_of_the_environments_side_by_side_the_differences_first(settings: Settings):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    with Session(create_engine(settings.database_url)) as db:
        adresses.save(
            db,
            {"dev:tprm-platform": "https://dev.example/tprm", "prod:tprm-platform": "https://prod.example/tprm"},
            access.person(),
            datetime(2026, 12, 1),
        )
        db.commit()
    client = TestClient(create_app(settings, logs_reader=_avec_reglages))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    assert "/admin/logs/reglages?appli=tprm" in client.get("/admin/logs?appli=tprm&env=dev&vue=reglages").text
    page = client.get("/admin/logs/reglages?appli=tprm").text
    assert "Réglages de TPRM" in page and "2 écart(s)" in page and page.count("Diffère") == 2
    assert page.index("AUTH_MODE") < page.index("HUB_RELEASE") < page.index("SECRET_KEY")  # the differences first
    assert "sso" in page and "choose" in page and "Secret, réglé" in page and "Non réglée" in page
    rows = flotte.compared([_avec_reglages("https://dev.example/x", ""), RemoteLogs("https://uat.example/x", problem="old")])
    assert [x.differs for x in rows] == [False, False, False] and rows[0].cells[1] is None  # an environment not read
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert "2 differences" in client.get("/admin/logs/reglages?appli=tprm").text
    reading = TestClient(create_app(replace(settings, tech_admins_raw=""), logs_reader=_avec_reglages))
    assert reading.get("/admin/logs/reglages?appli=tprm").status_code == 403
    online = TestClient(create_app(replace(settings, liens_en_ligne="a=https://x/a/"), logs_reader=_avec_reglages))
    assert online.get("/admin/logs/reglages?appli=tprm").status_code == 404


@pytest.mark.exigence("EX-184")
def test_an_environment_without_settings_says_why(settings: Settings):
    """Bruno, 01/12/2026: « je récupère toujours pas les variables même après restart »: the page says whether the
    container answering is older than bnp-shared 0.29.0 or has no .env.example."""
    old = RemoteLogs("https://dev.example/x", True)
    new = RemoteLogs("https://dev.example/x", True, started_at="2026-12-01T10:00:00")
    assert "avant bnp-shared 0.29.0" in flotte.why_no_settings(old)
    assert ".env.example" in flotte.why_no_settings(new)
    assert flotte.why_no_settings(_avec_reglages("https://dev.example/x", "")) == ""
    assert flotte.why_no_settings(RemoteLogs("https://dev.example/x", problem="old")) == ""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    with Session(create_engine(settings.database_url)) as db:
        adresses.save(db, {"dev:tprm-platform": "https://dev.example/tprm"}, access.person(), datetime(2026, 12, 1))
        db.commit()
    client = TestClient(create_app(settings, logs_reader=lambda url, token: old))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    assert "la nouvelle version n&#39;y tourne pas encore" in client.get("/admin/logs/reglages?appli=tprm").text
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert "the new version does not run there yet" in client.get("/admin/logs/reglages?appli=tprm").text


NOISY = RemoteLogs(
    "http://vm:8801",
    True,
    (
        "INFO:     Started server process [7]",
        'INFO:     127.0.0.1:5001 - "GET /health HTTP/1.1" 200 OK',
        'INFO:     10.0.0.2:5002 - "GET /ia-hub/health/info HTTP/1.1" 200 OK',
        'INFO:     10.0.0.2:5003 - "GET /health/details HTTP/1.1" 200 OK',
        'INFO:     10.0.0.2:5004 - "POST /health/espace HTTP/1.1" 200 OK',
        'INFO:     10.0.0.2:5005 - "GET /saison.json HTTP/1.1" 304 Not Modified',
        'INFO:     10.0.0.2:5006 - "GET /assets/hub.css?v=1a2b3c4d HTTP/1.1" 200 OK',
        'INFO:     10.0.0.2:5007 - "GET /health/logs HTTP/1.1" 403 Forbidden',
        'INFO:     10.0.0.2:5008 - "GET /health HTTP/1.1" 503 Service Unavailable',
        'INFO:     10.0.0.2:5009 - "GET /portal HTTP/1.1" 200 OK',
        "ERROR:    Exception in ASGI application",
    ),
    ("20/11/2026 09:00:00 INFO app Application started",),
)


@pytest.mark.exigence("EX-292")
def test_the_output_of_the_start_hides_the_successful_calls_of_the_health_checks():
    shown, hidden = flotte.startup_view(NOISY)
    assert hidden == 6
    assert shown == [NOISY.startup[i] for i in (0, 7, 8, 9, 10)]
    assert flotte.startup_view(NOISY, everything=True) == (flotte.startup_lines(NOISY), 0)
    assert flotte.startup_view(RemoteLogs("x")) == ([], 0)


@pytest.mark.exigence("EX-292")
def test_the_page_says_how_many_lines_are_hidden_and_shows_them_on_demand(settings: Settings):
    found = TestClient(create_app(settings, logs_reader=lambda url, token: NOISY))
    found.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    here = "/admin/logs?appli=Snow&env=&vue=demarrage"
    page = found.get(here).text
    assert "Appels réussis des contrôles de santé et des fichiers statiques masqués : 6" in page
    assert "/health/details" not in page and "403 Forbidden" in page and "503 Service Unavailable" in page and "/portal" in page
    assert 'href="/admin/logs?appli=Snow&amp;env=&amp;vue=demarrage&amp;tout=1"' in page
    everything = found.get(here + "&tout=1").text
    assert "/health/details" in everything and "masqués" not in everything
    assert '<pre class="log-sortie">' in page  # one block, not a table of rows
    tabs = found.get("/admin/logs?appli=Snow&env=").text
    assert 'Sortie du démarrage <span class="count">5</span>' in tabs and 'Journal technique <span class="count">1</span>' in tabs
    found.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert "Successful calls of the health checks and of the static files hidden: 6" in found.get(here).text
