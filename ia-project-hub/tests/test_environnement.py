"""Where the portal runs, seen at a glance (kit 0.12.0, Bruno 26/10/2026): from ENVIRONMENT, the tab title and icon, a
band above the header and a badge beside the avatar; in production, nothing but the green icon."""

from __future__ import annotations

import time
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ia_project_hub import jobs, langue, pages
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app


def _client(tmp_path: Path, monkeypatch, env: str) -> TestClient:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    client = TestClient(create_app(Settings(env=env, database_url=url, secret_key="test", data_dir=str(tmp_path), tech_admins_raw="TECH")))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    return client


@pytest.mark.exigence("EX-093")
@pytest.mark.parametrize(
    "env, label, icon", [("dev", "DEV", "favicon-dev.svg"), ("demo", "DEMO", "favicon-dev.svg"), ("uat", "UAT", "favicon-uat.svg")]
)
def test_outside_production_every_page_says_its_environment(tmp_path: Path, monkeypatch, env, label, icon):
    client = _client(tmp_path, monkeypatch, env)
    for path in ("/index.html", "/admin/acces"):  # a page written by build.py, a screen of the application
        page = client.get(path).text
        assert "<title>%s - IA Project Hub" % label in page
        assert "assets/%s?v=" % icon in page and "assets/favicon.svg?v=" not in page
        assert '<div class="env-banner env-%s"><strong>%s</strong>' % (env, label) in page
        assert '<span class="env-badge env-%s">%s</span>' % (env, label) in page
        assert page.index("env-banner") < page.index('class="appbar"') < page.index("env-badge")


@pytest.mark.exigence("EX-093")
def test_in_production_nothing_but_the_green_icon(tmp_path: Path, monkeypatch):
    page = _client(tmp_path, monkeypatch, "prod").get("/index.html").text
    assert "<title>IA Project Hub" in page and "assets/favicon.svg?v=" in page
    assert "env-banner" not in page and "env-badge" not in page


def test_a_page_copied_as_it_is_is_not_marked(tmp_path: Path, monkeypatch):
    page = _client(tmp_path, monkeypatch, "uat").get("/presentation/presentation.html").text
    assert "env-banner" not in page and "<title>UAT - " not in page


@pytest.mark.exigence("EX-093")
def test_the_band_names_the_environment_in_the_language_of_the_page(tmp_path: Path, monkeypatch):
    """Bruno, 26/10/2026: no more « pas la production » in the band (« on est pas débiles »)."""
    client = _client(tmp_path, monkeypatch, "uat")
    page = client.get("/index.html").text
    assert "Environnement de recette (UAT)</" in page and "pas la production" not in page
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    page = client.get("/index.html").text
    assert "Acceptance environment (UAT)</" in page and "not the production" not in page
    assert all("production" not in langue.t(langue.EN, sentence) for sentence in pages.BANNERS.values())


@pytest.mark.exigence("EX-104")
def test_the_compose_leaves_environment_to_the_settings_file():
    """26/10/2026: « avec la variable d'env PROD, l'icône est toujours bleue et le bandeau s'affiche » : the compose
    forced ENVIRONMENT=DEV, which wins over its env_file."""
    compose = (Path(__file__).resolve().parents[1] / "docker-compose.yaml").read_text(encoding="utf-8")
    services = [line for line in compose.splitlines() if not line.lstrip().startswith("#")]
    assert "    env_file: .env-dev" in services
    assert not any("ENVIRONMENT=" in line or line.strip() == "environment:" for line in services)


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.exigence("EX-113")
@pytest.mark.parametrize(
    "image",
    [
        "Dockerfile",
        # l'image de la démonstration du NAS n'est pas livrée (docker/ hors de la livraison) : la CI de la banque ne l'a pas
        pytest.param(
            "docker/demo/Dockerfile",
            marks=pytest.mark.skipif(not (ROOT / "docker/demo/Dockerfile").is_file(), reason="docker/demo/ n'est pas livré"),
        ),
    ],
)
def test_the_image_tells_the_time_of_paris_summer_and_winter(image: str, monkeypatch):
    """Bruno, 29/10/2026: a zip dropped at 17:56 was shown at 16:56, the container ran in UTC. The rule of Paris is
    written in the image, read without any file of time zones."""
    rule = next(
        word.split("=", 1)[1]
        for line in (ROOT / image).read_text(encoding="utf-8").splitlines()
        for word in line.split()
        if word.startswith("TZ=")
    )

    def paris(utc: str) -> str:
        return datetime.fromtimestamp(datetime.fromisoformat(utc).replace(tzinfo=UTC).timestamp()).strftime("%H:%M")

    monkeypatch.setenv("TZ", rule)
    time.tzset()
    try:  # winter, summer, and the change of the last Sunday of March
        assert [paris(x) for x in ("2026-10-29T16:56:00", "2026-07-01T10:00:00", "2026-03-29T00:59:00", "2026-03-29T01:00:00")] == [
            "17:56",
            "12:00",
            "01:59",
            "03:00",
        ]
    finally:
        monkeypatch.undo()
        time.tzset()
