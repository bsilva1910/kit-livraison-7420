"""Une question au PO (porte 10 du calendrier de l'avent, 10/12/2026) et la demande d'accès (porte 19, 19/12/2026) : posées
sur le CTO Office Portal, lues et répondues par le PO dans le hub, la réponse lue par leur auteur sur le portail."""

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

from bnp_shared import acces
from ia_project_hub import acces_demandes, access, avent, jobs, langue, questions, vitrine
from ia_project_hub.access import AdminError
from ia_project_hub.models import AccessRequest, Question
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

VEILLE, DIX, DIXNEUF = date(2026, 12, 9), date(2026, 12, 10), date(2026, 12, 19)
TEXTE = "Comment exporter la liste des fournisseurs ?\n<script>alert(1)</script>"
QUAND = datetime(2026, 12, 10, 9)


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
    for projet, depot in (("tprm", "tprm-platform"), ("govco", "govco"), ("hub", "ia-project-hub")):
        form = {"csrf": jeton(client), "prod:%s" % depot: "https://%s.example/" % projet, "actifs": "1", "actif:prod:%s" % depot: "on"}
        assert client.post("/reglages/%s" % projet, data=form, follow_redirects=False).status_code == 303
    return found


def navigateur(settings: Settings, jour: date = DIX, qui: str = "", lang: str = "fr", **plus) -> TestClient:
    client = TestClient(create_app(settings, advent_day=lambda: jour, **plus))
    client.cookies.set(langue.COOKIE, lang, domain="testserver.local")
    if qui:
        assert client.post("/view-as", data={"login": qui, "csrf": jeton(client)}, follow_redirects=False).status_code == 303
    return client


def corps(page: str) -> str:
    return page.split("<main", 1)[1]


def jeton(client: TestClient) -> str:
    found = re.search(r'name="csrf" value="([0-9a-f]+)"', client.get("/projets/tprm.html").text) or re.search(
        r'name="csrf" value="([0-9a-f]+)"', client.get("/portal").text
    )
    assert found
    return found.group(1)


def poser(client: TestClient, texte: str = TEXTE, projet: str = "tprm", **plus: str):
    return client.post("/portal/%s/questions" % projet, data={"csrf": jeton(client), "texte": texte, **plus}, follow_redirects=False)


def repondre(client: TestClient, numero: int, reponse: str = "Par le bouton Excel.", **plus: str):
    donnees = {"csrf": jeton(client), "reponse": reponse, **plus}
    return client.post("/demandes/questions/%d" % numero, data=donnees, follow_redirects=False)


def demander(client: TestClient, motif: str = "Je suis les contrats", projet: str = "tprm"):
    return client.post("/portal/%s/acces" % projet, data={"csrf": jeton(client), "motif": motif}, follow_redirects=False)


def decider(client: TestClient, numero: int, decision: str, mot: str = ""):
    donnees = {"csrf": jeton(client), "decision": decision, "mot": mot}
    return client.post("/demandes/acces/%d" % numero, data=donnees, follow_redirects=False)


def lignes(settings: Settings, quoi) -> List:
    with Session(create_engine(settings.database_url)) as db:
        return list(db.scalars(select(quoi).order_by(quoi.id)))


@pytest.mark.exigence("EX-227")
def test_poser_une_question_depuis_la_carte_et_lire_la_reponse(settings: Settings, caplog):
    client = navigateur(settings, qui="READER")
    assert 'href="/portal/tprm/questions"' in client.get("/portal").text
    assert 'href="/portal/tprm/questions"' in client.get("/portal/tprm").text
    with caplog.at_level(logging.INFO):
        reponse = poser(client)
    assert reponse.headers["location"] == "/portal/tprm/questions?demande=envoyee"
    assert "fournisseurs" not in caplog.text and "on tprm asked by READER" in caplog.text
    page = client.get(reponse.headers["location"]).text
    assert "Votre question est envoyée au PO." in page and "En attente du PO" in page
    assert "<script>alert(1)" not in page and "&lt;script&gt;alert(1)" in page
    [posee] = lignes(settings, Question)
    assert (posee.login, posee.project, posee.source, posee.trial, posee.published_at) == ("READER", "tprm", "portail", False, None)
    assert repondre(navigateur(settings, qui="PO-TPRM"), posee.id).headers["location"] == "/demandes?vue=questions&etat=repondue"
    assert "1 réponse(s) à lire" in client.get("/portal").text
    page = client.get("/portal/tprm/questions").text
    assert "Par le bouton Excel." in page and "Réponse de Camille Durand" in page and "Nouvelle réponse" in page
    assert "à lire" not in client.get("/portal").text  # lue
    assert "Nouvelle réponse" not in client.get("/portal/tprm/questions").text
    autre = navigateur(settings, qui="PO-OPS")  # ni l'auteur, ni le PO de l'application, rien n'est public
    assert "bouton Excel" not in autre.get("/portal/tprm/questions").text


@pytest.mark.exigence("EX-227")
def test_ce_que_la_question_dit_est_controle(settings: Settings):
    client = navigateur(settings, qui="READER")
    assert poser(client, " \n ").status_code == 422 and poser(client, "x" * 1001).status_code == 422
    assert poser(client, projet="snow").status_code == 404
    assert client.post("/portal/tprm/questions", data={"csrf": "faux", "texte": "x"}).status_code == 403
    assert lignes(settings, Question) == []
    poser(client)
    refus = poser(client)
    assert refus.status_code == 422 and "Cette question est déjà posée" in refus.text and len(lignes(settings, Question)) == 1
    with Session(create_engine(settings.database_url)) as db:
        for i in range(questions.WAITING_MAX - 1):
            questions.ask(db, "READER", "", "tprm", "Question %d" % i, QUAND, source="appli")
        with pytest.raises(AdminError, match="sans réponse"):
            questions.ask(db, "READER", "", "tprm", "Une de trop", QUAND)
        questions.ask(db, "READER", "", "govco", "Ailleurs", QUAND)
        with pytest.raises(AdminError):
            questions.ask(db, "", "", "tprm", "Sans nom", QUAND)
        assert questions.mine(db, "", "tprm") == [] and questions.news(db, "") == {} and acces_demandes.mine(db, "") == {}


@pytest.mark.exigence("EX-228")
def test_les_questions_deja_repondues_qui_ressemblent_d_abord(settings: Settings):
    po = navigateur(settings, qui="PO-TPRM")
    poser(navigateur(settings, qui="PO-OPS"), "Comment faire un export des fournisseurs, moi Julien ?")
    repondre(po, 1, "Le bouton Excel.", publier="1", question_publiee="Exporter les fournisseurs vers Excel ?")
    poser(navigateur(settings, qui="PO-OPS"), "Les fournisseurs archivés s'exportent ?")
    repondre(po, 2, "Réponse privée.")
    client = navigateur(settings, qui="READER")
    avant = poser(client)
    assert avant.status_code == 200 and "Ces questions ont déjà leur réponse" in avant.text
    assert "Exporter les fournisseurs vers Excel ?" in avant.text and "Julien" not in corps(avant.text)
    assert "Réponse privée." not in avant.text and "Envoyer quand même" in avant.text
    assert len(lignes(settings, Question)) == 2  # rien d'envoyé
    assert poser(client, confirme="1").status_code == 303 and len(lignes(settings, Question)) == 3
    assert poser(client, "Où changer mon mot de passe ?").status_code == 303  # rien qui ressemble
    assert questions.words("Les exports de l'Éditeur") == {"export", "editeur"}
    assert questions.score(set(), "a", "b") == 0.0


@pytest.mark.exigence("EX-229")
def test_le_po_et_le_tech_admin_lisent_avec_un_compteur_et_repondent(settings: Settings):
    client = navigateur(settings, qui="READER")
    poser(client)
    po = navigateur(settings, qui="PO-TPRM")
    assert "1 en attente" in po.get("/index.html").text and 'href="/demandes"' in po.get("/portal").text
    page = po.get("/demandes").text
    assert "Sophie Bernard" in page and "Comment exporter" in page and "&lt;script&gt;" in page and "Demandes d&#39;accès" not in page
    assert "1 en attente" in navigateur(settings, qui=TECH).get("/demandes").text
    autre = navigateur(settings, qui="PO-OPS")
    assert "Comment exporter" not in autre.get("/demandes").text and "en attente</" not in autre.get("/index.html").text
    assert repondre(autre, 1).status_code == 404 and client.get("/demandes").status_code == 403
    assert repondre(client, 1).status_code == 404 and repondre(po, 99).status_code == 404
    assert po.post("/demandes/questions/1", data={"csrf": "faux", "reponse": "x"}).status_code == 403
    vide = repondre(po, 1, " ")
    assert vide.status_code == 422 and "Écrivez votre réponse." in vide.text
    assert repondre(po, 1, "x" * 3001).status_code == 422
    assert repondre(po, 1, publier="1", question_publiee="x" * 1001).status_code == 422
    assert repondre(po, 1).status_code == 303
    page = po.get("/demandes?etat=repondue").text
    assert "La réponse est enregistrée" in page and "Déjà répondues" in page and "Privée" in page
    assert "en attente<" not in page
    avant = lignes(settings, Question)[0].answered_at
    repondre(po, 1, publier="1")  # publiée ensuite : la réponse n'est pas une nouvelle réponse
    assert lignes(settings, Question)[0].answered_at == avant
    with Session(create_engine(settings.database_url)) as db, pytest.raises(AdminError):
        questions.reply(db, access.person("READER"), db.get(Question, 1), "Non", False, "", QUAND)
    with Session(create_engine(settings.database_url)) as db, pytest.raises(AdminError):
        acces_demandes.decide(db, access.person("READER"), AccessRequest(project="tprm"), "acceptee", "", QUAND)


@pytest.mark.exigence("EX-230")
def test_rien_n_est_public_avant_que_le_po_le_publie_et_jamais_l_auteur(settings: Settings):
    poser(navigateur(settings, qui="READER"), "Ma question à moi, Sophie")
    po = navigateur(settings, qui="PO-TPRM")
    repondre(po, 1, "Sa réponse")
    autre = navigateur(settings, qui="PO-OPS")
    assert "Sa réponse" not in autre.get("/portal/tprm/questions").text
    repondre(po, 1, "Sa réponse", publier="1", question_publiee="La question de tous")
    page = autre.get("/portal/tprm/questions").text
    assert "La question de tous" in page and "Sa réponse" in page and "Sophie" not in corps(page) and "READER" not in corps(page)
    assert "Ma question à moi" in navigateur(settings, qui="READER").get("/portal/tprm/questions").text
    assert "Publiée" in po.get("/demandes").text
    repondre(po, 1, "Sa réponse")  # décochée : retirée
    assert "Sa réponse" not in autre.get("/portal/tprm/questions").text


@pytest.mark.exigence("EX-231")
def test_demander_un_acces_et_suivre_son_etat(settings: Settings, caplog):
    client = navigateur(settings, DIXNEUF, "READER")
    page = client.get("/portal").text
    assert 'action="/portal/tprm/acces"' in page and 'action="/portal/hub/acces"' not in page
    with caplog.at_level(logging.INFO):
        reponse = demander(client, "Je <b>suis</b> les contrats")
    assert "suis" not in caplog.text and "Access to tprm asked by READER" in caplog.text
    assert reponse.headers["location"] == "/portal?appli=tprm&demande=acces#demandes-tprm"
    page = client.get("/portal?appli=tprm&demande=acces").text
    assert "Votre demande est envoyée au PO." in page and "En attente du PO" in page and 'action="/portal/tprm/acces"' not in page
    assert 'action="/portal/govco/acces"' in page
    assert demander(client).status_code == 422  # déjà en cours
    po = navigateur(settings, DIXNEUF, "PO-TPRM")
    assert "1 en attente" in po.get("/index.html").text
    ecran = po.get("/demandes?vue=acces").text
    assert "Sophie Bernard" in ecran and "&lt;b&gt;suis" in ecran and "Accepter n&#39;ouvre pas" in ecran.replace("'", "&#39;")
    assert decider(po, 1, "ouverte").status_code == 422  # pas encore acceptée
    assert decider(po, 1, "acceptee", "Bienvenue").headers["location"] == "/demandes?vue=acces&etat=decidee"
    ecran = po.get("/demandes?vue=acces").text
    assert 'href="https://tprm.example/admin/people"' in ecran and "1 en attente" in ecran
    page = client.get("/portal").text
    assert "Acceptée, accès à ouvrir par le PO" in page and "Bienvenue" in page  # rien ne laisse croire qu'il est ouvert
    assert decider(po, 1, "refusee", "non").status_code == 422
    assert decider(po, 1, "ouverte").status_code == 303
    assert "Accès ouvert par le PO" in client.get("/portal").text and "en attente<" not in po.get("/index.html").text
    assert lignes(settings, AccessRequest)[0].state == "ouverte"
    assert "Déjà traitées" in po.get("/demandes?vue=acces").text


@pytest.mark.exigence("EX-231")
def test_un_refus_dit_pourquoi_et_la_demande_se_refait(settings: Settings):
    client = navigateur(settings, DIXNEUF, "READER")
    assert demander(client, " ").status_code == 422 and demander(client, "x" * 301).status_code == 422
    assert demander(client, projet="snow").status_code == 404 and demander(client, projet="hub").status_code == 404
    assert client.post("/portal/tprm/acces", data={"csrf": "faux", "motif": "x"}).status_code == 403
    demander(client)
    po = navigateur(settings, DIXNEUF, "PO-TPRM")
    assert decider(po, 1, "refusee").status_code == 422 and decider(po, 1, "refusee", "x" * 301).status_code == 422
    assert decider(po, 1, "autre").status_code == 422 and decider(navigateur(settings, DIXNEUF, "PO-OPS"), 1, "acceptee").status_code == 404
    assert decider(po, 1, "refusee", "Réservé au GOC").status_code == 303
    page = client.get("/portal").text
    assert "Refusée" in page and "Réservé au GOC" in page and 'action="/portal/tprm/acces"' in page
    assert demander(client).status_code == 303 and len(lignes(settings, AccessRequest)) == 2


@pytest.mark.exigence("EX-231")
def test_avec_le_sso_seulement_sans_acces(settings: Settings, monkeypatch):
    """La carte dit l'accès que l'application donne : la demande ne se montre, et ne passe, que sans accès."""
    from bnp_shared import sso

    prod = replace(settings, monitoring_token="k" * 32)
    personne = sso.Identity(login="SOPHIE.B", name="Sophie", uid="U12345", email="s@example.org", received="")
    monkeypatch.setattr(sso, "identity_of", lambda *_: personne)

    def lecteur(url, *_):
        return acces.Access("govco" in url, ("reader",) if "govco" in url else (), ("Lecteur",) if "govco" in url else ())

    monkeypatch.setattr(vitrine.Accesses, "of", lambda self, urls, who, token: {k: lecteur(u) for k, u in urls.items()})
    client = navigateur(replace(prod, auth_mode="sso"), DIXNEUF)
    page = client.get("/portal").text
    assert 'action="/portal/tprm/acces"' in page and 'action="/portal/govco/acces"' not in page
    assert demander(client, projet="govco").status_code == 409 and demander(client).status_code == 303
    [seule] = lignes(settings, AccessRequest)
    assert seule.email == "s@example.org"


@pytest.mark.exigence("EX-227")
@pytest.mark.exigence("EX-231")
def test_avant_le_jour_le_tech_admin_seul_en_apercu(settings: Settings):
    tech = navigateur(settings, VEILLE, TECH)
    page = tech.get("/portal").text
    assert "les questions au PO seront visibles de tous le 10 décembre 2026" in page
    assert "les demandes d'accès seront visibles de tous le 19 décembre 2026" in page.replace("&#39;", "'")
    assert poser(tech, "Mon essai").status_code == 303 and lignes(settings, Question)[0].trial
    assert "Mon essai" in tech.get("/demandes").text and "seulement vos essais" in tech.get("/demandes").text
    assert demander(tech).status_code == 303 and lignes(settings, AccessRequest)[0].trial
    for qui in ("READER", "PO-TPRM"):
        client = navigateur(settings, VEILLE, qui)
        page = client.get("/portal").text
        assert "portail-demandes" not in page and "/demandes" not in page
        assert client.get("/portal/tprm/questions").status_code == 404 and poser(client).status_code == 404
        assert demander(client).status_code == 404 and repondre(client, 1).status_code == 404
    assert navigateur(settings, VEILLE, "PO-TPRM").get("/demandes").status_code == 404
    assert "Mon essai" not in navigateur(settings, DIX, TECH).get("/demandes").text  # un essai ne se montre plus
    assert repondre(navigateur(settings, DIX, TECH), 1).status_code == 404
    dix = navigateur(settings, DIX, "READER").get("/portal").text  # les questions pour tous, pas encore les accès
    assert "/portal/tprm/questions" in dix and "/portal/tprm/acces" not in dix
    assert avent.revealed(questions.DAY, DIX) and avent.revealed(acces_demandes.DAY, DIXNEUF)


@pytest.mark.exigence("EX-227")
def test_jamais_en_ligne_ni_sans_connexion_et_en_anglais(settings: Settings):
    en_ligne = navigateur(replace(settings, liens_en_ligne="tprm-platform=https://demo.example/"), DIXNEUF)
    assert "portail-demandes" not in en_ligne.get("/portal").text and en_ligne.get("/portal/tprm/questions").status_code == 404
    assert "/demandes" not in en_ligne.get("/index.html").text
    anonyme = navigateur(replace(settings, tech_admins_raw=""), DIXNEUF)
    assert "Connectez-vous pour demander l'accès" in anonyme.get("/portal").text.replace("&#39;", "'")
    assert "Connectez-vous pour poser une question." in anonyme.get("/portal/tprm/questions").text
    assert poser(anonyme).status_code == 422 and demander(anonyme).status_code == 422
    assert navigateur(settings, DIX).get("/portal/inconnue/questions").status_code == 404
    anglais = navigateur(settings, DIXNEUF, "PO-TPRM", lang="en")
    assert "A question for the PO?" in anglais.get("/portal").text and "Questions about TPRM" in anglais.get("/portal/tprm/questions").text
    assert "Access requests" in anglais.get("/demandes").text


@pytest.mark.exigence("EX-227")
def test_la_vue_des_utilisateurs_cache_l_apercu(settings: Settings, monkeypatch):
    monkeypatch.setattr(Settings, "is_production", property(lambda self: True))
    tech = navigateur(settings, VEILLE, "TECH")
    assert "portail-demandes" in tech.get("/portal").text
    tech.post("/portal/vue", data={"vue": "utilisateurs", "retour": "/portal"}, follow_redirects=False)
    assert "portail-demandes" not in tech.get("/portal").text and tech.get("/portal/tprm/questions").status_code == 404
