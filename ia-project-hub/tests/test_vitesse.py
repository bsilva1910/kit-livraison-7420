"""Ce que l'audit de performance du 26/11/2026 a corrigé hors de la base (AUDIT_PERFORMANCE.md) : pages compressées,
fichiers de site/ décodés une fois, les applications lues en un seul lot par page, les dépôts de zip hors de la boucle
du serveur. Le nombre de requêtes à la base, lui, est gardé par tests/test_query_budget.py."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import List

import pytest
from fastapi.testclient import TestClient
from tests.tech import TECH, nommer_tech

from bnp_shared.monitoring import Remote
from ia_project_hub import flotte, jobs, langue, releases
from ia_project_hub import site as site_files
from ia_project_hub.access import AdminError
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

REPORT = {"schema": 1, "status": "ok", "version": "0.30.0", "env": "DEV", "connectors": [], "sources": []}


def lu(name: str, url: str, token: str) -> Remote:
    return Remote(name, url, "ok", REPORT, "")


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)  # le tech admin vient de TECH_ADMINS seul (30/11/2026)
    return Settings(
        tech_admins_raw=TECH,
        env="dev",
        database_url=url,
        secret_key="test",
        data_dir=str(tmp_path),
        release_asked=True,
        monitoring_token="k" * 32,
    )


def navigateur(settings: Settings) -> TestClient:
    client = TestClient(create_app(settings, monitor=lu))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    return client


def jeton(page: str) -> str:
    return page.split('name="csrf" value="', 1)[1].split('"', 1)[0]


@pytest.mark.exigence("EX-164")
def test_les_pages_partent_compressees(settings: Settings):
    client = navigateur(settings)
    lourde = client.get("/projets/tprm-exigences.html", headers={"Accept-Encoding": "gzip"})
    assert lourde.status_code == 200 and lourde.headers.get("content-encoding") == "gzip"
    assert "EX-001" in lourde.text  # le client de test la décompresse : la page est la même
    en_clair = client.get("/projets/tprm-exigences.html", headers={"Accept-Encoding": "identity"})
    assert "content-encoding" not in en_clair.headers and en_clair.text == lourde.text


@pytest.mark.exigence("EX-165")
def test_un_fichier_de_site_est_decode_une_fois_et_relu_quand_il_change(tmp_path: Path, monkeypatch):
    decodes: List[str] = []
    vrai = json.loads
    monkeypatch.setattr(site_files.json, "loads", lambda texte: decodes.append(texte) or vrai(texte))
    fichier = tmp_path / "exigences.json"
    assert site_files.decoded(fichier, {"rien": 1}) == {"rien": 1}  # absent : la valeur par défaut
    fichier.write_text('{"tprm": [1]}', encoding="utf-8")
    assert site_files.decoded(fichier) == {"tprm": [1]} and site_files.decoded(fichier) == {"tprm": [1]}
    assert len(decodes) == 1
    fichier.write_text('{"tprm": [1, 2]}', encoding="utf-8")  # build.py le réécrit
    os.utime(fichier, ns=(fichier.stat().st_atime_ns, fichier.stat().st_mtime_ns + 1_000_000))
    assert site_files.decoded(fichier) == {"tprm": [1, 2]} and len(decodes) == 2


@pytest.mark.exigence("EX-165")
def test_mes_exigences_a_valider_ne_decodent_pas_les_exigences_a_chaque_projet(settings: Settings, monkeypatch):
    client = navigateur(settings)
    assert client.get("/exigences/a-valider").status_code == 200  # la première ouverture lit le fichier
    decodes: List[int] = []
    vrai = json.loads
    monkeypatch.setattr(site_files.json, "loads", lambda texte: decodes.append(len(texte)) or vrai(texte))
    assert client.get("/exigences/a-valider").status_code == 200
    assert client.get("/exigences/tprm/EX-001").status_code == 200
    assert decodes == []


def regler(client: TestClient) -> None:
    page = client.get("/projets/tprm.html").text
    client.post(
        "/reglages/tprm",
        data={
            "csrf": jeton(page),
            "dev:tprm-platform": "https://tprm-dev.example",
            "uat:tprm-platform": "https://tprm-uat.example",
            "prod:tprm-platform": "https://tprm.example",
        },
    )


@pytest.mark.exigence("EX-166")
@pytest.mark.parametrize("page", ["/projets/tprm.html", "/projets/tprm-architecture.html", "/projets/tprm-release.html"])
def test_une_page_lit_les_applications_en_un_seul_lot(settings: Settings, monkeypatch, page: str):
    monkeypatch.setattr(Settings, "is_production", property(lambda self: True))  # le hub de prod lit la prod (07/12/2026)
    client = navigateur(settings)
    regler(client)
    lots: List[List[str]] = []
    vrai = flotte.read_all

    def compte(reglages, cibles, lecteur=lu):  # type: ignore[no-untyped-def]
        lots.append([x.url for x in cibles])
        return vrai(reglages, cibles, lecteur)

    monkeypatch.setattr(flotte, "read_all", compte)
    assert client.get(page).status_code == 200
    assert len(lots) == 1, lots
    assert lots[0].count("https://tprm.example") == 1  # la prod lue une fois (le Résumé la lisait deux fois)


@pytest.mark.exigence("EX-166")
def test_le_resume_dit_toujours_l_usage_de_la_prod_et_les_connecteurs(settings: Settings):
    client = navigateur(settings)
    regler(client)
    page = client.get("/projets/tprm.html").text
    assert "<!--hub:nb-connecteurs:" not in page and "<!--hub:usage-app:" not in page


@pytest.mark.exigence("EX-167")
@pytest.mark.parametrize("route", ["/releases/tprm/deposer", "/releases/deposer"])
def test_un_depot_de_zip_ne_bloque_pas_le_serveur(settings: Settings, monkeypatch, route: str):
    client = navigateur(settings)
    vu: List[bool] = []

    def drop(*args, **kwargs):  # type: ignore[no-untyped-def]
        try:
            asyncio.get_running_loop()
            vu.append(False)  # dans la boucle du serveur : toutes les pages attendraient
        except RuntimeError:
            vu.append(True)  # dans un thread
        raise AdminError("Essai.")

    monkeypatch.setattr(releases, "drop", drop)
    page = client.get("/projets/tprm-release.html").text
    reponse = client.post(route, data={"csrf": jeton(page)}, files={"zip": ("a.zip", b"PK", "application/zip")}, follow_redirects=False)
    assert reponse.status_code == 303 and vu == [True]


@pytest.mark.exigence("EX-167")
def test_l_api_de_cockpit_ne_bloque_pas_le_serveur(settings: Settings, monkeypatch):
    from test_jetons import creer, envoyer

    token = creer(navigateur(settings))
    vu: List[bool] = []

    def drop(*args, **kwargs):  # type: ignore[no-untyped-def]
        try:
            asyncio.get_running_loop()
            vu.append(False)
        except RuntimeError:
            vu.append(True)
        raise AdminError("Essai.")

    monkeypatch.setattr(releases, "drop", drop)
    reponse = envoyer(settings, token, ("a.zip", b"PK"))
    assert reponse.status_code == 200 and vu == [True]
