"""Les rôles (20/10/2026, Bruno : « deux rôles : reader, aucune modif possible, lecture seule, et ensuite PO qui peut
gérer les exigences », et un tech admin qui gère les droits d'accès, avec le changement de rôle comme dans les
applications). Tout le monde voit tous les projets, l'usage de l'IA compris (30/09/2026)."""

from __future__ import annotations

import html
import re
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from tests.tech import TECH, nommer_tech

from bnp_shared.auth import session_value
from bnp_shared.db import make_engine, make_session_factory
from ia_project_hub import access, jobs, langue
from ia_project_hub.pages import Site, fill
from ia_project_hub.settings import Settings
from ia_project_hub.site import SITE
from ia_project_hub.ui_web.app import create_app

PROJETS = Site.read(SITE).projects
MAINTENANT = datetime(2026, 10, 20)


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["seed-demo"]) == 0  # TECH, PO-TPRM, PO-OPS, READER
    nommer_tech(url)  # le tech admin vient de TECH_ADMINS seul (30/11/2026)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path), auth_mode="choose")


@pytest.fixture()
def db(settings: Settings):
    engine = make_engine(settings.database_url)
    with make_session_factory(engine)() as session:
        yield session
    engine.dispose()


def navigateur(settings: Settings, login: str = "") -> TestClient:
    client = TestClient(create_app(settings))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")  # the tests read the French pages; the default is English
    if login:
        client.cookies.set(settings.session_cookie, session_value(settings, login), domain="testserver.local")
    return client


def jeton(page: str) -> str:
    return re.search(r'name="csrf" value="(\w+)"', page).group(1)


def cartes(client: TestClient) -> list:
    names = re.findall(r'<span class="projet-nom"><a href="projets/[\w-]+\.html">([^<]+)</a>', client.get("/").text)
    return [html.unescape(n) for n in names]  # « Com'it » is written Com&#x27;it in the page


@pytest.mark.parametrize("login", ["TECH", "PO-TPRM", "READER"])
def test_tout_le_monde_voit_tous_les_projets(settings: Settings, login: str):
    client = navigateur(settings, login)
    assert cartes(client) == list(PROJETS.values())
    assert "<summary>Projets</summary>" in client.get("/").text
    for cle in PROJETS:
        assert client.get("/projets/%s.html" % cle).status_code == 200
    assert client.get("/usage-ia.html").status_code == 200


def test_le_poste_s_ouvre_en_premier_tech_admin_avec_son_menu(settings: Settings):
    client = navigateur(settings)
    page = client.get("/").text
    assert '<span class="user-menu-name">Morgan Petit</span>' in page and '<span class="user-menu-role">Tech admin</span>' in page
    assert "<summary>Tech admin</summary>" in page and "/admin/acces" in page
    assert "View as" in page and "Agir en tant que" in page
    assert settings.session_cookie in client.cookies  # the choice is kept
    acces = client.get("/admin/acces")
    assert acces.status_code == 200 and "4 personne(s)" in acces.text and "Camille Durand" in acces.text
    assert 'aria-current="page">Droits d&#39;accès' in acces.text or 'aria-current="page">Droits d\'accès' in acces.text


@pytest.mark.exigence("EX-002")
def test_le_lecteur_lit_sans_rien_modifier(settings: Settings):
    client = navigateur(settings, "READER")
    page = client.get("/projets/tprm-exigences.html").text
    assert '<span class="user-menu-role">Lecteur</span>' in page
    assert "/exigences/tprm/ajouter" not in page and 'name="numeros"' not in page
    fiche = client.get("/exigences/tprm/EX-001")  # the card, read only, is for everybody (30/10/2026)
    assert fiche.status_code == 200 and "/modifier" not in fiche.text and "exig-valider" not in fiche.text
    assert client.get("/exigences/tprm/EX-001/modifier").status_code == 403
    assert client.get("/exigences/tprm/export.md").status_code == 200  # the export stays for everybody
    assert "<summary>Tech admin</summary>" not in page and "Agir en tant que" not in page
    assert "<!--hub:reglages-->" not in client.get("/projets/tprm.html").text  # no pencil of the links
    assert client.get("/monitoring.html").status_code == 403  # the monitoring: the tech admin's (21/10/2026)
    assert client.get("/exigences/tprm/ajouter").status_code == 403
    assert client.get("/admin/acces").status_code == 403
    assert client.post("/reglages/tprm", data={"csrf": jeton(page), "dev:tprm": "http://x"}).status_code == 403
    assert client.post("/admin/acces", data={"csrf": jeton(page), "login": "X", "role": "tech_admin"}).status_code == 403


@pytest.mark.exigence("EX-024")
def test_le_po_modifie_les_exigences_de_ses_projets_seulement(settings: Settings):
    client = navigateur(settings, "PO-TPRM")
    page = client.get("/projets/tprm-exigences.html").text
    assert '<span class="user-menu-role">PO : TPRM' in page
    assert "/exigences/tprm/ajouter" in page
    assert client.get("/exigences/tprm/ajouter").status_code == 200
    autre = next(k for k in PROJETS if k != "tprm")
    assert client.get("/exigences/%s/ajouter" % autre).status_code in (403, 404)
    assert client.get("/exigences/inconnu/ajouter").status_code == 403
    assert "<!--hub:reglages-->" not in client.get("/projets/tprm.html").text


@pytest.mark.exigence("EX-033")
def test_le_tech_admin_agit_en_po_de_tous_les_projets_puis_revient(settings: Settings):
    client = navigateur(settings, "TECH")
    page = client.get("/projets/tprm-exigences.html").text
    assert "/exigences/tprm/ajouter" in page  # a tech admin is PO of every project (workshop of 21/10/2026)
    assert client.get("/exigences/govco/ajouter").status_code == 200
    answer = client.post(
        "/role", data={"csrf": jeton(page), "role": "po", "retour": "/projets/tprm-exigences.html"}, follow_redirects=False
    )
    assert answer.status_code == 303 and answer.headers["location"] == "/projets/tprm-exigences.html"
    page = client.get("/projets/tprm-exigences.html").text
    assert '<span class="user-menu-role">PO</span>' in page and "/exigences/tprm/ajouter" in page
    assert "<summary>Tech admin</summary>" not in page and "Agir en tant que" in page  # they may come back
    assert '<details class="role-view">' in page and "En tant que PO" in page and "Revenir en tech admin" in page
    assert "Agir en tant que Lecteur" in page and "Agir en tant que PO" not in page
    assert client.get("/exigences/govco/ajouter").status_code == 200
    assert client.get("/admin/acces").status_code == 403
    client.post("/role", data={"csrf": jeton(page), "role": "reader", "retour": "https://ailleurs.example/"})
    page = client.get("/").text
    assert '<span class="user-menu-role">Lecteur</span>' in page
    answer = client.post(
        "/role", data={"csrf": jeton(page), "role": "tech_admin", "retour": "https://ailleurs.example/"}, follow_redirects=False
    )
    assert answer.headers["location"] == "/index.html"  # never another site
    assert "<summary>Tech admin</summary>" in client.get("/").text
    assert client.post("/role", data={"csrf": jeton(page), "role": "roi"}).status_code == 404
    assert client.post("/role", data={"csrf": "faux", "role": "po"}).status_code == 403


def test_seul_le_tech_admin_change_de_role(settings: Settings):
    client = navigateur(settings, "PO-TPRM")
    page = client.get("/").text
    assert client.post("/role", data={"csrf": jeton(page), "role": "reader"}).status_code == 403


@pytest.mark.exigence("EX-036")
def test_view_as_choisit_une_personne_declaree(settings: Settings):
    client = navigateur(settings)
    page = client.get("/").text
    assert "Sophie Bernard - Lecteur" in page and "Camille Durand - PO : TPRM" in page
    client.post("/role", data={"csrf": jeton(page), "role": "po"})
    answer = client.post("/view-as", data={"csrf": jeton(page), "login": "PO-TPRM"}, follow_redirects=False)
    assert answer.status_code == 303
    page = client.get("/").text
    assert '<span class="user-menu-name">Camille Durand</span>' in page and "Agir en tant que" not in page
    assert client.post("/view-as", data={"csrf": jeton(page), "login": "PERSONNE"}).status_code == 404
    assert client.post("/view-as", data={"csrf": "faux", "login": "TECH"}).status_code == 403


@pytest.mark.exigence("EX-028", "EX-030")
def test_le_tech_admin_declare_modifie_et_retire(settings: Settings):
    client = navigateur(settings, "TECH")
    page = client.get("/admin/acces").text
    token = jeton(page)
    answer = client.post(
        "/admin/acces", data={"csrf": token, "login": "dom\\b54321", "name": "Alex Martin", "role": "po", "projets": ["tprm", "govco"]}
    )
    assert "Alex Martin enregistré." in answer.text
    assert "PO : " in answer.text and "B54321" in answer.text
    edition = client.get("/admin/acces?modifier=B54321").text
    assert "Modifier Alex Martin" in edition and "readonly" in edition and "Retirer Alex Martin ?" in edition
    assert client.get("/admin/acces?modifier=TECH").text.count("Retirer Morgan") == 0  # never themselves
    answer = client.post("/admin/acces", data={"csrf": token, "login": "B54321", "name": "", "role": "reader"})
    assert "Alex Martin enregistré." in answer.text
    nouveau = navigateur(settings, "B54321")
    assert '<span class="user-menu-role">Lecteur</span>' in nouveau.get("/").text
    answer = client.post("/admin/acces/retirer", data={"csrf": token, "login": "B54321"})
    assert "B54321 retiré : lecteur désormais." in answer.text and "Alex Martin" not in answer.text


@pytest.mark.exigence("EX-028", "EX-029", "EX-030")
def test_l_ecran_des_droits_par_uid_avec_tout_selectionner(settings: Settings):
    """21/10/2026 (Bruno) : l'identifiant s'appelle UID, celui que le SSO donne ; « Tout sélectionner » pour les projets
    d'un PO ; chaque personne avec son rôle en badge et, pour un PO, ses projets."""
    client = navigateur(settings, "TECH")
    page = client.get("/admin/acces?modifier=PO-OPS").text
    assert "<th>UID</th>" in page and "Identifiant" not in page and 'placeholder="A12345"' in page
    assert '<tr aria-current="true">' in page and '<span class="code">PO-OPS</span>' in page
    assert '<span class="badge badge-success">PO</span>' in page and '<span class="badge badge-info">Tech admin</span>' in page
    assert '<span class="chip">GovCo</span>' in page and "Tous les projets" in page
    assert 'data-cocher="projets" value="1">Tout sélectionner</button>' in page
    assert 'data-cocher="projets" value="0">Tout désélectionner</button>' in page
    assert 'data-compte="projets" data-modele="%d / %d projets">3 / ' in page
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    page = client.get("/admin/acces").text
    assert ">Select all</button>" in page and ">Clear all</button>" in page and "0 / " in page


@pytest.mark.exigence("EX-032", "EX-100")
@pytest.mark.parametrize(
    "champs, motif",
    [
        ({"login": "", "role": "po", "projets": ["tprm"]}, "Un UID est nécessaire."),
        ({"login": "C11111", "role": "roi"}, "Rôle inconnu : roi."),
        ({"login": "C11111", "role": "po"}, "Un PO a au moins un projet."),
        ({"login": "C11111", "role": "po", "projets": ["nulle-part"]}, "Projet inconnu : nulle-part."),
        (
            {"login": "damien.martin@example.invalid", "role": "po", "projets": ["govco"]},
            "DAMIEN.MARTIN n'est pas un UID (A12345) : le SSO ne le reconnaîtrait jamais.",
        ),
        ({"login": "TECH", "role": "reader"}, "TECH est tech admin par le réglage TECH_ADMINS du serveur."),
        ({"login": "C11111", "role": "tech_admin"}, "Le rôle tech admin ne se donne que par le réglage TECH_ADMINS du serveur."),
    ],
)
def test_les_refus_de_l_ecran_des_droits(settings: Settings, champs: dict, motif: str):
    client = navigateur(settings, "TECH")
    token = jeton(client.get("/admin/acces").text)
    answer = client.post("/admin/acces", data=dict(champs, csrf=token))
    assert 'class="alert alert-danger">%s' % html.escape(motif).replace("&#x27;", "&#39;") in answer.text


@pytest.mark.exigence("EX-032")
def test_les_refus_pour_retirer(settings: Settings):
    client = navigateur(settings, "TECH")
    token = jeton(client.get("/admin/acces").text)
    assert (
        html.escape("Un tech admin ne se retire pas lui-même.")
        in client.post("/admin/acces/retirer", data={"csrf": token, "login": "TECH"}).text
    )
    assert "Personne n&#39;est déclaré sous FANTOME." in client.post("/admin/acces/retirer", data={"csrf": token, "login": "fantome"}).text
    assert client.post("/admin/acces/retirer", data={"csrf": "faux", "login": "READER"}).status_code == 403


@pytest.mark.exigence("EX-032")
def test_un_tech_admin_du_reglage_ne_se_change_pas_a_l_ecran(settings: Settings, tmp_path: Path):
    reglage = Settings(
        env="dev",
        database_url=settings.database_url,
        secret_key="test",
        data_dir=str(tmp_path),
        auth_mode="choose",
        tech_admins_raw="dom\\c11111, READER",
    )
    client = navigateur(reglage, "READER")
    page = client.get("/admin/acces").text
    assert page.count('<span class="badge badge-neutral">TECH_ADMINS</span>') == 2 and "C11111" in page
    assert "modifier=READER" not in page
    answer = client.post("/admin/acces", data={"csrf": jeton(page), "login": "C11111", "role": "reader"})
    assert "C11111 est tech admin par le réglage TECH_ADMINS du serveur." in answer.text


def test_les_droits_en_anglais(settings: Settings):
    client = navigateur(settings, "PO-TPRM")
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert '<span class="user-menu-role">PO: TPRM' in client.get("/").text
    reader = navigateur(settings, "READER")
    reader.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert '<span class="user-menu-role">Reader</span>' in reader.get("/").text
    tech = navigateur(settings, "TECH")
    tech.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    page = tech.get("/admin/acces").text
    assert "Access rights" in page and "4 people" in page and "Act as" in page and "role-view" not in page
    tech.post("/role", data={"csrf": jeton(page), "role": "reader"})
    page = tech.get("/").text
    assert "Acting as Reader" in page and "Back to tech admin" in page and "Act as PO" in page


# access.py lui-même


def test_une_personne_sans_nom_est_utilisateur_en_anglais_user():
    assert access.person() == access.User(login="", name="Utilisateur")
    assert langue.name(access.person(), langue.EN) == "User"


@pytest.mark.exigence("EX-037")
def test_seed_demo_seulement_sur_une_table_vide(db):
    assert access.seed_demo(db, MAINTENANT, PROJETS) is False  # the fixture already declared them
    assert [u.login for u in access.people(db)] == ["PO-TPRM", "PO-OPS", "TECH", "READER"]  # by name


def test_seed_demo_sans_les_projets_d_un_po(tmp_path: Path, monkeypatch):
    url = "sqlite:///%s" % (tmp_path / "vide.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    engine = make_engine(url)
    with make_session_factory(engine)() as session:
        assert access.seed_demo(session, MAINTENANT, ["tprm"]) is True
        logins = {u.login: u for u in access.people(session)}
    engine.dispose()
    assert "PO-OPS" not in logins and logins["PO-TPRM"].po_projects == {"tprm"}


def test_les_anciens_roles_sont_relus(db):
    db.add(access.Person(login="ANCIEN", name="Ancien", role="admin", created_at=MAINTENANT))
    db.add(access.Person(login="LECTEUR", name="Lecteur", role="reader", created_at=MAINTENANT))
    db.add(access.Person(login="SANS", name="Sans", role="", created_at=MAINTENANT))
    db.add(access.PoProject(login="SANS", project="tprm"))
    db.flush()
    assert access.load_user(db, "ancien").role == access.READER  # tech admin by TECH_ADMINS only (30/11/2026)
    assert access.load_user(db, "lecteur").role == access.READER
    assert access.load_user(db, "sans").role == access.PO and access.load_user(db, "sans").po_projects == {"tprm"}
    assert access.load_user(db, "") is None and access.load_user(db, "inconnu") is None


def test_les_droits_d_une_personne(db):
    po = access.with_rights(db, access.person("po-tprm"), ())
    assert po.name == "Camille Durand" and po.may_edit("tprm") and not po.may_edit("govco") and not po.may_switch
    chef = access.with_rights(db, access.person("po-tprm"), ["PO-TPRM"])
    assert chef.is_tech_admin and chef.from_settings and chef.may_edit("tprm") and chef.may_switch
    en_po = access.acting(chef, access.PO, PROJETS)
    assert en_po.switched and en_po.may_edit("govco") and en_po.may_switch and not en_po.is_tech_admin
    assert access.acting(po, access.READER, PROJETS) is po  # only a tech admin switches
    assert access.acting(chef, "roi", PROJETS) is chef
    assert access.first_tech_admin(db) is None  # no fictive tech admin: anybody, a reader (30/11/2026)


def test_le_tech_admin_du_reglage_qui_n_est_pas_declare(db):
    assert access.first_tech_admin(db, ["CHEF", "TECH"]).login == "CHEF"  # the first of the setting
    chef = next(u for u in access.people(db, ["CHEF"]) if u.login == "CHEF")
    assert chef.is_tech_admin and chef.from_settings and chef.name == "CHEF"


def test_un_identifiant_inconnu_ne_s_ouvre_pas_en_tech_admin_sans_tech_admin(tmp_path: Path, monkeypatch):
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    client = navigateur(Settings(env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path), auth_mode="choose"))
    page = client.get("/").text
    assert '<span class="user-menu-name">Utilisateur</span>' in page and '<span class="user-menu-role">Lecteur</span>' in page
    assert "<summary>Tech admin</summary>" not in page


def test_les_marques_restent_des_commentaires():
    page = "<!--projet:tprm-->TPRM<!--/projet:tprm--><!--hub:reserve-->IA<!--/hub:reserve--><!--hub:admin--><!--hub:user-->"
    assert fill(page, "MENU") == "<!--projet:tprm-->TPRM<!--/projet:tprm--><!--hub:reserve-->IA<!--/hub:reserve-->MENU"
    assert fill(page, "MENU", "ADMIN").endswith("IA<!--/hub:reserve-->ADMINMENU")


def test_un_site_sans_carte_des_pages_reste_servi(tmp_path: Path):
    assert Site.read(tmp_path).projects == {}


# Le tech admin ne vient que de TECH_ADMINS (30/11/2026, Bruno : « tech admin ne peut se donner que via la variable
# d'environnement et pas dans l'UI »)


@pytest.mark.exigence("EX-171")
def test_l_ecran_ne_donne_pas_le_role_tech_admin(settings: Settings):
    client = navigateur(settings, TECH)
    page = client.get("/admin/acces").text
    assert 'name="role" value="tech_admin"' not in page and 'name="role" value="po"' in page and 'name="role" value="reader"' in page
    answer = client.post("/admin/acces", data={"csrf": jeton(page), "login": "C11111", "role": "tech_admin"})
    assert "Le rôle tech admin ne se donne que par le réglage TECH_ADMINS du serveur." in answer.text
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    answer = client.post("/admin/acces", data={"csrf": jeton(page), "login": "C11111", "role": "tech_admin"})
    assert "The tech admin role is only given by the TECH_ADMINS setting of the server." in answer.text
    assert access.DECLARED == {access.PO: "PO", access.READER: "Lecteur"}


@pytest.mark.exigence("EX-171", "EX-037")
def test_les_tech_admins_en_base_deviennent_lecteurs_a_init_db(tmp_path: Path, monkeypatch, caplog):
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["seed-demo"]) == 0
    engine = make_engine(url)
    with make_session_factory(engine)() as db:
        assert {p.role for p in db.query(access.Person)} == {access.PO, access.READER}  # seed-demo: no tech admin
        db.add(access.Person(login="A11111", name="Ancien tech admin", role=access.TECH_ADMIN, created_at=MAINTENANT))
        db.add(access.Person(login="A22222", name="Ancien admin", role="admin", created_at=MAINTENANT))
        db.add(access.Person(login="A33333", name="Admin et PO", role=access.TECH_ADMIN, created_at=MAINTENANT))
        db.add(access.PoProject(login="A33333", project="tprm"))
        db.commit()
    with caplog.at_level("INFO"):
        assert jobs.main(["init-db"]) == 0
    assert "Role tech admin of A11111 in hub_people made reader (origin: TECH_ADMINS)" in caplog.text
    with make_session_factory(engine)() as db:
        roles = {p.login: p.role for p in db.query(access.Person)}
        assert (roles["A11111"], roles["A22222"], roles["A33333"]) == (access.READER, access.READER, access.PO)  # nobody deleted
        trace = db.get(access.Setting, access.DEMOTED)
        assert (trace.value, trace.changed_by) == ("A11111,A22222,A33333", "TECH_ADMINS")
    caplog.clear()
    with caplog.at_level("INFO"):
        assert jobs.main(["init-db"]) == 0  # once done, nothing to do
    assert "origin: TECH_ADMINS" not in caplog.text
    engine.dispose()


@pytest.mark.exigence("EX-171")
def test_view_as_s_ouvre_sur_le_premier_uid_de_tech_admins(settings: Settings):
    reglage = Settings(
        env="dev", database_url=settings.database_url, secret_key="test", data_dir=settings.data_dir, tech_admins_raw="C22222, TECH"
    )
    client = navigateur(reglage)
    page = client.get("/").text
    assert '<span class="user-menu-name">C22222</span>' in page and '<span class="user-menu-role">Tech admin</span>' in page
    assert '<option value="C22222" selected>' in page and '<option value="TECH">' in page  # each UID of the setting
    client.post("/view-as", data={"csrf": jeton(page), "login": "TECH"})
    assert '<span class="user-menu-name">Morgan Petit</span>' in client.get("/").text
    sans = navigateur(Settings(env="dev", database_url=settings.database_url, secret_key="test", data_dir=settings.data_dir))
    page = sans.get("/").text  # people declared, none in TECH_ADMINS: a reader, never one of them
    assert '<span class="user-menu-name">Utilisateur</span>' in page and '<span class="user-menu-role">Lecteur</span>' in page
    assert "<summary>Tech admin</summary>" not in page
    engine = make_engine(settings.database_url)
    with make_session_factory(engine)() as db:
        assert access.with_rights(db, access.person(TECH), ()).role == access.READER  # declared, not in the setting
    engine.dispose()


@pytest.mark.exigence("EX-194")
def test_view_as_met_les_uid_de_tech_admins_en_tete_sans_ligne_en_base(settings: Settings):
    """Consigne du 01/12/2026 du responsable du kit : un UID de TECH_ADMINS entre en tech admin sans aucune ligne en
    base ; View as les met en tête, dans l'ordre du réglage, déclarés ou non."""
    reglage = replace(settings, tech_admins_raw="Z98765, TECH")
    engine = make_engine(settings.database_url)
    with make_session_factory(engine)() as db:
        assert db.get(access.Person, "Z98765") is None
        assert [u.login for u in access.people(db, reglage.tech_admins)][:2] == ["Z98765", "TECH"]
        sans_ligne = access.with_rights(db, access.person("z98765"), reglage.tech_admins)
        assert sans_ligne.is_tech_admin and sans_ligne.from_settings and sans_ligne.name == "Z98765"
        declare = access.load_user(db, TECH, reglage.tech_admins)
        assert declare.is_tech_admin and declare.name == "Morgan Petit"  # declared a reader: the name only
        lignes = db.query(access.Person).count()
    engine.dispose()
    client = navigateur(reglage)
    page = client.get("/").text
    assert '<span class="user-menu-name">Z98765</span>' in page and '<span class="user-menu-role">Tech admin</span>' in page
    options = re.findall(r'<option value="([^"]+)"', page.split('id="view-as-select"', 1)[1].split("</select>", 1)[0])
    assert options[:2] == ["Z98765", "TECH"]
    assert client.get("/admin/acces").status_code == 200
    with make_session_factory(engine)() as db:
        assert db.get(access.Person, "Z98765") is None and db.query(access.Person).count() == lignes
    engine.dispose()


@pytest.mark.exigence("EX-171")
@pytest.mark.parametrize(
    "env, reglage, etat, detail",
    [("dev", "A12345,B54321", "ok", "A12345, B54321"), ("dev", "", "warning", "none"), ("prod", "", "failed", "none")],
)
def test_le_check_dit_tech_admins(tmp_path: Path, env: str, reglage: str, etat: str, detail: str):
    from ia_project_hub import diagnostics

    checks = diagnostics.run_checks(
        Settings(env=env, database_url="sqlite:///%s" % (tmp_path / "x.db"), data_dir=str(tmp_path), tech_admins_raw=reglage),
        site=tmp_path,
        model=False,
    )
    line = next(c for c in checks if c.name == "TECH_ADMINS")
    assert (line.state, line.detail) == (etat, detail)
    assert not any(c.name == "Tech admins" for c in checks)


@pytest.mark.exigence("EX-103")
def test_une_ligne_terminee_ne_ressemble_a_personne(db):
    """Retirer garde la ligne, terminée (droits partagés) : elle n'est ni la personne déclarée sous cet UID ni celle qui
    ressemble à une connexion non reconnue (revue finale, 09/12/2026)."""
    from bnp_shared import sso

    tech = access.User("TECH", "Morgan Petit")
    access.declare(db, MAINTENANT, "A12345", "Alex Martin", access.READER, email="alex.martin@groupe.example")
    access.remove(db, "A12345", tech, now=MAINTENANT)
    for uid in ("A12345", "Z99999"):
        identity = sso.Identity("alex", "alex", "Alex Martin", "alex.martin@groupe.example", uid=uid)
        access.note_unknown(db, access.signed_in(identity), MAINTENANT)
    db.commit()
    listed = {row.uid: like for row, like in access.unknown_sign_ins(db)}
    assert set(listed) == {"A12345", "Z99999"} and listed["A12345"] is None and listed["Z99999"] is None


@pytest.mark.exigence("EX-100")
def test_une_ligne_terminee_sans_uid_ne_se_redeclare_pas(db):
    """Redéclarer sur une ligne terminée qui n'est pas un UID, c'est une nouvelle déclaration : refusée (EX-100)."""
    tech = access.User("TECH", "Morgan Petit")
    access.remove(db, "READER", tech, now=MAINTENANT)
    with pytest.raises(access.AdminError):
        access.declare(db, MAINTENANT, "READER", "Sophie Bernard", access.READER, uid_only=True)
    access.declare(db, MAINTENANT, "PO-OPS", "Julien Moreau", access.READER, uid_only=True)  # a row of before, not ended: changed
