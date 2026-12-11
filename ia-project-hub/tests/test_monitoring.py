"""The Monitoring page (01/10/2026): every application of the projects (their links, 21/10/2026) and of HUB_MONITORING
with its state, read at its /health/details with the token shared by the applications of the server; for the tech
admin (Tech admin menu, workshop of 21/10/2026), not online."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import List

import pytest
from fastapi.testclient import TestClient

from bnp_shared.monitoring import Remote
from ia_project_hub import flotte, jobs, langue
from ia_project_hub.pages import Site
from ia_project_hub.settings import Settings, load_settings
from ia_project_hub.site import SITE
from ia_project_hub.ui_web.app import create_app

TOKEN = "k" * 32
REPORT = {
    "schema": 1,
    "status": "warning",
    "version": "21",
    "shared": "0.6.0",
    "env": "DEV",
    "at": "2026-10-01T09:30:00",
    "connectors": [{"status": "ok"}, {"status": "error"}],
    "sources": [{"status": "ok"}, {"status": "warning"}],
}


def fake(name: str, url: str, token: str) -> Remote:
    assert token == TOKEN
    if name == "Snow":
        return Remote(name, url, "warning", REPORT, "")
    if name == "Old":
        return Remote(name, url, "unknown", None, "no monitoring in this version of the application")
    return Remote(name, url, "error", None, "not reachable: timed out")


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0  # who is looking is read in the database (20/10/2026)
    return Settings(
        env="dev",
        database_url=url,
        secret_key="test",
        tech_admins_raw="TECH",
        data_dir=str(tmp_path),
        monitoring_token=TOKEN,
        monitoring="Snow=http://snow/web/, Old=http://old,Gone=http://gone,broken",
    )


def test_the_applications_are_read_from_the_setting_in_its_order():
    read = load_settings({"HUB_MONITORING": " A=http://a/ , B=http://b,broken"}, env_file=Path("/nowhere"))
    assert read.monitored == [("A", "http://a/"), ("B", "http://b")]
    assert load_settings({}, env_file=Path("/nowhere")).monitored == []


@pytest.mark.exigence("EX-019")
def test_each_application_with_its_state_or_why_it_has_none(settings: Settings):
    lines: List[flotte.Line] = flotte.read(settings, fake)
    assert [x.remote.name for x in lines] == ["Snow", "Old", "Gone"]
    snow = lines[0]
    assert (snow.version, snow.shared, snow.connectors, snow.failing, snow.sources, snow.late) == ("21", "0.6.0", 2, 1, 2, 1)
    assert flotte.overall(lines) == "error" and flotte.overall(lines[:2]) == "warning" and flotte.overall([]) == "ok"
    assert flotte.read(replace(settings, monitoring=""), fake) == []


@pytest.mark.exigence("EX-019")
def test_the_page_is_for_the_tech_admin_in_both_languages(settings: Settings):
    client = TestClient(create_app(settings, monitor=fake))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    page = client.get("/monitoring.html").text
    assert '<a href="http://snow/web/monitoring">Snow</a>' in page and "1 à surveiller" in page and "1 en retard" in page
    assert "01/10/2026 09:30" in page and "Pas de monitoring" in page and "not reachable: timed out" in page
    assert '<span class="badge badge-danger">Erreur</span>' in page and TOKEN not in page
    assert '<a href="/monitoring.html" class="active" aria-current="page">Applications</a>' in page  # in the console
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert "1 to watch" in client.get("/monitoring.html").text
    reader = TestClient(create_app(replace(settings, tech_admins_raw=""), monitor=fake))
    assert reader.get("/monitoring.html").status_code == 403


@pytest.mark.exigence("EX-019")
def test_every_project_comes_by_itself_with_its_links(settings: Settings):
    """Bruno, 21/10/2026: « dans l'onglet monitoring je n'ai aucun projet » : each deliverable of each project, at its
    link, or at the address of the workstation for Dev; never a prototype (Bruno, 28/10/2026)."""
    site = Site.read(SITE)
    found = flotte.targets(
        site,
        {"tprm-platform": {"prod": "https://tprm.example/", "dev": "http://vm:8797"}},
        [("Snow", "http://snow/web/"), ("Twice", "https://tprm.example")],
    )
    tprm = [(x.env, x.url) for x in found if x.project == "tprm"]
    assert tprm == [("dev", "http://vm:8797"), ("prod", "https://tprm.example/")]
    assert found[-1] == flotte.Target("", "", "Snow", "http://snow/web/")  # HUB_MONITORING, an address read once
    assert {x.project for x in found} >= {"tprm", "e2e", "snow"}
    lines = flotte.read(settings, fake, site, {})
    assert lines[0].project == "tprm" and lines[0].where == "Dev"
    assert flotte.of_project(settings, site, {}, "tprm", ("prod",), fake, set_only=True) == {}


@pytest.mark.exigence("EX-047")
def test_online_there_is_no_monitoring(settings: Settings):
    online = TestClient(create_app(replace(settings, liens_en_ligne="a=https://x/a/")))
    assert online.get("/monitoring.html").status_code == 404
    assert "monitoring.html" not in online.get("/index.html").text


def test_why_an_application_gave_no_report_is_said_in_the_language_of_the_page():
    """read_remote of bnp-shared says it in English with its technical cause; the page says it in words (21/10/2026)."""
    fr, en = (lambda x: langue.t(langue.FR, x)), (lambda x: langue.t(langue.EN, x))
    assert flotte.said("not reachable: <urlopen error [Errno 61] Connection refused>", fr) == "injoignable"
    assert flotte.said("not reachable: timed out", en) == "unreachable"
    assert flotte.said("no monitoring in this version of the application", fr).startswith("pas de monitoring")
    assert flotte.said("answered 403: the monitoring token is not the same", fr) == "jeton de monitoring différent"
    assert flotte.said("answered 500", en) == "answered 500"
    assert flotte.said("the answer is not a monitoring report of schema 1", fr) == "réponse illisible"
    assert flotte.said("something new", fr) == "something new"
    assert (flotte.state("warning", fr), flotte.state("error", en), flotte.state("odd", fr)) == ("Attention", "Error", "odd")


CARD = {
    "schema": 1,
    "kind": "info",
    "status": "ok",
    "version": "0.92.0",
    "shared": "0.16.0",
    "env": "prod",
    "at": "2026-10-28T10:00:00",
    "auth": "sso",
    "sso": True,
    "started_at": "2026-10-27T08:15:00",
    "libraries": {"python": "3.13.1", "fastapi": "0.115.0", "bnp_ui": "0.12.0", "bnp_shared": "0.16.0", "uvicorn": "0.32.0"},
}


def with_card(name: str, url: str, token: str) -> Remote:
    """GovCo answers only its card: the token of its server is not the hub's."""
    if name == "GovCo":
        return Remote(name, url, "ok", CARD, "", detailed=False, note="answered 403: the monitoring token is not the same")
    return fake(name, url, token)


@pytest.mark.exigence("EX-107")
def test_the_card_of_every_application_on_the_page_even_without_the_details(settings: Settings):
    client = TestClient(create_app(replace(settings, monitoring="GovCo=https://govco/,Snow=http://snow/web/"), monitor=with_card))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    page = client.get("/monitoring.html").text
    assert '<span class="badge badge-info">SSO</span>' in page and "bnp-shared 0.16.0" in page and "bnp-ui 0.12.0" in page
    assert "python 3.13.1" in page and "2 de plus" in page and "fastapi 0.115.0" in page and "27/10/2026 08:15" in page
    assert "Détails non lus : jeton de monitoring différent" in page and "0.92.0" in page
    line = flotte.line(with_card("GovCo", "https://govco/", TOKEN))
    assert (line.detailed, line.sso, line.libraries[:3]) == (
        False,
        True,
        (("bnp_shared", "0.16.0"), ("bnp_ui", "0.12.0"), ("python", "3.13.1")),
    )
    assert not flotte.line(Remote("X", "http://x", "error", None, "not reachable")).detailed
    assert flotte.said("no token given, and no /health/info", lambda x: x) == "pas de jeton de monitoring"


@pytest.mark.exigence("EX-107")
def test_the_hub_serves_its_card_to_anyone_and_its_details_with_the_token(settings: Settings):
    sso = replace(settings, auth_mode="sso", sso_issuer_url="https://idp/", sso_client_id="hub", sso_client_secret="s" * 20)
    client = TestClient(create_app(sso), follow_redirects=False)
    card = client.get("/health/info").json()  # nobody signed in, and no SSO in the way
    assert (card["kind"], card["app"], card["sso"], card["auth"], card["status"]) == ("info", "ia_project_hub", True, "sso", "ok")
    assert card["libraries"]["bnp_shared"] == card["shared"] and "checks" not in card and TOKEN not in str(card)
    assert client.get("/health/details").status_code == 403  # never sent to the SSO
    details = client.get("/health/details", headers={"X-Monitoring-Token": TOKEN}).json()
    assert details["kind"] == "details" and {c["name"] for c in details["checks"]} >= {"Database", "Language model"}
    choose = TestClient(create_app(settings))  # a workstation opens as the first tech admin
    assert choose.get("/health/details").json()["kind"] == "details"
    assert TestClient(create_app(replace(settings, tech_admins_raw=""))).get("/health/details").status_code == 403


def with_models(name: str, url: str, token: str) -> Remote:
    """The line Language model of each application, as each one writes it (30/10/2026)."""
    line = {
        "Hub": ("ok", "LLM_ENABLED on, cto-office 1.2.0, settings present, not called here"),
        "GovCo": ("ok", "LLM_ENABLED off, not called here"),
        "TPRM": ("warning", "This machine has the stand-in of cto-office: the model of the bank is only reachable from the bank."),
    }.get(name)
    checks = [{"name": "Database", "status": "ok", "detail": "reachable"}]
    if line:
        checks.append({"name": "Language model", "status": line[0], "detail": line[1]})
    return Remote(name, url, "ok", dict(REPORT, checks=checks), "")


@pytest.mark.exigence("EX-125")
def test_whether_the_language_model_of_each_application_is_on(settings: Settings):
    """Bruno, 30/10/2026: « il faudrait voir dans le monitoring si llm enabled »."""
    lines = {
        x.remote.name: x
        for x in flotte.read(replace(settings, monitoring="Hub=http://h,GovCo=http://g,TPRM=http://t,Snow=http://s"), with_models)
    }
    assert [(n, lines[n].model) for n in ("Hub", "GovCo", "TPRM", "Snow")] == [
        ("Hub", "ok"),
        ("GovCo", flotte.OFF),
        ("TPRM", "warning"),
        ("Snow", ""),
    ]
    assert (
        flotte.model_of({"checks": [{"name": "Language model", "status": "ok", "detail": "not used (LLM_ENABLED): no check"}]})[0]
        == flotte.OFF
    )
    assert flotte.model_of({}) == ("", "") and flotte.model_of({"checks": "odd"}) == ("", "")
    client = TestClient(
        create_app(replace(settings, monitoring="Hub=http://h,GovCo=http://g,TPRM=http://t,Snow=http://s"), monitor=with_models)
    )
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    page = client.get("/monitoring.html").text
    assert "<th>Modèle IA</th>" in page and ">Allumé</span>" in page and ">Éteint</span>" in page
    assert '<span class="badge badge-warning" title="This machine has the stand-in' in page and ">Pas prêt</span>" in page
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    page = client.get("/monitoring.html").text
    assert "<th>AI model</th>" in page and ">On</span>" in page and ">Off</span>" in page and ">Not ready</span>" in page


@pytest.mark.exigence("EX-183")
def test_the_errors_of_the_day_and_when_the_image_was_built(settings: Settings):
    def with_errors(name: str, url: str, token: str) -> Remote:
        if name == "Snow":
            return Remote(
                name,
                url,
                "warning",
                dict(
                    REPORT,
                    started_at="2026-11-30T19:00:00",
                    built_at="2026-11-30T18:55:12+01:00",
                    errors_24h=3,
                    last_error={"at": "2026-12-01T00:06:00", "text": "app loading - reference A1B2C3"},
                ),
                "",
            )
        if name == "Old":
            return Remote(name, url, "ok", dict(REPORT, errors_24h=0), "")
        return Remote(name, url, "ok", REPORT, "")  # an older socle: says nothing

    client = TestClient(
        create_app(replace(settings, monitoring="Snow=http://snow/web/,Old=http://old,Gone=http://gone"), monitor=with_errors)
    )
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    page = client.get("/monitoring.html").text
    assert "Image du 30/11/2026 18:55" in page and "Erreurs 24 h" in page
    assert 'erreurs=1#lu" title="01/12/2026 00:06 : app loading - reference A1B2C3">3</a>' in page
    assert '<span class="badge badge-success">0</span>' in page and page.count("non dit") >= 1
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert "Errors 24 h" in client.get("/monitoring.html").text and "Image of 30/11/2026 18:55" in client.get("/monitoring.html").text


@pytest.mark.exigence("EX-183")
def test_the_hub_says_when_its_image_was_built():
    dockerfile = (Path(__file__).resolve().parents[1] / "Dockerfile").read_text(encoding="utf-8")
    assert "date -Iseconds > /app/built-at" in dockerfile


DETAILED = {
    **REPORT,
    "status": "error",
    "checks": [{"name": "Database", "status": "error", "detail": "connection refused"}, {"name": "Sign-in", "status": "ok", "detail": ""}],
    "connectors": [{"connector": "ServiceNow", "target": "incidents", "status": "error", "message": "timeout", "reference": "R1"}],
    "sources": [{"name": "PWise", "status": "warning", "last": "2026-11-30T08:00:00", "late_hours": 5}],
    "errors_24h": 2,
    "last_error": {"at": "2026-12-01T09:12:00", "text": "boom"},
}


@pytest.mark.exigence("EX-188")
def test_a_state_not_ok_opens_its_detail_and_the_page_filters_one_environment(settings: Settings):
    """Bruno, 01/12/2026: « un filtre DEV/PROD, que le lien logs soit mieux séparé, le lien vers les variables d'env, et
    qd le statut n'est pas ok cliquer sur le badge pour avoir le détail du problème »."""
    fr = lambda x: langue.t(langue.FR, x)  # noqa: E731
    said = flotte.troubles(flotte.line(Remote("A", "http://a", "error", DETAILED, "")), fr)
    assert [x.what for x in said] == ["Database", "ServiceNow → incidents", "PWise", "Dernière erreur"]
    assert "connection refused" in said[0].detail and "timeout R1" in said[1].detail and "5 h de retard" in said[2].detail
    assert "boom" in said[3].detail
    assert (
        flotte.troubles(flotte.line(Remote("B", "http://b", "ok", {**REPORT, "status": "ok", "connectors": [], "sources": []}, "")), fr)
        == []
    )
    gone = flotte.troubles(flotte.line(fake("Gone", "http://gone", TOKEN)), fr)
    assert gone[0].detail.startswith("injoignable")
    found = [
        flotte.Target("p", "dev", "P", "http://p-dev"),
        flotte.Target("p", "prod", "P", "http://p"),
        flotte.Target("", "", "X", "http://x"),
    ]
    assert [x.url for x in flotte.by_env(found, "prod")] == ["http://p"] and len(flotte.by_env(found, "")) == 3

    client = TestClient(create_app(settings, monitor=fake))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    page = client.get("/monitoring.html").text
    assert 'data-dialog-open="detail-' in page and "injoignable (not reachable: timed out)" in page
    assert 'href="/admin/logs/reglages?appli=Snow"' in page and "Variables d&#39;environnement" in page
    assert '<a href="/monitoring.html" class="active" aria-current="true">Tous</a>' in page
    assert '<a href="/monitoring.html?env=prod" class="active"' in client.get("/monitoring.html?env=prod").text
    assert "Aucune application déclarée." in client.get("/monitoring.html?env=prod").text  # HUB_MONITORING: no environment
