"""Le sapin de l'IA Factory, porte 5 du calendrier de l'avent (Bruno, 30/11/2026 : « le sapin c'est canon », puis
« c'est finalement une boîte à idées / vœux ») : montré à partir du 5 décembre ; chacun, connecté, y accroche une boule
(couleur, prénom, vœu de 80 caractères au plus), une par personne ; le tech admin en retire une, la ligne reste."""

from __future__ import annotations

import logging
import re
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from tests.tech import TECH, nommer_tech

from bnp_shared.db import make_engine
from ia_project_hub import jobs, langue, sapin
from ia_project_hub.models import Bauble
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

VOEU = "Que la prod tienne jusqu'en janvier"


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path))


def navigateur(settings: Settings, jour: date, lang: str = "fr") -> TestClient:
    client = TestClient(create_app(settings, advent_day=lambda: jour))
    client.cookies.set(langue.COOKIE, lang, domain="testserver.local")
    return client


def jeton(client: TestClient, adresse: str = "/index.html") -> str:
    found = re.search(r'name="csrf" value="([0-9a-f]+)"', client.get(adresse).text)
    assert found, adresse
    return found.group(1)


def accrocher(client: TestClient, voeu: str = VOEU, couleur: str = "houx", prenom: str = "Morgan"):
    return client.post(
        "/adventcalendar/sapin",
        data={"csrf": jeton(client, "/index.html"), "prenom": prenom, "couleur": couleur, "voeu": voeu},
        follow_redirects=False,
    )


def boules(settings: Settings) -> list:
    with Session(make_engine(settings.database_url)) as db:
        return list(db.scalars(select(Bauble).order_by(Bauble.id)))


def en_tant_que(client: TestClient, login: str) -> None:
    assert client.post("/view-as", data={"login": login, "csrf": jeton(client, "/index.html")}, follow_redirects=False).status_code == 303


@pytest.mark.exigence("EX-178")
def test_rien_du_sapin_avant_le_5_decembre(settings: Settings):
    client = navigateur(settings, date(2026, 12, 4))
    page = client.get("/adventcalendar").text
    assert 'id="sapin"' not in page and "Le sapin de l&#x27;IA Factory" not in page and "sapin-boule" not in page
    assert client.get("/adventcalendar/sapin").status_code == 404  # sa page non plus
    assert 'id="sapin"' in client.get("/adventcalendar/sapin?apercu=1").text  # le tech admin le voit en aperçu
    en_tant_que(client, "PO-TPRM")
    assert accrocher(client).status_code == 404 and boules(settings) == []  # pas avant son jour
    assert 'id="sapin"' in navigateur(settings, date(2026, 12, 5)).get("/adventcalendar/sapin").text
    assert 'id="sapin"' in navigateur(settings, date(2026, 12, 31), "en").get("/adventcalendar/sapin").text


@pytest.mark.exigence("EX-178")
def test_une_boule_par_personne_et_la_modifier_remplace_la_sienne(settings: Settings, caplog):
    client = navigateur(settings, date(2026, 12, 5))
    with caplog.at_level(logging.INFO):
        reponse = accrocher(client)
    assert reponse.status_code == 303 and reponse.headers["location"] == "/adventcalendar/sapin?sapin=ok"
    assert VOEU not in caplog.text and "bauble" in caplog.text  # le journal technique, jamais le texte du vœu
    accrocher(client, "Des tests verts pour Noël", "or")
    en_tant_que(client, "PO-TPRM")
    accrocher(client, "<script>alert(1)</script>", "argent", "Camille")
    trouvees = boules(settings)
    assert [(b.login, b.colour, b.wish) for b in trouvees] == [
        (TECH, "or", "Des tests verts pour Noël"),
        ("PO-TPRM", "argent", "<script>alert(1)</script>"),
    ]
    page = client.get("/adventcalendar/sapin").text
    assert "2 boules sur le sapin." in page and "Des tests verts pour Noël" in page and VOEU not in page
    assert "<script>alert(1)</script>" not in page and "&lt;script&gt;alert(1)&lt;/script&gt;" in page  # échappé
    assert "Modifier ma boule" in page and 'value="&lt;script&gt;alert(1)&lt;/script&gt;"' in page  # la sienne, à modifier
    assert page.count("sapin-mienne") == 1


@pytest.mark.exigence("EX-178")
def test_le_voeu_tient_en_80_caracteres(settings: Settings):
    client = navigateur(settings, date(2026, 12, 5))
    reponse = accrocher(client, "x" * 81)
    assert reponse.status_code == 303 and "sapin_erreur=" in reponse.headers["location"] and boules(settings) == []
    assert "Votre vœu tient en 80 caractères au plus." in client.get(reponse.headers["location"]).text
    for mauvais in ({"voeu": "   "}, {"couleur": "noir"}, {"prenom": ""}, {"prenom": "p" * 41}):
        assert "sapin_erreur=" in accrocher(client, **{"voeu": VOEU, **mauvais}).headers["location"]
    assert boules(settings) == []
    assert accrocher(client, "y" * 80).headers["location"].endswith("sapin=ok") and len(boules(settings)) == 1
    assert 'maxlength="80"' in client.get("/adventcalendar/sapin").text


@pytest.mark.exigence("EX-178")
def test_il_faut_etre_connecte_pour_accrocher_sa_boule(settings: Settings):
    navigateur(settings, date(2026, 12, 5)).get("/adventcalendar/sapin")
    anonyme = TestClient(
        create_app(
            Settings(env="dev", database_url=settings.database_url, secret_key="test", data_dir=settings.data_dir),
            advent_day=lambda: date(2026, 12, 5),
        )
    )
    anonyme.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    page = anonyme.get("/adventcalendar/sapin").text
    assert 'id="sapin"' in page and "Connectez-vous pour accrocher votre boule." in page and 'href="/index.html">Se connecter' in page
    assert 'action="/adventcalendar/sapin"' not in page
    refus = anonyme.post("/adventcalendar/sapin", data={"csrf": "x", "prenom": "A", "couleur": "or", "voeu": VOEU})
    assert refus.status_code == 403 and boules(settings) == []


@pytest.mark.exigence("EX-178")
def test_le_tech_admin_retire_une_boule_qui_reste_en_base(settings: Settings):
    client = navigateur(settings, date(2026, 12, 5))
    en_tant_que(client, "PO-TPRM")
    accrocher(client, "Une boule à retirer", prenom="Camille")
    numero = boules(settings)[0].id
    page = client.get("/adventcalendar/sapin").text
    assert "sapin/retirer" not in page  # un PO ne retire rien
    assert client.post("/adventcalendar/sapin/retirer", data={"csrf": jeton(client), "boule": numero}).status_code == 403
    en_tant_que(client, TECH)
    page = client.get("/adventcalendar/sapin").text
    assert 'action="/adventcalendar/sapin/retirer"' in page and 'data-confirm-title="Retirer la boule de Camille ?"' in page
    retrait = client.post("/adventcalendar/sapin/retirer", data={"csrf": jeton(client), "boule": numero}, follow_redirects=False)
    assert retrait.status_code == 303
    [ligne] = boules(settings)
    assert ligne.removed_at is not None and ligne.removed_by == "Morgan Petit" and ligne.wish == "Une boule à retirer"
    assert "Une boule à retirer" not in client.get("/adventcalendar/sapin").text
    encore = client.post("/adventcalendar/sapin/retirer", data={"csrf": jeton(client), "boule": numero}, follow_redirects=False)
    assert "sapin_erreur=" in encore.headers["location"]
    en_tant_que(client, "PO-TPRM")  # retirée, elle peut en accrocher une nouvelle
    accrocher(client, "Une autre", prenom="Camille")
    assert [b.wish for b in boules(settings) if b.removed_at is None] == ["Une autre"]


@pytest.mark.exigence("EX-178")
def test_les_boules_se_repartissent_dans_les_branches():
    places = [sapin.spot(n) for n in range(1, 400)]
    assert len({(p["gauche"], p["haut"]) for p in places}) == len(places)
    for p in places:
        x, y = p["gauche"] * sapin.VIEW_W / 100, p["haut"] * sapin.VIEW_H / 100
        assert sapin.TOP <= y <= sapin.BOTTOM + 0.5 and abs(x - sapin.VIEW_W / 2) <= sapin.half_width(y) + 0.5
    assert sapin.spot(7) == sapin.spot(7)  # toujours à la même place


@pytest.mark.exigence("EX-178")
def test_le_tech_admin_essaie_le_sapin_avant_le_5_decembre(settings: Settings):
    avant = navigateur(settings, date(2026, 12, 4))
    apercu = avant.get("/adventcalendar/sapin?apercu=1").text
    assert 'action="/adventcalendar/sapin"' in apercu  # utilisable en aperçu
    assert accrocher(avant, "Mon essai").status_code == 303
    accrocher(avant, "Mon essai modifié", "givre")
    [essai] = boules(settings)
    assert essai.trial and essai.wish == "Mon essai modifié" and essai.colour == "givre"
    page = avant.get("/adventcalendar/sapin?apercu=1").text
    assert "Mon essai modifié" in page and ">Essai</span>" in page and "Retirer les boules d’essai" in page
    assert "Mon essai modifié" not in avant.get("/adventcalendar/sapin").text  # hors aperçu, pas de sapin avant le 5
    en_tant_que(avant, "PO-TPRM")
    assert "Mon essai modifié" not in avant.get("/adventcalendar/sapin?apercu=1").text
    apres = navigateur(settings, date(2026, 12, 5))
    assert "Mon essai modifié" not in apres.get("/adventcalendar/sapin").text  # jamais aux autres, même après le 5
    assert "Le sapin attend sa première boule." in apres.get("/adventcalendar/sapin").text
    accrocher(apres, "Ma vraie boule")  # le 5, le tech admin accroche une vraie boule, à côté de son essai
    assert [(b.wish, b.trial) for b in boules(settings)] == [("Mon essai modifié", True), ("Ma vraie boule", False)]
    page = apres.get("/adventcalendar/sapin").text
    assert "Ma vraie boule" in page and "Mon essai modifié" not in page and "Retirer les boules d’essai" not in page
    vu = apres.get("/adventcalendar/sapin?apercu=1").text
    assert "Mon essai modifié" in vu and "Retirer les boules d’essai" in vu
    retrait = apres.post("/adventcalendar/sapin/essais/retirer", data={"csrf": jeton(apres), "apercu": "1"}, follow_redirects=False)
    assert retrait.status_code == 303 and retrait.headers["location"] == "/adventcalendar/sapin?apercu=1"
    essai, vraie = boules(settings)
    assert essai.removed_at is not None and essai.removed_by == "Morgan Petit" and vraie.removed_at is None


@pytest.mark.exigence("EX-178")
def test_le_tech_admin_retire_une_boule_d_essai_et_seul_lui_retire_les_essais(settings: Settings):
    client = navigateur(settings, date(2026, 12, 1))
    accrocher(client, "Un essai à retirer")
    numero = boules(settings)[0].id
    retrait = client.post(
        "/adventcalendar/sapin/retirer", data={"csrf": jeton(client), "boule": numero, "apercu": "1"}, follow_redirects=False
    )
    assert retrait.status_code == 303 and boules(settings)[0].removed_at is not None
    en_tant_que(client, "PO-TPRM")
    assert client.post("/adventcalendar/sapin/essais/retirer", data={"csrf": jeton(client, "/index.html")}).status_code == 403


def test_un_jour_de_decembre_atteint():
    from ia_project_hub import avent

    assert not avent.revealed(5, date(2026, 12, 4)) and avent.revealed(5, date(2026, 12, 5)) and avent.revealed(5, date(2027, 1, 1))


@pytest.mark.exigence("EX-179")
def test_les_portes_ouvertes_sont_gardees_pour_la_personne_connectee(settings: Settings):
    client = navigateur(settings, date(2026, 12, 3))
    page = client.get("/adventcalendar").text
    assert 'data-garder="/adventcalendar/porte"' in page and "data-vue" not in page
    garder = {"csrf": jeton(client)}
    assert client.post("/adventcalendar/porte", data={**garder, "jour": 2}).status_code == 204
    assert client.post("/adventcalendar/porte", data={**garder, "jour": 2}).status_code == 200  # déjà gardée
    assert client.post("/adventcalendar/porte", data={**garder, "jour": 4}).status_code == 200  # pas encore ouverte
    assert client.post("/adventcalendar/porte", data={"csrf": "x", "jour": 1}).status_code == 403
    autre_navigateur = navigateur(settings, date(2026, 12, 3))  # même personne, autre navigateur
    page = autre_navigateur.get("/adventcalendar").text
    assert 'data-avent-porte="2" data-ouverte data-vue' in page and 'data-avent-porte="1" data-ouverte style' in page
    assert "data-vue" not in autre_navigateur.get("/adventcalendar?apercu=1").text  # l'aperçu ne garde rien
    en_tant_que(autre_navigateur, "PO-TPRM")
    assert "data-vue" not in autre_navigateur.get("/adventcalendar").text  # chacun ses portes
    anonyme = TestClient(
        create_app(
            Settings(env="dev", database_url=settings.database_url, secret_key="test", data_dir=settings.data_dir),
            advent_day=lambda: date(2026, 12, 3),
        )
    )
    assert "data-garder" not in anonyme.get("/adventcalendar").text  # sans connexion, le navigateur s'en souvient
