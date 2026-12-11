"""Les modèles IA dans la Météo (07/12/2026, Bruno : « un modèle qu'utilise une de nos applications et qui ne répond plus
doit lever une alerte dans la Météo », « la dispo actuelle du modèle doit intégrer la page météo ») : l'application qui
l'utilise passe en Perturbée, et une section Modèles IA dit chaque modèle utilisé, sans jamais la cause technique."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from tests.tech import TECH, nommer_tech

from bnp_shared.monitoring import Remote
from ia_project_hub import jobs, langue, passerelle, vitrine
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

ICI = datetime(2026, 12, 7, 10, 0)


@pytest.mark.exigence("EX-273")
def test_un_modele_en_panne_perturbe_l_application():
    utilises = {"gemma": ["hc", "tprm"], "llama": ["tprm"]}
    lu = passerelle.Reading(ICI, True, ["llama"], {"gemma": "absent"})
    assert passerelle.down_by_app(lu, utilises) == {"hc": ("gemma",), "tprm": ("gemma",)}
    muette = passerelle.Reading(ICI, False, [], {passerelle.ALL: "erreur"})  # la passerelle entière : tous les modèles utilisés
    assert passerelle.down_by_app(muette, utilises) == {"hc": ("gemma",), "tprm": ("gemma", "llama")}
    bonne = vitrine.Reading(vitrine.AVAILABLE, ms=80)
    assert vitrine.judged(bonne, vitrine.Health(ICI, models_down=("gemma",)), ICI) == (vitrine.DISTURBED, [("modele", 1)])
    assert vitrine.judged(bonne, vitrine.Health(ICI, models_down=("gemma", "llama")), ICI) == (vitrine.DISTURBED, [("modele", 2)])


@pytest.mark.exigence("EX-273")
def test_une_application_sans_models_n_est_pas_touchee():
    lu = passerelle.Reading(ICI, True, ["llama"], {"gemma": "refus"})
    assert passerelle.down_by_app(lu, {"gemma": ["tprm"]}).get("hc", ()) == ()
    assert passerelle.down_by_app(None, {"gemma": ["tprm"]}) == {}  # la passerelle pas lue : on ne sait pas, ce n'est pas une panne
    bonne = vitrine.Reading(vitrine.AVAILABLE, ms=80)
    assert vitrine.judged(bonne, vitrine.Health(ICI), ICI) == (vitrine.AVAILABLE, [])


class Passerelle:
    def __init__(self, liste: list[str], refuses: tuple[str, ...] = ()) -> None:
        self.liste, self.refuses = liste, refuses

    async def lister(self) -> list[str]:
        return list(self.liste)

    async def sonder(self, modele: str) -> None:
        if modele in self.refuses:
            raise PermissionError("HTTP 403 SECRET-PASSERELLE")


def application(tmp_path: Path, monkeypatch, llm: bool, p: Passerelle, modeles: list[str]) -> TestClient:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("LLM_CIB_MODEL", raising=False)
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)
    settings = Settings(
        tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path), monitoring_token="jeton"
    )
    settings = replace(settings, llm_enabled=llm)

    def detail(nom: str, adresse: str, jeton: str) -> Remote:
        return Remote(nom, adresse, "ok", {"errors_24h": 0, "models": [{"name": m, "usage": "default"} for m in modeles]}, "")

    app = create_app(
        settings,
        state_reader=lambda adresse, delai: vitrine.AVAILABLE,
        monitor=detail,
        gateway=(p.lister, p.sonder),
        advent_day=lambda: date(2026, 12, 7),
    )
    client = TestClient(app)
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    page = client.get("/projets/hc.html").text
    jeton = page.split('name="csrf" value="', 1)[1].split('"', 1)[0]
    form = {"csrf": jeton, "prod:hc-monitoring": "https://hc.example/", "actifs": "1", "actif:prod:hc-monitoring": "on"}
    assert client.post("/reglages/hc", data=form, follow_redirects=False).status_code == 303
    return client


def veiller(client: TestClient, fois: int = 2) -> None:
    """Ce que fait la tâche toutes les cinq minutes : les détails, puis la passerelle ; les détails relus après."""
    etat = client.app.state  # type: ignore[attr-defined]
    for _ in range(fois):
        etat.read_healths()
        asyncio.run(etat.read_gateway())
    etat.read_healths()


def ligne(page: str, cle: str) -> str:
    return page.split('data-meteo-ligne="%s"' % cle, 1)[1].split("</article>", 1)[0]


def section(page: str) -> str:
    return page.split("data-meteo-modeles", 1)[1].split("</section>", 1)[0]


@pytest.mark.exigence("EX-273")
@pytest.mark.exigence("EX-274")
def test_hub_sans_llm_modeles_en_etat_inconnu_et_aucune_appli_perturbee(tmp_path: Path, monkeypatch):
    client = application(tmp_path, monkeypatch, False, Passerelle([]), ["gemma-4-31b-ITG"])
    veiller(client)
    page = client.get("/portal/meteo").text
    assert 'data-meteo="disponible"' in ligne(page, "hc") and "Le modèle IA ne répond plus" not in page
    modeles = section(page)
    assert 'data-modele="gemma-4-31b-ITG"' in modeles and 'data-meteo="inconnu">État inconnu' in modeles
    assert 'data-meteo-passerelle="inconnu"' in modeles


@pytest.mark.exigence("EX-273")
@pytest.mark.exigence("EX-274")
def test_section_modeles_ia_sur_la_page_meteo(tmp_path: Path, monkeypatch):
    client = application(
        tmp_path, monkeypatch, True, Passerelle(["gemma-4-31b-ITG", "llama", "bge-m3"], ("gemma-4-31b-ITG",)), ["gemma-4-31b-ITG"]
    )
    veiller(client)
    page = client.get("/portal/meteo").text
    hc = ligne(page, "hc")
    assert 'data-meteo="perturbee"' in hc and "Le modèle IA ne répond plus" in hc
    assert page.index('data-meteo-ligne="hc"') < page.index("data-meteo-modeles") < page.index("Le serveur (DEV)")
    modeles = section(page)
    assert "<h2" in modeles and "Modèles IA" in modeles
    gemma = modeles.split('data-modele="gemma-4-31b-ITG"', 1)[1].split("</tr>", 1)[0]
    assert 'data-meteo="indisponible">Indisponible depuis' in gemma and "HC Monitoring" in gemma
    # compacte (Bruno, 07/12/2026 : « prend beaucoup de place pour peu d'info ») : une ligne de tableau, sans ses sept jours
    assert "<table" in modeles and "<article" not in modeles and "meteo-jours" not in modeles
    assert gemma.count("picto-petit") == 1
    assert 'data-meteo-passerelle="disponible"' in modeles
    assert 'href="/passerelle"' in modeles and "2 autres modèles disponibles" in modeles
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    anglais = client.get("/portal/meteo").text
    assert "AI models" in section(anglais) and "The AI model no longer answers" in ligne(anglais, "hc")


@pytest.mark.exigence("EX-274")
def test_la_page_meteo_ne_dit_aucune_cause_technique(tmp_path: Path, monkeypatch):
    client = application(tmp_path, monkeypatch, True, Passerelle(["gemma"], ("gemma",)), ["gemma"])
    veiller(client)
    page = client.get("/portal/meteo").text
    assert 'data-modele="gemma"' in page
    for cause in ("refus", "403", "SECRET-PASSERELLE", "PermissionError", "absent", "erreur"):
        assert cause not in section(page) and cause not in ligne(page, "hc")
    assert "SECRET-PASSERELLE" not in page


@pytest.mark.exigence("EX-274")
def test_le_ciel_compte_les_modeles(tmp_path: Path, monkeypatch):
    client = application(tmp_path, monkeypatch, True, Passerelle(["gemma"], ("gemma",)), [])
    monkeypatch.setenv("LLM_CIB_MODEL", "gemma")  # le seul modèle utilisé : celui du hub, qui n'est pas sur le portail
    veiller(client)
    page = client.get("/portal/meteo").text
    assert 'data-meteo="disponible"' in ligne(page, "hc")  # l'application va bien
    tete = page.split('<section class="portail-tete', 1)[1].split("</section>", 1)[0]
    assert "ciel-indisponible" in tete and "Orage sur un modèle IA" in tete
    assert vitrine.sky_of({vitrine.AVAILABLE: 1, vitrine.DOWN: 1}) == vitrine.DOWN


@pytest.mark.exigence("EX-273")
def test_la_meteo_suit_la_lecture_de_la_passerelle_sans_attendre(tmp_path: Path, monkeypatch):
    """La panne se voit à la lecture qui la confirme, le retour aussitôt : pas un tour de veille de retard."""
    p = Passerelle(["gemma"], ("gemma",))
    client = application(tmp_path, monkeypatch, True, p, ["gemma"])
    etat = client.app.state  # type: ignore[attr-defined]
    for _ in range(2):  # comme la tâche : les détails, puis la passerelle ; rien relu après
        etat.read_healths()
        asyncio.run(etat.read_gateway())
    assert 'data-meteo="perturbee"' in ligne(client.get("/portal/meteo").text, "hc")
    p.refuses = ()
    etat.read_healths()
    asyncio.run(etat.read_gateway())
    assert 'data-meteo="disponible"' in ligne(client.get("/portal/meteo").text, "hc")
