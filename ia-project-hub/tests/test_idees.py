"""La boîte à idées en mode sapin, porte 7 du calendrier de l'avent (7 décembre 2026)."""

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

from ia_project_hub import idees, jobs, langue
from ia_project_hub.models import Idea, IdeaSupport
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

JOUR, VEILLE = date(2026, 12, 7), date(2026, 12, 6)
PHRASE = "<script>alert(1)</script> Un export Excel"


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


def poste(client: TestClient, chemin: str = "", **champs: str):
    return client.post("/portal/idees" + chemin, data={"csrf": jeton(client), **champs}, follow_redirects=False)


def deposer(client: TestClient, phrase: str = "Un export Excel", appli: str = "tprm", pourquoi: str = ""):
    return poste(client, phrase=phrase, appli=appli, pourquoi=pourquoi)


def lignes(settings: Settings) -> List[Idea]:
    with Session(create_engine(settings.database_url)) as db:
        return list(db.scalars(select(Idea).order_by(Idea.id)))


@pytest.mark.exigence("EX-264")
def test_deposer_modifier_et_retirer_son_idee(settings: Settings, caplog):
    lecteur = navigateur(settings, qui="READER")
    assert "Le sapin attend sa première boule." in lecteur.get("/portal/idees").text
    with caplog.at_level(logging.INFO):
        reponse = deposer(lecteur, PHRASE, pourquoi="Pour le   comité\n\n\nmensuel")
    assert reponse.status_code == 303 and reponse.headers["location"] == "/portal/idees?fait=deposee&idee=1#idee-1"
    assert "Excel" not in caplog.text and "deposee by READER" in caplog.text
    [seule] = lignes(settings)
    assert (seule.project, seule.login, seule.why, seule.trial) == ("tprm", "READER", "Pour le comité\nmensuel", False)
    page = navigateur(settings, qui="PO-OPS").get("/portal/idees").text
    assert "<script>alert(1)" not in page and "&lt;script&gt;alert(1)" in page and "Sophie Bernard" in page
    assert "/1/modifier" not in page and "/1/retirer" not in page
    autre = navigateur(settings, qui="PO-OPS")
    assert poste(autre, "/1/modifier", phrase="Pirate", appli="tprm").status_code == 403
    assert poste(autre, "/1/retirer").status_code == 403
    assert poste(lecteur, "/1/modifier", phrase="Un export CSV", appli="nouvelle").status_code == 303
    changee = lignes(settings)[0]
    assert (changee.sentence, changee.project) == ("Un export CSV", "") and changee.changed_at is not None
    assert "fait=retiree" in poste(lecteur, "/1/retirer", retour="tri=date").headers["location"]
    assert lignes(settings)[0].removed_at is not None and "Un export CSV" not in lecteur.get("/portal/idees").text
    assert "plus dans la boîte" in poste(lecteur, "/1/retirer").text
    deposer(lecteur)
    assert poste(navigateur(settings), "/2/retirer").status_code == 303  # le tech admin
    assert lignes(settings)[1].removed_by == "Morgan Petit"


@pytest.mark.exigence("EX-264")
def test_ce_que_le_formulaire_dit_est_controle(settings: Settings):
    client = navigateur(settings, qui="READER")
    for champs in ({"phrase": " "}, {"phrase": "x" * 141}, {"pourquoi": "x" * 601}, {"appli": "snow"}, {"appli": ""}):
        refus = deposer(client, **champs)
        assert refus.status_code == 400 and 'id="idee-deposer" aria-labelledby="idee-deposer-titre" data-open-on-load' in refus.text
        assert 'class="field-error"' in refus.text
    assert "Gardée" in deposer(client, "Gardée", appli="").text  # ce qui était tapé revient
    assert client.post("/portal/idees", data={"csrf": "faux", "phrase": "x"}).status_code == 403
    assert lignes(settings) == []
    anonyme = navigateur(replace(settings, tech_admins_raw=""))
    deposer(client, "Secrète pour les inconnus")
    page = anonyme.get("/portal/idees").text
    assert "Connectez-vous pour lire" in page and "Secrète" not in page
    assert deposer(anonyme).status_code == 400
    assert poste(anonyme, "/1/soutenir").status_code == 400
    assert poste(client, "/1/modifier", phrase="", appli="tprm").status_code == 400
    assert (
        'id="idee-modifier-1" aria-labelledby="idee-modifier-1-titre" data-open-on-load'
        in poste(client, "/1/modifier", phrase="", appli="tprm").text
    )


@pytest.mark.exigence("EX-264")
def test_avant_le_7_le_tech_admin_seul_et_jamais_en_ligne(settings: Settings, monkeypatch):
    tech = navigateur(settings, VEILLE)
    assert "Aperçu : la boîte à idées s&#39;ouvre à tous le 7 décembre 2026" in tech.get("/portal/idees").text
    deposer(tech, "Mon essai")
    assert lignes(settings)[0].trial and "Mon essai" in tech.get("/portal/idees").text
    for qui in ("READER", "PO-TPRM"):
        autre = navigateur(settings, VEILLE, qui)
        assert autre.get("/portal/idees").status_code == 404 and deposer(autre).status_code == 404
        assert "/portal/idees" not in autre.get("/portal").text
    apres = navigateur(settings)
    assert "Mon essai" not in apres.get("/portal/idees").text and "Aperçu" not in apres.get("/portal/idees").text
    en_ligne = navigateur(replace(settings, liens_en_ligne="govco=https://demo.example/"))
    assert en_ligne.get("/portal/idees").status_code == 404 and "/portal/idees" not in en_ligne.get("/portal").text
    monkeypatch.setattr(Settings, "is_production", property(lambda self: True))
    tech.post("/portal/vue", data={"vue": "utilisateurs", "retour": "/portal"}, follow_redirects=False)
    assert tech.get("/portal/idees").status_code == 404 and "/portal/idees" not in tech.get("/portal").text


@pytest.mark.exigence("EX-265")
def test_moi_aussi_une_fois_par_personne_et_tri(settings: Settings):
    lecteur, po = navigateur(settings, qui="READER"), navigateur(settings, qui="PO-OPS")
    deposer(lecteur, "Première")
    deposer(lecteur, "Seconde", "nouvelle")
    assert poste(lecteur, "/1/soutenir").status_code == 400  # la sienne
    reponse = poste(po, "/1/soutenir", retour="tri=date&appli=tprm&autre=x")
    assert reponse.headers["location"] == "/portal/idees?tri=date&appli=tprm&fait=soutien&idee=1#idee-1"
    poste(navigateur(settings), "/1/soutenir")
    page = po.get("/portal/idees").text
    assert 'aria-pressed="true"' in page and page.index('id="idee-1"') < page.index('id="idee-2"')
    recentes = po.get("/portal/idees?tri=date").text
    assert recentes.index('id="idee-2"') < recentes.index('id="idee-1"')
    poste(po, "/1/soutenir")
    with Session(create_engine(settings.database_url)) as db:
        assert len(list(db.scalars(select(IdeaSupport)))) == 2  # la ligne reste
        assert idees.supports(db, "PO-OPS") == ({1: 1}, set())
    poste(po, "/1/soutenir")
    with Session(create_engine(settings.database_url)) as db:
        assert idees.supports(db, "PO-OPS") == ({1: 2}, {1})
    assert 'id="idee-2"' not in po.get("/portal/idees?appli=tprm").text
    assert 'id="idee-1"' not in po.get("/portal/idees?appli=nouvelle").text
    assert "1 idée(s) trouvée(s)" in po.get("/portal/idees?q=SECONDE").text
    assert "Aucune idée ne correspond." in po.get("/portal/idees?etat=retenue").text
    assert 'id="idee-1"' in po.get("/portal/idees?etat=attente&page=99&idee=abc").text


@pytest.mark.exigence("EX-266")
def test_le_po_repond_a_son_application_le_tech_admin_a_une_nouvelle(settings: Settings):
    lecteur = navigateur(settings, qui="READER")
    deposer(lecteur)
    deposer(lecteur, "Un nouvel outil", "nouvelle")
    po, autre, tech = navigateur(settings, qui="PO-TPRM"), navigateur(settings, qui="PO-OPS"), navigateur(settings)
    assert poste(autre, "/1/repondre", etat="retenue", reponse="Oui").status_code == 403
    assert poste(po, "/2/repondre", etat="retenue", reponse="Oui").status_code == 403
    assert "idee-repondre-1" in po.get("/portal/idees").text and "idee-repondre-2" not in po.get("/portal/idees").text
    for champs in ({"etat": "x", "reponse": "Oui"}, {"etat": "etude", "reponse": " "}, {"etat": "etude", "reponse": "x" * 401}):
        refus = poste(po, "/1/repondre", **champs)
        assert refus.status_code == 400 and 'aria-labelledby="idee-repondre-1-titre" data-open-on-load' in refus.text
    assert poste(po, "/1/repondre", etat="etude", reponse="On regarde").status_code == 303
    assert poste(tech, "/2/repondre", etat="non-retenue", reponse="Pas cette année").status_code == 303
    page = lecteur.get("/portal/idees").text
    assert "On regarde" in page and "Camille Durand" in page and "Pas cette année" in page
    assert poste(lecteur, "/1/modifier", phrase="Autre", appli="govco").status_code == 400  # répondue : l'application reste
    assert poste(lecteur, "/1/modifier", phrase="Autre", appli="tprm").status_code == 303
    poste(po, "/1/repondre", etat="retenue", reponse="En janvier")
    assert lignes(settings)[0].state == "retenue"


@pytest.mark.exigence("EX-267")
def test_une_boule_par_idee_et_des_pages(settings: Settings):
    with Session(create_engine(settings.database_url)) as db:
        for i in range(200):
            db.add(Idea(project="", login="X%d" % i, name="X", sentence="Idée %03d" % i, dropped_at=datetime(2026, 12, 7, 9, 0, i % 60)))
        db.commit()
    client = navigateur(settings, qui="READER", lang="en")
    page = client.get("/portal/idees").text
    assert page.count('class="idee-boule ') == 200 and page.count("<article") == idees.PER_PAGE
    assert "200 ideas on the tree" in page and "Page 1 of 9" in page
    assert 'id="idee-60"' in client.get("/portal/idees?idee=60").text  # de la boule à sa page
    assert 'aria-current="page">Idea box</a>' in page and 'href="/portal/idees"' in client.get("/portal").text


@pytest.mark.exigence("EX-267")
def test_un_filtre_estompe_les_autres_boules_et_l_idee_deposee_s_accroche(settings: Settings):
    client = navigateur(settings, qui="READER")
    ou = deposer(client, "Pour tous", "transverse").headers["location"]
    deposer(client, "Un outil", "nouvelle")
    page = client.get(ou.split("#")[0]).text
    assert page.count("idee-posee") == 1 and "Toutes les applications" in page and "ajoutez vos idées" in page
    page = client.get("/portal/idees?appli=transverse").text
    assert page.count('class="idee-boule ') == 2 and page.count("idee-cachee") == 1
    assert poste(navigateur(settings, qui="PO-TPRM"), "/1/repondre", etat="retenue", reponse="Oui").status_code == 403
    assert poste(navigateur(settings), "/1/repondre", etat="retenue", reponse="Oui").status_code == 303


@pytest.mark.exigence("EX-267")
@pytest.mark.parametrize("nombre", [0, 1, 2, 3, 20, 200, 400, 900])
def test_les_boules_tiennent_sur_le_sapin_sans_se_couvrir(nombre: int):
    boules = list(idees.balls(range(1, nombre + 1)).values())
    assert len(boules) == min(nombre, idees.PLACES)
    for rang, (x, y, rayon) in enumerate(boules):
        assert x - rayon > 0 and x + rayon < 600 and 60 < y < 660
        assert all((x - a) ** 2 + (y - b) ** 2 >= (2 * rayon) ** 2 * 0.95 for a, b, _ in boules[:rang])


@pytest.mark.exigence("EX-267")
def test_une_boule_garde_sa_place():
    avant, apres = idees.balls([3, 5, 9]), idees.balls([5, 9, 10, 605])
    assert avant[5][:2] == apres[5][:2] and avant[9][:2] == apres[9][:2] and len(apres) == 4
    assert len(set(apres.values())) == 4
