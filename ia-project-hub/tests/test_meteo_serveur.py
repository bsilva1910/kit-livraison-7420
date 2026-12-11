"""Le serveur et sa base sur la page Météo du CTO Office Portal (Bruno, 01/12/2026 : « récupérer des indicateurs de la
charge machine [...] le CPU, la RAM, l'espace disque, rafraîchi toutes les 5 minutes avec la petite date de refresh »,
« pareil sur la partie Postgre, la taille de la base »), et les sept derniers jours de chaque application."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from tests.tech import TECH, nommer_tech

from ia_project_hub import jobs, langue, machine, vitrine
from ia_project_hub.models import Incident, MachineSample
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app


def proc(tmp_path: Path, stat: str) -> Path:
    racine = tmp_path / "proc"
    racine.mkdir(exist_ok=True)
    (racine / "stat").write_text(stat, encoding="utf-8")
    (racine / "meminfo").write_text("MemTotal:       16000000 kB\nMemFree:  1000 kB\nMemAvailable:    4000000 kB\n", encoding="utf-8")
    (racine / "uptime").write_text("93784.12 1000.00\n", encoding="utf-8")
    return racine


@pytest.mark.exigence("EX-196")
def test_processeur_memoire_et_disque_sont_lus_dans_proc_de_la_machine(tmp_path: Path):
    racine = proc(tmp_path, "cpu  100 0 100 800 0 0 0 0 0 0\ncpu0 1 1 1 1\n")
    attentes: list[float] = []

    def attendre(secondes: float) -> None:  # la seconde passée, la machine a travaillé
        attentes.append(secondes)
        (racine / "stat").write_text("cpu  150 0 150 900 0 0 0 0 0 0\n", encoding="utf-8")

    processeur = machine.Processor(racine, wait=attendre)
    (racine / "stat").write_text("cpu  100 0 100 800 0 0 0 0 0 0\n", encoding="utf-8")
    assert processeur.percent() == 50.0 and attentes == [1.0]  # la première fois : sur une seconde
    (racine / "stat").write_text("cpu  225 0 225 950 0 0 0 0 0 0\n", encoding="utf-8")
    assert processeur.percent() == 75.0 and attentes == [1.0]  # ensuite : depuis le relevé d'avant
    assert machine.memory(racine) == (12000000 * 1024, 16000000 * 1024)
    assert machine.uptime(racine) == 93784.12 and machine.lasted(93784.12) == "1 j 2 h"
    utilise, total = machine.disk(str(tmp_path))
    assert total and utilise is not None and 0 < utilise <= total
    assert machine.memory(tmp_path / "rien") == (None, None)  # le poste du développeur : pas de /proc


@pytest.mark.exigence("EX-196")
def test_un_releve_est_ecrit_et_les_plus_vieux_que_sept_jours_retires(tmp_path: Path):
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    moteur = create_engine(url)
    MachineSample.__table__.create(moteur)
    racine = proc(tmp_path, "cpu  10 0 10 80 0 0 0 0\n")
    maintenant = datetime(2026, 12, 3, 10, 25, 12, 400)
    with Session(moteur) as db:
        db.add(MachineSample(taken_at=maintenant - timedelta(days=8), schemas="{}"))
        db.commit()
        releve = machine.take(machine.Database(4096), str(tmp_path), machine.Processor(racine, wait=lambda s: None), maintenant, racine)
        machine.keep(db, releve)
        gardes = list(db.scalars(select(MachineSample)))
    assert [g.taken_at for g in gardes] == [datetime(2026, 12, 3, 10, 25, 12)]
    assert gardes[0].memory_total == 16000000 * 1024 and gardes[0].base_bytes == 4096


def releves(maintenant: datetime) -> list[MachineSample]:
    return [
        MachineSample(
            taken_at=maintenant - timedelta(minutes=5 * (12 - i)),
            cpu=20.0 + i,
            cores=8,
            memory_used=6 * 2**30,
            memory_total=8 * 2**30,
            disk_used=95 * 2**30,
            disk_total=100 * 2**30,
            uptime=3 * 86400.0,
            base_bytes=500 * 2**20 + i * 2**20,
            base_connections=12,
            base_cache=99.4,
            schemas=json.dumps({"tprm": 300 * 2**20, "hub": 150 * 2**20, "vide": 0}),
        )
        for i in range(12)
    ]


@pytest.mark.exigence("EX-196")
def test_le_ciel_du_serveur_dit_ses_valeurs_en_mots_et_ses_courbes():
    maintenant = datetime(2026, 12, 3, 10, 25)
    ciel = machine.sky(releves(maintenant), maintenant)
    assert ciel is not None and ciel.at == datetime(2026, 12, 3, 10, 20)
    processeur, memoire, disque = ciel.gauges
    assert (processeur.percent, processeur.state, processeur.high) == (31.0, machine.CALM, 31.0)
    assert (memoire.percent, memoire.state) == (75.0, machine.BUSY) and (disque.percent, disque.state) == (95.0, machine.TENSE)
    assert processeur.path["ligne"].startswith("M") and processeur.path["aire"].endswith("Z")
    assert ciel.base_change == 11 * 2**20 and [nom for nom, _, _ in ciel.schemas] == ["tprm", "hub"]  # un schéma vide ne se montre pas
    assert machine.size(1.5 * 2**30) == "1,5 Go" and machine.size(1.5 * 2**30, english=True) == "1.5 GB"
    assert machine.sky([], maintenant) is None


@pytest.mark.exigence("EX-197")
def test_les_sept_derniers_jours_viennent_des_incidents_du_veilleur():
    maintenant = datetime(2026, 12, 3, 10, 0)
    apps: list[vitrine.App] = [{"cle": "tprm", "meteo": {"etat": vitrine.AVAILABLE}}, {"cle": "hub", "meteo": {"etat": vitrine.DISTURBED}}]
    vecus = [
        SimpleNamespace(
            key="tprm:prod", cause="injoignable", started_at=datetime(2026, 11, 30, 23, 50), ended_at=datetime(2026, 12, 1, 0, 10)
        ),
        SimpleNamespace(key="tprm:prod", cause="degradee", started_at=datetime(2026, 12, 2, 9, 0), ended_at=datetime(2026, 12, 2, 9, 30)),
        SimpleNamespace(key="govco:prod", cause="injoignable", started_at=datetime(2026, 12, 3, 9, 0), ended_at=None),
    ]
    vitrine.days_before(apps, vecus, maintenant)
    tprm = {j["jour"]: j["etat"] for j in apps[0]["jours"]}  # type: ignore[union-attr]
    assert list(tprm) == [date(2026, 11, 27) + timedelta(days=n) for n in range(7)]
    assert tprm[date(2026, 11, 30)] == tprm[date(2026, 12, 1)] == vitrine.DOWN and tprm[date(2026, 12, 2)] == vitrine.DISTURBED
    assert tprm[date(2026, 12, 3)] == vitrine.AVAILABLE and tprm[date(2026, 11, 29)] == vitrine.AVAILABLE
    assert apps[1]["jours"][-1]["etat"] == vitrine.DISTURBED  # type: ignore[index]  aujourd'hui : au moins le temps de maintenant
    assert vitrine.sky_of({vitrine.AVAILABLE: 2, vitrine.DISTURBED: 1, vitrine.DOWN: 0, vitrine.UNKNOWN: 0}) == vitrine.DISTURBED


@pytest.mark.exigence("EX-196")
@pytest.mark.exigence("EX-197")
def test_la_page_meteo_montre_le_serveur_sa_base_et_les_jours_passes(tmp_path: Path, monkeypatch):
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    nommer_tech(url)
    settings = Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path))
    client = TestClient(create_app(settings, state_reader=lambda url, delai: vitrine.AVAILABLE, advent_day=lambda: date(2026, 12, 3)))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    page = client.get("/portal/meteo").text
    assert "Le serveur (DEV)" in page and "data-serveur-vide" in page and 'data-rafraichir="300"' in page
    client.app.state.read_healths()  # type: ignore[attr-defined]  la base du hub, lue avant
    assert client.app.state.read_machine() is True  # type: ignore[attr-defined]  le relevé que fait la tâche toutes les cinq minutes
    maintenant = datetime.now()
    with Session(create_engine(url)) as db:
        db.add_all(releves(maintenant + timedelta(minutes=6)))  # après celui du poste, qui ne lit pas la mémoire
        db.add(
            Incident(
                key="hub",
                name="Hub",
                env="prod",
                kind="hub",
                cause="injoignable",
                started_at=maintenant - timedelta(days=2),
                ended_at=maintenant - timedelta(days=2) + timedelta(minutes=5),
                seen_at=maintenant,
                closed_by="veilleur",
            )
        )
        db.commit()
    page = client.get("/portal/meteo").text
    assert "data-serveur-allume" in page and "prochain relevé" not in page and "Toutes les bases, PostgreSQL et SQLite" in page
    assert 'data-jauge="processeur"' in page and 'data-jauge="base"' in page
    assert "Calme" in page and "Tendu" in page and "6,0 Go sur 8,0 Go" in page and "tprm" in page and "Lectures en mémoire" in page
    assert 'data-dialog-open="meteo-schemas"' in page and '<dialog class="modal modal-wide meteo-schemas" id="meteo-schemas"' in page
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert "Clear skies over our applications" in client.get("/portal/meteo").text


@pytest.mark.exigence("EX-202")
def test_toutes_les_bases_s_additionnent_une_base_partagee_comptee_une_fois():
    partagee = {"kind": "postgresql", "name": "ia_factory_prod", "size": 900, "connections": 4, "cache": 99.2}
    bases = [
        machine.base_of({**partagee, "schemas": {"tprm_platform": 500}}, "TPRM"),
        machine.base_of({**partagee, "size": 910, "schemas": {"tprm_platform": 500, "hc_monitoring": 80}}, "HC Monitoring"),
        machine.base_of({"kind": "sqlite", "name": "govco.db", "size": 50, "schemas": {}}, "GovCo"),
        machine.base_of({"kind": "sqlite", "name": "hub.db", "size": 7, "schemas": {}}, "IA Hub"),
    ]
    tout = machine.merged([b for b in bases if b])
    assert (tout.size, tout.connections, tout.cache) == (967, 4, 99.2)
    assert tout.schemas == {
        "GovCo (SQLite)": 50,
        "IA Hub (SQLite)": 7,
        "tprm_platform (PostgreSQL ia_factory_prod)": 500,
        "hc_monitoring (PostgreSQL ia_factory_prod)": 80,
    }
    assert machine.base_of(None, "X") is None and machine.base_of({"kind": "oracle", "size": 1}, "X") is None
    assert machine.merged([]).size is None  # rien de lu : « non lue », jamais zéro


@pytest.mark.exigence("EX-202")
def test_une_base_lue_pour_la_premiere_fois_n_est_pas_une_croissance():
    maintenant = datetime(2026, 12, 3, 10, 0)
    avant = MachineSample(taken_at=maintenant - timedelta(minutes=10), base_bytes=7, schemas='{"IA Hub (SQLite)": 7}')
    apres = [
        MachineSample(
            taken_at=maintenant - timedelta(minutes=m), base_bytes=n, schemas=json.dumps({"IA Hub (SQLite)": 7, "GovCo (SQLite)": n - 7})
        )
        for m, n in ((5, 900), (0, 903))
    ]
    ciel = machine.sky([avant, *apres], maintenant)
    assert ciel is not None and (ciel.base_size, ciel.base_change) == (903, 3)
