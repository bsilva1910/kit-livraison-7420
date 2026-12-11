"""La neige à la demande (kit 0.19.0, porte 4 du calendrier de l'avent, 30/11/2026) : révélée à tous le 4 décembre
2026, le tech admin l'essaie avant, dans le hub comme ailleurs, par la marque <html data-neige-apercu> que l'application
pose au service pour lui seul."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from tests.tech import TECH, nommer_tech

from bnp_shared.auth import session_value
from ia_project_hub import avent, jobs, langue
from ia_project_hub.pages import snow_preview, snowed
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

MARQUE = "<html data-neige-apercu"


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path), auth_mode="choose")


def navigateur(settings: Settings, login: str) -> TestClient:
    client = TestClient(create_app(settings))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    client.cookies.set(settings.session_cookie, session_value(settings, login), domain="testserver.local")
    return client


def test_the_mark_goes_on_the_html_tag_only_when_asked():
    page = '<!doctype html>\n<html lang="fr"><head></head><body></body></html>'
    assert snow_preview(page, True) == '<!doctype html>\n<html data-neige-apercu lang="fr"><head></head><body></body></html>'
    assert snow_preview(page, False) == page


@pytest.mark.parametrize(
    "adresse",
    [
        "/index.html",
        "/admin/acces",
        "/portal",
        "/portal/meteo",
        "/adventcalendar",
        "/presentation/presentation.html",
        "/powerbi/mode-operatoire.html",
    ],
)
def test_the_tech_admin_has_the_mark_on_every_page(settings: Settings, adresse: str):
    page = navigateur(settings, TECH).get(adresse)
    assert page.status_code == 200 and page.text.count(MARQUE) == 1


@pytest.mark.parametrize("adresse", ["/index.html", "/portal", "/adventcalendar", "/presentation/presentation.html"])
def test_never_for_the_others(settings: Settings, adresse: str):
    for login in ("PO-TPRM", "READER"):
        page = navigateur(settings, login).get(adresse)
        assert page.status_code == 200 and "data-neige-apercu" not in page.text, login


SCRIPT = re.compile(r'<script src="[^"]*/(theme|neige)\.js\?v=[0-9a-f]{8}"></script>')
COMMUNES = [
    "/index.html",
    "/admin/acces",
    "/portal",
    "/portal/meteo",
    "/adventcalendar",
    "/une-page-absente.html",
    "/presentation/presentation.html",
    "/presentation/onboarding.html",
    "/presentation/donnees.html",
    "/presentation/strategie.html",
    "/powerbi/mode-operatoire.html",
]


@pytest.mark.exigence("EX-208")
@pytest.mark.parametrize("lang", ["fr", "en"])
def test_every_screen_loads_the_snow_once(settings: Settings, lang: str):
    client = navigateur(settings, TECH)
    client.cookies.set(langue.COOKIE, lang, domain="testserver.local")
    for adresse in COMMUNES:
        assert len(SCRIPT.findall(client.get(adresse).text)) == 1, adresse


@pytest.mark.exigence("EX-208")
def test_the_snow_of_a_copied_page_is_the_one_of_the_kit(settings: Settings):
    client = navigateur(settings, TECH)
    neige = client.get("/assets/neige.js").text
    assert neige.startswith("/* Snow on demand") and 'WORDS = ["neige", "snow"]' in neige
    assert neige in client.get("/assets/theme.js").text  # taken as it is by build.py
    assert client.get("/assets/neige-page.js").status_code == 200


@pytest.mark.exigence("EX-208")
def test_the_door_says_both_words():
    for lang in (langue.FR, langue.EN):
        etapes = " ".join(avent.DAYS[3]["etapes"][lang])
        assert "**neige**" in etapes and "**snow**" in etapes


def test_a_page_with_theme_js_is_left_alone():
    page = '<head><script src="../assets/theme.js?v=1"></script></head><body></body>'
    assert snowed(page, "", lambda name: "1") == page
    assert '<script src="/hub/assets/neige.js?v=1"></script>\n</body>' in snowed("<body></body>", "/hub", lambda name: "1")
