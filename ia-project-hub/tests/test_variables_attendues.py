"""Les variables d'une release en service comparées à ce qu'elle déclare (Bruno, 01/12/2026 : « il manque telle variable
ou cette variable-là n'est pas utile », un petit warning dans le statut de la release, à quoi sert la variable en
infobulle), et AUTH_MODE=choose normal hors production (« c'est pas un warning, c'est normal »)."""

from __future__ import annotations

import io
import zipfile
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from tests.test_releases import DEV, deposer, jeton, lu, settings  # noqa: F401 (settings : la fixture)

from bnp_shared.monitoring import Remote, RemoteLogs
from ia_project_hub import attendues, flotte, langue
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

EXEMPLE = """# Development workstation (fictive data). Copy to .env.
ENVIRONMENT=DEV
SECRET_KEY=change-me
AUTH_MODE=choose
# SSO of the bank: the three given when the application is registered.
# OIDC_ISSUER_URL=   (si AUTH_MODE=sso)
# OIDC_CLIENT_ID=   (si AUTH_MODE=sso)
# OIDC_CLIENT_SECRET=   (si AUTH_MODE=sso)
# Language model of the bank, off unless true.
LLM_ENABLED=false
# LLM_CIB_API_URL=   (machine, si LLM_ENABLED=true)
# LLM_CIB_MODELS_URL=   (machine, facultatif)
# Mail of the team, in the footer.
CONTACT_MAIL=team@example.invalid
"""


def var(name: str, value: str | None = None, secret: bool = False) -> dict:
    return {"name": name, "set": value is not None, "secret": secret, "value": "" if secret else (value or "")}


@pytest.mark.exigence("EX-192")
def test_ce_qui_manque_et_ce_qui_est_en_trop():
    declarees = attendues.declared(EXEMPLE)
    assert [x.name for x in declarees][:4] == ["ENVIRONMENT", "SECRET_KEY", "AUTH_MODE", "OIDC_ISSUER_URL"]
    oidc = next(x for x in declarees if x.name == "OIDC_CLIENT_ID")
    assert oidc.condition == ("AUTH_MODE", "sso") and "registered" in oidc.help  # le commentaire du groupe : l'infobulle
    assert next(x for x in declarees if x.name == "LLM_CIB_MODELS_URL").optional
    # en SSO sans ses variables, le modèle allumé sans son adresse, le secret pas réglé
    conteneur = [
        var("ENVIRONMENT", "DEV"),
        var("SECRET_KEY", None, secret=True),
        var("AUTH_MODE", "sso"),
        var("OIDC_ISSUER_URL", "https://idp"),
        var("OIDC_CLIENT_ID"),
        var("OIDC_CLIENT_SECRET", "x", secret=True),
        var("LLM_ENABLED", "true"),
        var("LLM_CIB_API_URL"),
        var("LLM_CIB_MODELS_URL"),  # facultative : jamais manquante
        var("CONTACT_MAIL"),
    ]
    verdict = attendues.compare(declarees, conteneur, new=["CONTACT_MAIL"])
    assert [(f.name, f.missing) for f in verdict.findings] == [
        ("SECRET_KEY", True),
        ("OIDC_CLIENT_ID", True),
        ("LLM_CIB_API_URL", True),
        ("CONTACT_MAIL", True),  # nouvelle dans cette version (VARIABLES-A-REPORTER.txt)
    ]
    # en View as, les variables du SSO sont inutiles ; le modèle éteint, la sienne aussi
    conteneur = [
        var("SECRET_KEY", "s", secret=True),
        var("AUTH_MODE", "choose"),
        var("OIDC_CLIENT_ID", "x"),
        var("LLM_ENABLED", "false"),
        var("LLM_CIB_API_URL", "https://llm"),
    ]
    verdict = attendues.compare(declarees, conteneur)
    assert [(f.name, f.missing, f.values) for f in verdict.findings] == [
        ("OIDC_CLIENT_ID", False, ("AUTH_MODE", "sso")),
        ("LLM_CIB_API_URL", False, ("LLM_ENABLED", "true")),
    ]
    assert attendues.compare(declarees, [var("SECRET_KEY", "s", secret=True), var("AUTH_MODE", "choose")]).findings == ()


def zip_avec_exemple(version: str = "0.79.0", variables: str = "") -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        fichiers = [
            ("tprm-platform/pyproject.toml", '[project]\nname = "tprm-platform"\nversion = "%s"\n' % version),
            ("tprm-platform/.env.example", EXEMPLE),
        ] + ([("VARIABLES-A-REPORTER.txt", variables)] if variables else [])
        for nom, texte in fichiers:
            archive.writestr(zipfile.ZipInfo(nom, date_time=(2026, 12, 1, 12, 0, 0)), texte)
    return data.getvalue()


@pytest.mark.exigence("EX-192")
def test_la_release_en_service_dit_ses_variables(settings: Settings, monkeypatch):  # noqa: F811
    monkeypatch.setitem(DEV, "version", "0.78.0")
    conteneur = {"variables": [var("SECRET_KEY", "s", secret=True), var("AUTH_MODE", "sso"), var("OIDC_ISSUER_URL")]}
    lus = []

    def logs(url: str, token: str) -> RemoteLogs:
        lus.append(url)
        return RemoteLogs(url, True, started_at="2026-12-01T12:00:00", version=DEV["version"], variables=conteneur["variables"])

    def navigateur(s: Settings) -> TestClient:
        client = TestClient(create_app(s, monitor=lu, logs_reader=logs))
        client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
        page = client.get("/index.html").text
        client.post("/view-as", data={"login": "TECH", "csrf": jeton(page)})
        return client

    reglee = replace(settings, monitoring_token="jeton-partage")
    client = navigateur(reglee)
    deposer(client, zip_avec_exemple())
    page = client.get("/projets/tprm-release.html").text
    client.post("/releases/tprm/1/dev", data={"csrf": jeton(page)})
    assert "Problème de variables" not in page and lus == []  # pas en service : rien n'est lu
    DEV["version"] = "0.79.0"
    page = client.get("/projets/tprm-release.html").text
    assert "En service" in page and "Problème de variables" in page
    assert 'title="SSO of the bank: the three given when the application is registered. (si AUTH_MODE=sso)">OIDC_ISSUER_URL' in page
    assert "demandée par AUTH_MODE=sso, pas réglée" in page and "Manquante" in page
    assert "Problème de variables" in client.get("/admin/releases").text  # et sur la page Release du menu
    conteneur["variables"] = [var("SECRET_KEY", "s", secret=True), var("AUTH_MODE", "choose")]
    page = client.get("/projets/tprm-release.html").text
    assert "Variables OK" in page and "Problème de variables" not in page
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert "Variables OK" in client.get("/projets/tprm-release.html").text
    assert "Variables OK" not in navigateur(settings).get("/projets/tprm-release.html").text  # sans jeton : rien


@pytest.mark.exigence("EX-193")
def test_view_as_est_normal_hors_production():
    def rapport(env: str, auth: str = "warning", autre: str = "ok") -> Remote:
        checks = [
            {"name": "Authentication", "status": auth, "detail": "View as: a person is picked in the list, no SSO (development only)"},
            {"name": "Database", "status": autre, "detail": ""},
        ]
        return Remote("App", "http://app", "warning", {"env": env, "status": "warning", "checks": checks}, "")

    lu_dev = flotte.view_as_allowed(rapport("dev"))
    assert lu_dev.status == "ok" and lu_dev.report and lu_dev.report["checks"][0]["status"] == "ok"
    assert flotte.troubles(flotte.line(lu_dev), lambda x: x) == []
    assert flotte.view_as_allowed(rapport("UAT", autre="warning")).status == "warning"  # un autre souci reste
    assert flotte.view_as_allowed(rapport("prod")).status == "warning"  # en production, le SSO est obligatoire
