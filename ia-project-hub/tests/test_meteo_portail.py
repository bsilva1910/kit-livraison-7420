"""La météo des applications sur le CTO Office Portal (porte 3 du calendrier de l'avent, 03/12/2026) : sur chaque carte,
Disponible, Perturbée ou Indisponible « depuis 10 h 20 », l'incident en cours et la prochaine maintenance ; en tête, une
ligne pour toutes. Lu sur /health/info, gardé une minute, délai court."""

from __future__ import annotations

import json
import socket
import threading
from dataclasses import replace
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Iterator, List

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from tests.tech import TECH, nommer_tech

from bnp_shared.monitoring import Remote
from ia_project_hub import jobs, langue, vitrine
from ia_project_hub.models import Incident, Maintenance
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app
from ia_project_hub.vitrine import read_state as lire_vraiment  # avant que conftest ne l'imite

REPONSES = {
    "/ok/health/info": (200, json.dumps({"schema": 1, "status": "ok"})),
    "/attention/health/info": (200, json.dumps({"schema": 1, "status": "warning"})),
    "/secours/health/info": (503, json.dumps({"status": "error", "rescue": True})),
    "/ancienne/health/info": (404, "Not found"),
    "/connexion/health/info": (200, "<html>Sign in</html>"),
    "/casse/health/info": (500, "boom"),
}


class Serveur(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/lente/health/info":
            threading.Event().wait(1.0)
        code, texte = REPONSES.get(self.path, (200, "{}"))
        corps = texte.encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def log_message(self, *args: object) -> None:
        pass


@pytest.fixture()
def adresse() -> Iterator[str]:
    serveur = ThreadingHTTPServer(("127.0.0.1", 0), Serveur)
    fil = threading.Thread(target=serveur.serve_forever, daemon=True)
    fil.start()
    yield "http://127.0.0.1:%d" % serveur.server_address[1]
    serveur.shutdown()


def port_ferme() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.mark.exigence("EX-180")
def test_l_etat_se_lit_sur_la_fiche_ouverte_de_chaque_application(adresse: str):
    assert lire_vraiment(adresse + "/ok") == vitrine.AVAILABLE
    assert lire_vraiment(adresse + "/attention") == vitrine.DISTURBED
    assert lire_vraiment(adresse + "/casse") == vitrine.DISTURBED
    assert lire_vraiment(adresse + "/secours") == vitrine.DOWN  # la page de secours : elle n'a pas démarré
    assert lire_vraiment(adresse + "/ancienne") == vitrine.AVAILABLE  # une version sans fiche répond quand même
    assert lire_vraiment(adresse + "/connexion") == vitrine.AVAILABLE
    assert lire_vraiment(adresse + "/lente", 0.2) == vitrine.UNKNOWN  # trop lente : on ne sait pas, la page continue
    assert lire_vraiment("http://127.0.0.1:%d" % port_ferme()) == vitrine.DOWN  # personne n'écoute
    assert lire_vraiment("ftp://x") == vitrine.UNKNOWN


@pytest.mark.exigence("EX-180")
def test_chaque_application_est_lue_au_plus_une_fois_par_minute_et_tombee_depuis_la_premiere_lecture():
    horloge, demandes = [0.0], []
    etats = {"https://a": vitrine.DOWN, "https://b": vitrine.AVAILABLE}
    jour = [datetime(2026, 12, 3, 10, 20)]

    def lire(url: str, delai: float) -> str:
        demandes.append((url, delai))
        return etats[url]

    lu = vitrine.States(lire, clock=lambda: horloge[0], now=lambda: jour[0])
    urls = {"a": "https://a", "b": "https://b"}
    premier = lu.of(urls)
    assert premier["a"] == vitrine.Reading(vitrine.DOWN, datetime(2026, 12, 3, 10, 20)) and premier["b"].since is None
    assert all(delai == vitrine.STATE_TIMEOUT for _, delai in demandes)
    horloge[0], jour[0] = 30.0, datetime(2026, 12, 3, 10, 21)
    lu.of(urls)
    assert len(demandes) == 2  # gardé une minute
    horloge[0], jour[0] = 61.0, datetime(2026, 12, 3, 10, 22)
    assert lu.of(urls)["a"].since == datetime(2026, 12, 3, 10, 20) and len(demandes) == 4  # toujours tombée depuis 10 h 20
    etats["https://a"] = vitrine.AVAILABLE
    horloge[0] = 122.0
    assert lu.of(urls)["a"] == vitrine.Reading(vitrine.AVAILABLE)


@pytest.mark.exigence("EX-180")
def test_incident_et_maintenance_sur_la_carte_concernee():
    maintenant = datetime(2026, 12, 3, 9, 0)
    applis: List[vitrine.App] = [{"cle": k} for k in ("hub", "tprm", "govco", "hc", "snow")]
    lus = {
        "hub": vitrine.Reading(vitrine.AVAILABLE, ms=42),
        "tprm": vitrine.Reading(vitrine.AVAILABLE),
        "govco": vitrine.Reading(vitrine.UNKNOWN),
        "hc": vitrine.Reading(vitrine.AVAILABLE),
        "snow": vitrine.Reading(vitrine.DOWN, datetime(2026, 12, 3, 8, 50)),
    }
    debut = datetime(2026, 12, 3, 7, 30)
    ouverts = [
        SimpleNamespace(key="tprm:prod", kind="appli", cause="lente", started_at=debut),
        SimpleNamespace(key="govco:prod", kind="appli", cause="injoignable", started_at=debut),
        SimpleNamespace(key="hc:dev", kind="appli", cause="injoignable", started_at=debut),  # pas la production
    ]
    fenetres = [
        SimpleNamespace(key="hc", env="prod", starts_at=datetime(2026, 12, 12, 18), ends_at=datetime(2026, 12, 12, 20)),
        SimpleNamespace(key="tprm", env="uat", starts_at=maintenant, ends_at=maintenant + timedelta(hours=1)),  # pas la prod
        SimpleNamespace(key="*", env="", starts_at=datetime(2026, 12, 3, 8), ends_at=datetime(2026, 12, 3, 10)),
    ]
    compte = vitrine.weather(applis, lus, ouverts, fenetres, maintenant)
    meteo = {str(a["cle"]): a["meteo"] for a in applis}
    assert meteo["hub"]["etat"] == vitrine.AVAILABLE and meteo["hub"]["ms"] == 42  # lu comme les autres
    for injoignable in (vitrine.DOWN, vitrine.UNKNOWN):  # il ne se joint pas lui-même, mais il sert cette page
        seul: List[vitrine.App] = [{"cle": "hub"}]
        assert vitrine.weather(seul, {"hub": vitrine.Reading(injoignable)}, [], [], maintenant)[vitrine.AVAILABLE] == 1
    assert meteo["tprm"]["etat"] == vitrine.DISTURBED and meteo["tprm"]["incident"]  # répond, mais un incident est ouvert
    assert meteo["govco"]["etat"] == vitrine.DOWN and meteo["govco"]["depuis"] == debut  # l'incident dit depuis quand
    assert meteo["hc"]["etat"] == vitrine.AVAILABLE and not meteo["hc"]["incident"]
    assert meteo["snow"]["depuis"] == datetime(2026, 12, 3, 8, 50)
    assert meteo["hub"]["maintenance_en_cours"] and meteo["hc"]["maintenance"] is fenetres[2]  # la plus proche d'abord
    assert compte == {vitrine.AVAILABLE: 2, vitrine.LIGHT: 0, vitrine.DISTURBED: 1, vitrine.DOWN: 2, vitrine.UNKNOWN: 0}
    assert vitrine.hour(datetime(2026, 12, 3, 10, 20), False) == "10 h 20" and vitrine.hour(datetime(2026, 12, 3, 18), False) == "18 h"
    assert vitrine.hour(datetime(2026, 12, 3, 18), True) == "18:00" and vitrine.day_month(datetime(2026, 12, 1), False) == "1er décembre"
    assert vitrine.day_month(datetime(2026, 12, 12), True) == "12 December"


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path))


def regler(client: TestClient, projet: str, depot: str, prod: str) -> None:
    page = client.get("/projets/%s.html" % projet).text
    jeton = page.split('name="csrf" value="', 1)[1].split('"', 1)[0]
    form = {"csrf": jeton, "prod:%s" % depot: prod, "actifs": "1", "actif:prod:%s" % depot: "on"}
    assert client.post("/reglages/%s" % projet, data=form, follow_redirects=False).status_code == 303


def carte(page: str, nom: str) -> str:
    return page.split('">%s</a></h2>' % nom, 1)[1].split("</article>", 1)[0]


@pytest.mark.exigence("EX-180")
def test_le_portail_dit_l_etat_de_chaque_application_et_la_synthese(settings: Settings, monkeypatch):
    monkeypatch.setattr(Settings, "is_production", property(lambda self: True))  # le hub de prod lit la prod (07/12/2026)
    etats = {"https://hc.example/": vitrine.AVAILABLE, "https://govco.example/": vitrine.DOWN}
    demandes: list = []

    def lire(url: str, delai: float) -> str:
        demandes.append(url)
        return etats.get(url, vitrine.UNKNOWN)

    client = TestClient(create_app(settings, state_reader=lire, advent_day=lambda: date(2026, 12, 3)))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    regler(client, "hc", "hc-monitoring", "https://hc.example/")
    page = client.get("/portal").text
    assert "data-meteo-apercu" not in page  # le 3 décembre : pour tous, plus un aperçu
    assert "Toutes les applications sont disponibles" in page and 'data-meteo="disponible"' in carte(page, "HC Monitoring")
    regler(client, "govco", "govco", "https://govco.example/")
    now = datetime.now()
    with Session(create_engine(settings.database_url)) as db:
        db.add(
            Incident(
                key="govco:prod",
                name="GovCo",
                env="prod",
                kind="appli",
                cause="pas-demarre",
                started_at=now.replace(hour=0, minute=5),
                seen_at=now,
            )
        )
        debut = (now + timedelta(days=2)).replace(hour=18, minute=0, second=0, microsecond=0)
        db.add(
            Maintenance(
                key="hc", env="prod", starts_at=debut, ends_at=debut + timedelta(hours=2), reason="Montée de version", by="Tech", at=now
            )
        )
        db.commit()
    page = client.get("/portal").text
    assert "Une application indisponible" in page and "Les autres sont disponibles" in page
    govco, hc = carte(page, "GovCo"), carte(page, "HC Monitoring")
    assert 'data-meteo="indisponible"' in govco and "depuis 0 h 05" in govco and "nous y travaillons" in govco
    assert "Maintenance prévue le %s de 18 h à 20 h" % vitrine.day_month(debut, False) in hc and "Montée de version" not in hc
    assert "SSO" not in hc and "bnp-shared" not in page  # rien de technique
    client.get("/portal")
    assert demandes.count("https://hc.example/") == 1  # lue une fois, puis gardée une minute, quel que soit le visiteur
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    anglais = client.get("/portal").text
    assert "One application down" in anglais and "since 0:05" in anglais and "from 18:00 to 20:00" in anglais


def en_production(monkeypatch) -> None:
    """Le hub de production (ENVIRONMENT=PROD), sans les verrous du démarrage : la seule différence que lit le portail ;
    la météo pas encore ouverte (sa date d'ouverture repoussée, quel que soit le jour où tournent les tests)."""
    monkeypatch.setattr(Settings, "is_production", property(lambda self: True))
    monkeypatch.setattr(vitrine, "WEATHER_FROM", date(2999, 1, 1))


@pytest.mark.exigence("EX-180")
def test_en_production_seul_le_tech_admin_voit_la_meteo_en_apercu(settings: Settings, monkeypatch):
    demandes: list = []

    def lire(url: str, delai: float) -> str:
        demandes.append(url)
        return vitrine.AVAILABLE

    tech = TestClient(create_app(settings, state_reader=lire))
    tech.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    regler(tech, "hc", "hc-monitoring", "https://hc.example/")
    en_production(monkeypatch)
    tech = TestClient(create_app(settings, state_reader=lire))
    tech.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    lecteur = TestClient(
        create_app(
            Settings(env="dev", database_url=settings.database_url, secret_key="test", data_dir=settings.data_dir),
            state_reader=lire,
        )
    )
    lecteur.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    page = lecteur.get("/portal").text
    assert "Ouvrir HC Monitoring" in page and "data-meteo" not in page and "Disponible" not in page
    assert "/portal/vue" not in page  # pas d'interrupteur pour lui
    assert demandes == []  # aucune application lue pour lui
    apercu = tech.get("/portal").text
    assert "Aperçu : caché aux utilisateurs en production" in apercu and 'data-meteo="disponible"' in apercu
    assert 'action="/portal/vue"' in apercu and 'value="" role="radio" aria-checked="true"' in apercu
    assert demandes == ["https://hc.example/"]
    tech.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert "Preview: hidden from users in production" in tech.get("/portal").text


@pytest.mark.exigence("EX-180")
def test_en_production_la_meteo_s_ouvre_a_tous_le_3_decembre_a_0_h(settings: Settings, monkeypatch):
    tech = TestClient(create_app(settings, state_reader=lambda url, delai: vitrine.AVAILABLE))
    regler(tech, "hc", "hc-monitoring", "https://hc.example/")
    monkeypatch.setattr(Settings, "is_production", property(lambda self: True))
    reglages = Settings(env="dev", database_url=settings.database_url, secret_key="test", data_dir=settings.data_dir)
    veille = TestClient(create_app(reglages, state_reader=lambda url, delai: vitrine.AVAILABLE, advent_day=lambda: date(2026, 12, 2)))
    assert veille.get("/portal/meteo").status_code == 404 and "data-meteo" not in veille.get("/portal").text
    jour = TestClient(create_app(reglages, state_reader=lambda url, delai: vitrine.AVAILABLE, advent_day=lambda: date(2026, 12, 3)))
    assert jour.get("/portal/meteo").status_code == 200 and 'data-meteo="disponible"' in jour.get("/portal").text
    assert date(2026, 12, 3) == vitrine.WEATHER_FROM


@pytest.mark.exigence("EX-187")
def test_l_interrupteur_du_tech_admin_montre_la_vue_des_utilisateurs(settings: Settings, monkeypatch):
    tech = TestClient(create_app(settings, state_reader=lambda url, delai: vitrine.AVAILABLE))
    tech.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    regler(tech, "hc", "hc-monitoring", "https://hc.example/")
    assert "/portal/vue" not in tech.get("/portal").text  # hors production rien n'est caché : pas d'interrupteur
    en_production(monkeypatch)
    tech = TestClient(create_app(settings, state_reader=lambda url, delai: vitrine.AVAILABLE))
    tech.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    retour = tech.post("/portal/vue", data={"vue": "utilisateurs", "retour": "/portal/hc"}, follow_redirects=False)
    assert retour.status_code == 303 and retour.headers["location"] == "/portal/hc"
    vue = tech.get("/portal").text
    assert "data-meteo" not in vue and "Aperçu : caché" not in vue  # ce que voient les utilisateurs
    assert 'value="utilisateurs" role="radio" aria-checked="true"' in vue
    assert tech.get("/portal/meteo").status_code == 404
    assert "data-meteo" not in tech.get("/portal/hc").text
    tech.post("/portal/vue", data={"vue": "", "retour": "https://ailleurs.example/"}, follow_redirects=False)
    assert 'data-meteo="disponible"' in tech.get("/portal").text  # revenu à l'aperçu
    assert (
        tech.post("/portal/vue", data={"vue": "", "retour": "https://ailleurs.example/"}, follow_redirects=False).headers["location"]
        == "/portal"
    )  # jamais vers un autre site


@pytest.mark.exigence("EX-180")
def test_la_page_meteo_dit_l_etat_de_chaque_application_avec_le_badge_de_sa_carte(settings: Settings, monkeypatch):
    monkeypatch.setattr(Settings, "is_production", property(lambda self: True))  # le hub de prod lit la prod (07/12/2026)
    etats = {"https://hc.example/": vitrine.DISTURBED}
    client = TestClient(
        create_app(settings, state_reader=lambda url, delai: etats.get(url, vitrine.UNKNOWN), advent_day=lambda: date(2026, 12, 3))
    )
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    regler(client, "hc", "hc-monitoring", "https://hc.example/")
    portail = client.get("/portal").text
    assert '<span class="badge badge-warning" data-meteo="perturbee">Perturbée</span>' in carte(
        portail, "HC Monitoring"
    )  # le badge de la carte
    assert 'href="/portal/meteo"' in portail and "Voir la météo" in portail
    assert 'class="meteo-station portail-meteo-bande ciel-perturbee"' in portail
    page = client.get("/portal/meteo")
    assert page.status_code == 200 and '<h1 id="meteo-titre">Météo des applications</h1>' in page.text
    assert "Gros nuages sur une application" in page.text and "ciel-perturbee" in page.text  # le ciel du jour
    ligne = page.text.split('data-meteo-ligne="hc"', 1)[1].split("</article>", 1)[0]
    assert 'href="https://hc.example/" target="_blank"' in ligne and 'data-meteo="perturbee"' in ligne and "Elle répond mal" in ligne
    assert 'href="/portal/meteo" aria-current="page"' in page.text and "Une application perturbée" in page.text
    assert 'id="meteo-regles"' in page.text and "10 erreurs ou plus" in page.text  # la légende
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert '<h1 id="meteo-titre">Application status</h1>' in client.get("/portal/meteo").text


@pytest.mark.exigence("EX-180")
def test_en_production_la_page_meteo_n_existe_que_pour_le_tech_admin(settings: Settings, monkeypatch):
    tech = TestClient(create_app(settings, state_reader=lambda url, delai: vitrine.AVAILABLE))
    regler(tech, "hc", "hc-monitoring", "https://hc.example/")
    en_production(monkeypatch)
    tech = TestClient(create_app(settings, state_reader=lambda url, delai: vitrine.AVAILABLE))
    assert "Aperçu : caché aux utilisateurs en production" in tech.get("/portal/meteo", cookies={langue.COOKIE: "fr"}).text
    lecteur = TestClient(create_app(Settings(env="dev", database_url=settings.database_url, secret_key="test", data_dir=settings.data_dir)))
    assert lecteur.get("/portal/meteo").status_code == 404 and "/portal/meteo" not in lecteur.get("/portal").text


@pytest.mark.exigence("EX-201")
def test_les_regles_de_la_meteo_disent_le_temps_et_pourquoi():
    ici = datetime(2026, 12, 3, 9, 0)
    bonne = vitrine.Reading(vitrine.AVAILABLE, ms=80)

    def temps(lecture: vitrine.Reading = bonne, **sante: int) -> str:
        return vitrine.judged(lecture, vitrine.Health(ici, **sante), ici)[0]

    assert temps() == vitrine.AVAILABLE and vitrine.judged(bonne, None, ici) == (vitrine.AVAILABLE, [])
    assert temps(errors=1) == temps(errors=9) == temps(shaky=1) == temps(late=2) == vitrine.LIGHT
    assert temps(vitrine.Reading(vitrine.AVAILABLE, ms=1001)) == vitrine.LIGHT
    assert temps(errors=10) == temps(failing=1) == temps(vitrine.Reading(vitrine.DISTURBED)) == vitrine.DISTURBED
    assert (
        temps(vitrine.Reading(vitrine.DOWN, ici), errors=50) == vitrine.DOWN and temps(vitrine.Reading(vitrine.UNKNOWN)) == vitrine.UNKNOWN
    )
    vieille = vitrine.Health(ici - timedelta(hours=1), errors=50)
    assert vitrine.judged(bonne, vieille, ici)[0] == vitrine.AVAILABLE  # des détails trop vieux ne disent plus rien
    rapport = {"errors_24h": 3, "connectors": [{"status": "error"}, {"status": "ok"}], "sources": [{"status": "warning"}]}
    assert vitrine.health_of(rapport, ici) == vitrine.Health(ici, 3, 1, 0, 1) and vitrine.health_of({}, ici) == vitrine.Health(ici)
    assert vitrine.sky_of({vitrine.LIGHT: 1, vitrine.UNKNOWN: 1}) == vitrine.LIGHT


@pytest.mark.exigence("EX-201")
def test_les_erreurs_de_chaque_application_sont_lues_en_arriere_plan(settings: Settings, monkeypatch):
    monkeypatch.setattr(Settings, "is_production", property(lambda self: True))  # le hub de prod lit la prod (07/12/2026)
    reglages = replace(settings, monitoring_token="jeton")
    lus: list = []

    def detail(nom: str, url: str, jeton: str) -> Remote:
        lus.append((nom, url, jeton))
        return Remote(nom, url, "ok", {"errors_24h": 3, "last_error": {"text": "SECRET"}}, "")

    app = create_app(reglages, state_reader=lambda url, delai: vitrine.AVAILABLE, monitor=detail, advent_day=lambda: date(2026, 12, 3))
    client = TestClient(app)
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    regler(client, "hc", "hc-monitoring", "https://hc.example/")
    lus.clear()  # ce qu'a lu la page du projet, par regler
    client.get("/portal/meteo")
    assert lus == []  # jamais pendant qu'une page attend
    app.state.read_healths()
    assert lus == [("hc", "https://hc.example/", "jeton")]
    page = client.get("/portal/meteo").text
    ligne = page.split('data-meteo-ligne="hc"', 1)[1].split("</article>", 1)[0]
    assert 'data-meteo="eclaircies">Disponible' in ligne and "3 erreurs ces dernières 24 heures" in ligne and "SECRET" not in page
    assert "Léger nuage sur une application" in page and "Toutes les applications sont disponibles" in page
