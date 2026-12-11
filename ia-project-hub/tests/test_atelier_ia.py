"""L'Atelier IA déclare au hub l'application que son PO y construit (10/12/2026) : une demande de nouveau projet, au
jeton de monitoring, vue de son PO et du tech admin seuls tant qu'elle n'est pas validée."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from ia_project_hub import agent, jobs, langue
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

TOKEN = "k" * 32
HEADERS = {"X-Monitoring-Token": TOKEN}
BODY = {
    "uid": "U10001",
    "nom_po": "Camille Martin",
    "nom": "Suivi des contrôles",
    "besoin": "Suivre les contrôles fournisseurs qui vivent dans un Excel partagé.",
    "personas": ["Contrôleur", "Manager"],
}


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    return Settings(env="dev", database_url=url, secret_key="test", tech_admins_raw="TECH", data_dir=str(tmp_path), monitoring_token=TOKEN)


@pytest.fixture()
def client(settings: Settings) -> TestClient:
    found = TestClient(create_app(settings), follow_redirects=False)
    found.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    return found


@pytest.mark.exigence("EX-304")
def test_the_atelier_declares_a_request_at_the_monitoring_token(client: TestClient, settings: Settings) -> None:
    assert client.post("/health/atelier", json=BODY).status_code == 403
    answer = client.post("/health/atelier", json=BODY, headers=HEADERS)
    assert answer.status_code == 200, answer.text
    assert answer.json() == {"cle": "suivi-des-controles", "etat": "demande", "adresse": "/cadrage/suivi-des-controles"}
    again = client.post("/health/atelier", json={**BODY, "besoin": "Le besoin précisé."}, headers=HEADERS).json()
    assert again["cle"] == "suivi-des-controles"
    with Session(create_engine(settings.database_url)) as db:
        rows = list(db.scalars(select(agent.NewProject)))
    assert len(rows) == 1 and rows[0].need == "Le besoin précisé." and rows[0].created_login == "U10001"
    assert "Atelier IA" in rows[0].conversation and rows[0].created_by == "Camille Martin"


@pytest.mark.exigence("EX-304")
def test_a_request_without_its_need_is_refused(client: TestClient) -> None:
    refused = client.post("/health/atelier", json={"uid": "U10001", "nom": "x"}, headers=HEADERS)
    assert refused.status_code == 400 and "besoin" in refused.json()["detail"]
    assert client.post("/health/atelier", content=b"not json", headers=HEADERS).status_code == 400
