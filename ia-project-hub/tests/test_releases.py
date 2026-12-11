"""Atelier du 21/10/2026 : ce que seul le serveur sait d'un projet (statut, PO, chiffres, builds de prod, connecteurs,
usage de la production) et les releases du hub de production (un zip déposé, demandé en dev puis en prod, que le job
Jenkins de l'intégrateur lit dans le dossier releases du serveur, un sous-dossier par projet, avec a-livrer.json ;
l'audit ; trois zips gardés par projet)."""

from __future__ import annotations

import io
import json
import time
import zipfile
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from tests.tech import TECH, nommer_tech

from bnp_shared.db import make_engine
from bnp_shared.monitoring import Remote
from ia_project_hub import access, flotte, jobs, langue, modifications, portail, releases
from ia_project_hub.access import AdminError
from ia_project_hub.models import Release, ReleaseEvent
from ia_project_hub.settings import Settings, load_settings
from ia_project_hub.site import SITE
from ia_project_hub.ui_web.app import create_app

REPORT = {
    "schema": 1,
    "status": "ok",
    "version": "0.78.0",
    "shared": "0.10.0",
    "env": "prod",
    "at": "2026-10-21T08:00:00",
    "connectors": [
        {"connector": "sqlserver", "target": "Référentiel fournisseurs", "status": "ok"},
        {"connector": "sharepoint", "target": "Contrats", "status": "error"},
    ],
    "sources": [{"name": "Contrats signés", "status": "warning"}],
    "usage": {"days": 30, "users": 42, "returning": 17, "minutes": 1260},
}


def zip_de(depot: str = "tprm-platform", version: str = "0.79.0", dossier: str = "", variables: str = "", migrations: tuple = ()) -> bytes:
    """Le même zip à chaque appel : ses fichiers ont une date fixe (writestr d'un nom les date de l'instant, à 2 secondes
    près : deux appels de part et d'autre d'un pas donnaient deux zips différents, l'échec intermittent du 21/10/2026)."""
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        fichiers = [
            (dossier + "pyproject.toml", '[project]\nname = "%s"\nversion = "%s"\n' % (depot, version)),
            (dossier + "README.md", "Lisez-moi"),
        ]
        fichiers += [(dossier + "migrations/versions/%s_x.py" % n, "revision = '%s'\n" % n) for n in migrations]
        for nom, texte in fichiers + ([("VARIABLES-A-REPORTER.txt", variables)] if variables else []):
            archive.writestr(zipfile.ZipInfo(nom, date_time=(2026, 10, 21, 12, 0, 0)), texte)
    return data.getvalue()


DEV = {"version": "0.79.0"}  # ce que le dev de TPRM répond au monitoring ; un test le change quand Jenkins y a livré
PROTO = {"version": "0.37.0"}  # ce que le proto de TPRM répond à sa fiche


def lu(name: str, url: str, token: str) -> Remote:
    if "tprm.example" in url:
        return Remote(name, url, "ok", REPORT, "")
    if ":8797" in url:  # le dev de TPRM, à l'adresse du poste
        return Remote(
            name,
            url,
            "ok",
            dict(REPORT, version=DEV["version"], usage=None, env="dev", started_at=DEV.get("started_at", "2026-10-01T00:00:00")),
            "",
        )
    if ":8796" in url:  # le proto de TPRM, à l'adresse du poste
        return Remote(name, url, "ok", dict(REPORT, version=PROTO["version"], usage=None, env="dev"), "", detailed=False)
    return Remote(name, url, "error", None, "not reachable: refused")


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)  # le tech admin vient de TECH_ADMINS seul (30/11/2026)
    return Settings(
        tech_admins_raw=TECH,
        env="dev",
        database_url=url,
        secret_key="test",
        data_dir=str(tmp_path),
        release_asked=True,
        app_base_url="https://hub.example",
    )


def a_livrer(settings: Settings) -> list:
    """Ce que lit le job Jenkins : a-livrer.json, dans le dossier releases du serveur (26/10/2026)."""
    return json.loads((Path(settings.data_dir) / "releases" / "a-livrer.json").read_text(encoding="utf-8"))["a_livrer"]


def navigateur(settings: Settings, qui: str = "TECH", langue_choisie: str = "fr") -> TestClient:
    client = TestClient(create_app(settings, monitor=lu))
    client.cookies.set(langue.COOKIE, langue_choisie, domain="testserver.local")
    page = client.get("/index.html").text
    jeton = page.split('name="csrf" value="', 1)[1].split('"', 1)[0]
    client.post("/view-as", data={"login": qui, "csrf": jeton})
    return client


def jeton(page: str) -> str:
    return page.split('name="csrf" value="', 1)[1].split('"', 1)[0]


def regler_prod(client: TestClient) -> None:
    page = client.get("/projets/tprm.html").text
    client.post("/reglages/tprm", data={"csrf": jeton(page), "prod:tprm-platform": "https://tprm.example"})


def deposer(client: TestClient, data: bytes, nom: str = "tprm-platform-L79-20261021-0930.zip", projet: str = "tprm"):
    page = client.get("/projets/%s-release.html" % projet).text
    return client.post(
        "/releases/%s/deposer" % projet, data={"csrf": jeton(page)}, files={"zip": (nom, data, "application/zip")}, follow_redirects=False
    )


@pytest.mark.exigence("EX-050", "EX-061")
def test_le_resume_nomme_le_po_et_ses_co_po_avec_teams(settings: Settings):
    client = navigateur(settings)
    page = client.get("/admin/acces").text
    client.post(
        "/admin/acces",
        data={
            "csrf": jeton(page),
            "login": "PO-TPRM",
            "name": "Camille Durand",
            "role": "po",
            "projets": ["tprm"],
            "email": "camille.durand@example.invalid",
        },
    )
    client.post("/admin/acces", data={"csrf": jeton(page), "login": "C22222", "name": "Alex Co", "role": "po", "projets": ["tprm", "e2e"]})
    resume = client.get("/projets/tprm.html").text
    assert (
        '<span class="po-nom">Alex Co</span><span class="po-nom">Camille Durand <a class="small" '
        'href="https://teams.microsoft.com/l/chat/0/0?users=camille.durand%40example.invalid"'
    ) in resume
    assert '<span class="po-nom">Morgan Petit' not in resume  # le tech admin n'est pas nommé PO
    assert "Pas encore désigné" in client.get("/projets/hc.html").text
    refus = client.post("/admin/acces", data={"csrf": jeton(page), "login": "X", "role": "reader", "email": "pas-un-mail"})
    assert "Adresse e-mail illisible : pas-un-mail" in refus.text


@pytest.mark.exigence("EX-061")
def test_le_sso_donne_l_e_mail_d_une_personne_declaree(settings: Settings):
    from bnp_shared import sso

    with Session(make_engine(settings.database_url)) as db:
        identity = sso.Identity(
            received={},
            login="cdurand",
            name="Camille Durand",
            email="camille@example.invalid",
            given_name="Camille",
            family_name="Durand",
            uid="PO-TPRM",
        )
        assert access.remember(db, access.signed_in(identity), datetime(2026, 10, 26, 9, 5))
        inconnue = replace(identity, uid="NOBODY", login="nobody")
        assert not access.remember(db, access.signed_in(inconnue), datetime.now())  # personne de non déclaré n'est écrit
        assert not access.remember(db, access.signed_in(replace(identity, uid="", login="PO-TPRM")), datetime.now())
        assert not access.remember(db, access.person("x"), datetime.now())
        db.commit()
        camille = access.load_user(db, "PO-TPRM")
        assert camille.email == "camille@example.invalid" and camille.seen_at == datetime(2026, 10, 26, 9, 5)
        assert camille.seen_as == "UID PO-TPRM - camille@example.invalid"
        # le prénom et le nom tels que le SSO les donne, pour a-livrer.json ; sans le SSO, le nom tapé est coupé au
        # premier espace, un seul mot est un nom
        assert (camille.given_name, camille.family_name) == ("Camille", "Durand") and camille.first_last == ("Camille", "Durand")
        assert access.person("x", "Jean-Marie De La Tour").first_last == ("Jean-Marie", "De La Tour")
        assert access.person("x", "Durand").first_last == ("", "Durand")


@pytest.mark.exigence("EX-048", "EX-051", "EX-053", "EX-054", "EX-073")
def test_le_lien_prod_fait_le_statut_et_le_monitoring_remplit_le_resume_et_l_architecture(settings: Settings, monkeypatch):
    monkeypatch.setattr(Settings, "is_production", property(lambda self: True))  # le hub de prod lit la prod (07/12/2026)
    client = navigateur(settings)
    resume = client.get("/projets/tprm.html").text
    assert '<span class="badge badge-info statut">En développement</span>' in resume
    assert "Pas encore de lien de production." in resume
    assert '<span class="tile-label">À implémenter</span>' in resume  # les chiffres des exigences, recomptés
    regler_prod(client)
    resume = client.get("/projets/tprm.html").text
    assert '<span class="badge badge-success statut">En production</span>' in resume
    assert '<span class="tile-label">Utilisateurs uniques</span><span class="tile-value">42</span>' in resume
    assert '<span class="tile-value">21</span>' in resume  # 1 260 minutes = 21 heures
    # les connecteurs comptés au monitoring, menant à l'onglet Architecture (atelier du 21/10/2026)
    assert '2 connecteur(s), 1 source(s) de données &middot; <a href="tprm-architecture.html">' in resume
    assert "après le prototype</span>" in resume  # le délai du dev, sous son premier build
    archi = client.get("/projets/tprm-architecture.html").text
    assert '<span class="flux-titre">sharepoint</span><span class="flux-ligne">Contrats</span>' in archi
    assert '<span class="badge badge-danger">Erreur</span>' in archi and "Contrats signés" in archi
    accueil = client.get("/index.html").text
    assert '<article class="projet" data-statut="production" data-projet="tprm">' in accueil
    assert (
        '<label class="tile tuile-filtre" for="filtre-statut-production"><span class="tile-label">En production</span>'
        '<span class="tile-value">1</span></label>' in accueil
    )
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert "Unique users" in client.get("/projets/tprm.html").text


def test_ce_que_le_serveur_ecrit_quand_rien_ne_repond():
    def t(x: str) -> str:
        return x

    assert "Aucune adresse à lire" in portail.connectors(None, "", t)
    perdu = Remote("TPRM", "http://x", "error", None, "not reachable")
    assert "Monitoring non lu (Prod) : injoignable" in portail.connectors(perdu, "Prod", t)
    vide = Remote("TPRM", "http://x", "ok", {"connectors": [], "sources": []}, "")
    assert "Aucun connecteur déclaré (Dev)." in portail.connectors(vide, "Dev", t)
    assert "ne remonte pas encore son usage" in portail.usage(vide, t)
    assert portail.day(None, False) == "-" and portail.day(datetime(2026, 10, 21, 9, 30), True) == "21 October 2026"
    assert portail.project_statuses({"a": "developpement", "b": "prototypage"}, {"a": "a-app", "b": None}, {}, ["a-app"]) == {
        "a": "production",
        "b": "prototypage",
    }


@pytest.mark.exigence("EX-056")
def test_le_monitoring_est_au_tech_admin_dans_son_menu(settings: Settings):
    client = navigateur(settings)
    page = client.get("/monitoring.html").text
    assert (
        '<a href="/monitoring.html" class="active" aria-current="page">Applications</a>' in page
        and '<a href="/admin/releases">Release</a>' in page
    )
    assert "TPRM" in page and '<td class="nowrap">Dev</td>' in page and "Prototype" not in page
    lecteur = navigateur(settings, "READER")
    assert lecteur.get("/monitoring.html").status_code == 403
    assert "/monitoring.html" not in lecteur.get("/index.html").text


@pytest.mark.exigence("EX-057", "EX-058", "EX-059", "EX-060", "EX-071", "EX-073", "EX-011", "EX-088", "EX-089", "EX-110")
def test_une_release_deposee_demandee_en_dev_puis_en_prod_et_livree_par_jenkins(settings: Settings, monkeypatch):
    monkeypatch.setitem(DEV, "version", "0.78.0")
    client = navigateur(settings)
    regler_prod(client)
    page = client.get("/projets/tprm-release.html").text
    assert "Versions en service" in page and '<span class="code">0.78.0</span>' in page  # la prod, lue au monitoring
    reponse = deposer(client, zip_de())
    assert reponse.status_code == 303
    page = client.get(reponse.headers["location"]).text
    assert "Version 0.79.0 de tprm-platform déposée." in page and "Zip déposé" in page
    assert "Morgan Petit" in page  # l'audit dit qui
    with Session(make_engine(settings.database_url)) as db:
        release = db.query(Release).one()
        assert (release.project, release.depot, release.version) == ("tprm", "tprm-platform", "0.79.0")
        numero = release.id
    assert a_livrer(settings) == []
    assert (Path(settings.data_dir) / "releases" / "tprm-platform" / "tprm-platform-0.79.0.zip").read_bytes() == zip_de()

    prod_trop_tot = client.post("/releases/tprm/%d/prod" % numero, data={"csrf": jeton(page)}, follow_redirects=False)
    assert "passe en prod après avoir été demandée en dev" in client.get(prod_trop_tot.headers["location"]).text
    client.post("/releases/tprm/%d/dev" % numero, data={"csrf": jeton(page)})
    # a-livrer.json : pour chaque dépôt et environnement, la dernière version demandée et son zip, chemin depuis le
    # dossier releases (plus d'adresse /jenkins, 26/10/2026)
    liste = a_livrer(settings)
    # la PO de seed-demo, sans e-mail connu, son nom tapé coupé au premier espace
    assert liste[0]["po"] == [{"uid": "PO-TPRM", "prenom": "Camille", "nom": "Durand", "email": ""}]
    acces = client.get("/admin/acces").text
    client.post(
        "/admin/acces",
        data={
            "csrf": jeton(acces),
            "login": "PO-TPRM",
            "name": "Camille Durand",
            "role": "po",
            "projets": ["tprm"],
            "email": "camille.durand@example.invalid",
        },
    )
    client.post("/admin/acces", data={"csrf": jeton(acces), "login": "C22222", "name": "Alex Co", "role": "po", "projets": ["tprm"]})
    client.post("/releases/tprm/%d/dev" % numero, data={"csrf": jeton(page)})  # réécrit a-livrer.json
    liste = a_livrer(settings)
    # UID, prénom, nom et e-mail du PO, pour que l'intégrateur le prévienne de la mise à jour (Baptiste Cuchet et
    # Bruno, 28/10/2026) ; un co-PO sans e-mail connu est nommé quand même, par ordre de nom
    assert liste[0]["po"] == [
        {"uid": "C22222", "prenom": "Alex", "nom": "Co", "email": ""},
        {"uid": "PO-TPRM", "prenom": "Camille", "nom": "Durand", "email": "camille.durand@example.invalid"},
    ]
    assert [(x["projet"], x["depot"], x["version"], x["environnement"]) for x in liste] == [("tprm", "tprm-platform", "0.79.0", "dev")]
    assert liste[0]["zip"] == "tprm-platform/tprm-platform-0.79.0.zip"
    assert len(liste[0]["sha256"]) == 64 and liste[0]["demandee_par"] == "Morgan Petit"
    assert liste[0]["en_service_le"] is None and "T" in liste[0]["demandee_le"]
    assert client.get("/jenkins/a-livrer.json").status_code == 404  # plus aucune adresse
    DEV["version"] = "0.79.0"  # Jenkins l'a livrée en dev : le monitoring le dit
    page = client.get("/projets/tprm-release.html").text
    assert "En service" in page and "En service en dev" in page  # le dev répond 0.79.0 au monitoring : noté
    assert a_livrer(settings) == []  # en service : plus à livrer, la ligne sort du fichier (29/10/2026)
    assert "Ce que lit Jenkins" in page and "a-livrer.json" in page and "Rien à livrer." in page
    assert "Ce que lit Jenkins" in page and datetime.now().strftime(" à %H:") in page  # la date et l'heure
    # pas de demande vers un environnement qui l'a déjà, sauf forcée, dans sa fenêtre (29/10/2026)
    assert "Forcer la relivraison" in page and "Version 0.79.0 déjà livrée en dev" in page
    deja = client.post("/releases/tprm/%d/dev" % numero, data={"csrf": jeton(page)}, follow_redirects=False)
    assert "La version 0.79.0 est déjà en service en dev." in client.get(deja.headers["location"]).text

    # la prod attend que le PO valide les exigences fonctionnelles que la release apporte (atelier du 21/10/2026)
    assert "Attend la validation du PO" in page
    refus = client.post("/releases/tprm/%d/prod" % numero, data={"csrf": jeton(page), "dev_valide": "1"}, follow_redirects=False)
    assert "La mise en production attend la validation du PO" in client.get(refus.headers["location"]).text
    with Session(make_engine(settings.database_url)) as db:
        liste = modifications.surveyed(SITE)["tprm"]
        valideur = access.User("PO-TPRM", "Camille Durand", role=access.PO, po_projects=frozenset({"tprm"}))
        modifications.validate(db, "tprm", liste, modifications.blocking(liste, 79), valideur, datetime.now())
        db.commit()
    page = client.get("/projets/tprm-release.html").text
    assert "Attend la validation du PO" not in page
    assert "Le dev de la version 0.79.0 est-il validé ?" in page  # la fenêtre de la prod
    sans = client.post("/releases/tprm/%d/prod" % numero, data={"csrf": jeton(page)}, follow_redirects=False)
    assert "Dire que le dev est validé" in client.get(sans.headers["location"]).text
    client.post("/releases/tprm/%d/prod" % numero, data={"csrf": jeton(page), "dev_valide": "1"})
    assert [(x["environnement"], x["dev_valide"], x["forcee"], x["zip"]) for x in a_livrer(settings)] == [
        ("prod", True, False, "tprm-platform/tprm-platform-0.79.0.zip")
    ]  # le dev, en service, est sorti du fichier
    monkeypatch.setitem(REPORT, "version", "0.79.0")  # Jenkins l'a livrée en prod
    page = client.get("/projets/tprm-release.html").text
    assert "En service en prod" in page and "Demandée en prod" in page
    resume = client.get("/projets/tprm.html").text
    builds = resume.split("<tr><td>Production</td>", 1)[1].split("</tr>", 1)[0]
    assert builds.count(str(datetime.now().year)) == 2  # premier et dernier build de prod
    assert " jour(s) après le prototype</span>" in builds  # depuis le premier build du prototype
    # l'onglet Livraisons : la partie Production, et ce que la release a apporté
    livraisons = client.get("/projets/tprm-livraisons.html").text
    assert '<input type="radio" class="env-prod" name="env-tprm" id="env-tprm-prod">' in livraisons
    assert "<!--hub:prod-nb:tprm-->" not in livraisons and '<span class="nombre">1</span>' in livraisons
    assert "Mise en production des livraisons jusqu&#x27;à la 79" in livraisons and "Quoi de neuf" in livraisons


@pytest.mark.exigence("EX-057")
def test_un_zip_mal_venu_est_refuse(settings: Settings):
    client = navigateur(settings)
    for data, nom, attendu in (
        (b"pas un zip", "x.zip", "pas un zip"),
        (zip_de("inconnu"), "x.zip", "inconnu n&#39;est le dépôt d&#39;aucun projet"),
        (zip_de("e2e-mapping"), "x.zip", "Ce zip est celui de E2E Mapping"),
        (b"", "x.zip", "Aucun fichier choisi"),
    ):
        reponse = deposer(client, data, nom)
        assert attendu in client.get(reponse.headers["location"]).text, nom
    deposer(client, zip_de())
    assert "déjà déposée" in client.get(deposer(client, zip_de()).headers["location"]).text
    sans_toml = io.BytesIO()
    with zipfile.ZipFile(sans_toml, "w") as archive:
        archive.writestr("lisez-moi.txt", "rien")
    assert releases.recognise("tprm-platform-L80-20261021-1000.zip", sans_toml.getvalue()) == ("tprm-platform", "0.80.0")
    assert releases.recognise("x.zip", zip_de(dossier="tprm-platform/")) == ("tprm-platform", "0.79.0")
    with pytest.raises(AdminError):
        releases.recognise("x.zip", sans_toml.getvalue())


@pytest.mark.exigence("EX-060")
def test_trois_zips_gardes_par_depot_l_audit_reste(settings: Settings):
    """Bruno, 26/10/2026 : trois zips par dépôt, l'implémentation et le prototype à part ; toutes les releases restent
    pour l'audit."""
    client = navigateur(settings)
    for n in range(35, 38):
        deposer(client, zip_de("tprm-platform-proto", "0.%d.0" % n))
    for n in range(75, 80):
        deposer(client, zip_de(version="0.%d.0" % n))
    with Session(make_engine(settings.database_url)) as db:
        assert all(r.purged_at is None for r in releases.of_depot(db, "tprm-platform-proto"))  # le prototype garde ses 3
        rangs = db.query(Release).filter(Release.depot == "tprm-platform").order_by(Release.id).all()
        assert [r.purged_at is None for r in rangs] == [False, False, True, True, True]
        assert all(releases.file_of(settings, r).is_file() == (r.purged_at is None) for r in rangs)
        assert sum(1 for ev, _ in releases.events(db, "tprm") if ev.action == "purgee") == 2
    page = client.get("/projets/tprm-release.html").text
    assert page.count("Zip purgé") >= 2 and page.count('<span class="code">0.75.0</span><br>') == 1  # toujours à l'écran
    assert sorted(f.name for f in (Path(settings.data_dir) / "releases" / "tprm-platform").iterdir()) == [
        "tprm-platform-0.77.0.zip",
        "tprm-platform-0.78.0.zip",
        "tprm-platform-0.79.0.zip",
    ]
    vieux = rangs[0].id
    refus = client.post("/releases/tprm/%d/dev" % vieux, data={"csrf": jeton(page)}, follow_redirects=False)
    assert "purgé : le déposer à nouveau" in client.get(refus.headers["location"]).text


@pytest.mark.exigence("EX-057", "EX-059", "EX-099")
def test_un_prototype_se_livre_aussi_chaque_depot_a_sa_ligne(settings: Settings):
    """Bruno, 26/10/2026 : « le module release empêche de livrer un proto alors que ce n'est rien de plus qu'un projet
    de démo qu'on veut pouvoir livrer »."""
    client = navigateur(settings)
    assert "hc-release.html" in client.get("/projets/hc.html").text  # un projet sans implémentation a son onglet
    reponse = deposer(client, zip_de("hc-monitoring-proto", "0.16.0"), "x.zip", "hc")
    assert "Version 0.16.0 de hc-monitoring-proto déposée." in client.get(reponse.headers["location"]).text
    reponse = deposer(client, zip_de("tprm-platform-proto", "0.38.0"), "x.zip")  # le proto d'un projet implémenté
    page = client.get(reponse.headers["location"]).text
    assert "Version 0.38.0 de tprm-platform-proto déposée." in page and "tprm-platform-proto" in page
    deposer(client, zip_de(version="0.80.0"))  # le dev de TPRM répond 0.79.0
    with Session(make_engine(settings.database_url)) as db:
        for release in db.query(Release).all():
            client.post("/releases/%s/%d/dev" % (release.project, release.id), data={"csrf": jeton(page)})
    assert sorted((x["projet"], x["zip"]) for x in a_livrer(settings)) == [
        ("hc", "hc-monitoring-proto/hc-monitoring-proto-0.16.0.zip"),
        ("tprm", "tprm-platform-proto/tprm-platform-proto-0.38.0.zip"),
        ("tprm", "tprm-platform/tprm-platform-0.80.0.zip"),
    ]


@pytest.mark.exigence("EX-099")
def test_les_zips_d_avant_vont_dans_le_dossier_de_leur_depot(settings: Settings):
    """Bruno, 26/10/2026 : le dossier porte le nom du dépôt, tprm-platform ou tprm-platform-proto, pas tprm."""
    client = navigateur(settings)
    deposer(client, zip_de())
    deposer(client, zip_de("tprm-platform-proto", "0.38.0"))
    dossier = Path(settings.data_dir) / "releases"
    with Session(make_engine(settings.database_url)) as db:
        implementation, prototype = db.query(Release).order_by(Release.id).all()
        rangee = releases.file_of(settings, implementation)
        assert rangee == dossier / "tprm-platform" / "tprm-platform-0.79.0.zip"
        ancien = dossier / ("tprm-platform-0.79.0-%d.zip" % implementation.id)  # le nom d'avant, à la racine
        rangee.replace(ancien)
        proto = releases.file_of(settings, prototype)
        assert proto == dossier / "tprm-platform-proto" / "tprm-platform-proto-0.38.0.zip"
        (dossier / "tprm").mkdir()
        dans_le_projet = dossier / "tprm" / "tprm-platform-proto-0.38.0.zip"  # rangé par projet, plus tôt le même jour
        proto.replace(dans_le_projet)
        (dossier / "a-livrer.json").unlink()
    TestClient(create_app(settings, monitor=lu))  # au démarrage
    assert rangee.read_bytes() == zip_de() and not ancien.exists()
    assert proto.is_file() and not (dossier / "tprm").exists()  # le dossier du projet, vide, est retiré
    assert json.loads((dossier / "a-livrer.json").read_text(encoding="utf-8")) == {
        "genere_le": json.loads((dossier / "a-livrer.json").read_text(encoding="utf-8"))["genere_le"],
        "a_livrer": [],
    }


@pytest.mark.exigence("EX-057", "EX-102")
def test_l_implementation_puis_le_prototype_les_plus_recentes_d_abord(settings: Settings):
    """Bruno, 26/10/2026 : deux projets techniques à part, l'implémentation au-dessus du prototype, les releases de la
    plus récente à la plus ancienne, sur l'onglet comme dans le menu Tech admin."""
    client = navigateur(settings)
    deposer(client, zip_de(version="0.78.0"))
    deposer(client, zip_de("tprm-platform-proto", "0.37.0"))
    deposer(client, zip_de(version="0.79.0"))
    page = client.get("/projets/tprm-release.html").text
    implementation = page.index('Implémentation <span class="code">tprm-platform</span>')
    prototype = page.index('Prototype <span class="code">tprm-platform-proto</span>')
    assert implementation < prototype
    partie = page[implementation:prototype]
    assert partie.index("0.79.0") < partie.index("0.78.0") and "0.37.0" not in partie
    menu = client.get("/admin/releases").text
    # le menu : une ligne par dépôt, la dernière activité d'abord (30/11/2026) ; la 0.78.0, plus récente, n'y est plus
    assert menu.index("0.79.0") < menu.index("0.37.0") and "0.78.0" not in menu


def test_les_releases_au_tech_admin_du_hub_de_production_seulement(settings: Settings):
    lecteur = navigateur(settings, "READER")
    assert lecteur.get("/projets/tprm-release.html").status_code == 403
    assert "tprm-release.html" not in lecteur.get("/projets/tprm.html").text  # pas d'onglet Release
    assert lecteur.get("/admin/releases").status_code == 403
    eteint = navigateur(replace(settings, release_asked=False))
    assert eteint.get("/projets/tprm-release.html").status_code == 404
    assert eteint.get("/admin/releases").status_code == 404
    assert "tprm-release.html" not in eteint.get("/projets/tprm.html").text
    assert replace(settings, release_asked=False, env="prod").release_enabled
    assert load_settings({"HUB_RELEASE": "1"}, env_file=Path("/nowhere")).release_enabled


def test_la_page_release_du_menu_reconnait_le_projet(settings: Settings):
    client = navigateur(settings)
    page = client.get("/admin/releases").text
    assert "Déposer des zips" in page and "Aucune release déposée." in page and " multiple>" in page
    assert " multiple>" not in client.get("/projets/tprm-release.html").text  # l'onglet d'un projet : un zip à la fois
    reponse = client.post(
        "/releases/deposer",
        data={"csrf": jeton(page)},
        files={"zip": ("z.zip", zip_de("e2e-mapping", "0.23.0"), "application/zip")},
        follow_redirects=False,
    )
    assert reponse.headers["location"].startswith("/admin/releases?depose=")
    assert '<span class="code">0.23.0</span>' in client.get("/admin/releases").text
    erreur = client.post(
        "/releases/deposer", data={"csrf": jeton(page)}, files={"zip": ("z.zip", b"x", "application/zip")}, follow_redirects=False
    )
    assert "pas un zip" in client.get(erreur.headers["location"]).text


def deposer_plusieurs(client: TestClient, *zips: tuple):
    page = client.get("/admin/releases").text
    return client.post(
        "/releases/deposer",
        data={"csrf": jeton(page)},
        files=[("zip", (nom, data, "application/zip")) for nom, data in zips],
        follow_redirects=False,
    )


def demander_dev(client: TestClient, *ids: int):
    return client.post(
        "/releases/demander-dev", data={"csrf": jeton(client.get("/admin/releases").text), "release": ids}, follow_redirects=False
    )


def numeros(settings: Settings) -> dict:
    with Session(make_engine(settings.database_url)) as db:
        return {(x.depot, x.version): x.id for x in db.query(Release)}


@pytest.mark.exigence("EX-138")
def test_plusieurs_zips_deposes_d_un_coup_puis_demandes_en_dev(settings: Settings):
    """Bruno, 03/11/2026 : « dropper plusieurs zip et que ça me demande si je veux les ask for dev direct plutôt que de
    passer par chaque projet »."""
    client = navigateur(settings)
    reponse = deposer_plusieurs(
        client,
        ("a.zip", zip_de("tprm-platform", "0.80.0")),
        ("casse.zip", b"pas un zip"),
        ("b.zip", zip_de("e2e-mapping", "0.23.0")),
        ("autre.zip", zip_de("inconnu", "0.1.0")),
        ("c.zip", zip_de("tprm-platform", "0.80.0")),
    )
    assert reponse.status_code == 303
    ids = numeros(settings)
    assert set(ids) == {("tprm-platform", "0.80.0"), ("e2e-mapping", "0.23.0")}  # un refus n'annule pas les autres
    assert not a_livrer(settings)  # rien de demandé tant que la fenêtre n'a pas répondu
    page = client.get(reponse.headers["location"]).text
    fenetre = page.split('id="zips-deposes"', 1)[1].split("</dialog>", 1)[0]
    assert "data-open-on-load" in fenetre and "2 zip(s) déposé(s)" in fenetre
    assert "3 zip(s) refusé(s)" in fenetre and "casse.zip : Ce fichier n&#39;est pas un zip." in fenetre
    assert "autre.zip : inconnu n&#39;est le dépôt d&#39;aucun projet du portail." in fenetre
    assert "c.zip : La version 0.80.0 de tprm-platform est déjà déposée : pour la remplacer, refaire le zip" in fenetre
    assert fenetre.count('name="release"') == 2 and fenetre.count(" checked>") == 2 and "Les demander en dev ?" in fenetre
    assert "Do not ask" in navigateur(settings, langue_choisie="en").get(reponse.headers["location"]).text
    # refuser : les releases restent déposées, sans demande
    assert client.get("/admin/releases").text.count('id="zips-deposes"') == 0 and not a_livrer(settings)
    with Session(make_engine(settings.database_url)) as db:
        assert all(x.dev_asked_at is None for x in db.query(Release))
    # accepter : a-livrer.json et l'audit, comme une demande faite depuis le projet
    reponse = demander_dev(client, *ids.values())
    page = client.get(reponse.headers["location"]).text
    assert "2 version(s) demandée(s) en dev : tprm-platform 0.80.0, e2e-mapping 0.23.0" in page
    assert {(x["depot"], x["version"], x["environnement"]) for x in a_livrer(settings)} == {
        ("tprm-platform", "0.80.0", "dev"),
        ("e2e-mapping", "0.23.0", "dev"),
    }
    with Session(make_engine(settings.database_url)) as db:
        assert db.query(ReleaseEvent).filter_by(action="dev", by="Morgan Petit").count() == 2
    # la même demande une seconde fois (la fenêtre rouverte, un double clic) n'écrit rien de plus
    reponse = demander_dev(client, ids[("e2e-mapping", "0.23.0")])
    assert "La version 0.23.0 est déjà demandée en dev." in client.get(reponse.headers["location"]).text
    with Session(make_engine(settings.database_url)) as db:
        assert db.query(ReleaseEvent).filter_by(action="dev").count() == 2
    assert "Aucune release cochée." in client.get(demander_dev(client).headers["location"]).text
    assert '"depose"' not in page and 'id="zips-deposes"' not in page
    # tout refusé : la fenêtre le dit, rien à demander
    reponse = deposer_plusieurs(client, ("casse.zip", b"x"))
    fenetre = client.get(reponse.headers["location"]).text.split('id="zips-deposes"', 1)[1].split("</dialog>", 1)[0]
    assert "Aucun zip déposé" in fenetre and 'name="release"' not in fenetre and "Demander en dev" not in fenetre


@pytest.mark.exigence("EX-141")
def test_un_zip_corrige_d_une_livraison_part_sous_son_propre_numero(settings: Settings, monkeypatch):
    """Bruno, 03/11/2026 : « ça incrémenterait le dernier chiffre 0.34.1 ... 0.34.2 vu que ça reste la même version »."""

    def demander(client: TestClient, version: str, env: str, **champs: str):
        page = client.get("/projets/tprm-release.html").text
        return client.post(
            "/releases/tprm/%d/%s" % (numeros(settings)[("tprm-platform", version)], env),
            data=dict(champs, csrf=jeton(page)),
            follow_redirects=False,
        )

    client = navigateur(settings)
    regler_prod(client)
    monkeypatch.setitem(DEV, "version", "0.78.0")
    deposer(client, zip_de())
    # le même numéro reste refusé, et le refus dit quoi faire : deux contenus ne portent jamais le même numéro
    refus = client.get(deposer(client, zip_de(variables="autre contenu")).headers["location"]).text
    assert "La version 0.79.0 de tprm-platform est déjà déposée : pour la remplacer, refaire le zip" in refus
    with Session(make_engine(settings.database_url)) as db:
        liste = modifications.surveyed(SITE)["tprm"]
        valideur = access.User("PO-TPRM", "Camille Durand", role=access.PO, po_projects=frozenset({"tprm"}))
        modifications.validate(db, "tprm", liste, modifications.blocking(liste, 79), valideur, datetime.now())
        db.commit()
    demander(client, "0.79.0", "dev")
    monkeypatch.setitem(DEV, "version", "0.79.0")
    client.get("/projets/tprm-release.html")
    demander(client, "0.79.0", "prod", dev_valide="1")

    # la prod attend le 0.79.0 : le job livrerait l'ancien zip, le dépôt du correctif attend
    refus = client.get(deposer(client, zip_de(version="0.79.1")).headers["location"]).text
    assert "La prod attend encore la version 0.79.0 : la noter livrée ou en échec avant de déposer la 0.79.1." in refus
    assert ("tprm-platform", "0.79.1") not in numeros(settings)

    # le 0.79.0 en service en dev et en prod : le 0.79.1 fait le chemin de toute version, sans forcer
    monkeypatch.setitem(REPORT, "version", "0.79.0")
    client.get("/projets/tprm-release.html")
    deposer(client, zip_de(version="0.79.1"))
    dossier = Path(settings.data_dir) / "releases" / "tprm-platform"
    assert (dossier / "tprm-platform-0.79.0.zip").is_file() and (dossier / "tprm-platform-0.79.1.zip").is_file()
    with Session(make_engine(settings.database_url)) as db:
        corrige = db.get(Release, numeros(settings)[("tprm-platform", "0.79.1")])
        assert releases.delivery_of(corrige) == 79 and corrige.dev_asked_at is None
    demander(client, "0.79.1", "dev")
    assert [(x["environnement"], x["version"], x["forcee"], x["zip"]) for x in a_livrer(settings)] == [
        ("dev", "0.79.1", False, "tprm-platform/tprm-platform-0.79.1.zip")
    ]
    monkeypatch.setitem(DEV, "version", "0.79.1")  # le monitoring lit le numéro du zip
    assert "Remplacée par 0.79.1" in client.get("/projets/tprm-release.html").text
    assert a_livrer(settings) == []
    demander(client, "0.79.1", "prod", dev_valide="1")  # les exigences de la livraison 79 restent validées
    assert [(x["environnement"], x["version"], x["dev_valide"]) for x in a_livrer(settings)] == [("prod", "0.79.1", True)]

    # le suivant, une fois la demande en prod notée en échec
    assert "La prod attend encore la version 0.79.1" in client.get(deposer(client, zip_de(version="0.79.2")).headers["location"]).text
    page = client.get("/projets/tprm-release.html").text
    client.post(
        "/releases/tprm/%d/prod/intervention" % numeros(settings)[("tprm-platform", "0.79.1")],
        data={"csrf": jeton(page), "type": "echec", "note": "Le logo manque."},
    )
    deposer(client, zip_de(version="0.79.2"))
    assert ("tprm-platform", "0.79.2") in numeros(settings) and a_livrer(settings) == []
    # une autre livraison n'attend pas la prod d'une précédente
    with Session(make_engine(settings.database_url)) as db:
        assert releases.prod_waits(db, "tprm", "tprm-platform", "0.80.0") is None


@pytest.mark.exigence("EX-138", "EX-109")
def test_une_version_deja_en_dev_n_est_pas_redemandee_d_office(settings: Settings, monkeypatch):
    """Le dev de TPRM répond 0.79.0 : la relivraison forcée reste un geste à part, sur l'onglet Release du projet."""
    monkeypatch.setitem(DEV, "version", "0.79.0")
    client = navigateur(settings)
    reponse = deposer_plusieurs(client, ("a.zip", zip_de(version="0.79.0")), ("b.zip", zip_de("e2e-mapping", "0.23.0")))
    ids = numeros(settings)
    fenetre = client.get(reponse.headers["location"]).text.split('id="zips-deposes"', 1)[1].split("</dialog>", 1)[0]
    assert fenetre.count('name="release"') == 1 and 'value="%d"' % ids[("e2e-mapping", "0.23.0")] in fenetre
    assert "sa relivraison se force sur l&#39;onglet Release du projet." in fenetre
    assert 'href="/projets/tprm-release.html"' in fenetre
    # le formulaire d'une page restée ouverte : refusée quand même, l'autre part
    reponse = demander_dev(client, *ids.values())
    page = client.get(reponse.headers["location"]).text
    assert "tprm-platform 0.79.0 : La version 0.79.0 a déjà été livrée en dev" in page
    assert "1 version(s) demandée(s) en dev : e2e-mapping 0.23.0" in page
    assert [x["depot"] for x in a_livrer(settings)] == ["e2e-mapping"]


@pytest.mark.exigence("EX-138")
def test_deux_versions_d_un_depot_seule_la_plus_recente_est_proposee(settings: Settings):
    """a-livrer.json tient une version par dépôt et par environnement. Quatre versions d'un coup : la plus ancienne est
    purgée par le dépôt même (trois zips gardés), la fenêtre le dit."""
    client = navigateur(settings)
    reponse = deposer_plusieurs(client, *[("v%d.zip" % n, zip_de(version="0.%d.0" % n)) for n in (9, 10, 11, 12)])
    ids = numeros(settings)
    fenetre = client.get(reponse.headers["location"]).text.split('id="zips-deposes"', 1)[1].split("</dialog>", 1)[0]
    assert fenetre.count('name="release"') == 1 and 'value="%d"' % ids[("tprm-platform", "0.12.0")] in fenetre  # 12 > 9
    assert "Une version plus récente de tprm-platform est déposée avec celle-ci : 0.12.0." in fenetre
    assert "Le zip de cette release est purgé" in fenetre
    reponse = demander_dev(client, ids[("tprm-platform", "0.10.0")], ids[("tprm-platform", "0.12.0")])
    assert "Une version plus récente" in client.get(reponse.headers["location"]).text
    assert [x["version"] for x in a_livrer(settings)] == ["0.12.0"]


@pytest.mark.exigence("EX-138", "EX-124")
def test_un_retour_en_arriere_est_dit_et_pas_coche(settings: Settings, monkeypatch):
    client = navigateur(settings)
    deposer(client, zip_de(version="0.80.0", migrations=("0001", "0002")))
    monkeypatch.setitem(DEV, "version", "0.80.0")
    reponse = deposer_plusieurs(client, ("a.zip", zip_de(version="0.79.0", migrations=("0001",))))
    ids = numeros(settings)
    fenetre = client.get(reponse.headers["location"]).text.split('id="zips-deposes"', 1)[1].split("</dialog>", 1)[0]
    assert 'name="release" value="%d"' % ids[("tprm-platform", "0.79.0")] in fenetre and " checked>" not in fenetre
    assert "Retour en arrière de la base" in fenetre and "La 0.80.0 en service a migré la base en 0002" in fenetre
    demander_dev(client, ids[("tprm-platform", "0.79.0")])
    with Session(make_engine(settings.database_url)) as db:
        assert db.query(ReleaseEvent).filter_by(action="dev").one().detail == "Retour en arrière : base en 0002"


@pytest.mark.exigence("EX-138", "EX-106")
def test_les_variables_de_chaque_zip_s_ouvrent_par_dessus_la_fenetre(settings: Settings):
    client = navigateur(settings)
    reponse = deposer_plusieurs(
        client,
        ("a.zip", zip_de(version="0.80.0", variables=VARIABLES)),
        ("b.zip", zip_de("e2e-mapping", "0.23.0", variables=VARIABLES)),
        ("c.zip", zip_de("snow-certif-proto", "0.5.0")),
    )
    ids = numeros(settings)
    avec = [ids[("tprm-platform", "0.80.0")], ids[("e2e-mapping", "0.23.0")]]
    assert reponse.headers["location"].count("variables=") == 2
    page = client.get(reponse.headers["location"]).text
    for numero in avec:
        assert 'id="variables-%d" aria-labelledby="variables-%d-title" data-open-on-load' % (numero, numero) in page
        # chacune se rouvre aussi depuis la fenêtre des zips déposés
        assert 'data-dialog-open="variables-%d"' % numero in page.split('id="zips-deposes"', 1)[1].split("</dialog>", 1)[0]
    # ouvertes après la fenêtre des zips déposés, donc par-dessus, et lues d'abord ; fermées, la fenêtre reste à la
    # relecture de la page, sans les variables
    assert page.index('id="zips-deposes"') < page.index('id="variables-%d"' % avec[0])
    assert 'data-close-url="/admin/releases?depose=' in page.split('id="variables-%d"' % avec[0], 1)[1].split(">", 1)[0]
    assert "variables=" not in page.split('id="variables-%d"' % avec[0], 1)[1].split(">", 1)[0].split("data-close-url", 1)[1]
    assert page.count("data-open-on-load") == 3  # la fenêtre des zips et les deux des variables, pas celle du zip sans


@pytest.mark.exigence("EX-138")
def test_le_depot_multiple_et_sa_demande_sont_au_tech_admin(settings: Settings):
    lecteur = navigateur(settings, "READER")
    page = lecteur.get("/index.html").text
    donnees = {"csrf": jeton(page)}
    assert lecteur.post("/releases/deposer", data=donnees, files={"zip": ("a.zip", zip_de(), "application/zip")}).status_code == 403
    assert lecteur.post("/releases/demander-dev", data=dict(donnees, release="1")).status_code == 403
    assert lecteur.post("/releases/demander-dev", data={"csrf": "faux", "release": "1"}).status_code == 403
    eteint = navigateur(replace(settings, release_asked=False))
    donnees = {"csrf": jeton(eteint.get("/index.html").text)}
    assert eteint.post("/releases/deposer", data=donnees, files={"zip": ("a.zip", zip_de(), "application/zip")}).status_code == 404
    assert eteint.post("/releases/demander-dev", data=dict(donnees, release="1")).status_code == 404


@pytest.mark.exigence("EX-105")
def test_une_prod_qui_repond_un_autre_environment_n_est_pas_en_service(settings: Settings, monkeypatch):
    """28/10/2026 : la prod de la banque tournait en DEV (ENVIRONMENT=PROD écrit dans le .env du compose, jamais dans le
    conteneur) ; le SSO et les releases marchaient quand même, seul le bandeau bleu le trahissait."""
    monkeypatch.setitem(REPORT, "env", "dev")
    monkeypatch.setattr(Settings, "is_production", property(lambda self: True))  # le hub de prod lit la prod (07/12/2026)
    client = navigateur(settings)
    regler_prod(client)
    deposer(client, zip_de(version="0.78.0"))
    with Session(make_engine(settings.database_url)) as db:
        release = db.query(Release).one()
        release.prod_asked_at = datetime.now()
        db.commit()
    page = client.get("/projets/tprm-release.html").text
    assert "En service avec ENVIRONMENT=DEV" in page and "En service en prod" not in page
    assert page.count('class="badge badge-danger" title="Cette application ne tourne pas') == 1  # la prod seule
    assert "ENVIRONMENT=DEV" in client.get("/admin/releases").text
    with Session(make_engine(settings.database_url)) as db:
        assert db.query(Release).one().prod_fetched_at is None  # pas en service en prod
    monitoring = client.get("/monitoring.html").text
    assert monitoring.count(">ENVIRONMENT=DEV</span>") == 1 and '<span class="badge badge-danger">Erreur</span>' in monitoring
    assert "Running with ENVIRONMENT=DEV" in navigateur(settings, langue_choisie="en").get("/projets/tprm-release.html").text
    monkeypatch.setitem(REPORT, "env", "prod")  # la variable mise dans .env-dev, le conteneur recréé
    page = client.get("/projets/tprm-release.html").text
    assert "ENVIRONMENT=DEV" not in page and "En service en prod" in page


# VARIABLES-A-REPORTER.txt tel que zip-livraison.ps1 l'écrit
VARIABLES = (
    "Variables a reporter dans le fichier de reglages du serveur (.env-dev, a cote de docker-compose.yaml), puis : "
    "docker compose up -d\n"
    "tprm-platform, livraison 80, zip du 28/10/2026 10:00. La liste complete et son explication : .env.example du zip.\n"
    """
Nouvelles depuis le zip precedent (tprm-platform-L79.zip) : 2

# Le modele de la banque
LLM_CIB_CLIENT_SECRET=   (une valeur a demander : jamais ecrite ici)

OIDC_SCOPES=openid profile   (si AUTH_MODE=sso)

Valeurs de ce poste qui peuvent valoir pour le serveur : 1
(lues dans le .env du poste ; jamais un secret, une adresse du poste, ENVIRONMENT, AUTH_MODE, DATABASE_URL ni APP_TODAY)
LLM_ENABLED=1
"""
)


@pytest.mark.exigence("EX-106")
def test_les_variables_a_reporter_du_zip_dans_une_fenetre_a_copier(settings: Settings):
    """Bruno, 28/10/2026 : la prod tournait en DEV, l'intégrateur avait mis les variables dans .env ; celles du zip
    s'ouvrent au dépôt, prêtes à coller dans le fichier que nomme env_file du compose."""
    assert releases.env_file(VARIABLES).splitlines()[:2] == [
        "# Variables a reporter dans le fichier de reglages du serveur (.env-dev, a cote de docker-compose.yaml), puis : "
        "docker compose up -d",
        "# tprm-platform, livraison 80, zip du 28/10/2026 10:00. La liste complete et son explication : .env.example du zip.",
    ]
    lignes = releases.env_file(VARIABLES).splitlines()
    # une valeur à demander ne vide jamais celle déjà réglée plus haut dans le fichier : en commentaire
    assert lignes[6:8] == ["# (une valeur a demander : jamais ecrite ici)", "# LLM_CIB_CLIENT_SECRET="]
    assert lignes[9:11] == ["# (si AUTH_MODE=sso)", "OIDC_SCOPES=openid profile"]  # pas de note en bout de ligne
    assert lignes[-1] == "LLM_ENABLED=1" and releases.env_file("\n\n") == ""
    client = navigateur(settings)
    reponse = deposer(client, zip_de(version="0.80.0", variables=VARIABLES))
    assert "variables=" in reponse.headers["location"]
    page = client.get(reponse.headers["location"]).text
    assert "data-open-on-load" in page and "Variables à reporter" in page and 'data-copier="variables-' in page
    assert "# LLM_CIB_CLIENT_SECRET=\n" in page and "\nLLM_ENABLED=1\n</textarea>" in page
    page = client.get("/projets/tprm-release.html").text
    assert "Variables à reporter" in page and "data-open-on-load" not in page  # la fenêtre, plus ouverte d'elle-même
    assert "Variables to set" in navigateur(settings, langue_choisie="en").get("/admin/releases").text
    deposer(client, zip_de(version="0.81.0", dossier="tprm-platform/"))  # un zip sans le fichier : pas de bouton
    assert client.get("/projets/tprm-release.html").text.count('data-dialog-open="variables-') == 1
    assert 'data-dialog-open="variables-' not in client.get("/admin/releases").text  # le menu : le dernier zip seul
    # Bruno, 29/10/2026 : un fichier qui ne dit rien à reporter, ni fenêtre ni bouton
    rien = VARIABLES.split("Nouvelles", 1)[0] + (
        "Nouvelles depuis le zip precedent (tprm-platform-L81.zip) : aucune\n\n"
        "Valeurs de ce poste qui peuvent valoir pour le serveur : aucune\n"
    )
    reponse = deposer(client, zip_de(version="0.82.0", variables=rien))
    assert "variables=" not in reponse.headers["location"]
    assert "data-open-on-load" not in client.get(reponse.headers["location"]).text
    assert client.get("/projets/tprm-release.html").text.count('data-dialog-open="variables-') == 1
    # Bruno, 30/10/2026 : « uniquement s'il y a des variables à ajouter » : ni une variable retirée, ni les valeurs du
    # poste, qui reviennent à chaque zip
    retiree = rien + (
        "\nRetirees depuis le zip precedent (a enlever du .env-dev, sans effet sinon) : RELEASE_TOKEN\n"
        "Valeurs de ce poste qui peuvent valoir pour le serveur : 1\n(lues dans le .env du poste)\n"
        "LLM_ENABLED=1\n"
    )
    reponse = deposer(client, zip_de(version="0.83.0", variables=retiree))
    assert "variables=" not in reponse.headers["location"]
    assert 'data-dialog-open="variables-' not in client.get(reponse.headers["location"]).text.split("0.83.0", 1)[1].split("</tr>", 1)[0]
    assert releases.to_add(retiree) == [] and releases.to_add(VARIABLES) == ["LLM_CIB_CLIENT_SECRET", "OIDC_SCOPES"]
    premier = "Premier zip de cette application dans ce dossier : toutes les variables sont a regarder.\n\nAPP_BASE_URL=\n"
    assert releases.to_add(premier) == ["APP_BASE_URL"]  # le premier zip d'un dossier : toutes à ajouter


@pytest.mark.exigence("EX-087", "EX-089")
def test_la_page_release_du_menu_dit_l_heure_l_etat_et_les_versions_en_service(settings: Settings):
    anglais = navigateur(settings, langue_choisie="en")
    page = anglais.get("/admin/releases").text
    assert "Choose zips" in page and "or drop them here" in page and 'accept=".zip"' in page
    assert "Choisir" not in page and "application/zip" not in page  # tout dans la langue du portail
    assert "Versions running" in page and '<span class="code">0.79.0</span>' in page  # le dev de TPRM, au monitoring
    client = navigateur(settings)
    deposer(client, zip_de(version="0.80.0"))
    page = client.get("/admin/releases").text
    assert "Choisir des zips" in page and "ou les glisser ici" in page and "Pas demandée" in page
    assert "Choisir un zip" in client.get("/projets/tprm-release.html").text
    assert datetime.now().strftime(" à %H:") in page  # déposée le ... à hh:mm
    with Session(make_engine(settings.database_url)) as db:
        numero = db.query(Release).one().id
    client.post("/releases/tprm/%d/dev" % numero, data={"csrf": jeton(page)})
    menu = client.get("/admin/releases").text
    assert '<span class="badge badge-warning">Demandée</span>' in menu and "Demandée le " not in menu  # le moment dessous
    assert " MB, sha256 " in anglais.get("/projets/tprm-release.html").text  # la taille de l'audit, en anglais
    assert portail.moment(datetime(2026, 10, 1, 9, 5), False) == "1er octobre 2026 à 09:05"
    assert portail.moment(datetime(2026, 10, 1, 9, 5), True) == "1 October 2026, 09:05"


@pytest.mark.exigence("EX-109")
def test_la_relivraison_forcee_en_dev_jusqu_au_redemarrage(settings: Settings, monkeypatch):
    """Bruno, 29/10/2026 : « un bouton qui permet de forcer la relivraison en dev, une modale qui dit que la version a
    déjà été livrée » : a-livrer.json dit forcee ; elle est en service quand l'application a redémarré après."""
    client = navigateur(settings)
    regler_prod(client)
    page = client.get(deposer(client, zip_de()).headers["location"]).text
    with Session(make_engine(settings.database_url)) as db:
        numero = db.query(Release).one().id
    assert "Forcer la relivraison" in page  # le dev tourne déjà 0.79.0 au monitoring
    client.post("/releases/tprm/%d/dev" % numero, data={"csrf": jeton(page), "forcer": "1"})
    page = client.get("/projets/tprm-release.html").text
    [ligne] = a_livrer(settings)
    assert (ligne["environnement"], ligne["forcee"], ligne["en_service_le"]) == ("dev", True, None)
    assert "Relivraison forcée en dev" in page and "En service en dev" not in page  # démarrée avant la demande
    assert "Relivraison forcée le " in page  # pas « En service » : le dev tourne la version d'avant la demande
    monkeypatch.setitem(DEV, "started_at", (datetime.now() + timedelta(minutes=1)).isoformat(timespec="seconds"))
    page = client.get("/projets/tprm-release.html").text
    assert "En service en dev" in page and a_livrer(settings) == []
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert "Force the redelivery" in client.get("/projets/tprm-release.html").text


def ecrire_livree(settings: Settings, quand: str) -> None:
    """Le job Jenkins écrit dans a-livrer.json ce qu'il a livré (Marc Poisson, 29/10/2026) : livree_le, livree_par."""
    chemin = Path(settings.data_dir) / "releases" / "a-livrer.json"
    fichier = json.loads(chemin.read_text(encoding="utf-8"))
    for ligne in fichier["a_livrer"]:
        ligne.update(livree_le=quand, livree_par="Jenkins")
    chemin.write_text(json.dumps(fichier), encoding="utf-8")


@pytest.mark.exigence("EX-111")
def test_la_livraison_ecrite_par_jenkins_est_reprise_et_sort_du_fichier(settings: Settings):
    """Marc Poisson, 29/10/2026 : le job écrit livree_le et livree_par ; Bruno, même jour : « le fichier a-livrer ne
    contient que ce qui est à livrer » : la livraison va à l'audit, la ligne sort du fichier."""
    client = navigateur(settings)
    regler_prod(client)
    page = client.get(deposer(client, zip_de()).headers["location"]).text
    with Session(make_engine(settings.database_url)) as db:
        numero = db.query(Release).one().id
    client.post("/releases/tprm/%d/dev" % numero, data={"csrf": jeton(page), "forcer": "1"})
    [ligne] = a_livrer(settings)
    assert "livree_le" not in ligne and "livree_par" not in ligne  # absents tant que le job n'a rien livré
    ecrire_livree(settings, "2026-10-29T09:37:08")
    page = client.get("/projets/tprm-release.html").text
    assert "Livrée par Jenkins en dev" in page and "29 octobre 2026 à 09:37" in page  # à l'audit, à l'heure du job
    assert "En service en dev" in page  # le job l'a livrée : la relivraison forcée est faite
    assert a_livrer(settings) == []  # réécrit par le hub : plus rien à livrer
    client.get("/projets/tprm-release.html")
    with Session(make_engine(settings.database_url)) as db:  # relu une seule fois
        assert db.query(ReleaseEvent).filter(ReleaseEvent.action == "dev-livree").count() == 1
    time.sleep(1.05)  # demandee_le est à la seconde : une autre demande, une autre seconde
    client.post("/releases/tprm/%d/dev" % numero, data={"csrf": jeton(page), "forcer": "1"})
    [ligne] = a_livrer(settings)  # une nouvelle demande : rien de livré pour elle
    assert "livree_le" not in ligne
    ecrire_livree(settings, "2026-10-29T08:00:00")  # le job réécrit une liste d'avant la demande : refaite
    chemin = Path(settings.data_dir) / "releases" / "a-livrer.json"
    fichier = json.loads(chemin.read_text(encoding="utf-8"))
    fichier["a_livrer"][0]["demandee_le"] = "2026-10-01T00:00:00"
    chemin.write_text(json.dumps(fichier), encoding="utf-8")
    client.get("/projets/tprm-release.html")
    [ligne] = a_livrer(settings)
    assert ligne["demandee_le"] != "2026-10-01T00:00:00" and "livree_le" not in ligne
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert "Delivered by Jenkins in dev" in client.get("/projets/tprm-release.html").text


def historique(settings: Settings) -> list:
    return json.loads((Path(settings.data_dir) / "releases" / "historique.json").read_text(encoding="utf-8"))["livraisons"]


@pytest.mark.exigence("EX-112")
def test_les_livraisons_passees_sont_historisees_relivraisons_comprises(settings: Settings):
    """Bruno, 29/10/2026 : a-livrer.json « ne contient que ce qui est à livrer », « on historise les livraisons déjà
    passées », « si on force une livraison c'est bien le a-livrer qui porte l'info », « dans IA Hub on doit bien garder
    toutes les demandes et livraisons »."""
    client = navigateur(settings)
    regler_prod(client)
    page = client.get(deposer(client, zip_de()).headers["location"]).text
    with Session(make_engine(settings.database_url)) as db:
        numero = db.query(Release).one().id
    client.post("/releases/tprm/%d/dev" % numero, data={"csrf": jeton(page), "forcer": "1"})
    assert historique(settings) == []  # encore à livrer : dans a-livrer.json seulement
    ecrire_livree(settings, "2026-10-29T09:37:08")
    client.get("/projets/tprm-release.html")
    time.sleep(1.05)  # demandee_le est à la seconde
    client.post("/releases/tprm/%d/dev" % numero, data={"csrf": jeton(page), "forcer": "1"})  # relivrée
    [ligne] = a_livrer(settings)  # la relivraison forcée, dans a-livrer.json
    assert (ligne["version"], ligne["forcee"]) == ("0.79.0", True)
    [passee] = historique(settings)
    assert (passee["version"], passee["forcee"], passee["statut"], passee["livree_le"], passee["livree_par"]) == (
        "0.79.0",
        True,
        "en_service",
        "2026-10-29T09:37:08",
        "Jenkins",
    )
    assert passee["demandee_le"] != ligne["demandee_le"] and passee["en_service_le"]
    ecrire_livree(settings, "2026-10-29T10:00:00")
    page = client.get("/projets/tprm-release.html").text
    assert a_livrer(settings) == [] and [x["livree_le"] for x in historique(settings)] == [
        "2026-10-29T10:00:00",
        "2026-10-29T09:37:08",
    ]  # une ligne par demande, la plus récente d'abord
    assert "Livraisons passées" in page and "historique.json" in page and page.count("Forcée</span>") == 2
    (Path(settings.data_dir) / "releases" / "historique.json").unlink()
    time.sleep(1.05)
    client.post("/releases/tprm/%d/dev" % numero, data={"csrf": jeton(page), "forcer": "1"})
    assert len(historique(settings)) == 2  # refait depuis la base : rien de perdu
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert "Past deliveries" in client.get("/projets/tprm-release.html").text


@pytest.mark.exigence("EX-114")
def test_deux_livraisons_de_suite_chacune_sur_sa_ligne(settings: Settings, monkeypatch):
    """Bruno, 29/10/2026 : un zip poussé, demandé, livré ; la version précédente disait « Delivered on » à l'heure du
    dépôt du dernier zip (la première fois que le hub l'avait vue en service), la courante n'avait pas de date."""
    client = navigateur(settings)
    monkeypatch.setitem(DEV, "version", "0.78.0")
    for numero, version, quand in ((1, "0.79.0", "2026-10-29T09:00:00"), (2, "0.80.0", "2026-10-29T16:56:00")):
        page = client.get(deposer(client, zip_de(version=version)).headers["location"]).text
        time.sleep(1.05)  # demandee_le est à la seconde
        client.post("/releases/tprm/%d/dev" % numero, data={"csrf": jeton(page)})
        ecrire_livree(settings, quand)
        monkeypatch.setitem(DEV, "version", version)  # Jenkins l'a livrée : le dev la répond
    page = client.get("/projets/tprm-release.html").text
    lignes = page.split("releases-table", 1)[1].split("<tbody>", 1)[1].split("</tbody>", 1)[0].split("<tr>")
    courante, precedente = lignes[1], lignes[2]
    assert "0.80.0" in courante and "En service</span>" in courante  # puis, dessous, sa livraison (30/10/2026)
    assert "Livrée le 29 octobre 2026 à 16:56 par Jenkins" in courante
    assert "0.79.0" in precedente and "Remplacée par 0.80.0" in precedente
    assert "Livrée le 29 octobre 2026 à 09:00 par Jenkins" in precedente  # sa propre livraison, plus celle du dépôt
    with Session(make_engine(settings.database_url)) as db:
        premiere = db.get(Release, 1)
        assert releases.replaced_by(db, premiere, "dev", {"dev": "0.79.0"}) == ""  # elle tourne : pas remplacée
        assert releases.replaced_by(db, db.get(Release, 2), "dev", {"dev": "0.79.0"}) == ""  # une plus ancienne
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    page = client.get("/projets/tprm-release.html").text
    assert "Delivered on 29 October 2026, 16:56 by Jenkins" in page and "Replaced by 0.80.0" in page


@pytest.mark.exigence("EX-114")
def test_chaque_release_garde_la_version_qui_l_a_remplacee(settings: Settings, monkeypatch):
    """Bruno, 03/11/2026 : « si je relivre la 220, celle qui était à 215 est toujours replaced by 217 et la 217 est
    marquée replaced by 220. On ne réécrase pas tous les historiques. »"""
    client = navigateur(settings)
    monkeypatch.setitem(DEV, "version", "0.78.0")
    for numero, version in ((1, "0.79.0"), (2, "0.80.0"), (3, "0.81.0")):
        page = client.get(deposer(client, zip_de(version=version)).headers["location"]).text
        time.sleep(1.05)  # demandee_le est à la seconde
        client.post("/releases/tprm/%d/dev" % numero, data={"csrf": jeton(page)})
        ecrire_livree(settings, "2026-11-03T09:0%d:00" % numero)
        monkeypatch.setitem(DEV, "version", version)
    page = client.get("/projets/tprm-release.html").text
    lignes = page.split("releases-table", 1)[1].split("<tbody>", 1)[1].split("</tbody>", 1)[0].split("<tr>")
    assert "0.81.0" in lignes[1] and "En service</span>" in lignes[1]
    assert "0.80.0" in lignes[2] and "Remplacée par 0.81.0" in lignes[2]
    assert "0.79.0" in lignes[3] and "Remplacée par 0.80.0" in lignes[3]  # pas réécrite par la 0.81.0
    with Session(make_engine(settings.database_url)) as db:
        premiere, seconde = db.get(Release, 1), db.get(Release, 2)
        assert releases.replaced_by(db, premiere, "dev", {}) == "0.80.0"  # le monitoring muet n'efface rien
        assert releases.replaced_by(db, seconde, "dev", {}) == "0.81.0"
        assert releases.replaced_by(db, db.get(Release, 3), "dev", {}) == ""


@pytest.mark.exigence("EX-114")
def test_une_demande_qui_n_est_pas_arrivee_ne_remplace_rien(settings: Settings, monkeypatch):
    """Une version demandée et pas livrée, ou en échec, ne remplace personne ; un retour à une version précédente, si."""
    client = navigateur(settings)
    monkeypatch.setitem(DEV, "version", "0.78.0")
    for numero, version in ((1, "0.79.0"), (2, "0.80.0")):
        page = client.get(deposer(client, zip_de(version=version)).headers["location"]).text
        time.sleep(1.05)
        client.post("/releases/tprm/%d/dev" % numero, data={"csrf": jeton(page)})
        if numero == 1:
            ecrire_livree(settings, "2026-11-03T09:00:00")
            monkeypatch.setitem(DEV, "version", version)
    with Session(make_engine(settings.database_url)) as db:
        assert releases.replaced_by(db, db.get(Release, 1), "dev", {"dev": "0.79.0"}) == ""  # elle tourne encore
        assert releases.replaced_by(db, db.get(Release, 1), "dev", {}) == ""  # la 0.80.0 pas encore livrée
    page = client.get(deposer(client, zip_de(version="0.81.0")).headers["location"]).text
    time.sleep(1.05)
    client.post("/releases/tprm/3/dev", data={"csrf": jeton(page)})
    intervenir(client, 3, "dev", type="echec", note="Ne démarre pas")
    time.sleep(1.05)
    client.post("/releases/tprm/1/dev", data={"csrf": jeton(page), "forcer": "1"})  # retour à la 0.79.0
    ecrire_livree(settings, "2026-11-03T10:00:00")
    client.get("/projets/tprm-release.html")
    with Session(make_engine(settings.database_url)) as db:
        assert releases.replaced_by(db, db.get(Release, 2), "dev", {}) == "0.79.0"  # ni la 0.81.0 en échec
        assert releases.replaced_by(db, db.get(Release, 1), "dev", {}) == ""  # sa dernière demande est la dernière


@pytest.mark.exigence("EX-140")
def test_un_proto_livre_a_le_meme_statut_qu_une_implementation(settings: Settings, monkeypatch):
    """Bruno, 03/11/2026 : « les protos ont un statut delivered. Il n'y a pas de raison qu'ils n'aient pas le même statut
    running. C'est des applications en tant que telles. »"""
    client = navigateur(settings)
    for numero, version in ((1, "0.38.0"), (2, "0.39.0")):
        page = client.get(deposer(client, zip_de("tprm-platform-proto", version), "x.zip").headers["location"]).text
        time.sleep(1.05)
        client.post("/releases/tprm/%d/dev" % numero, data={"csrf": jeton(page)})
        ecrire_livree(settings, "2026-11-03T09:0%d:00" % numero)
        monkeypatch.setitem(PROTO, "version", version)
    page = client.get("/projets/tprm-release.html").text
    assert a_livrer(settings) == []
    service = page.split("</tbody>", 1)[0]
    lignes = page.split("releases-table", 2)[2].split("<tbody>", 1)[1].split("</tbody>", 1)[0].split("<tr>")  # après l'implémentation, vide
    assert "Prototype" in service and "0.39.0" in service
    assert "0.39.0" in lignes[1] and "En service</span>" in lignes[1]
    assert "0.38.0" in lignes[2] and "Remplacée par 0.39.0" in lignes[2]
    assert "Forcer la relivraison" in lignes[1]  # comme une implémentation : déjà en dev, la relivraison se force
    with Session(make_engine(settings.database_url)) as db:
        assert db.get(Release, 2).dev_fetched_at is not None  # notée en service par le monitoring


def test_le_lien_dev_d_un_proto_seul_passe_avant_son_lien_proto(settings: Settings):
    site = SimpleNamespace(
        projects={"a": "A", "b": "B", "c": "C"},
        ports={"a-proto": 1, "b-proto": 2},
        depots={"a": {"prototype": "a-proto"}, "b": {"prototype": "b-proto"}, "c": {}},
    )
    lus = []

    def lecteur(name: str, url: str, token: str) -> Remote:
        lus.append(url)
        return Remote(name, url, "ok", {}, "")

    trouves = flotte.of_prototypes(settings, site, {"a-proto": {"dev": "https://a-dev"}}, ["a-proto", "b-proto"], lecteur)
    assert list(trouves) == ["b-proto"] and lus == ["http://localhost:2"]  # a : son Dev, lu avec le projet
    assert flotte.of_prototypes(settings, site, {"b-proto": {"proto": ""}}, ["b-proto"], lecteur) == {}  # éteint


@pytest.mark.exigence("EX-115")
def test_a_livrer_est_lu_sans_attendre_une_page_et_se_vide(settings: Settings, monkeypatch):
    """Bruno, 30/10/2026 : « il faudrait lire rapidement que c'est livré, et que le fichier à livrer soit vide pour que
    le job n'ait rien à faire » : l'application relit a-livrer.json toutes les 30 secondes, sans page ouverte."""
    app = create_app(settings, monitor=lu)
    client = TestClient(app)
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    client.post("/view-as", data={"login": "TECH", "csrf": jeton(client.get("/index.html").text)})
    page = client.get(deposer(client, zip_de(version="0.80.0")).headers["location"]).text
    client.post("/releases/tprm/1/dev", data={"csrf": jeton(page)})
    assert app.state.sweep_releases() is False  # rien de livré : le fichier ne change pas
    assert [x["version"] for x in a_livrer(settings)] == ["0.80.0"]
    ecrire_livree(settings, "2026-10-30T10:00:00")
    assert app.state.sweep_releases() is True  # aucune page ouverte : la lecture suffit
    dossier = Path(settings.data_dir) / "releases"
    assert json.loads((dossier / "a-livrer.json").read_text(encoding="utf-8"))["a_livrer"] == []  # vide
    [passee] = json.loads((dossier / "historique.json").read_text(encoding="utf-8"))["livraisons"]
    assert (passee["version"], passee["livree_le"], passee["statut"]) == ("0.80.0", "2026-10-30T10:00:00", "livree")
    assert app.state.sweep_releases() is False and releases.SWEEP_SECONDS == 30
    page = client.get("/projets/tprm-release.html").text
    assert "Livrée</span>" in page and "Livrée le 30 octobre 2026 à 10:00 par Jenkins" in page
    time.sleep(1.05)  # demandee_le est à la seconde
    client.post("/releases/tprm/1/dev", data={"csrf": jeton(page), "forcer": "1"})
    monkeypatch.setattr(releases, "SWEEP_SECONDS", 0.05)
    with TestClient(create_app(settings, monitor=lu)) as running:  # l'appli lancée relit le fichier d'elle-même
        assert running.get("/health").status_code == 200 and [x["version"] for x in a_livrer(settings)] == ["0.80.0"]
        ecrire_livree(settings, "2026-10-30T11:00:00")
        for _ in range(100):
            if not a_livrer(settings):
                break
            time.sleep(0.05)
        assert a_livrer(settings) == []  # vidé sans aucune page ouverte


def intervenir(client: TestClient, numero: int, env: str, **champs: str) -> str:
    page = client.get("/projets/tprm-release.html").text
    reponse = client.post("/releases/tprm/%d/%s/intervention" % (numero, env), data=dict(champs, csrf=jeton(page)), follow_redirects=False)
    return client.get(reponse.headers["location"]).text


@pytest.mark.exigence("EX-124")
def test_un_retour_en_arriere_de_la_base_est_dit_avant_de_demander(settings: Settings, monkeypatch):
    """Bruno, 30/10/2026 : le hub ramené de la 262 à la 257 ne démarrait plus, la 257 ne connaissait pas la migration
    0017 de la base. La fenêtre le dit avant de demander, et l'audit le garde."""
    client = navigateur(settings)
    deposer(client, zip_de(version="0.79.0", migrations=("0001", "0002")))
    deposer(client, zip_de(version="0.80.0", migrations=("0001", "0002", "0003")))
    monkeypatch.setitem(DEV, "version", "0.80.0")  # la plus récente est en service en dev
    page = client.get("/projets/tprm-release.html").text
    ancienne = page.split('<span class="code">0.79.0</span>', 1)[1].split("</tr>", 1)[0]
    assert "Retour en arrière de la base" in ancienne and "a migré la base en 0003, que la 0.79.0 ne connaît pas" in ancienne
    assert "Retour en arrière de la base" not in page.split('<span class="code">0.79.0</span>', 1)[0]  # la 0.80.0 non
    client.post("/releases/tprm/1/dev", data={"csrf": jeton(page)})
    page = client.get("/projets/tprm-release.html").text
    assert "Retour en arrière : base en 0003" in page  # l'audit
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    page = client.get("/projets/tprm-release.html").text
    assert "Going back: database at 0003" in page and "Going back on the database" in page


@pytest.mark.exigence("EX-123")
def test_une_livraison_ratee_ou_faite_a_la_main_se_note_sur_sa_demande(settings: Settings, monkeypatch):
    """Bruno, 30/10/2026 : la 257 demandée, livrée par Jenkins, n'a jamais démarré ; le hub relivré à la main, la demande
    restait « Demandée », rien dans l'historique. Le tech admin note ce qui s'est passé : la demande sort de
    a-livrer.json (le job relivrerait la version qui plante) et l'historique le garde."""
    client = navigateur(settings)
    monkeypatch.setitem(DEV, "version", "0.78.0")
    page = client.get(deposer(client, zip_de(version="0.79.0")).headers["location"]).text
    assert "Noter une intervention" not in page  # rien de demandé, rien à noter
    assert "jamais été demandée en dev" in intervenir(client, 1, "dev", type="echec", note="Rien")
    client.post("/releases/tprm/1/dev", data={"csrf": jeton(page)})
    assert [x["version"] for x in a_livrer(settings)] == ["0.79.0"]
    page = client.get("/projets/tprm-release.html").text
    assert "Noter une intervention" in page and "Intervention sur la 0.79.0 en dev" in page
    assert "Dire ce qui s&#39;est passé." in intervenir(client, 1, "dev", type="echec", note="  ")
    futur = (datetime.now() + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M")
    assert "ne se note pas dans le futur" in intervenir(client, 1, "dev", type="echec", note="x", quand=futur)
    assert "Intervention inconnue" in intervenir(client, 1, "dev", type="autre", note="x")
    ecrire_livree(settings, datetime.now().isoformat(timespec="seconds"))  # Jenkins l'a livrée, elle ne démarre pas
    client.get("/projets/tprm-release.html")
    quand = datetime.now().strftime("%Y-%m-%dT%H:%M")
    page = intervenir(
        client, 1, "dev", type="echec", quand=quand, note="Migration 0017 inconnue, le conteneur s'arrête ; 0.78.0 relivrée à la main"
    )
    assert "Intervention notée sur la 0.79.0 en dev." in page
    assert "Échec le " in page and "Migration 0017 inconnue" in page and "Échec en dev" in page
    assert "déjà notée en échec" in intervenir(client, 1, "dev", type="echec", note="encore")
    assert a_livrer(settings) == []
    [passee] = historique(settings)
    assert (passee["statut"], passee["echec_par"], passee["a_la_main"]) == ("echec", "Morgan Petit", False)
    assert passee["livree_par"] == "Jenkins" and passee["note"].startswith("Migration 0017 inconnue")

    # le hub tombé ne lit plus rien : la demande suivante est livrée à la main, notée une fois le hub revenu
    page = client.get(deposer(client, zip_de(version="0.80.0")).headers["location"]).text
    client.post("/releases/tprm/2/dev", data={"csrf": jeton(page)})
    assert [x["version"] for x in a_livrer(settings)] == ["0.80.0"]
    page = intervenir(client, 2, "dev", type="manuelle", note="docker compose up à la main, le hub était tombé")
    assert a_livrer(settings) == []  # le job ne la relivre pas
    assert "Livrée à la main le " in page and "Livrée à la main en dev" in page
    assert "déjà livrée" in intervenir(client, 2, "dev", type="manuelle", note="encore")
    manuelle = historique(settings)[0]
    assert (manuelle["version"], manuelle["statut"], manuelle["a_la_main"]) == ("0.80.0", "livree", True)
    assert "À la main" in client.get("/projets/tprm-release.html").text
    with Session(make_engine(settings.database_url)) as db:  # la date donnée, à la minute ; jamais avant la demande
        release = db.get(Release, 2)
        hier = datetime.now() - timedelta(days=1)
        with pytest.raises(AdminError, match="après la demande"):
            releases.intervene(
                db, release, "dev", "echec", "x", access.User("TECH", "Morgan Petit", role=access.TECH_ADMIN), datetime.now(), hier
            )
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    page = client.get("/projets/tprm-release.html").text
    assert "Note an intervention" in page and "Delivered by hand on " in page and "Failed on " in page


def test_une_version_majeure_repart_de_1_0(tmp_path: Path):
    """Bruno, 30/11/2026 : la 1.0.0 est la livraison écrite dans majeures.json du dépôt, la 1.n.0 la n-ième après elle ;
    le hub la retrouve par pages-projets.json (« majeures »), sans quoi une 1.n.0 ne dit aucune livraison."""
    from ia_project_hub.pages import Site

    def release(version: str) -> Release:
        return Release(project="tprm", depot="tprm-platform", version=version)

    assert releases.delivery_of(release("0.136.0")) == 136 and releases.delivery_of(release("0.136.1"), {"1": 137}) == 136
    assert [releases.delivery_of(release(v), {"1": 137}) for v in ("1.0.0", "1.3.1")] == [137, 140]
    assert releases.delivery_of(release("1.3.0")) == 0 and releases.delivery_of(release("2.0.0"), {"1": 137}) == 0
    assert releases.version_key(release("1.0.0")) > releases.version_key(release("0.136.1"))
    (tmp_path / "pages-projets.json").write_text(json.dumps({"majeures": {"tprm-platform": {"1": 137}}}), encoding="utf-8")
    assert Site.read(tmp_path).majors == {"tprm-platform": {"1": 137}}


@pytest.mark.exigence("EX-176")
def test_une_version_demandee_jamais_livree_puis_depassee_est_sautee(settings: Settings):
    """Bruno, 30/11/2026 : une version pas livrée parce qu'une plus récente a été demandée après elle passe à Sautée,
    au lieu de rester « Demandée » ; le menu ne garde qu'une ligne par dépôt, la plus récente demandée."""
    client = navigateur(settings)
    deposer(client, zip_de(version="0.90.0"))
    deposer(client, zip_de(version="0.91.0"))
    with Session(make_engine(settings.database_url)) as db:
        ids = {x.version: x.id for x in db.query(Release)}
    page = client.get("/projets/tprm-release.html").text
    client.post("/releases/tprm/%d/dev" % ids["0.90.0"], data={"csrf": jeton(page)})
    assert "Sautée" not in client.get("/projets/tprm-release.html").text
    client.post("/releases/tprm/%d/dev" % ids["0.91.0"], data={"csrf": jeton(page)})
    onglet = client.get("/projets/tprm-release.html").text
    assert onglet.count('<span class="badge badge-neutral">Sautée</span>') == 1
    assert "Skipped" in navigateur(settings, langue_choisie="en").get("/projets/tprm-release.html").text
    menu = client.get("/admin/releases").text
    assert "Sautée" not in menu and menu.count('<span class="code">0.91.0</span>') == 2  # dernier zip et dev


@pytest.mark.exigence("EX-182")
def test_livree_par_jenkins_sans_redemarrage_est_dite_en_rouge(settings: Settings, monkeypatch):
    """Bruno, 01/12/2026 : le hub de dev noté livré par Jenkins à 00:13 tournait toujours la 0.454 démarrée à 19:00.
    Dix minutes après la livraison du job, l'application qui n'a pas redémarré, ou qui répond une autre version, est dite."""
    client = navigateur(settings)
    regler_prod(client)
    page = client.get(deposer(client, zip_de(version="0.80.0")).headers["location"]).text
    with Session(make_engine(settings.database_url)) as db:
        numero = db.query(Release).one().id
    client.post("/releases/tprm/%d/dev" % numero, data={"csrf": jeton(page)})
    ecrire_livree(settings, (datetime.now() - timedelta(minutes=20)).isoformat(timespec="seconds"))
    onglet = client.get("/projets/tprm-release.html").text
    assert "Livrée, pas redémarrée" in onglet  # le dev tourne la 0.79.0 démarrée le 01/10/2026
    assert "Livrée, pas redémarrée" in client.get("/admin/releases").text
    monkeypatch.setitem(DEV, "started_at", datetime.now().isoformat(timespec="seconds"))  # redémarrée, l'ancienne version
    assert "Livrée, la 0.79.0 répond" in client.get("/projets/tprm-release.html").text
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert "Delivered, 0.79.0 answers" in client.get("/projets/tprm-release.html").text
    monkeypatch.setitem(DEV, "version", "0.80.0")  # la bonne version répond : en service
    assert "Livrée, la" not in client.get("/projets/tprm-release.html").text


@pytest.mark.exigence("EX-182")
def test_une_livraison_recente_reste_livree_le_temps_du_redemarrage(settings: Settings):
    client = navigateur(settings)
    regler_prod(client)
    page = client.get(deposer(client, zip_de(version="0.80.0")).headers["location"]).text
    with Session(make_engine(settings.database_url)) as db:
        numero = db.query(Release).one().id
    client.post("/releases/tprm/%d/dev" % numero, data={"csrf": jeton(page)})
    ecrire_livree(settings, (datetime.now() - timedelta(minutes=2)).isoformat(timespec="seconds"))
    onglet = client.get("/projets/tprm-release.html").text
    assert "Livrée, pas redémarrée" not in onglet and "Livrée" in onglet


@pytest.mark.exigence("EX-190")
def test_un_etat_pas_ok_des_versions_en_service_ouvre_sa_raison(settings: Settings):
    """Bruno, 01/12/2026 : « qd jai un warning ou error il faut que je puisse voir rapidement pkoi » (Versions en
    service de Release) : le badge ouvre la même fenêtre que sur la page Monitoring."""

    def en_panne(name: str, url: str, token: str) -> Remote:
        if ":8797" in url:  # le dev de TPRM
            report = dict(REPORT, version="0.79.0", env="dev", status="error")
            report["checks"] = [{"name": "Database", "status": "error", "detail": "connection refused"}]
            return Remote(name, url, "error", report, "")
        return lu(name, url, token)

    client = TestClient(create_app(settings, monitor=en_panne))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    page = client.get("/index.html").text
    client.post("/view-as", data={"login": "TECH", "csrf": jeton(page)})
    deposer(client, zip_de())
    for page in (client.get("/admin/releases").text, client.get("/projets/tprm-release.html").text):
        assert 'class="badge badge-danger badge-detail" data-dialog-open="etat-' in page
        assert "connection refused" in page and "Contrats" in page  # le contrôle et le connecteur en erreur
        assert "/admin/logs?appli=tprm&amp;env=dev" in page


@pytest.mark.exigence("EX-198")
def test_le_badge_de_synchro_et_la_mise_a_niveau_de_la_prod(settings: Settings, monkeypatch):
    """02/12/2026 (Bruno) : un badge dit si le dev et la prod tournent la même version ; un bouton met la prod à niveau
    de la version du dev, derrière une fenêtre, grisé tant que le PO n'a pas validé ce qu'elle livre."""
    client = navigateur(settings)
    menu = client.get("/admin/releases").text
    assert "Pas de prod" not in menu  # aucune release déposée : aucune ligne
    regler_prod(client)
    deposer(client, zip_de())  # 0.79.0, en service en dev ; la prod répond 0.78.0
    with Session(make_engine(settings.database_url)) as db:
        numero = db.query(Release).one().id
    menu = client.get("/admin/releases").text
    assert "Prod en retard sur le dev" in menu and 'title="Dev en 0.79.0, prod en 0.78.0."' in menu
    assert "Attend la validation du PO" in menu and "disabled" in menu.split("Prod en retard sur le dev", 1)[1].split("</td>", 1)[0]
    assert "Prod en retard sur le dev" in client.get("/projets/tprm-release.html").text  # l'onglet du projet aussi
    with Session(make_engine(settings.database_url)) as db:
        liste = modifications.surveyed(SITE)["tprm"]
        valideur = access.User("PO-TPRM", "Camille Durand", role=access.PO, po_projects=frozenset({"tprm"}))
        modifications.validate(db, "tprm", liste, modifications.blocking(liste, 79), valideur, datetime.now())
        db.commit()
    menu = client.get("/admin/releases").text
    assert 'data-confirm-title="Mettre la prod à niveau en 0.79.0 ?"' in menu
    assert "La prod passe de la 0.78.0 à la 0.79.0" in menu and 'action="/releases/tprm/%d/prod"' % numero in menu
    reponse = client.post(
        "/releases/tprm/%d/prod" % numero, data={"csrf": jeton(menu), "dev_valide": "1", "retour": "menu"}, follow_redirects=False
    )
    assert reponse.headers["location"].startswith("/admin/releases?")  # retour sur la page du menu
    assert "Version 0.79.0 demandée en prod." in client.get(reponse.headers["location"]).text
    assert [(x["environnement"], x["dev_valide"]) for x in a_livrer(settings)] == [("prod", True)]
    assert "Mise à niveau demandée" in client.get("/admin/releases").text
    monkeypatch.setitem(REPORT, "version", "0.79.0")  # Jenkins l'a livrée en prod
    menu = client.get("/admin/releases").text
    assert "Dev et prod synchronisés" in menu and "Mettre à niveau la prod" not in menu
    assert "Dev and prod in sync" in navigateur(settings, langue_choisie="en").get("/admin/releases").text
