"""La carte de vœux de l'IA Factory, porte 24 du calendrier de l'avent (Bruno, 03/12/2026) : montrée à partir du
24 décembre, jamais en ligne ; les vraies boules du sapin, sans prénom ni vœu ; les têtes au pied, ou leur repli."""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from tests.tech import TECH, nommer_tech

from bnp_shared.db import make_engine
from ia_project_hub import access, jobs, langue, sapin, voeux
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

ASSETS = Path(__file__).resolve().parent.parent / "site" / "assets"
CARTE = "/adventcalendar/voeux"
NOEL = date(2026, 12, 24)
TETE = '<circle cx="50" cy="50" r="40" fill="#E0B04F"/>'


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path))


def navigateur(settings: Settings, jour: date = NOEL, lang: str = "fr") -> TestClient:
    client = TestClient(create_app(settings, advent_day=lambda: jour))
    client.cookies.set(langue.COOKIE, lang, domain="testserver.local")
    return client


def accrocher(settings: Settings, login: str, voeu: str, prenom: str, essai: bool = False) -> None:
    with Session(make_engine(settings.database_url)) as db:
        personne = access.User(login=login, name=prenom, role=access.READER)
        sapin.hang(db, personne, prenom, "givre", voeu, datetime(2026, 12, 6), essai)
        db.commit()


@pytest.mark.exigence("EX-257")
def test_la_carte_s_ouvre_le_24_et_le_tech_admin_seul_la_voit_avant(settings: Settings):
    veille = navigateur(settings, date(2026, 12, 23))
    assert veille.get(CARTE).status_code == 404
    assert "Aperçu" in veille.get(CARTE + "?apercu=1").text
    jeton = re.search(r'name="csrf" value="([0-9a-f]+)"', veille.get("/index.html").text)
    assert jeton
    veille.post("/view-as", data={"login": "READER", "csrf": jeton.group(1)})
    assert veille.get(CARTE + "?apercu=1").status_code == 404  # un lecteur n'a pas d'aperçu
    for jour in (NOEL, date(2027, 1, 4)):
        assert navigateur(settings, jour).get(CARTE).status_code == 200


@pytest.mark.exigence("EX-257")
def test_jamais_en_ligne(settings: Settings):
    en_ligne = replace(settings, liens_en_ligne="govco=https://exemple.test/govco")
    client = navigateur(en_ligne)
    assert client.get(CARTE).status_code == 404 and client.get(CARTE + "?apercu=1").status_code == 404


@pytest.mark.exigence("EX-257")
def test_le_mot_dans_les_deux_langues(settings: Settings):
    page = navigateur(settings).get(CARTE).text
    assert "Joyeuses fêtes, et merci." in page and "En 2027, l&#39;IA sera à vos côtés" in page and "Enregistrer l&#39;image" in page
    anglais = navigateur(settings, lang="en").get(CARTE).text
    assert "Happy holidays, and thank you." in anglais and "In 2027, AI will be by your side" in anglais and "Save the image" in anglais
    assert "vœux" not in anglais.split("<main", 1)[1].split("</main>", 1)[0]
    for cle in ("merci", "demain"):
        assert len(voeux.MESSAGE["fr"][cle]) == len(voeux.MESSAGE["en"][cle])


@pytest.mark.exigence("EX-257", "EX-258")
def test_les_vraies_boules_sans_prenom_ni_voeu(settings: Settings):
    accrocher(settings, "A00001", "Moins de courriels", "Zéphyrine")
    accrocher(settings, "A00002", "Plus de soleil", "Barnabé")
    accrocher(settings, TECH, "Un essai", "Wilfrid", essai=True)
    page = navigateur(settings).get(CARTE).text
    assert page.count('fill="url(#v-boule-givre)"') == 2  # l'essai du tech admin n'y est pas
    assert page.count("data-hors-image") == 0
    for secret in ("Zéphyrine", "Barnabé", "Moins de courriels", "Plus de soleil"):
        assert secret not in page
    apercu = navigateur(settings, date(2026, 12, 10)).get(CARTE + "?apercu=1").text
    assert apercu.count('fill="url(#v-boule-givre)"') == 3 and "Wilfrid" not in apercu
    assert apercu.count("data-hors-image") == 1  # la sienne, cerclée à l'écran seulement


@pytest.mark.exigence("EX-257")
def test_sans_tetes_un_bonhomme_de_neige_avec_elles_toutes_au_pied(settings: Settings, monkeypatch):
    assert "data-voeux-sans-tetes" in navigateur(settings).get(CARTE).text
    monkeypatch.setattr(voeux, "heads", lambda db: [TETE] * 5)
    page = navigateur(settings).get(CARTE).text
    assert "data-voeux-sans-tetes" not in page and page.count(TETE) == 5


@pytest.mark.parametrize("nombre", [1, 2, 7, 12, 30, 61, 200])
def test_toutes_les_tetes_tiennent_au_pied_du_sapin(nombre: int):
    placees = voeux.placed([TETE] * nombre)
    assert len(placees) == nombre and len({(t["x"], t["y"]) for t in placees}) == nombre
    for tete in placees:
        x, y, taille = (float(str(tete[cle])) for cle in ("x", "y", "taille"))
        assert x >= voeux.FOOT_LEFT - 1 and x + taille <= voeux.FOOT_RIGHT + 1
        assert y >= voeux.FOOT_TOP - 1 and y + taille <= voeux.FOOT_BOTTOM + 1
        assert taille > 12


@pytest.mark.exigence("EX-258")
def test_l_image_se_fait_dans_le_navigateur_sans_rien_envoyer(settings: Settings):
    script = (ASSETS / "voeux.js").read_text(encoding="utf-8")
    assert "toBlob" in script and "[data-hors-image], title" in script
    assert "fetch(" not in script and "XMLHttpRequest" not in script and "sendBeacon" not in script
    dessin = navigateur(settings).get(CARTE).text.split("data-voeux-paysage", 1)[1].split("</svg>", 1)[0]
    assert "<image" not in dessin and "href=" not in dessin and "foreignObject" not in dessin  # rien qui teinte le canvas


@pytest.mark.exigence("EX-257")
def test_rien_ne_bouge_quand_on_demande_moins_d_animations():
    feuille = (ASSETS / "voeux.css").read_text(encoding="utf-8")
    avant, calme = feuille.split("prefers-reduced-motion", 1)
    for classe in re.findall(r"\.(voeux-[\w-]+)[^{}]*\{[^}]*animation:", avant):
        assert "." + classe in calme, classe
