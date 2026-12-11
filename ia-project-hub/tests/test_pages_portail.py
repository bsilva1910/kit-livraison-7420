"""Deux pages du CTO Office Portal du calendrier de l'avent : Quoi de neuf ? (17 décembre 2026) et L'IA à la banque
(18 décembre 2026), avec l'écran du tech admin."""

from __future__ import annotations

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

from bnp_shared.monitoring import Remote
from ia_project_hub import jobs, journal, langue, modifications, outils_ia
from ia_project_hub.models import AiNote, AiTool, Incident, Release
from ia_project_hub.settings import Settings
from ia_project_hub.site import SITE
from ia_project_hub.ui_web.app import create_app

JOUR = date(2026, 12, 18)
LISTE = [
    {"numero": "EX-1", "livraison": 5, "persona": "GOC", "role": "GOC", "veux": "lire", "pour": ""},
    {
        "numero": "EX-2",
        "livraison": 8,
        "persona": "GOC",
        "role": "GOC",
        "veux": "**déposer** un contrat sans le ressaisir (PDF)",
        "pour": "gagner",
    },
    {"numero": "EX-3", "livraison": 8, "persona": "Intégrateur", "role": "intégrateur", "veux": "lire les journaux", "pour": ""},
    {"numero": "EX-4", "livraison": 9, "persona": "GOC", "role": "GOC", "veux": "to export <b>", "pour": "in order to share"},
    {"numero": "EX-5", "livraison": 8, "persona": "GOC", "role": "GOC", "veux": "pas encore validée", "pour": "", "etat": "a-valider"},
]


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)
    liste = [{"fonction": "", "ecran": "", "note": "", "detail": "", "tests": 1, "etat": "validee", **x} for x in LISTE]
    monkeypatch.setattr(modifications, "surveyed", lambda folder: {"tprm": liste})
    found = Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path))
    client = navigateur(found)
    for projet, depot in (("tprm", "tprm-platform"), ("govco", "govco")):
        form = {"csrf": jeton(client), "prod:%s" % depot: "https://%s.example/" % projet, "actifs": "1", "actif:prod:%s" % depot: "on"}
        assert client.post("/reglages/%s" % projet, data=form, follow_redirects=False).status_code == 303
    return found


def navigateur(settings: Settings, jour: date = JOUR, qui: str = "", lang: str = "fr", **plus) -> TestClient:
    client = TestClient(create_app(settings, advent_day=lambda: jour, **plus))
    client.cookies.set(langue.COOKIE, lang, domain="testserver.local")
    if qui:
        assert client.post("/view-as", data={"login": qui, "csrf": jeton(client)}, follow_redirects=False).status_code == 303
    return client


def jeton(client: TestClient) -> str:
    found = re.search(r'name="csrf" value="([0-9a-f]+)"', client.get("/projets/tprm.html").text)
    assert found
    return found.group(1)


def release(version: str, quand: datetime) -> Release:
    return Release(
        project="tprm", depot="tprm-platform", version=version, filename="z", size=1, sha256="0", uploaded_by="x",
        uploaded_at=quand, prod_fetched_at=quand,
    )  # fmt: skip


def incident(cle: str, cause: str = "injoignable", fin: int = 25) -> Incident:
    debut = datetime(2026, 12, 15, 10, 0)
    return Incident(
        key=cle, name=cle, env="prod", kind="appli", cause=cause, detail="secret technique", started_at=debut, seen_at=debut,
        ended_at=datetime(2026, 12, 15, 10, fin) if fin else None, closed_by="", note="", actions="[]", told="[]",
    )  # fmt: skip


def remplir(settings: Settings) -> None:
    with Session(create_engine(settings.database_url)) as db:
        db.add_all([release("0.5.0", datetime(2026, 12, 10, 9)), release("0.8.0", datetime(2026, 12, 14, 9))])
        db.add_all([release("0.8.1", datetime(2026, 12, 14, 18)), release("0.9.0", datetime(2026, 12, 16, 9))])
        db.add_all([incident("tprm:prod"), incident("govco:dev"), incident("govco:prod", "environnement")])
        db.commit()


@pytest.mark.exigence("EX-253")
def test_le_journal_dit_les_mises_en_production_et_les_incidents_clos(settings: Settings):
    client = navigateur(settings, qui="READER")
    assert "Rien pour l" in client.get(journal.PATH).text
    remplir(settings)
    page = client.get(journal.PATH).text
    assert page.index("16 décembre") < page.index("15 décembre") < page.index("14 décembre") < page.index("10 décembre")
    assert "Déposer un contrat sans le ressaisir</span>" in page and "Gagner" in page  # sans l'aparté ni les marques
    assert "lire les journaux" not in page.lower()  # une exigence technique
    assert "Pas encore validée" not in page and "Première mise en production suivie ici." in page
    assert page.count('class="card journal-entree') == 4  # les deux versions du 14 ensemble, avec l'incident du 15
    assert "Indisponible pendant 25 min, rétablie." in page and "secret technique" not in page
    assert "&lt;b&gt;" in page and "<b>" not in page
    assert 'href="/portal/nouveautes"' in client.get("/portal").text
    seul = client.get(journal.PATH + "?appli=govco").text
    assert "Déposer" not in seul and "Rien pour l" in seul
    anglais = navigateur(settings, qui="READER", lang="en").get(journal.PATH + "?appli=tprm").text
    assert "Export &lt;b&gt;" in anglais and "Down for 25 min, restored." in anglais


@pytest.mark.exigence("EX-254")
def test_les_nouveautes_d_une_version(settings: Settings):
    remplir(settings)
    with Session(create_engine(settings.database_url)) as db:
        found = journal.of_version(db, SITE, "tprm-platform", "0.8.1", "fr")
        assert found is not None and found["projet"] == "tprm" and found["premiere"] is False
        assert [x["titre"] for x in found["nouveautes"]] == ["Déposer un contrat sans le ressaisir"]  # type: ignore[attr-defined]
        assert found == {**found, **(journal.of_version(db, SITE, "tprm", "0.8.1", "fr") or {})}
        assert found["journal"] == "/portal/nouveautes?appli=tprm"
        pas_vue = journal.of_version(db, SITE, "tprm", "0.12.0", "en")  # en service, pas encore relevée en prod
        assert pas_vue is not None and pas_vue["nouveautes"] == []
        premiere = journal.of_version(db, SITE, "tprm", "0.5.0", "fr")
        assert premiere is not None and premiere["premiere"] and premiere["nouveautes"] == []
        assert journal.of_version(db, SITE, "inconnue", "0.8.0", "fr") is None
        assert journal.of_version(db, SITE, "tprm", "n'importe quoi", "fr") is None


@pytest.mark.exigence("EX-253", "EX-255")
def test_avant_leur_jour_le_tech_admin_seul_et_jamais_en_ligne(settings: Settings):
    for chemin, veille in ((journal.PATH, date(2026, 12, 16)), (outils_ia.PATH, date(2026, 12, 17))):
        assert navigateur(settings, veille, "READER").get(chemin).status_code == 404
        assert chemin not in navigateur(settings, veille, "READER").get("/portal").text
        page = navigateur(settings, veille, TECH).get(chemin)
        assert page.status_code == 200 and "Aperçu : visible de tous le" in page.text
        assert "Aperçu : visible" not in navigateur(settings, qui="READER").get(chemin).text
        en_ligne = replace(settings, liens_en_ligne="tprm-platform=https://x.example")
        assert navigateur(en_ligne, qui=TECH).get(chemin).status_code == 404
        assert navigateur(en_ligne, qui=TECH).get("/admin/ia").status_code == 404


OUTIL = {"name": "Outil A", "purpose": "Résumer <un> texte", "purpose_en": "Summarise a text", "link": "https://outil.example/"}


def envoyer(client: TestClient, quoi: str, **champs):
    return client.post("/admin/ia/" + quoi, data={"csrf": jeton(client), **champs}, follow_redirects=False)


def lignes(settings: Settings, modele=AiTool) -> List:
    with Session(create_engine(settings.database_url)) as db:
        return list(db.scalars(select(modele).order_by(modele.position, modele.id)))


@pytest.mark.exigence("EX-255")
def test_la_page_part_vide_puis_dit_les_outils_et_les_regles(settings: Settings):
    assert lignes(settings) == [] and lignes(settings, AiNote) == []
    lecteur, tech = navigateur(settings, qui="READER"), navigateur(settings, qui=TECH)
    vide = lecteur.get(outils_ia.PATH).text
    assert "Les outils arrivent" in vide and "Les règles d" not in vide and "/admin/ia" not in vide
    envoyer(tech, "outil", **OUTIL, needs=["resumer", "inconnu"], forbidden="Un mot de passe", forbidden_en="A password")
    envoyer(tech, "outil", name="Outil B", purpose="Coder", purpose_en="Code", needs="coder")
    envoyer(tech, "regle", text="Relire", text_en="Read again", link="https://regle.example/")
    page = lecteur.get(outils_ia.PATH).text
    assert "Résumer &lt;un&gt; texte" in page and "Un mot de passe" in page and "https://regle.example/" in page
    assert "besoin=resumer" in page and "besoin=traduire" not in page  # seuls les besoins servis
    filtree = lecteur.get(outils_ia.PATH + "?besoin=coder").text
    assert "Outil B" in filtree and "Outil A" not in filtree
    anglais = navigateur(settings, qui="READER", lang="en").get(outils_ia.PATH).text
    assert "Summarise a text" in anglais and "Read again" in anglais and "A password" in anglais


@pytest.mark.exigence("EX-255")
def test_nos_applications_qui_utilisent_l_ia(settings: Settings):
    def lire(nom: str, url: str, jeton_lu: str) -> Remote:
        etat = "ok" if nom == "tprm" else "warning"
        detail = "up" if nom == "tprm" else "LLM_ENABLED off"
        return Remote(nom, url, "ok", {"checks": [{"name": "Language model", "status": etat, "detail": detail}]}, "", detailed=True)

    settings = replace(settings, monitoring_token="x" * 40)
    client = navigateur(settings, qui="READER", monitor=lire)
    assert "Nos applications" not in client.get(outils_ia.PATH).text
    client.app.state.read_healths()  # type: ignore[attr-defined]
    page = client.get(outils_ia.PATH).text
    assert page.count("journal-entree") == 1 and "les contrats lus par l" in page
    tech = navigateur(settings, qui=TECH)
    assert envoyer(tech, "appli", project="govco", text="Reformule", text_en="Rewords").status_code == 303
    envoyer(tech, "appli", project="govco", text="Reformule mieux", text_en="Rewords better")
    assert len(lignes(settings, AiNote)) == 1
    assert "Application inconnue" in envoyer(tech, "appli", project="xxx", text="a", text_en="b").text
    assert "Reformule mieux" in client.get(outils_ia.PATH).text
    assert "Reformule mieux" in tech.get("/admin/ia?appli=govco").text


@pytest.mark.exigence("EX-256")
def test_le_tech_admin_ajoute_modifie_ordonne_et_retire(settings: Settings):
    tech = navigateur(settings, qui=TECH)
    assert 'href="/admin/ia"' in tech.get("/index.html").text
    for nom in ("A", "B"):
        assert envoyer(tech, "outil", **{**OUTIL, "name": nom}).headers["location"] == "/admin/ia?etat=ok"
    un, deux = lignes(settings)
    for geste, attendu in (("monter", ["B", "A"]), ("monter", ["B", "A"]), ("descendre", ["A", "B"])):
        assert envoyer(tech, "outil/%d/%s" % (deux.id, geste)).status_code == 303
        assert [x.name for x in lignes(settings)] == attendu
    assert 'value="A"' in tech.get("/admin/ia?outil=%d" % un.id).text
    envoyer(tech, "outil", **{**OUTIL, "name": "A2"}, id=str(un.id))
    assert [x.name for x in lignes(settings)] == ["A2", "B"] and lignes(settings)[0].changed_by == "Morgan Petit"
    assert envoyer(tech, "outil/%d/retirer" % un.id).headers["location"] == "/admin/ia?etat=retire"
    assert len(lignes(settings)) == 2 and "A2" not in tech.get(outils_ia.PATH).text  # la ligne reste
    for champs, motif in (
        ({**OUTIL, "name": " "}, "Donnez le nom"),
        ({**OUTIL, "purpose_en": ""}, "le français et l"),
        ({**OUTIL, "link": "javascript:alert(1)"}, "http:// ou https://"),
        ({**OUTIL, "example": "x" * 1001, "example_en": "y"}, "1000 caractères"),
        ({**OUTIL, "id": str(un.id)}, "existe plus"),
    ):
        refus = envoyer(tech, "outil", **champs)
        assert refus.status_code == 200 and motif in refus.text, motif
        assert 'id="ia-outil" aria-labelledby="ia-outil-titre" data-open-on-load' in refus.text
    assert "existe plus" in envoyer(tech, "outil/999/retirer").text
    assert "existe plus" in envoyer(tech, "outil/%d/autre" % deux.id).text
    assert "existe plus" in envoyer(tech, "autre").text
    envoyer(tech, "regle", text="Relire", text_en="Read again")
    [regle] = lignes(settings, AiNote)
    envoyer(tech, "regle", text="Relire tout", text_en="Read all", id=str(regle.id))
    assert "Relire tout" in tech.get("/admin/ia?regle=%d" % regle.id).text
    lecteur = navigateur(settings, qui="READER")
    assert lecteur.get("/admin/ia").status_code == 403 and envoyer(lecteur, "outil", **OUTIL).status_code == 403
    assert tech.post("/admin/ia/outil", data={"csrf": "faux", **OUTIL}).status_code == 403
