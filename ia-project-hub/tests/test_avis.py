"""Votre avis en un clic, porte 8 du calendrier de l'avent (08/12/2026) : les pouces des cartes du CTO Office Portal, lus
par le PO et le tech admin, et le sondage du mois (Bruno, 03/12/2026) avec son compte rendu."""

from __future__ import annotations

import logging
import re
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from typing import List

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from tests.tech import TECH, nommer_tech

from ia_project_hub import access, avent, avis, jobs, langue, sondage
from ia_project_hub.access import AdminError
from ia_project_hub.models import Feedback, SurveyAnswer
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

JOUR = date(2026, 12, 8)
VEILLE = date(2026, 12, 7)
MOT = "<script>alert(1)</script> très pratique"


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)
    found = Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path))
    client = navigateur(found, VEILLE)
    for projet, depot in (("tprm", "tprm-platform"), ("govco", "govco")):
        form = {"csrf": jeton(client), "prod:%s" % depot: "https://%s.example/" % projet, "actifs": "1", "actif:prod:%s" % depot: "on"}
        assert client.post("/reglages/%s" % projet, data=form, follow_redirects=False).status_code == 303
    return found


def navigateur(settings: Settings, jour: date = JOUR, qui: str = "", lang: str = "fr") -> TestClient:
    client = TestClient(create_app(settings, advent_day=lambda: jour))
    client.cookies.set(langue.COOKIE, lang, domain="testserver.local")
    if qui:
        assert client.post("/view-as", data={"login": qui, "csrf": jeton(client)}, follow_redirects=False).status_code == 303
    return client


def jeton(client: TestClient) -> str:
    found = re.search(r'name="csrf" value="([0-9a-f]+)"', client.get("/projets/tprm.html").text)
    assert found
    return found.group(1)


def pouce(client: TestClient, sens: str = "haut", projet: str = "tprm", **plus: str):
    return client.post("/portal/%s/avis" % projet, data={"csrf": jeton(client), "pouce": sens, **plus}, follow_redirects=False)


def lignes(settings: Settings) -> List[Feedback]:
    with Session(create_engine(settings.database_url)) as db:
        return list(db.scalars(select(Feedback).order_by(Feedback.id)))


def repondre(client: TestClient, notes: str = "543", **plus: str):
    donnees = {"csrf": jeton(client), "retour": "/portal", **dict(zip(("overall", "easy", "useful"), notes, strict=False)), **plus}
    return client.post("/sondage", data=donnees, follow_redirects=False)


@pytest.mark.exigence("EX-212")
def test_un_pouce_par_personne_et_par_application_modifiable_et_retirable(settings: Settings, caplog):
    client = navigateur(settings, qui="READER")
    page = client.get("/portal").text
    assert page.count('action="/portal/tprm/avis"') == 1 and "data-avis-apercu" not in page and "Ajouter un mot" not in page
    with caplog.at_level(logging.INFO):
        reponse = pouce(client)
        pouce(client, "bas", mot=MOT)
    assert reponse.status_code == 303 and reponse.headers["location"] == "/portal?appli=tprm&avis=ok#avis-tprm"
    assert "pratique" not in caplog.text and "Feedback on tprm" in caplog.text
    [seule] = lignes(settings)
    assert (seule.login, seule.up, seule.word, seule.trial) == ("READER", False, MOT, False)
    pouce(client, "haut")  # un clic sur la carte ne touche pas au mot
    assert lignes(settings)[0].up and lignes(settings)[0].word == MOT
    pouce(client, "haut", "govco")
    assert len(lignes(settings)) == 2
    page = client.get("/portal?appli=tprm&avis=ok").text
    assert page.count("Votre avis est enregistré. Merci !") == 1 and "Modifier mon mot" in page
    assert "<script>alert(1)" not in page and "&lt;script&gt;alert(1)" in page
    retrait = client.post("/portal/tprm/avis/retirer", data={"csrf": jeton(client)}, follow_redirects=False)
    assert retrait.headers["location"].endswith("avis=retire#avis-tprm")
    assert lignes(settings)[0].removed_at is not None and len(lignes(settings)) == 2  # la ligne reste
    encore = client.post("/portal/tprm/avis/retirer", data={"csrf": jeton(client)}, follow_redirects=False)
    assert "avis_erreur=" in encore.headers["location"] and "Votre avis est déjà retiré." in client.get(encore.headers["location"]).text
    pouce(client, "bas")  # redonné après le retrait : l'ancien mot n'y est plus
    assert lignes(settings)[0].removed_at is None and lignes(settings)[0].word == ""


@pytest.mark.exigence("EX-212")
def test_ce_que_le_formulaire_dit_est_controle(settings: Settings):
    client = navigateur(settings, qui="READER")
    assert "avis_erreur=" in pouce(client, "autre").headers["location"]
    assert "avis_erreur=" in pouce(client, mot="x" * 301).headers["location"]
    assert pouce(client, projet="snow").status_code == 404  # pas sur le portail
    assert client.post("/portal/tprm/avis", data={"csrf": "faux", "pouce": "haut"}).status_code == 403
    assert lignes(settings) == []
    assert pouce(client, mot="x" * 300).headers["location"].endswith("avis=ok#avis-tprm")


@pytest.mark.exigence("EX-212")
def test_sans_connexion_invite_a_se_connecter(settings: Settings):
    anonyme = navigateur(replace(settings, tech_admins_raw=""))
    page = anonyme.get("/portal").text
    assert "Connectez-vous pour donner votre avis." in page and "/portal/tprm/avis" not in page and 'id="sondage"' not in page
    assert "avis_erreur=" in pouce(anonyme).headers["location"] and lignes(settings) == []
    with Session(create_engine(settings.database_url)) as db, pytest.raises(AdminError):
        sondage.answer(db, access.person(), {}, "", JOUR, datetime(2026, 12, 8))


@pytest.mark.exigence("EX-212")
def test_avant_le_8_decembre_le_tech_admin_seul_en_apercu(settings: Settings):
    tech = navigateur(settings, VEILLE)
    page = tech.get("/portal").text
    assert "data-avis-apercu" in page and "visibles de tous le 8 décembre 2026" in page
    assert pouce(tech, mot="Mon essai").status_code == 303 and lignes(settings)[0].trial
    assert "Mon essai" in tech.get("/projets/tprm.html").text
    for qui in ("READER", "PO-TPRM"):
        autre = navigateur(settings, VEILLE, qui)
        assert "/portal/tprm/avis" not in autre.get("/portal").text and pouce(autre).status_code == 404
        assert "Avis des utilisateurs" not in autre.get("/projets/tprm.html").text
    apres = navigateur(settings, JOUR)
    assert "data-avis-apercu" not in apres.get("/portal").text and "Mon essai" not in apres.get("/projets/tprm.html").text
    assert "Preview: feedback will be open to everybody on 8 December 2026" in navigateur(settings, VEILLE, lang="en").get("/portal").text


@pytest.mark.exigence("EX-212")
def test_en_production_la_bascule_du_tech_admin_cache_l_apercu(settings: Settings, monkeypatch):
    monkeypatch.setattr(Settings, "is_production", property(lambda self: True))
    tech = navigateur(settings, VEILLE)
    assert "portail-bascule" in tech.get("/portal").text and "/portal/tprm/avis" in tech.get("/portal").text
    tech.post("/portal/vue", data={"vue": "utilisateurs", "retour": "/portal"}, follow_redirects=False)
    assert "/portal/tprm/avis" not in tech.get("/portal").text
    assert "portail-bascule" not in navigateur(settings, date(2026, 12, 31)).get("/portal").text  # plus rien à révéler


@pytest.mark.exigence("EX-214")
def test_seuls_le_po_et_le_tech_admin_lisent_les_avis(settings: Settings):
    pouce(navigateur(settings, qui="READER"), mot="Le premier mot")
    pouce(navigateur(settings, qui="PO-OPS"), "bas", mot="Le second mot")
    for qui, lit in (("PO-TPRM", True), (TECH, True), ("PO-OPS", False), ("READER", False)):
        page = navigateur(settings, qui=qui).get("/projets/tprm.html").text
        assert ("Le premier mot" in page, "Avis des utilisateurs" in page) == (lit, lit), qui
    page = navigateur(settings, qui="PO-TPRM").get("/projets/tprm.html").text
    assert page.index("Le second mot") < page.index("Le premier mot") and "Sophie Bernard" in page
    assert "1 pouce(s) levé(s), 1 pouce(s) baissé(s)" in page
    assert "Aucun avis pour l&#39;instant." in navigateur(settings, qui="PO-OPS").get("/projets/govco.html").text
    assert "Avis des utilisateurs" not in navigateur(settings).get("/projets/snow.html").text  # pas sur le portail
    anglais = navigateur(settings, qui="PO-TPRM", lang="en").get("/projets/tprm.html").text
    assert "User feedback" in anglais and "1 thumbs up, 1 thumbs down" in anglais
    for n in range(12):
        with Session(create_engine(settings.database_url)) as db:
            avis.give(db, access.person("U%05d" % n, "Personne %d" % n), "tprm", "haut", None, datetime(2026, 12, 8, 8, n), False)
            db.commit()
    assert "Voir les 4 autres avis" in navigateur(settings).get("/projets/tprm.html").text


@pytest.mark.exigence("EX-212")
@pytest.mark.exigence("EX-214")
def test_rien_en_ligne(settings: Settings, monkeypatch):
    pouce(navigateur(settings), mot="Pas en ligne")
    monkeypatch.setattr(Settings, "online_links", property(lambda self: {"tprm-platform": "https://demo.example/"}))
    client = navigateur(settings)
    assert "/portal/tprm/avis" not in client.get("/portal").text and 'id="sondage"' not in client.get("/portal").text
    assert "Pas en ligne" not in client.get("/projets/tprm.html").text
    assert "/admin/avis" not in client.get("/index.html").text and client.get("/admin/avis").status_code == 404
    csrf = re.search(r'name="csrf" value="([0-9a-f]+)"', client.get("/index.html").text)
    assert csrf and client.post("/portal/tprm/avis", data={"csrf": csrf.group(1), "pouce": "haut"}).status_code == 404
    assert client.post("/sondage", data={"csrf": csrf.group(1)}).status_code == 404


@pytest.mark.exigence("EX-213")
def test_les_cinq_premiers_jours_de_chaque_mois():
    assert [d for d in range(1, 32) if sondage.opened(date(2026, 12, d))] == [8, 9, 10, 11, 12]
    assert [d for d in range(1, 32) if sondage.opened(date(2027, 1, d))] == [1, 2, 3, 4, 5]
    assert not sondage.opened(date(2026, 11, 3))


@pytest.mark.exigence("EX-213")
def test_le_sondage_est_propose_a_la_connexion_une_fois_par_jour_jusqu_a_la_reponse(settings: Settings, caplog):
    client = navigateur(settings, qui="READER")
    assert 'id="sondage"' in client.get("/index.html").text and 'id="sondage"' not in client.get("/portal").text  # une seule fois
    demain = navigateur(settings, date(2026, 12, 9), "READER")
    page = demain.get("/portal").text
    assert 'id="sondage"' in page and page.count('type="radio" name="easy"') == 5 and "Êtes-vous content de nos applications" in page
    with caplog.at_level(logging.INFO):
        assert repondre(demain, mot=MOT).headers["location"] == "/portal?sondage=merci"
    assert "pratique" not in caplog.text and "Merci, votre avis du mois" in demain.get("/portal?sondage=merci").text
    assert "sondage_erreur=" in repondre(demain).headers["location"]  # une seule réponse par mois
    plus_tard = navigateur(settings, date(2026, 12, 10), "READER")
    assert 'id="sondage"' not in plus_tard.get("/portal").text
    assert 'id="sondage"' in navigateur(settings, date(2027, 1, 2), "READER").get("/portal").text
    with Session(create_engine(settings.database_url)) as db:
        [seule] = db.scalars(select(SurveyAnswer))
        assert (seule.month, seule.login, seule.overall, seule.easy, seule.useful, seule.word) == ("2026-12", "READER", 5, 4, 3, MOT)


@pytest.mark.exigence("EX-213")
def test_fermer_ecarte_le_sondage_du_mois_et_repondre_plus_tard_le_repropose_le_lendemain(settings: Settings):
    def vu(qui: str, jour: date) -> bool:
        return 'id="sondage"' in navigateur(settings, jour, qui).get("/portal").text

    def choisir(qui: str, choix: str, jour: date = JOUR) -> int:
        client = navigateur(settings, jour, qui)
        return client.post("/sondage/choix", data={"csrf": jeton(client), "choix": choix}).status_code

    page = navigateur(settings, qui="READER").get("/portal").text
    assert "Répondre plus tard" in page and 'data-sondage="/sondage/choix"' in page
    demain, janvier = date(2026, 12, 9), date(2027, 1, 2)
    assert choisir("READER", "later") == 204
    assert not vu("READER", JOUR) and vu("READER", demain)  # un autre navigateur, le même jour : rien
    assert choisir("READER", "closed", demain) == 204
    assert not vu("READER", demain) and not vu("READER", date(2026, 12, 12)) and vu("READER", janvier)
    assert vu("PO-TPRM", JOUR) and 'id="sondage"' in navigateur(settings, demain, "READER").get("/portal?sondage=1").text
    assert choisir("PO-TPRM", "autre") == 400 and choisir("PO-TPRM", "closed", date(2026, 12, 20)) == 404
    assert navigateur(settings).post("/sondage/choix", data={"csrf": "faux", "choix": "closed"}).status_code == 403
    assert repondre(navigateur(settings, demain, "READER")).headers["location"] == "/portal?sondage=merci"  # il peut changer d'avis


@pytest.mark.exigence("EX-213")
def test_une_note_a_chaque_question_et_jamais_vers_un_autre_site(settings: Settings):
    client = navigateur(settings, qui="READER")
    for notes in ("54", "560", "5x5"):
        assert "sondage_erreur=" in repondre(client, notes).headers["location"]
    assert "sondage_erreur=" in repondre(client, mot="x" * 501).headers["location"]
    refus = repondre(client, "54").headers["location"]
    assert "Donnez une note à chaque question." in client.get(refus).text
    assert repondre(client, retour="https://ailleurs.example/").headers["location"] == "/portal?sondage=merci"
    assert client.post("/sondage", data={"csrf": "faux"}).status_code == 403
    ferme = navigateur(settings, date(2026, 12, 20), "READER")
    assert 'id="sondage"' not in ferme.get("/portal?sondage=1").text and repondre(ferme).status_code == 404


@pytest.mark.exigence("EX-215")
def test_le_tech_admin_lit_le_compte_rendu_et_essaie_sans_compter(settings: Settings):
    with Session(create_engine(settings.database_url)) as db:
        for login, notes in (("A00001", (5, 4, 3)), ("A00002", (2, 4, 4))):
            donnees = dict(zip(("overall", "easy", "useful"), map(str, notes), strict=True))
            sondage.answer(db, access.person(login, "Nom " + login), donnees, "Mot " + login, JOUR, datetime(2026, 12, 8, 9))
        sondage.answer(
            db,
            access.person("A00001"),
            {"overall": "4", "easy": "4", "useful": "4"},
            "Mot de janvier",
            date(2027, 1, 2),
            datetime(2027, 1, 2),
        )
        db.commit()
    tech = navigateur(settings, date(2027, 1, 20))
    pouce(tech, "bas")
    assert repondre(tech, "111", mot="Un essai").headers["location"] == "/portal?sondage=merci"
    repondre(tech, "222", mot="Un autre essai")  # l'essai se remplace
    assert "Essai : cette réponse ne comptera pas." in tech.get("/portal?sondage=1").text
    page = tech.get("/admin/avis").text
    assert "janvier 2027" in page and "Mot de janvier" in page and "Un autre essai" not in page and "Mot A00001" not in page
    assert "<strong>4,0</strong> / 5" in page and "(+0,5)" in page and "Prochain sondage : du 1er février 2027 au 5 février 2027" in page
    assert "Pouces du CTO Office Portal" in page and 'href="/projets/tprm.html#avis"' in page
    decembre = tech.get("/admin/avis?mois=2026-12").text
    assert "Mot A00001" in decembre and "Mot A00002" in decembre and "<strong>3,5</strong> / 5" in decembre
    assert "Sondage ouvert du 8 décembre 2026" in navigateur(settings).get("/admin/avis").text
    assert "Next survey: from 8 December 2026" in navigateur(settings, VEILLE, lang="en").get("/admin/avis").text
    for qui in ("PO-TPRM", "READER"):
        autre = navigateur(settings, qui=qui)
        assert autre.get("/admin/avis").status_code == 403 and "/admin/avis" not in autre.get("/index.html").text


@pytest.mark.exigence("EX-212")
def test_la_porte_8_du_calendrier_est_votre_avis():
    porte = avent.BY_DAY[avis.DAY]
    assert porte["fr"][0] == "Votre avis en un clic" and porte["lien"] == "/portal"
    assert len(porte["etapes"]["fr"]) == len(porte["etapes"]["en"]) == 3 and "du 8 au 12" in porte["suite"]["fr"]


@pytest.mark.exigence("EX-259")
def test_le_sondage_dans_une_autre_application(settings: Settings, monkeypatch, caplog):
    reglages = replace(settings, monitoring_token="j" * 32)
    entetes = {"X-Monitoring-Token": "j" * 32}
    client = navigateur(reglages)

    def dire(corps: object, **plus: object):
        return client.post("/health/sondage", json=corps, headers=plus.get("entetes", entetes))  # type: ignore[arg-type]

    personne = {"app": "tprm-platform", "login": "a12345", "name": "Jean Dupont"}
    assert dire({"action": "status", **personne}, entetes={}).status_code == 403
    lu = dire({"action": "status", **personne}).json()
    assert lu["open"] and lu["month"] == "2026-12" and [q["label"] for q in lu["questions"]][0] == "Are you happy with our applications?"
    notes = {"overall": "4", "easy": "2", "useful": "5"}
    refus = dire({"action": "answer", **personne, "stars": {"overall": "9"}, "word": ""})
    assert refus.status_code == 400 and refus.json() == {"detail": "Rate each question."}
    with caplog.at_level(logging.INFO):
        assert dire({"action": "answer", **personne, "stars": notes, "word": MOT}).json() == {"ok": True}
    assert "pratique" not in caplog.text and "answered in tprm-platform" in caplog.text
    assert dire({"action": "status", **personne}).json() == {"open": False}  # répondu là-bas, plus jamais proposé ce mois
    assert dire({"action": "answer", **personne, "stars": notes, "word": ""}).status_code == 400
    autre = {**personne, "login": "D12345"}
    assert dire({"action": "later", **autre}).json() == {"ok": True} and dire({"action": "status", **autre}).json() == {"open": False}
    lendemain = navigateur(reglages, date(2026, 12, 9)).post("/health/sondage", json={"action": "status", **autre}, headers=entetes)
    assert lendemain.json()["open"] is True
    assert dire({"action": "closed", **autre}).json() == {"ok": True} and dire({"action": "status", **autre}).json() == {"open": False}
    mauvais = ([], {"action": "status"}, {"action": "autre", **personne}, {"action": "status", **personne, "login": 3})
    for corps in (*mauvais, {"action": "answer", **personne, "login": "B12345"}, {"action": "status", **personne, "app": "x" * 61}):
        assert dire(corps).status_code == 400, corps
    assert client.post("/health/sondage", content=b"non", headers=entetes).status_code == 400
    assert repondre(navigateur(reglages, qui="READER")).status_code == 303
    page = client.get("/admin/avis").text
    assert "Où les réponses ont été données" in page and "<td>TPRM</td>" in page and "tprm-platform" not in page and "Jean Dupont" in page
    with Session(create_engine(settings.database_url)) as db:
        assert sorted((x.login, x.source) for x in db.scalars(select(SurveyAnswer))) == [("A12345", "tprm-platform"), ("READER", "")]
    ferme = navigateur(reglages, VEILLE)
    assert ferme.post("/health/sondage", json={"action": "status", **personne, "login": "C12345"}, headers=entetes).json() == {
        "open": False
    }
    tard = {"action": "answer", **personne, "login": "C12345", "stars": notes}
    assert ferme.post("/health/sondage", json=tard, headers=entetes).status_code == 400  # fermé : jamais un essai
    monkeypatch.setattr(Settings, "online_links", property(lambda self: {"tprm-platform": "https://demo.example/"}))
    assert navigateur(reglages).post("/health/sondage", json={}, headers=entetes).status_code == 403
