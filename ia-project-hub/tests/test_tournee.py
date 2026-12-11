"""La tournée des livraisons, porte 12-13 du calendrier de l'avent (03/12/2026) : la page du jeu à son jour, le score
recompté par le serveur, une partie impossible refusée, le classement."""

from __future__ import annotations

import html
import json
import re
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterator, List

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from tests.tech import TECH, nommer_tech

from ia_project_hub import access, jobs, langue, tournee
from ia_project_hub.access import AdminError
from ia_project_hub.models import TourScore
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web import tournee_web
from ia_project_hub.ui_web.app import create_app

JOUR = date(2026, 12, 12)
VEILLE = date(2026, 12, 11)
MIDI = datetime(2026, 12, 12, 12, 0)
# l'atelier, la mairie, le chalet, retour à l'atelier, la forge : jouable dans les deux versions
PARTIE = [[0, -1, 0], [2000, 2, 5], [4000, 3, 4], [9000, -1, 0], [13000, 6, 0]]
POINTS = (10 + 5) + (10 + 4 + 5) + 10


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path))


@pytest.fixture()
def db(settings: Settings) -> Iterator[Session]:
    with Session(create_engine(settings.database_url)) as ouverte:
        yield ouverte


def navigateur(settings: Settings, jour: date = JOUR, qui: str = "READER", lang: str = "fr") -> TestClient:
    client = TestClient(create_app(settings, advent_day=lambda: jour))
    client.cookies.set(langue.COOKIE, lang, domain="testserver.local")
    if qui:
        jeton = re.search(r'name="csrf" value="([0-9a-f]+)"', client.get("/index.html").text)
        assert jeton
        assert client.post("/view-as", data={"login": qui, "csrf": jeton.group(1)}, follow_redirects=False).status_code == 303
    return client


def jeton(client: TestClient) -> str:
    found = re.search(r'data-csrf="([0-9a-f]*)"', client.get(tournee.PATH).text)
    assert found
    return found.group(1)


def personne(login: str) -> access.User:
    return replace(access.person(), login=login, name="Nom " + login)


def jouer(db: Session, login: str, partie: List[List[int]], calme: bool = False, duree: float = 80, jour: date = JOUR, apres: int = 0):
    fin = MIDI + timedelta(seconds=apres)
    billet = tournee.ticket("cle", login, calme, fin.timestamp() - duree)
    return tournee.keep(db, personne(login), "cle", billet, json.dumps(partie), jour, fin)


@pytest.mark.exigence("EX-235")
def test_le_jeu_s_ouvre_le_12_le_tech_admin_avant_jamais_en_ligne(settings: Settings, monkeypatch):
    assert navigateur(settings, VEILLE).get(tournee.PATH).status_code == 404
    apercu = navigateur(settings, VEILLE, TECH).get(tournee.PATH).text
    assert "Visible de tous le 12 décembre 2026" in apercu and "adventcalendar?apercu=1" in apercu
    page = navigateur(settings).get(tournee.PATH)
    assert page.status_code == 200 and "Visible de tous" not in page.text and "assets/tournee.js?v=" in page.text
    regles = re.search(r"data-regles='(.+?)'", page.text)
    assert regles and json.loads(html.unescape(regles.group(1))) == json.loads(json.dumps(tournee.rules()))
    assert "Version calme" in page.text and "Where to go" in navigateur(settings, lang="en").get(tournee.PATH).text
    en_ligne = navigateur(settings)
    monkeypatch.setattr(Settings, "online_links", property(lambda self: {"tprm-platform": "https://demo.example/"}))
    assert en_ligne.get(tournee.PATH).status_code == 404


@pytest.mark.exigence("EX-235")
def test_chaque_texte_du_jeu_a_son_anglais_et_le_script_sa_version_calme():
    for texte in list(tournee_web.TEXTS.values()) + [nom for nom, _x, _y in tournee.HOUSES]:
        assert texte in langue.EN_TEXTES, texte
    script = (jobs.ROOT / "site" / "assets" / "tournee.js").read_text(encoding="utf-8")
    assert "prefers-reduced-motion" in script
    for cle in re.findall(r"\bT\.(\w+)", script):
        assert cle in tournee_web.TEXTS, cle


@pytest.mark.exigence("EX-236")
def test_une_partie_jouee_entre_au_classement(settings: Settings, db: Session):
    client = navigateur(settings)
    secret = jeton(client)
    billet = client.post(tournee.PATH + "/depart", data={"csrf": secret}).json()["billet"]
    envoi = {"csrf": secret, "billet": billet, "journal": json.dumps(PARTIE)}
    trop_tot = client.post(tournee.PATH + "/score", data=envoi)  # une nuit de 75 secondes rendue aussitôt
    assert trop_tot.status_code == 422 and trop_tot.json()["raison"] == "Cette partie ne peut pas être enregistrée."
    envoi["billet"] = tournee.ticket("test", "READER", False, datetime.now().timestamp() - 80)
    rendu = client.post(tournee.PATH + "/score", data=envoi).json()
    assert rendu["ok"] and rendu["record"] and rendu["score"] == POINTS and rendu["moi"]["place"] == 1 and rendu["joueurs"] == 1
    assert [(x["nom"], x["score"], x["moi"]) for x in rendu["classement"]] == [("Sophie Bernard", POINTS, True)]
    page = client.get(tournee.PATH).text
    assert "Sophie Bernard" in page and "Place 1 sur 1. Votre meilleur score : %d" % POINTS in page
    seule = db.scalars(select(TourScore)).one()
    assert (seule.login, seule.score, seule.deliveries, seule.games, seule.trial) == ("READER", POINTS, 3, 1, False)


@pytest.mark.exigence("EX-236")
def test_sans_jeton_sans_personne_ou_avant_le_jour_rien_n_est_garde(settings: Settings, db: Session):
    client = navigateur(settings)
    for chemin in ("/depart", "/score"):
        assert client.post(tournee.PATH + chemin, data={"csrf": "faux"}).status_code == 403
    avant = navigateur(settings, VEILLE, TECH)
    secret = jeton(avant)
    lecteur = navigateur(settings, VEILLE)
    sien = jeton(client)
    for chemin in ("/depart", "/score"):
        assert lecteur.post(tournee.PATH + chemin, data={"csrf": sien}).status_code == 404
    anonyme = navigateur(replace(settings, tech_admins_raw=""), qui="")
    assert jeton(anonyme) == "" and "menu du compte pour entrer au classement" in anonyme.get(tournee.PATH).text
    pour_personne = re.search(r'name="csrf" value="([0-9a-f]+)"', anonyme.get("/index.html").text)
    assert pour_personne and anonyme.post(tournee.PATH + "/depart", data={"csrf": pour_personne.group(1)}).status_code == 403
    envoi = {"csrf": secret, "billet": tournee.ticket("test", TECH, False, datetime.now().timestamp() - 80), "journal": json.dumps(PARTIE)}
    assert avant.post(tournee.PATH + "/score", data=envoi).json()["ok"]
    assert db.scalars(select(TourScore)).one().trial
    assert "Personne n’a encore fait sa tournée." in client.get(tournee.PATH).text  # un essai ne compte pas


@pytest.mark.exigence("EX-236")
@pytest.mark.parametrize(
    "journal",
    [
        "",
        "pas du json",
        "[" * 9000,
        "[]",
        "{}",
        "[[0, -1]]",
        "[[0, -1, true]]",
        "[[0, -1, 0.5]]",
        "[[0, 2, 5]]",  # sans partir de l'atelier
        "[[5, -1, 0]]",
        "[[0, -1, 0], [2000, 10, 5]]",  # une maison qui n'existe pas
        "[[0, -1, 0], [2000, 2, 6]]",  # plus de bougie qu'une bougie
        "[[0, -1, 0], [75001, 2, 5]]",  # après l'aube
        "[[0, -1, 0], [100, 2, 5]]",  # trop vite
        "[[0, -1, 0], [3000, 2, 5], [2000, 3, 5]]",  # à rebours
        "[[0, -1, 0], [3000, 2, 5], [3100, 2, 5]]",  # deux fois la même maison
        "[[0, -1, 0], [3000, 2, 5], [5000, 3, 5], [7000, 5, 5], [9000, 9, 5], [11000, 8, 5]]",  # cinq paquets à bord
        "[[0, -1, 0]]" + " " * tournee.MAX_JOURNAL,
    ],
)
def test_une_partie_impossible_est_refusee(journal: str):
    with pytest.raises(AdminError):
        tournee.count(journal, False)


@pytest.mark.exigence("EX-236")
def test_pas_plus_de_livraisons_que_de_bougies_allumees():
    assert tournee.wishes_by(0) == tournee.FIRST_WISHES and tournee.wishes_by(2900) == tournee.FIRST_WISHES + 1
    assert 30 < tournee.wishes_by(tournee.DURATION * 1000) < 50
    quatre = [[0, -1, 0], [300, 2, 5], [700, 3, 5], [1000, 5, 5], [1300, 9, 5]]
    with pytest.raises(AdminError):
        tournee.count(json.dumps(quatre), False)
    assert tournee.count(json.dumps(PARTIE), False) == (POINTS, 3) == tournee.count(json.dumps(PARTIE), True)
    vive = [[0, -1, 0], [400, 2, 5]]  # jouable en vif, pas au pas de la version calme
    assert tournee.count(json.dumps(vive), False) == (15, 1)
    with pytest.raises(AdminError):
        tournee.count(json.dumps(vive), True)


@pytest.mark.exigence("EX-236")
def test_le_billet_est_a_celui_qui_joue_et_a_son_heure(db: Session):
    with pytest.raises(AdminError):
        tournee.keep(db, personne(""), "cle", "x", "[]", JOUR, MIDI)
    billet = tournee.ticket("cle", "A", False, MIDI.timestamp() - 80)
    debut, suite = billet.split(".", 1)
    for faux in ("", "x", "é.é", "1.0.a.b", billet[:-1] + "x", "%d.%s" % (int(debut) - 1, suite)):
        with pytest.raises(AdminError):
            tournee.keep(db, personne("A"), "cle", faux, json.dumps(PARTIE), JOUR, MIDI)
    with pytest.raises(AdminError):  # le billet d'un autre
        tournee.keep(db, personne("B"), "cle", billet, json.dumps(PARTIE), JOUR, MIDI)
    with pytest.raises(AdminError):  # une partie oubliée des heures
        jouer(db, "A", PARTIE, duree=3 * 3600)
    assert jouer(db, "A", PARTIE, calme=True, duree=2).score == POINTS  # la version calme va au pas de qui clique
    with pytest.raises(AdminError):
        jouer(db, "A", PARTIE, calme=True, duree=0.2)


@pytest.mark.exigence("EX-236")
def test_le_meilleur_score_les_dix_premiers_et_ma_place(db: Session):
    assert tournee.ranking(db, "A", False) == tournee.Ranking([], None, 0)
    assert jouer(db, "A", PARTIE).record
    moins = jouer(db, "A", PARTIE[:2], apres=10)
    assert not moins.record and moins.best == POINTS
    for n in range(11):  # onze autres, au même score mais après : le premier arrivé reste devant
        jouer(db, "P%02d" % n, PARTIE, apres=20 + n)
    rang = tournee.ranking(db, "P10", False)
    assert rang.players == 12 and len(rang.first) == 10 and rang.first[0].name == "Nom A" and not any(x.mine for x in rang.first)
    assert rang.mine == tournee.Line(12, "Nom P10", POINTS, False, True)
    mieux = jouer(db, "P10", [*PARTIE, [17000, -1, 0], [20000, 7, 5]], calme=True, apres=99)
    assert mieux.record
    rang = tournee.ranking(db, "P10", False)
    assert rang.mine == rang.first[0] == tournee.Line(1, "Nom P10", POINTS + 15, True, True)
    assert tournee.ranking(db, "inconnu", False).mine is None and tournee.ranking(db, "A", True).players == 0
    assert db.scalars(select(TourScore).where(TourScore.login == "A")).one().games == 2
