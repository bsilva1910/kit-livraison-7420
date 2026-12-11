"""Le SSO de la banque (AUTH_MODE=sso, 20/10/2026, comme GovCo) : OpenID Connect par sso_cib, la librairie du CTO
Office, au travers de bnp_shared.sso. Il ne fait que nommer : la personne qu'il reconnaît signe les modifications des
exigences et s'affiche dans le menu du compte ; tout le monde voit et fait tout. sso_cib est imité ici comme le décrit
son README ; la doublure du poste de développement (libs/sso-cib-standin) ne connecte personne."""

from __future__ import annotations

import base64
import importlib.util
import json
import sys
import time
import types
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any, Dict
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from tests.tech import TECH, nommer_tech

from bnp_shared import acces, sso
from bnp_shared.db import make_engine, make_session_factory
from ia_project_hub import access, diagnostics, jobs, langue, modifications
from ia_project_hub.models import Address, RequirementChange
from ia_project_hub.settings import Settings
from ia_project_hub.site import SITE
from ia_project_hub.ui_web.app import create_app

ROOT = Path(__file__).resolve().parents[1]
PREMIERE = modifications.surveyed(SITE)["tprm"][0]
CAMILLE = {"email": "camille.berger@example.invalid", "given_name": "Camille", "family_name": "BERGER", "uid": "a12345"}


def imitation(username: str, reachable: bool = True, **claims: str) -> Any:
    """sso_cib tel que son README le décrit ; claims : ce que dit le jeton d'identité, gardé comme sso_cib le garde."""
    lib = types.ModuleType("sso_cib")

    class Params:
        def __init__(self, values: Dict[str, str]) -> None:
            self.values = values

        def to_dict(self) -> Dict[str, str]:
            return dict(self.values)

    class Provider:
        def __init__(self, config: Any, user_store: Any, session_store: Any, token_store: Any, query_params: Any) -> None:
            self.store, self.query = token_store, query_params

        def build_auth_url(self) -> str:
            if not reachable:
                raise ConnectionError("discovery failed")
            self.store.set("pkce_verifier", "v-1")
            return "https://idp.example/authorize?client_id=hub&state=S-1"

        def login(self) -> Any:
            query = self.query.to_dict()
            if query.get("state") != self.store.get("oidc_state") or self.store.get("pkce_verifier") != "v-1":
                raise ValueError("state mismatch")
            if claims:
                payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
                self.store.set("oidc_id_token", "e30.%s.sig" % payload)
            return types.SimpleNamespace(username=username, display_name="Nom affiché par le SSO"), {"session_id": "s"}

    lib.OIDCConfig = lambda **values: values
    lib.OidcAuthProvider, lib.StaticQueryParams = Provider, Params
    lib.InMemoryUserStore = lib.InMemorySessionStore = object
    return lib


def doublure() -> Any:
    """La doublure livrée avec le dépôt, chargée telle quelle (elle n'est pas installée par make check)."""
    spec = importlib.util.spec_from_file_location("sso_cib", ROOT / "libs" / "sso-cib-standin" / "sso_cib" / "__init__.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)  # le tech admin vient de TECH_ADMINS seul (30/11/2026)
    return Settings(
        tech_admins_raw=TECH,
        env="dev",
        database_url=url,
        secret_key="test",
        data_dir=str(tmp_path),
        auth_mode="sso",
        sso_issuer_url="https://idp.example/realms/bank",
        sso_client_id="hub",
        sso_client_secret="hunter2",
        app_base_url="http://testserver",
    )


def navigateur(settings: Settings, monkeypatch, username: str = "DOMAINE\\cberger", reachable: bool = True, **claims: str) -> TestClient:
    monkeypatch.setitem(sys.modules, "sso_cib", imitation(username, reachable, **claims))
    client = TestClient(create_app(settings), follow_redirects=False)
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")  # the tests read the French pages
    return client


def aller_retour(client: TestClient, page: str = "/architecture.html", retour: str = "/sso/callback") -> Any:
    """Ouvrir une page sans être connecté, suivre le chemin jusqu'au SSO, revenir comme le SSO le dit."""
    vers_depart = client.get(page)
    assert vers_depart.status_code == 303 and vers_depart.headers["location"].startswith("/sso/login?then=")
    vers_sso = client.get(vers_depart.headers["location"])
    assert vers_sso.status_code == 303 and vers_sso.headers["location"].startswith("https://idp.example/authorize")
    state = parse_qs(urlparse(vers_sso.headers["location"]).query)["state"][0]
    return client.get(retour, params={"code": "c-1", "state": state})


def menu(page: str) -> str:
    return page.split('<div class="user-menu-section"><span class="user-menu-label">SSO</span>', 1)[1].split("</div>", 1)[0]


@pytest.mark.exigence("EX-001", "EX-004")
def test_une_page_ouverte_sans_connexion_passe_par_le_sso_et_y_revient(settings: Settings, monkeypatch):
    client = navigateur(settings, monkeypatch, **CAMILLE)
    retour = aller_retour(client, "/projets/tprm.html?onglet=1")
    assert retour.status_code == 303 and retour.headers["location"] == "/projets/tprm.html?onglet=1"
    page = client.get("/projets/tprm.html").text
    assert '<span class="user-menu-name">Camille BERGER</span>' in page
    for montre in ("DOMAINE\\cberger", "UID A12345", "camille.berger@example.invalid"):
        assert '<span class="user-menu-role">%s</span>' % montre in menu(page)
    assert client.get("/projets/tprm-exigences.html").status_code == 200  # tout le monde lit : le SSO ne fait que nommer
    assert client.get("/monitoring.html").status_code == 403  # le monitoring : au tech admin (21/10/2026)


@pytest.mark.exigence("EX-002")
def test_sans_droit_declare_la_personne_du_sso_lit_seulement(settings: Settings, monkeypatch):
    client = navigateur(settings, monkeypatch, **CAMILLE)
    aller_retour(client)
    page = client.get("/projets/tprm-exigences.html").text
    assert '<span class="user-menu-role">Lecteur</span>' in page and "/exigences/tprm/ajouter" not in page
    assert client.get("/exigences/tprm/ajouter").status_code == 403
    assert "Tech admin" not in page and client.get("/admin/acces").status_code == 403


def test_la_personne_du_sso_signe_les_exigences_qu_elle_ajoute(settings: Settings, monkeypatch):
    engine = make_engine(settings.database_url)
    with make_session_factory(engine)() as db:  # déclarée PO de TPRM par le tech admin
        access.declare(db, datetime.now(), "A12345", "", access.PO, ["tprm"])
        db.commit()
    engine.dispose()
    client = navigateur(settings, monkeypatch, **CAMILLE)
    aller_retour(client)
    formulaire = client.get("/exigences/tprm/ajouter").text
    jeton = formulaire.split('name="csrf" value="', 1)[1].split('"', 1)[0]
    valeurs = dict(
        {champ: PREMIERE.get(champ) or "" for champ in modifications.FIELDS},
        veux="exporter la liste en PDF",
        pour="la joindre au comité",
        csrf=jeton,
    )
    reponse = client.post("/exigences/tprm/ajouter", data=valeurs)
    assert reponse.status_code == 303
    page = client.get(reponse.headers["location"]).text
    assert "Ajoutée le %s par Camille BERGER" % datetime.now().strftime("%d/%m/%Y") in page
    engine = make_engine(settings.database_url)
    with make_session_factory(engine)() as db:
        assert db.scalars(select(RequirementChange.changed_by)).all() == ["Camille BERGER"]
    engine.dispose()


def test_le_nom_vient_du_jeton_sinon_du_nom_affiche_sinon_de_l_identifiant():
    plein = sso.Identity("DOMAINE\\cberger", "CBERGER", "Affiché", given_name="Camille", family_name="BERGER")
    assert access.signed_in(plein) == access.User("CBERGER", "Camille BERGER", plein)
    assert access.signed_in(sso.Identity("x", "CBERGER", "Affiché")).name == "Affiché"
    assert access.signed_in(sso.Identity("x", "CBERGER")).name == "CBERGER"


def declarer(settings: Settings, login: str, role: str, projets: tuple = ()) -> None:
    engine = make_engine(settings.database_url)
    with make_session_factory(engine)() as db:
        access.declare(db, datetime.now(), login, "Camille Berger", role, projets, ("tprm", "govco"))
        db.commit()
    engine.dispose()


@pytest.mark.exigence("EX-031")
def test_la_personne_du_sso_est_reconnue_par_son_uid():
    """Bruno, 21/10/2026 : « on doit bien matcher les gens par UID via le SSO » ; son identifiant sans UID."""
    avec = sso.Identity("DOMAINE\\cberger", "CBERGER", given_name="Camille", family_name="BERGER", uid="A12345")
    assert access.signed_in(avec).login == "A12345"
    assert access.signed_in(sso.Identity("DOMAINE\\cberger", "CBERGER")).login == "CBERGER"


@pytest.mark.exigence("EX-031")
def test_le_po_declare_sous_son_uid_modifie_ses_exigences(settings: Settings, monkeypatch):
    declarer(settings, "a12345", access.PO, ("tprm",))
    client = navigateur(settings, monkeypatch, **CAMILLE)
    aller_retour(client)
    page = client.get("/projets/tprm-exigences.html").text
    assert "/exigences/tprm/ajouter" in page and '<span class="user-menu-name">Camille BERGER</span>' in page
    assert client.get("/exigences/govco/ajouter").status_code == 403


@pytest.mark.exigence("EX-031", "EX-100", "EX-103")
def test_une_personne_declaree_sous_autre_chose_que_son_uid_est_vue_a_l_ecran(settings: Settings, monkeypatch, caplog):
    """Damien (26/10/2026) : PO à l'écran des droits, lecteur une fois connecté. Bruno : « le matching doit se faire via
    l'uid systématiquement ». Déclaré sous son identifiant, le SSO ne le trouve pas, le journal et l'écran le disent."""
    declarer(settings, "CBERGER", access.PO, ("tprm",))
    client = navigateur(settings, monkeypatch, **CAMILLE)
    aller_retour(client)
    page = client.get("/projets/tprm-exigences.html").text
    assert '<span class="user-menu-role">Lecteur</span>' in page and "/exigences/tprm/ajouter" not in page
    assert "(UID A12345, user name CBERGER) - declared under no UID, a reader" in caplog.text
    admin = navigateur(replace(settings, tech_admins_raw="Z99999"), monkeypatch, uid="z99999")
    aller_retour(admin)
    ecran = admin.get("/admin/acces").text
    ligne = ecran.split('<td class="nowrap"><span class="code">CBERGER</span>', 1)[1].split("</tr>", 1)[0]
    assert '<span class="badge badge-warning"' in ligne and ">Pas un UID</span>" in ligne
    assert '<span class="badge badge-neutral">Jamais connecté</span>' in ligne
    # ce que le SSO a vraiment donné, à côté de la personne déclarée qui lui ressemble (même e-mail, même nom)
    inconnus = ecran.split("Connexions non reconnues", 1)[1].split("</table>", 1)[0]
    assert '<span class="code">A12345</span>' in inconnus and 'Camille Berger : <span class="code">CBERGER</span>' in inconnus
    assert "/admin/acces?declarer=A12345&amp;nom=Camille+Berger" in inconnus
    formulaire = admin.get("/admin/acces?declarer=a12345%E2%80%8B&nom=Camille+Berger").text
    assert 'name="login" value="A12345"' in formulaire  # l'UID collé avec un caractère invisible, nettoyé
    page = admin.get("/admin/acces").text
    jeton_admin = page.split('name="csrf" value="', 1)[1].split('"', 1)[0]
    admin.post(
        "/admin/acces", data={"csrf": jeton_admin, "login": "a12345\u200b", "name": "Camille Berger", "role": "po", "projets": ["tprm"]}
    )
    assert "Connexions non reconnues" not in admin.get("/admin/acces").text  # déclarée sous cet UID : reconnue
    camille = navigateur(settings, monkeypatch, **CAMILLE)
    aller_retour(camille)
    assert "/exigences/tprm/ajouter" in camille.get("/projets/tprm-exigences.html").text  # PO, enfin


@pytest.mark.exigence("EX-031", "EX-100")
def test_sans_uid_du_sso_personne_n_est_reconnu(settings: Settings, monkeypatch):
    declarer(settings, "CBERGER", access.READER)
    client = navigateur(replace(settings, tech_admins_raw="CBERGER"), monkeypatch, "DOMAINE\\cberger")
    aller_retour(client)
    assert client.get("/admin/acces").status_code == 403


@pytest.mark.exigence("EX-100")
def test_la_derniere_connexion_est_notee_avec_ce_que_le_sso_a_donne(settings: Settings, monkeypatch):
    declarer(settings, "a12345", access.READER)
    declarer(settings, "b54321", access.READER)
    client = navigateur(replace(settings, tech_admins_raw="A12345"), monkeypatch, **CAMILLE)
    aller_retour(client)
    ecran = client.get("/admin/acces").text
    assert "<th>Connexion</th>" in ecran
    camille = ecran.split('<span class="code">A12345</span>', 1)[1].split("</tr>", 1)[0]
    assert 'title="UID A12345 - DOMAINE\\cberger - camille.berger@example.invalid">' in camille and " à " in camille
    autre = ecran.split('<span class="code">B54321</span>', 1)[1].split("</tr>", 1)[0]
    assert "Jamais connecté" in autre and "Pas un UID" not in autre


@pytest.mark.exigence("EX-031", "EX-032")
def test_tech_admins_nomme_par_uid(settings: Settings, monkeypatch):
    client = navigateur(replace(settings, tech_admins_raw="A12345"), monkeypatch, **CAMILLE)
    aller_retour(client)
    page = client.get("/admin/acces").text
    assert '<span class="code">A12345</span>' in page and '<span class="badge badge-neutral">TECH_ADMINS</span>' in page


def contenu_de_la_base(settings: Settings) -> list:
    """Toutes les lignes de toutes les tables, pour voir qu'une connexion n'a rien écrit."""
    import sqlite3

    with sqlite3.connect(settings.database_url.removeprefix("sqlite:///")) as base:
        return list(base.iterdump())


@pytest.mark.exigence("EX-194")
def test_un_uid_de_tech_admins_entre_sans_aucune_ligne_en_base(settings: Settings, monkeypatch, caplog):
    """Consigne du 01/12/2026 du responsable du kit, pour toutes les applications : le tech admin ne vient que du réglage
    TECH_ADMINS, rien n'est nécessaire en base, rien n'y est écrit."""
    reglage = replace(settings, tech_admins_raw="Z98765")
    engine = make_engine(settings.database_url)
    with make_session_factory(engine)() as db:
        assert db.get(access.Person, "Z98765") is None and access.load_user(db, "z98765") is None
        assert access.load_user(db, "z98765", ["Z98765"]).is_tech_admin  # sans ligne
    engine.dispose()
    avant = contenu_de_la_base(settings)
    client = navigateur(reglage, monkeypatch, "DOMAINE\\zadmin", uid="z98765", given_name="Zoé", family_name="ADMIN")
    with caplog.at_level("INFO"):
        aller_retour(client)
    page = client.get("/index.html").text
    assert '<span class="user-menu-name">Zoé ADMIN</span>' in page and '<span class="user-menu-role">Tech admin</span>' in page
    ecran = client.get("/admin/acces")
    assert ecran.status_code == 200 and '<span class="code">Z98765</span>' in ecran.text
    assert "declared under no UID" not in caplog.text  # ni avertissement ni connexion non reconnue
    assert contenu_de_la_base(settings) == avant  # rien d'écrit : ni personne, ni rôle, ni connexion


def test_sans_nom_dans_le_jeton_le_menu_dit_le_nom_affiche_par_le_sso(settings: Settings, monkeypatch):
    client = navigateur(settings, monkeypatch, "cberger")
    aller_retour(client)
    page = client.get("/index.html").text
    assert '<span class="user-menu-name">Nom affiché par le SSO</span>' in page
    assert menu(page).count("user-menu-role") == 1  # ni UID ni adresse : seulement ce que le SSO a donné


def test_une_connexion_expiree_repasse_par_le_sso(settings: Settings, monkeypatch):
    client = navigateur(settings, monkeypatch)
    ancienne = sso.identity_value(settings, sso.Identity("x", "CBERGER"), now=time.time() - 9 * 3600)
    client.cookies.set(sso.identity_cookie(settings), ancienne, domain="testserver.local")
    assert client.get("/index.html").headers["location"] == "/sso/login?then=%2Findex.html"


def test_un_formulaire_envoye_sans_connexion_dit_qu_elle_a_expire(settings: Settings, monkeypatch):
    client = navigateur(settings, monkeypatch)
    reponse = client.post("/exigences/tprm/ajouter", data={"persona": "X", "csrf": "x"})
    assert reponse.status_code == 401 and "Votre connexion a expiré" in reponse.text
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    reponse = client.post("/reglages/tprm", data={"csrf": "x"})
    assert reponse.status_code == 401 and "Your sign-in has expired" in reponse.text


def test_un_retour_rate_relance_la_connexion_une_fois_puis_dit_pourquoi(settings: Settings, monkeypatch):
    client = navigateur(settings, monkeypatch)
    rate = client.get("/sso/callback", params={"code": "c-1", "state": "forged"})
    assert rate.status_code == 303 and rate.headers["location"] == "/sso/login"
    encore = client.get("/sso/callback", params={"code": "c-1", "state": "forged"})
    assert encore.status_code == 401 and "Le SSO n&#39;a pas confirmé votre identité" in encore.text
    assert client.get("/sso/callback", params={"error": "access_denied"}).status_code == 303  # le compteur est reparti
    assert sso.identity_cookie(settings) not in client.cookies


def test_le_retour_ne_mene_jamais_vers_un_autre_site(settings: Settings, monkeypatch):
    client = navigateur(settings, monkeypatch)
    vers_sso = client.get("/sso/login", params={"then": "//ailleurs.example/piege"})
    state = parse_qs(urlparse(vers_sso.headers["location"]).query)["state"][0]
    assert client.get("/sso/callback", params={"code": "c", "state": state}).headers["location"] == "/"


@pytest.mark.exigence("EX-001")
def test_derriere_un_sous_chemin_le_retour_garde_le_sous_chemin(settings: Settings, monkeypatch):
    settings = replace(settings, root_path="/hub", sso_redirect_uri="https://portail.example/hub/sso/retour")
    client = navigateur(settings, monkeypatch)
    client.base_url = "https://testserver"  # l'adresse enregistrée est en https : ses cookies aussi (EX-220)
    vers_depart = client.get("/architecture.html")
    assert vers_depart.headers["location"] == "/hub/sso/login?then=%2Fhub%2Farchitecture.html"
    vers_sso = client.get("/sso/login", params={"then": "/hub/architecture.html"})
    state = parse_qs(urlparse(vers_sso.headers["location"]).query)["state"][0]
    retour = client.get("/sso/retour", params={"code": "c", "state": state})  # settings.callback_path, sans /hub
    assert retour.status_code == 303 and retour.headers["location"] == "/hub/architecture.html"


def test_le_sso_injoignable_le_dit(settings: Settings, monkeypatch):
    client = navigateur(settings, monkeypatch, reachable=False)
    reponse = client.get("/sso/login")
    assert reponse.status_code == 503 and "Le SSO ne répond pas" in reponse.text


def test_la_doublure_du_poste_ne_connecte_personne(settings: Settings, monkeypatch):
    monkeypatch.setitem(sys.modules, "sso_cib", doublure())
    client = TestClient(create_app(settings), follow_redirects=False)
    assert client.get("/sso/login").status_code == 503
    assert sso.library() == sso.STANDIN


def test_ce_qui_ne_demande_pas_de_connexion(settings: Settings, monkeypatch):
    client = navigateur(settings, monkeypatch)
    assert client.get("/health").status_code == 200
    assert client.get("/assets/hub.css").status_code == 200
    assert client.post("/langue", data={"langue": "en", "retour": "/index.html"}).status_code == 303


def test_sans_sso_ses_adresses_n_existent_pas(settings: Settings):
    client = TestClient(create_app(replace(settings, auth_mode="choose")), follow_redirects=False)
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    assert client.get("/sso/login").status_code == 404
    assert client.get("/sso/callback", params={"code": "c", "state": "s"}).status_code == 404
    page = client.get("/index.html").text
    # sans SSO, View as : le poste s'ouvre en premier tech admin (seed-demo)
    assert '<span class="user-menu-name">Morgan Petit</span>' in page and "View as" in page


@pytest.mark.exigence("EX-039")
def test_le_diagnostic_dit_la_connexion(settings: Settings, monkeypatch):
    def lignes(s: Settings) -> Dict[str, diagnostics.Check]:
        return {c.name: c for c in diagnostics.run_checks(s)}

    sans = lignes(replace(settings, auth_mode="choose"))
    assert sans["Sign-in"].state == diagnostics.OK and "SSO discovery" not in sans  # View as : normal hors prod
    assert lignes(replace(settings, auth_mode="choose", env="prod"))["Sign-in"].state == diagnostics.FAIL
    monkeypatch.setitem(sys.modules, "sso_cib", imitation("cberger"))
    avec = lignes(settings)
    assert avec["Sign-in"].state == diagnostics.OK and "http://testserver/sso/callback" in avec["Sign-in"].detail
    assert avec["SSO discovery"].detail == "sso_cib reads https://idp.example/realms/bank/.well-known/openid-configuration"
    monkeypatch.setitem(sys.modules, "sso_cib", imitation("cberger", reachable=False))
    assert lignes(settings)["Sign-in"].state == diagnostics.FAIL
    monkeypatch.setitem(sys.modules, "sso_cib", doublure())
    assert lignes(settings)["SSO discovery"].state == diagnostics.WARN
    monkeypatch.setitem(sys.modules, "sso_cib", None)  # ni la vraie ni la doublure : l'extra sso manque
    assert "not installed" in lignes(settings)["Sign-in"].detail


@pytest.mark.exigence("EX-169")
def test_le_cto_office_portal_s_ouvre_sans_connexion(settings: Settings, monkeypatch):
    client = navigateur(settings, monkeypatch, **CAMILLE)
    page = client.get("/portal")
    assert page.status_code == 200  # accès libre : personne n'est envoyé au SSO
    assert 'href="/sso/login?then=%2Fportal"' in page.text and "Voir mes accès" in page.text
    retour = aller_retour(client, "/index.html")
    assert retour.status_code == 303
    connecte = client.get("/portal").text
    assert "Camille BERGER" in connecte and "Voir mes accès" not in connecte


@pytest.mark.exigence("EX-170")
def test_connecte_par_le_sso_chaque_application_dit_si_on_y_a_acces(settings: Settings, monkeypatch):
    with make_session_factory(make_engine(settings.database_url))() as db:
        for depot in ("hc-monitoring", "govco", "tprm-platform"):
            db.add(
                Address(
                    depot=depot,
                    env="prod",
                    url="https://%s.example" % depot,
                    active=True,
                    changed_by="x",
                    changed_at=datetime(2026, 11, 30),
                )
            )
        db.commit()
    dits = {
        "https://hc-monitoring.example": acces.Access(True, ("central_finance", "team_manager"), ("Central Finance", "Team Manager")),
        "https://govco.example": acces.Access(False),
    }  # TPRM ne répond pas
    demandes = []

    def lire(url: str, jeton: str, qui: acces.Who, delai: float) -> Any:
        demandes.append((url, jeton, qui, delai))
        return dits.get(url)

    monkeypatch.setitem(sys.modules, "sso_cib", imitation("DOMAINE\\cberger", **CAMILLE))
    client = TestClient(create_app(replace(settings, monitoring_token="m" * 32), access_reader=lire), follow_redirects=False)
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    assert "pas encore accès" not in client.get("/portal").text and demandes == []  # personne de connecté : rien demandé
    assert aller_retour(client, "/index.html").status_code == 303
    page = client.get("/portal").text
    cartes = {nom: page.split('">%s</a></h2>' % nom, 1)[1].split("</article>", 1)[0] for nom in ("HC Monitoring", "GovCo", "TPRM")}
    assert "Vous y avez accès en tant que Central Finance, Team Manager" in cartes["HC Monitoring"]
    assert "Vous n&#39;y avez pas encore accès." in cartes["GovCo"]
    assert "portail-acces" not in cartes["TPRM"]  # pas de réponse : rien, jamais un faux « pas d'accès »
    assert {d[0] for d in demandes} == set(dits) | {"https://tprm-platform.example"}
    assert all(d[1] == "m" * 32 and d[2] == acces.Who("A12345", "CBERGER", CAMILLE["email"]) and d[3] == 2.0 for d in demandes)
    client.get("/portal")  # gardé : rien redemandé aux applications qui ont répondu
    assert len(demandes) == 3


@pytest.mark.exigence("EX-173", "EX-179")
def test_le_calendrier_de_l_avent_passe_par_le_sso(settings: Settings, monkeypatch):
    client = navigateur(settings, monkeypatch, **CAMILLE)
    retour = aller_retour(client, "/adventcalendar")
    assert retour.status_code == 303 and retour.headers["location"] == "/adventcalendar"
    page = client.get("/adventcalendar").text
    assert "Camille BERGER" in page and 'data-garder="/adventcalendar/porte"' in page  # nommée : ses portes gardées
