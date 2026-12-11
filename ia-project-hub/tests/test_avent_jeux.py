"""Deux portes du calendrier de l'avent (03/12/2026) : l'élection (11), trois coeurs par personne et le podium du 21 ;
« Vrai ou faux : l'IA » (23), dix affirmations, l'explication après chaque réponse, la part des collègues en agrégé."""

from __future__ import annotations

import dataclasses
import re
from datetime import date, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from tests.tech import TECH, nommer_tech

from bnp_shared.db import make_engine
from ia_project_hub import election, jobs, langue, vrai_faux
from ia_project_hub.models import AdventAnswer, AdventHeart
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

QUIZ = "/adventcalendar/vrai-ou-faux"


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path))


def navigateur(settings: Settings, jour: int, login: str = "PO-TPRM", lang: str = "fr") -> TestClient:
    client = TestClient(create_app(settings, advent_day=lambda: date(2026, 12, jour)))
    client.cookies.set(langue.COOKIE, lang, domain="testserver.local")
    if login != TECH:
        reponse = client.post("/view-as", data={"login": login, "csrf": jeton(client)}, follow_redirects=False)
        assert reponse.status_code == 303
    return client


def anonyme(settings: Settings, jour: int) -> TestClient:
    reglages = Settings(env="dev", database_url=settings.database_url, secret_key="test", data_dir=settings.data_dir)
    client = TestClient(create_app(reglages, advent_day=lambda: date(2026, 12, jour)))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    return client


def jeton(client: TestClient) -> str:
    found = re.search(r'name="csrf" value="([0-9a-f]+)"', client.get("/index.html").text)
    assert found
    return found.group(1)


def voter(client: TestClient, porte: int, geste: str = "donner", **champs: str):
    data = {"csrf": jeton(client), "porte": porte, "geste": geste, **champs}
    return client.post("/adventcalendar/election", data=data, follow_redirects=False)


def repondre(client: TestClient, cle: str, reponse: str):
    data = {"csrf": jeton(client), "affirmation": cle, "reponse": reponse}
    return client.post(QUIZ, data=data, follow_redirects=False)


def lignes(settings: Settings, quoi) -> list:
    with Session(make_engine(settings.database_url)) as db:
        return list(db.scalars(select(quoi).order_by(quoi.id)))


def semer(settings: Settings, votes: dict) -> None:
    """{porte: nombre de coeurs}, chacun d'une personne différente."""
    with Session(make_engine(settings.database_url)) as db:
        for porte, nombre in votes.items():
            for i in range(nombre):
                login = "P%d-%d" % (porte, i)
                db.add(AdventHeart(login=login, slot=1, door=porte, trial=False, changed_at=datetime(2026, 12, 12)))
        db.commit()


@pytest.mark.exigence("EX-232")
def test_trois_coeurs_a_donner_reprendre_et_deplacer(settings: Settings):
    client = navigateur(settings, 11)
    page = client.get("/adventcalendar").text
    assert 'id="election"' in page and "Il vous reste 3 coeurs." in page
    assert 'data-election-porte="11"' in page and 'data-election-porte="12"' not in page  # pas encore ouverte
    for porte in (1, 5, 11):
        assert voter(client, porte).headers["location"] == "/adventcalendar#election"
    voter(client, 5)  # deux fois la même porte : un seul coeur
    refus = voter(client, 2).headers["location"]
    assert "election_erreur=" in refus and "reprenez-en un d&#39;abord" in client.get(refus.split("#")[0]).text
    voter(client, 5, "reprendre")
    assert "Il vous reste un coeur." in client.get("/adventcalendar").text
    voter(client, 2)
    trouves = lignes(settings, AdventHeart)
    assert [(c.login, c.slot, c.door, c.trial) for c in trouves] == [
        ("PO-TPRM", 1, 1, False),
        ("PO-TPRM", 2, 2, False),
        ("PO-TPRM", 3, 11, False),
    ]
    for mauvaise in (6, 12, 0, 99):
        voter(client, 1, "reprendre")
        assert "election_erreur=" in voter(client, mauvaise).headers["location"], mauvaise
        voter(client, 1)


@pytest.mark.exigence("EX-232")
def test_le_vote_dure_du_11_au_18_et_les_portes_d_apres_sont_hors_concours(settings: Settings):
    assert voter(navigateur(settings, 10), 1).status_code == 404
    assert 'id="election"' not in navigateur(settings, 10).get("/adventcalendar").text
    dernier = navigateur(settings, 18)
    assert voter(dernier, 18).headers["location"] == "/adventcalendar#election"
    apres = navigateur(settings, 19)
    page = apres.get("/adventcalendar").text
    assert "Le vote est clos. Le podium, lundi 21 décembre." in page and "Vous avez donné un coeur." in page
    assert "data-election-porte" not in page and "Demande d&#39;accès</span>" not in page
    assert "election_erreur=" in voter(apres, 18, "reprendre").headers["location"]
    assert [c.door for c in lignes(settings, AdventHeart)] == [18]
    assert voter(navigateur(settings, 21), 1).status_code == 404 and max(election.competing(date(2026, 12, 20))) == 18


@pytest.mark.exigence("EX-232")
def test_personne_ne_voit_les_votes_ni_les_totaux_avant_le_21(settings: Settings):
    semer(settings, {1: 4, 2: 2})
    for jour, login in ((12, "PO-OPS"), (20, TECH)):
        client = navigateur(settings, jour, login)
        for adresse in ("/adventcalendar", "/adventcalendar?apercu=1"):
            page = client.get(adresse).text
            assert "avent-podium" not in page and "4 coeurs" not in page and "election-choisie" not in page, (jour, adresse)


@pytest.mark.exigence("EX-232")
def test_avant_le_11_le_tech_admin_essaie_sans_compter(settings: Settings):
    client = navigateur(settings, 4, TECH)
    assert 'id="election"' not in client.get("/adventcalendar").text
    assert voter(client, 18, apercu="1").headers["location"] == "/adventcalendar?apercu=1#election"
    page = client.get("/adventcalendar?apercu=1").text
    assert 'class="avent-podium"' in page and "Un coeur" in page  # son seul essai
    assert "avent-podium" not in navigateur(settings, 4).get("/adventcalendar?apercu=1").text
    assert [c.trial for c in lignes(settings, AdventHeart)] == [True]
    assert "Il vous reste 3 coeurs." in navigateur(settings, 12, TECH).get("/adventcalendar").text
    assert "avent-podium" not in navigateur(settings, 21, TECH).get("/adventcalendar").text  # jamais compté


@pytest.mark.exigence("EX-232")
def test_il_faut_etre_connecte_pour_voter(settings: Settings):
    client = anonyme(settings, 12)
    page = client.get("/adventcalendar").text
    assert "Connectez-vous pour voter." in page and "data-election-porte" not in page
    assert client.post("/adventcalendar/election", data={"csrf": "x", "porte": 1}).status_code == 403
    assert "election_erreur=" in voter(client, 1).headers["location"] and lignes(settings, AdventHeart) == []


@pytest.mark.exigence("EX-233")
def test_le_podium_et_ses_ex_aequo(settings: Settings):
    semer(settings, {1: 3, 7: 3, 2: 2, 5: 2, 8: 1})
    with Session(make_engine(settings.database_url)) as db:
        assert [(m["rang"], m["coeurs"], m["portes"]) for m in election.podium(db, date(2026, 12, 21))] == [(1, 3, [1, 7]), (3, 2, [2, 5])]
        assert election.podium(db, date(2026, 12, 20)) == []
    page = navigateur(settings, 21).get("/adventcalendar").text
    assert page.index('class="avent-podium"') < page.index('class="avent-plateau"') and 'id="election"' not in page
    podium = page[page.index('class="avent-podium"') : page.index("</section>", page.index('class="avent-podium"'))]
    assert "CTO Office Portal" in podium and "La boîte à idées" in podium and "Votre avis en un clic" not in podium
    assert podium.count("ex aequo") == 2 and "3 coeurs" in podium
    anglais = navigateur(settings, 31, lang="en").get("/adventcalendar").text
    assert "The podium of your favourite doors" in anglais and "The idea box" in anglais


@pytest.mark.exigence("EX-233")
def test_trois_premieres_sans_ex_aequo(settings: Settings):
    semer(settings, {3: 5, 4: 4, 9: 2, 10: 1})
    with Session(make_engine(settings.database_url)) as db:
        assert [m["portes"] for m in election.podium(db, date(2026, 12, 24))] == [[3], [4], [9]]


@pytest.mark.exigence("EX-234")
def test_dix_affirmations_dans_les_deux_langues():
    assert len(vrai_faux.STATEMENTS) == len(vrai_faux.BY_KEY) == 10
    assert sum(1 for s in vrai_faux.STATEMENTS if s["vrai"]) == 5
    for cle in vrai_faux.BY_KEY:
        assert all(vrai_faux.said(cle, "fr")) and all(vrai_faux.said(cle, "en")) and vrai_faux.said(cle, "fr") != vrai_faux.said(cle, "en")
        assert len(cle) <= 40 and "banque" not in " ".join(vrai_faux.said(cle, "fr"))


@pytest.mark.exigence("EX-234")
def test_une_affirmation_a_la_fois_puis_le_score(settings: Settings):
    client = navigateur(settings, 23)
    page = client.get(QUIZ).text
    premiere, seconde = list(vrai_faux.BY_KEY)[:2]
    assert "Affirmation 1 sur 10" in page and "vf-verdict" not in page and "une part de hasard" not in page  # rien avant la réponse
    suite = repondre(client, premiere, "faux").headers["location"]
    page = client.get(suite).text
    assert "Raté." in page and "C’est vrai." in page and "une part de hasard" in page and "Affirmation suivante" in page
    repondre(client, premiere, "vrai")  # la première réponse reste
    assert [a.said for a in lignes(settings, AdventAnswer)] == [False]
    assert "Affirmation 2 sur 10" in client.get(QUIZ).text
    assert "erreur=" in repondre(client, seconde, "peut-être").headers["location"]
    assert "erreur=" in repondre(client, "inconnue", "vrai").headers["location"]
    for cle, trouvee in vrai_faux.BY_KEY.items():
        repondre(client, cle, "vrai" if trouvee["vrai"] else "faux")
    page = client.get(QUIZ).text
    assert "<strong>9</strong> / 10" in page and page.count("<summary>Pourquoi ?") == 10 and page.count("vous aviez dit le contraire.") == 1
    assert "recommencer" not in page
    assert client.post(QUIZ + "/recommencer", data={"csrf": jeton(client)}).status_code == 404
    assert "<strong>9</strong>" in navigateur(settings, 23, lang="en").get(QUIZ).text


@pytest.mark.exigence("EX-234")
def test_la_part_des_collegues_a_partir_de_cinq_reponses(settings: Settings):
    vraie, fausse = "reponses", "mots"
    with Session(make_engine(settings.database_url)) as db:
        for i in range(5):
            for cle, dit in ((vraie, i > 0), (fausse, i < 2), ("age", True)):
                if cle != "age" or i < 4:
                    db.add(AdventAnswer(login="P%d" % i, statement=cle, said=dit, trial=False, answered_at=datetime(2026, 12, 23)))
        db.add(AdventAnswer(login="T", statement=vraie, said=False, trial=True, answered_at=datetime(2026, 12, 5)))
        db.commit()
        assert vrai_faux.wrong(db, "PO-TPRM") == {vraie: 20, fausse: 40}
        assert vrai_faux.wrong(db, "P0") == {}  # les autres seulement : quatre
    client = navigateur(settings, 23)
    assert "des collègues se sont trompés" not in client.get(QUIZ).text
    assert "20 % des collègues se sont trompés." in client.get(repondre(client, vraie, "vrai").headers["location"]).text
    assert "à partir de 5 réponses" in client.get(repondre(client, "age", "vrai").headers["location"]).text


@pytest.mark.exigence("EX-234")
def test_avant_le_23_le_tech_admin_seul_l_essaie(settings: Settings):
    assert navigateur(settings, 22).get(QUIZ).status_code == 404 and repondre(navigateur(settings, 22), "mots", "vrai").status_code == 404
    client = navigateur(settings, 5, TECH)
    repondre(client, "reponses", "vrai")
    assert "Affirmation 2 sur 10" in client.get(QUIZ).text and "Recommencer l’essai" in client.get(QUIZ).text
    assert client.post(QUIZ + "/recommencer", data={"csrf": jeton(client)}, follow_redirects=False).status_code == 303
    assert "Affirmation 1 sur 10" in client.get(QUIZ).text
    repondre(client, "reponses", "faux")
    assert [(a.said, a.trial) for a in lignes(settings, AdventAnswer)] == [(False, True)]
    assert "Affirmation 1 sur 10" in navigateur(settings, 23, TECH).get(QUIZ).text  # l'essai ne compte pas
    assert "Connectez-vous pour répondre." in anonyme(settings, 23).get(QUIZ).text
    assert client.post(QUIZ, data={"csrf": "x"}).status_code == 403
    assert client.post(QUIZ + "/recommencer", data={"csrf": "x"}).status_code == 403


@pytest.mark.exigence("EX-234")
def test_jamais_en_ligne(settings: Settings):
    en_ligne = dataclasses.replace(settings, liens_en_ligne="tprm=https://exemple.test")
    client = TestClient(create_app(en_ligne, advent_day=lambda: date(2026, 12, 23)))
    assert client.get(QUIZ).status_code == 404
    assert voter(client, 1).status_code == 404 and 'id="election"' not in client.get("/adventcalendar?apercu=1").text
