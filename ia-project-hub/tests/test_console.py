"""La console Tech admin (07/12/2026, Bruno : « le menu est illisible, interminable, sur un 13 pouces je n'arrive pas en
bas ») : un menu latéral du kit (.module-nav) rangé par familles sur chaque écran du tech admin, une entrée Tech admin
courte dans l'en-tête, des écrans regroupés (Monitoring et Logs en Applications, Demandes dans Planning)."""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from typing import List, Tuple

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from bnp_shared.auth import session_value
from ia_project_hub import access, jobs, langue
from ia_project_hub.models import Incident
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

JOUR = datetime(2026, 12, 7, 15)


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    return Settings(env="dev", database_url=url, secret_key="test", tech_admins_raw="TECH", data_dir=str(tmp_path), release_asked=True)


def navigateur(settings: Settings, login: str = "", jour: date = date(2026, 12, 7)) -> TestClient:
    client = TestClient(create_app(settings, advent_day=lambda: jour))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    if login:
        client.cookies.set(settings.session_cookie, session_value(settings, login), domain="testserver.local")
    return client


def console(page: str) -> List[Tuple[str, str]]:
    """Le menu latéral, dans l'ordre : (« groupe », intertitre) et (« lien », libellé sans son compteur)."""
    bloc = re.search(r'<nav class="module-nav"[^>]*>(.*?)</nav>', page, re.S)
    assert bloc, "pas de menu latéral"
    return [
        ("groupe", m[1]) if m[1] else ("lien", re.sub(r"<[^>]+>.*", "", m[2]).strip())
        for m in re.finditer(r'<div class="module-nav-group"[^>]*>([^<]+)</div>|<a [^>]*>(.*?)</a>', bloc[1])
    ]


def entete(page: str) -> List[str]:
    """Les libellés de l'entrée Tech admin de l'en-tête."""
    bloc = re.search(r"<details><summary[^>]*>Tech admin[^<]*(?:<span[^>]*>\d+</span>)?</summary>(.*?)</details>", page, re.S)
    assert bloc, "pas d'entrée Tech admin"
    return [re.sub(r"<[^>]+>.*", "", m).strip() for m in re.findall(r"<a [^>]*>(.*?)</a>", bloc[1])]


@pytest.mark.exigence("EX-283")
def test_chaque_ecran_du_tech_admin_a_le_menu_lateral_range_par_familles(settings: Settings):
    page = navigateur(settings).get("/admin/incidents").text
    assert '<div class="module">' in page and '<main class="module-body">' in page
    attendu = [
        ("lien", "Tableau de bord"),
        ("groupe", "Run"), ("lien", "Applications"), ("lien", "Incidents"), ("lien", "Modèles IA"),
        ("groupe", "Livraisons"), ("lien", "Release"),
        ("groupe", "Utilisateurs"), ("lien", "Droits d'accès"),
        ("groupe", "Pilotage"), ("lien", "Planning"), ("lien", "Avis du mois"),
        ("groupe", "Portail"), ("lien", "L'IA à la banque"), ("lien", "Thème de saison"), ("lien", "Calendrier de l'avent"),
        ("groupe", "Outils"), ("lien", "Jetons personnels"), ("lien", "Synchro des exigences"),
    ]  # fmt: skip
    assert console(page) == attendu
    assert re.search(r'<a href="/admin/incidents" class="active" aria-current="page">Incidents', page)


@pytest.mark.exigence("EX-283")
def test_le_calendrier_de_l_avent_n_est_dans_la_console_qu_en_novembre_et_decembre(settings: Settings):
    page = navigateur(settings, jour=date(2026, 10, 20)).get("/admin/saison").text
    assert ("lien", "Calendrier de l'avent") not in console(page)


@pytest.mark.exigence("EX-283")
def test_logs_et_demandes_sont_sous_applications_et_planning(settings: Settings):
    logs = navigateur(settings).get("/admin/logs").text
    assert re.search(r'<a href="/monitoring.html" class="active" aria-current="page">Applications', logs)
    demandes = navigateur(settings).get("/admin/demandes").text
    assert re.search(r'<a href="/admin/planning" class="active" aria-current="page">Planning', demandes)
    planning = navigateur(settings).get("/admin/planning").text
    assert 'href="/admin/demandes"' in planning and 'href="/admin/demandes"' in demandes  # les onglets
    assert '<h1 class="page-title">Applications</h1>' in navigateur(settings).get("/monitoring.html").text


@pytest.mark.exigence("EX-283")
def test_l_entree_de_l_en_tete_est_courte(settings: Settings):
    menu = entete(navigateur(settings).get("/admin").text)
    assert menu == ["Tableau de bord", "Run", "Livraisons", "Utilisateurs", "Pilotage", "Portail", "Outils"]


@pytest.mark.exigence("EX-283")
def test_les_compteurs_sont_dans_la_console_et_sur_l_entree(settings: Settings):
    with Session(create_engine(settings.database_url)) as db:
        db.add(Incident(key="govco", name="GovCo", env="prod", kind="appli", cause="injoignable", started_at=JOUR, seen_at=JOUR))
        db.commit()
    page = navigateur(settings).get("/admin").text
    nav = page.split('<nav class="module-nav"', 1)[1].split("</nav>", 1)[0]
    assert re.search(r'href="/admin/incidents"[^>]*>Incidents <span class="badge badge-danger">1</span>', nav)
    assert re.search(r"<summary[^>]*>Tech admin <span class=\"badge badge-danger\">1</span></summary>", page)


@pytest.mark.exigence("EX-283")
def test_les_autres_pages_et_les_autres_roles_n_ont_pas_la_console(settings: Settings):
    assert 'class="module-nav"' not in navigateur(settings).get("/projets/tprm.html").text
    with Session(create_engine(settings.database_url)) as db:
        access.declare(db, JOUR, "LEC", "Sophie Bernard", access.READER)
        db.commit()
    lecteur = navigateur(settings, "LEC").get("/passerelle").text
    assert 'class="module-nav"' not in lecteur and ">Tech admin<" not in lecteur


@pytest.mark.exigence("EX-283")
def test_en_ligne_la_console_ne_garde_que_ce_qui_s_y_lit(settings: Settings):
    en_ligne = TestClient(create_app(replace(settings, liens_en_ligne="govco=https://exemple.test/govco")))
    en_ligne.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    menu = console(en_ligne.get("/admin/saison").text)
    assert [x for k, x in menu if k == "groupe"] == ["Utilisateurs", "Portail"]
    assert ("lien", "Tableau de bord") not in menu
