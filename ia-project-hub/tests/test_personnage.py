"""Le personnage de Noël, porte 9 du calendrier de l'avent (09/12/2026) : le quiz, la tête dans le badge du compte, la
répartition de l'équipe sans les noms."""

from __future__ import annotations

import html
import itertools
import logging
import re
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from typing import Sequence

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from tests.tech import TECH, nommer_tech

from bnp_shared.db import make_engine
from ia_project_hub import access, avatars, jobs, langue
from ia_project_hub.access import AdminError
from ia_project_hub.models import AdventCharacter
from ia_project_hub.settings import Settings
from ia_project_hub.site import SITE
from ia_project_hub.ui_web.app import create_app

JOUR = date(2026, 12, 9)
VEILLE = date(2026, 12, 8)
QUIZ = "/adventcalendar/personnage"
GRINCHEUX = (3, 1, 2, 3, 0, 0)
PINGOUIN = (0, 3, 0, 2, 3, 1)


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path))


def jeton(client: TestClient) -> str:
    found = re.search(r'name="csrf" value="([0-9a-f]+)"', client.get("/index.html").text)
    assert found
    return found.group(1)


def navigateur(settings: Settings, jour: date = JOUR, qui: str = "READER", lang: str = "fr") -> TestClient:
    client = TestClient(create_app(settings, advent_day=lambda: jour))
    client.cookies.set(langue.COOKIE, lang, domain="testserver.local")
    assert client.post("/view-as", data={"login": qui, "csrf": jeton(client)}, follow_redirects=False).status_code == 303
    return client


def repondre(client: TestClient, reponses: Sequence[int] = GRINCHEUX):
    donnees = {"csrf": jeton(client), **{"q%d" % (i + 1): str(r) for i, r in enumerate(reponses)}}
    return client.post(QUIZ, data=donnees, follow_redirects=False)


def poster(client: TestClient, chemin: str, **plus: str):
    return client.post(QUIZ + chemin, data={"csrf": jeton(client), **plus}, follow_redirects=False)


def lignes(settings: Settings):
    with Session(make_engine(settings.database_url)) as db:
        return list(db.scalars(select(AdventCharacter).order_by(AdventCharacter.id)))


@pytest.mark.exigence("EX-224")
def test_six_questions_menent_a_chacun_des_huit_personnages():
    assert len(avatars.QUESTIONS) == 6 and len(avatars.HEADS) == 8
    trouves = Counter(avatars.character_of(r) for r in itertools.product(range(4), repeat=6))
    assert set(trouves) == set(avatars.HEADS) and min(trouves.values()) > 4096 / 8 / 2 and max(trouves.values()) < 4096 / 8 * 2
    premiers = Counter(premier for _, reponses in avatars.QUESTIONS for _, premier, _ in reponses)
    seconds = Counter(second for _, reponses in avatars.QUESTIONS for _, _, second in reponses)
    assert set(premiers.values()) == set(seconds.values()) == {3}  # personne n'est avantagé
    for fausses in ((), (0, 0, 0, 0, 0), (0, 0, 0, 0, 0, 4), (0, 0, 0, 0, 0, -1)):
        with pytest.raises(AdminError):
            avatars.character_of(fausses)


@pytest.mark.exigence("EX-224")
def test_le_quiz_se_fait_se_refait_et_ne_garde_pas_les_reponses(settings: Settings, caplog):
    client = navigateur(settings)
    page = client.get(QUIZ).text
    assert page.count("data-perso-question") == 6 and page.count('type="radio"') >= 24 and "Quel personnage de Noël" in page
    with caplog.at_level(logging.INFO):
        assert repondre(client).headers["location"] == QUIZ
    assert "quiz taken by READER" in caplog.text
    [seule] = lignes(settings)
    assert (seule.login, seule.character, seule.head, seule.trial) == ("READER", "grincheux", "", False)
    page = client.get(QUIZ).text
    assert "le grincheux" in page and "Adopter cette tête" in page and "data-perso-question" not in page
    assert "data-perso-question" in client.get(QUIZ + "?refaire=1").text
    repondre(client, PINGOUIN)
    assert [x.character for x in lignes(settings)] == ["pingouin"]
    refus = repondre(client, (0, 0))
    assert "erreur=" in refus.headers["location"] and "Répondez aux six questions." in client.get(refus.headers["location"]).text
    anglais = navigateur(settings, lang="en")
    assert "Adopt this face" in anglais.get(QUIZ).text and "the penguin" in anglais.get(QUIZ).text
    assert client.post(QUIZ, data={"csrf": "faux"}).status_code == 403


@pytest.mark.exigence("EX-224")
def test_avant_le_9_le_tech_admin_seul_l_essaie_et_jamais_en_ligne(settings: Settings):
    lecteur = navigateur(settings, VEILLE)
    assert lecteur.get(QUIZ).status_code == 404 and repondre(lecteur).status_code == 404 and QUIZ not in lecteur.get("/index.html").text
    tech = navigateur(settings, VEILLE, TECH)
    repondre(tech)
    poster(tech, "/adopter")
    assert "avatar-tete" in tech.get("/index.html").text and lignes(settings)[0].trial
    with Session(make_engine(settings.database_url)) as db:
        assert avatars.participants(db) == [] and sum(avatars.spread(db, False).values()) == 0
    jour = navigateur(settings, JOUR, TECH)
    assert "avatar-tete" not in jour.get("/index.html").text  # l'essai ne compte pas le 9
    en_ligne = TestClient(create_app(replace(settings, liens_en_ligne="govco=https://x.example/"), advent_day=lambda: JOUR))
    assert en_ligne.get(QUIZ).status_code == 404 and QUIZ not in en_ligne.get("/index.html").text


@pytest.mark.exigence("EX-225")
def test_la_tete_remplace_les_initiales_partout_puis_on_revient_aux_initiales(settings: Settings):
    client = navigateur(settings)
    avant = {p: client.get(p).text for p in ("/index.html", "/portal", "/adventcalendar")}
    assert all("Faire le quiz du personnage" in page and "avatar-tete" not in page for page in avant.values())
    assert "erreur=" in poster(client, "/adopter").headers["location"]  # rien à adopter avant le quiz
    repondre(client)
    assert poster(client, "/adopter").headers["location"] == QUIZ + "?etat=adoptee"
    for chemin, page in avant.items():
        apres = client.get(chemin).text
        assert apres.count('src="/avatars/grincheux.svg"') == 2, chemin
        assert apres.count('class="avatar-head"') == 2, chemin  # le kit ne pose pas une seconde tête par-dessus
        assert "Refaire le quiz du personnage" in apres and "Revenir à mes initiales" in apres
        nom = r'<summary aria-label="([^"]*)" aria-haspopup="menu">'
        assert re.findall(nom, apres) == re.findall(nom, page)  # le nom accessible ne change pas
    repondre(client, PINGOUIN)  # refaire le quiz ne change pas la tête portée avant de l'adopter
    assert 'src="/avatars/grincheux.svg"' in client.get("/index.html").text
    assert 'src="/avatars/grincheux.svg"' not in navigateur(settings, qui="PO-TPRM").get("/index.html").text
    assert poster(client, "/initiales", retour="/portal").headers["location"] == "/portal"
    assert poster(client, "/initiales", retour="https://ailleurs.example").headers["location"] == "/index.html"
    assert "avatar-tete" not in client.get("/index.html").text


@pytest.mark.exigence("EX-226")
def test_la_repartition_sans_les_noms_et_les_tetes_des_participants(settings: Settings):
    with Session(make_engine(settings.database_url)) as db:
        for login, reponses in (("A1", GRINCHEUX), ("A2", GRINCHEUX), ("A3", PINGOUIN)):
            avatars.answer(db, access.User(login, "Nom de " + login), reponses, datetime(2026, 12, 9), False)
        avatars.adopt(db, access.User("A3", "Nom de A3"), datetime(2026, 12, 9), False)
        db.commit()
        tetes = avatars.participants(db)
        assert [(t["login"], t["head"], t["worn"]) for t in tetes] == [
            ("A1", "grincheux", ""),
            ("A2", "grincheux", ""),
            ("A3", "pingouin", "1"),
        ]
        assert avatars.svg_de(db, "A1") == avatars.svg_de(db, "inconnu") == avatars.svg_de(db, "") == ""
        assert avatars.svg_de(db, "A3") == avatars.svg(SITE, "pingouin") and len(avatars.svg_de(db, "A3")) < 12_000
        with pytest.raises(AdminError):
            avatars.answer(db, access.User("", ""), GRINCHEUX, datetime(2026, 12, 9), False)
    client = navigateur(settings)
    repondre(client)
    page = client.get(QUIZ).text
    assert "4 personnes ont fait le quiz." in page and "Nom de" not in page
    assert re.findall(r'class="perso-nombre">(\d+)', page) == ["3", "1", "0", "0", "0", "0", "0", "0"]
    descriptifs = re.findall(r'class="perso-desc">([^<]*)<', page)  # le descriptif de chaque tête, pas seulement le nombre
    assert len(descriptifs) == 8 and html.unescape(descriptifs[0]) == avatars.HEADS["grincheux"][2][0]


@pytest.mark.exigence("EX-226")
def test_une_adresse_par_tete_et_un_seul_fichier(settings: Settings):
    client = TestClient(create_app(settings, advent_day=lambda: JOUR))
    for cle in avatars.HEADS:
        dessin = client.get("/avatars/%s.svg" % cle)
        assert dessin.status_code == 200 and dessin.headers["content-type"] == "image/svg+xml"
        ET.fromstring(dessin.text)  # noqa: S314  our own file
    assert client.get("/avatars/inconnu.svg").status_code == 404
    feuille = (SITE / avatars.SHEET).read_text(encoding="utf-8")
    assert (
        set(re.findall(r'symbol id="([\w-]+)"', feuille)) == set(avatars.HEADS)
        and "href" not in feuille
        and "style" not in feuille.split("-->")[1]
    )
