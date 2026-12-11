"""Le thème de saison (kit 0.13.0, seize saisons depuis la 0.15.0, 30/10/2026, Bruno : « on pourrait assigner le
thème dans les settings d'IA Hub pour définir le thème associé à seasonal pour tout le monde ») : chacun choisit Saison
dans le menu du compte, le tech admin règle la saison qu'il montre, et /saison.json la donne au portail et à chaque
application."""

from __future__ import annotations

import html
import re
from datetime import date
from pathlib import Path

import bnp_ui.season
import pytest
from fastapi.testclient import TestClient
from tests.tech import TECH, nommer_tech

from bnp_shared.auth import session_value
from ia_project_hub import jobs, langue
from ia_project_hub.pages import seasoned
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["seed-demo"]) == 0  # TECH, PO-TPRM, PO-OPS, READER
    nommer_tech(url)  # le tech admin vient de TECH_ADMINS seul (30/11/2026)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path), auth_mode="choose")


def navigateur(settings: Settings, login: str = "") -> TestClient:
    client = TestClient(create_app(settings))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    if login:
        client.cookies.set(settings.session_cookie, session_value(settings, login), domain="testserver.local")
    return client


def jeton(page: str) -> str:
    return re.search(r'name="csrf" value="(\w+)"', page).group(1)


@pytest.mark.exigence("EX-130")
def test_the_tech_admin_sets_the_season_for_everybody(settings: Settings):
    anonyme = navigateur(settings)
    assert anonyme.get("/saison.json").json() == {"season": "auto"}  # nothing set: the calendar of the kit
    client = navigateur(settings, "TECH")
    page = client.get("/admin/saison")
    assert page.status_code == 200 and "Thème de saison" in page.text
    assert 'value="auto" checked' in page.text and 'href="/admin/saison"' in page.text  # in the Tech admin menu
    today = bnp_ui.season.BY_KEY[bnp_ui.season.of(date.today())].nom
    until = bnp_ui.season.until(date.today()).strftime("%d/%m")
    assert "aujourd'hui : %s, jusqu'au %s" % (today, until) in html.unescape(page.text)
    assert page.text.count('type="radio" name="saison"') == 18  # the calendar, the 16 seasons, none
    assert "Pâques (" in page.text and 'href="/?season=fete-musique"' in page.text  # in French, and the preview
    answer = client.post("/admin/saison", data={"csrf": jeton(page.text), "saison": "noel"}, follow_redirects=False)
    assert answer.status_code == 303 and answer.headers["location"].startswith("/admin/saison?message=")
    again = client.get(answer.headers["location"])
    assert 'value="noel" checked' in again.text and "Thème de saison enregistré." in again.text
    assert "Réglé le " in again.text and 'content="/saison.json" data-fresh>' in again.text  # read again at once
    assert "data-fresh" not in client.get("/admin/saison").text
    said = anonyme.get("/saison.json")  # open to anyone, from the pages of every application
    assert said.json() == {"season": "noel"} and said.headers["access-control-allow-origin"] == "*"
    client.post("/admin/saison", data={"csrf": jeton(page.text), "saison": "none"})
    assert anonyme.get("/saison.json").json() == {"season": "none"}


@pytest.mark.exigence("EX-130")
def test_only_the_tech_admin_sets_it_and_only_a_season_the_kit_knows(settings: Settings):
    for login in ("READER", "PO-TPRM"):
        client = navigateur(settings, login)
        assert client.get("/admin/saison").status_code == 403
        page = client.get("/")
        assert client.post("/admin/saison", data={"csrf": jeton(page.text), "saison": "halloween"}).status_code == 403
        assert 'href="/admin/saison"' not in page.text
    client = navigateur(settings, "TECH")
    page = client.get("/admin/saison")
    refused = client.post("/admin/saison", data={"csrf": jeton(page.text), "saison": "easter"})
    assert refused.status_code == 200 and "Thème de saison inconnu : easter" in refused.text
    assert client.post("/admin/saison", data={"csrf": "faux", "saison": "halloween"}).status_code == 403
    assert navigateur(settings).get("/saison.json").json() == {"season": "auto"}


@pytest.mark.exigence("EX-131")
def test_every_page_offers_seasonal_and_names_where_the_season_is_read(settings: Settings):
    client = navigateur(settings, "READER")
    page = client.get("/").text
    assert 'data-theme-value="seasonal">Saison</button>' in page
    meta = page.index('<meta name="bnp-ui-season-source" content="/saison.json">')
    assert meta < page.index("theme.js")  # named before theme.js, which reads it
    screen = navigateur(settings, "TECH").get("/admin/saison").text  # the screens of the application too
    assert screen.count('<meta name="bnp-ui-season-source" content="/saison.json">') == 1
    english = navigateur(settings, "READER")
    english.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert 'data-theme-value="seasonal">Seasonal</button>' in english.get("/").text


def test_a_page_without_theme_js_is_left_as_it_is():
    copied = "<!doctype html><title>Carousel</title><body>slides</body>"
    assert seasoned(copied, "/hub") == copied
    written = '<head><script src="assets/theme.js?v=1"></script></head>'
    assert seasoned(written, "/hub") == (
        '<head><meta name="bnp-ui-season-source" content="/hub/saison.json">\n<script src="assets/theme.js?v=1"></script></head>'
    )
