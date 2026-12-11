"""Un hub ne lit que son environnement (07/12/2026, Bruno : « le dev regarde que la dev et la prod regarde que la
prod »), sauf Release et la synchro dev / prod. Conception :
docs/superpowers/specs/2026-12-07-separation-environnements-design.md."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import List

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from tests.tech import nommer_tech

from bnp_shared.monitoring import Remote, RemoteLogs
from ia_project_hub import flotte, jobs, langue, vitrine
from ia_project_hub.models import Address
from ia_project_hub.pages import Site
from ia_project_hub.settings import Settings
from ia_project_hub.site import SITE
from ia_project_hub.ui_web.app import create_app

TOKEN = "k" * 32
HEADERS = {"X-Monitoring-Token": TOKEN}
DEV, PROD = "https://tprm-dev.example/", "https://tprm-prod.example/"


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    nommer_tech(url)
    with Session(create_engine(url)) as db:
        for env, link in (("dev", DEV), ("prod", PROD)):
            db.add(Address(depot="tprm-platform", env=env, url=link, active=True, changed_by="x", changed_at=datetime(2026, 12, 7)))
        db.commit()
    return Settings(
        env="dev",
        database_url=url,
        secret_key="test",
        tech_admins_raw="TECH",
        data_dir=str(tmp_path),
        monitoring_token=TOKEN,
        monitoring="Snow=http://snow/web/",
    )


def en_production(monkeypatch) -> None:
    """Le hub de production, sans les verrous du démarrage (comme tests/test_meteo_portail.py)."""
    monkeypatch.setattr(Settings, "is_production", property(lambda self: True))


def client_of(settings: Settings, **kwargs) -> TestClient:
    found = TestClient(create_app(settings, **kwargs), follow_redirects=False)
    found.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    return found


def test_l_environnement_du_hub():
    assert Settings(env="dev").own_env == "dev"
    assert Settings(env="demo").own_env == "dev"
    assert Settings(env="uat").own_env == "uat"
    assert Settings(env="prod").own_env == "prod"


def test_les_cibles_d_un_seul_environnement():
    site = Site.read(SITE)
    addresses = {"tprm-platform": {"dev": DEV, "prod": PROD}}
    found = flotte.targets(site, addresses, [("Snow", "http://snow/web/")], only="prod")
    assert [(x.project, x.env, x.url) for x in found if x.project == "tprm"] == [("tprm", "prod", PROD)]
    assert not [x for x in found if x.env == "dev"]
    assert ("", "", "http://snow/web/") in [(x.project, x.env, x.url) for x in found]  # HUB_MONITORING : partout


@pytest.mark.exigence("EX-291")
def test_le_veilleur_du_hub_de_dev_ne_recoit_que_le_dev(settings: Settings):
    found = client_of(settings).get("/health/flotte", headers=HEADERS).json()["applis"]
    assert {x["env"] for x in found} == {"dev", ""}
    assert DEV in [x["url"] for x in found] and PROD not in [x["url"] for x in found]


@pytest.mark.exigence("EX-291")
def test_le_veilleur_du_hub_de_prod_ne_recoit_que_la_prod(settings: Settings, monkeypatch):
    en_production(monkeypatch)
    found = client_of(settings).get("/health/flotte", headers=HEADERS).json()["applis"]
    assert {x["env"] for x in found} == {"prod", ""}
    assert PROD in [x["url"] for x in found] and DEV not in [x["url"] for x in found]


@pytest.mark.exigence("EX-291")
def test_le_monitoring_du_hub_de_dev_ne_lit_pas_la_prod(settings: Settings):
    lus: List[str] = []

    def lire(name: str, url: str, token: str) -> Remote:
        lus.append(url)
        return Remote(name, url, "error", None, "unreachable")

    page = client_of(settings, monitor=lire).get("/monitoring.html").text
    assert DEV in lus and PROD not in lus
    assert "tprm-prod" not in page


@pytest.mark.exigence("EX-291")
def test_les_logs_du_hub_de_prod_ne_lisent_pas_le_dev(settings: Settings, monkeypatch):
    en_production(monkeypatch)
    lus: List[str] = []

    def lire(url: str, token: str) -> RemoteLogs:
        lus.append(url)
        return RemoteLogs(url=url, running=True, problem="unreachable")

    client = client_of(settings, logs_reader=lire)
    client.get("/admin/logs?appli=tprm&env=dev")
    assert DEV not in lus
    client.get("/admin/logs?appli=tprm&env=prod")
    assert PROD in lus


@pytest.mark.exigence("EX-291")
def test_la_meteo_du_portail_du_hub_de_dev_lit_le_dev(settings: Settings):
    lus: List[str] = []

    def lire(url: str, delai: float) -> str:
        lus.append(url)
        return vitrine.AVAILABLE

    page = client_of(settings, state_reader=lire, advent_day=lambda: date(2026, 12, 3)).get("/portal").text
    assert "Ouvrir TPRM" in page or "TPRM" in page  # la carte reste : le catalogue est celui de la production
    assert DEV in lus and PROD not in lus


@pytest.mark.exigence("EX-291")
def test_release_du_hub_de_prod_lit_encore_le_dev_et_la_prod(settings: Settings, monkeypatch):
    en_production(monkeypatch)
    lus: List[str] = []

    def lire(name: str, url: str, token: str) -> Remote:
        lus.append(url)
        return Remote(name, url, "error", None, "unreachable")

    client_of(settings, monitor=lire).get("/admin/releases")
    assert DEV in lus and PROD in lus


@pytest.mark.exigence("EX-291")
def test_le_resume_d_un_projet_sur_le_hub_de_dev_ne_lit_pas_la_prod(settings: Settings):
    lus: List[str] = []

    def lire(name: str, url: str, token: str) -> Remote:
        lus.append(url)
        return Remote(name, url, "error", None, "unreachable")

    client = client_of(settings, monitor=lire)
    client.get("/projets/tprm.html")
    client.get("/projets/tprm-architecture.html")
    assert DEV in lus and PROD not in lus
