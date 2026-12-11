"""Les adresses des livrables en base (Bruno, 16/10/2026 : « quand je mets à jour les liens dev / int sur chaque projet,
ils restent et ne reviennent pas à localhost »). Avant, chaque navigateur les gardait dans son localStorage : un autre
navigateur, un autre poste, un stockage vidé, et tout revenait à http://localhost:<port>. Maintenant le crayon du Résumé
d'un projet (l'onglet Réglages jusqu'au 21/10/2026) les écrit dans hub_addresses, et chaque page servie les porte, pour
tout le monde.

Quatre liens par projet depuis le 21/10/2026 (Bruno) : Proto, Dev, UAT et Prod (« pour la prod c'est l'actuel lien
int ») ; du 16 au 21/10/2026, Proto, Dev et Int (Prod) ; avant, une adresse de dev et une de prod par livrable."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import List

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from bnp_shared import monitoring
from bnp_shared.db import make_engine
from ia_project_hub import access, adresses, jobs, langue
from ia_project_hub.models import Address
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

REGLAGES = "/projets/tprm.html"  # le crayon du Résumé (atelier du 21/10/2026)


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    # a tech admin (TECH_ADMINS): a workstation opens as them, and they see the pencil of the links (20/10/2026)
    return Settings(env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path), tech_admins_raw="TECH")


def navigateur(settings: Settings, langue_choisie: str = "fr") -> TestClient:
    client = TestClient(create_app(settings))
    client.cookies.set(langue.COOKIE, langue_choisie, domain="testserver.local")
    return client


def jeton(page: str) -> str:
    return page.split('name="csrf" value="', 1)[1].split('"', 1)[0]


def enregistrer(client: TestClient, **champs: str):
    page = client.get(REGLAGES).text
    return client.post("/reglages/tprm", data=dict(champs, csrf=jeton(page)), follow_redirects=False)


def crayon(page: str) -> str:
    return page.split("<!--hub:reglages-->", 1)[1].split("<!--/hub:reglages-->", 1)[0]


@pytest.mark.exigence("EX-006", "EX-007", "EX-034")
def test_the_addresses_set_in_settings_are_served_to_every_browser(settings: Settings):
    poste = navigateur(settings)
    page = poste.get(REGLAGES).text
    form = crayon(page)
    assert 'data-adresses="serveur"' in page and 'method="post" action="../reglages/tprm"' in form
    assert 'name="proto:tprm-platform-proto" data-adresse="tprm-platform-proto" data-env="proto" value="http://localhost:8796"' in form
    assert 'name="dev:tprm-platform" data-adresse="tprm-platform" data-env="dev" value="http://localhost:8797"' in form
    assert 'name="uat:tprm-platform" data-adresse="tprm-platform" data-env="uat" value=""' in form
    assert 'name="prod:tprm-platform" data-adresse="tprm-platform" data-env="prod" value=""' in form
    assert 'name="csrf" value="' in form and '<span class="small muted" id="etat"></span>' in form
    assert form.count("<tr>") == 4  # Proto, Dev, UAT, Prod
    assert 'name="defaut"' not in form  # plus de bouton « Adresses par défaut » (21/10/2026)

    reponse = enregistrer(
        poste,
        **{
            "dev:tprm-platform": " http://vm-dev.example:8797 ",
            "prod:tprm-platform": "https://tprm.example",
            "proto:tprm-platform-proto": "http://localhost:8796",
        },
    )
    assert reponse.status_code == 303 and reponse.headers["location"] == "/projets/tprm.html?etat=ok"
    page = poste.get(reponse.headers["location"]).text
    assert 'id="etat">Enregistré.</span>' in page and '<details class="menu-local reglages-crayon" open>' in page
    form = crayon(page)
    assert 'name="dev:tprm-platform" data-adresse="tprm-platform" data-env="dev" value="http://vm-dev.example:8797"' in form
    assert 'name="prod:tprm-platform" data-adresse="tprm-platform" data-env="prod" value="https://tprm.example"' in form
    assert 'name="uat:tprm-platform" data-adresse="tprm-platform" data-env="uat" value=""' in form

    # Un autre navigateur, un autre poste : les mêmes adresses, sur les boutons du projet comme sur la fiche de l'accueil
    autre = navigateur(settings, "en")
    infos = autre.get("/projets/tprm.html").text
    assert (
        '<a class="btn btn-secondary btn-sm" href="http://vm-dev.example:8797" data-adresse="tprm-platform" '
        'data-env="dev" data-garder-texte target="_blank" rel="noopener">Development '
    ) in infos
    assert (
        '<a href="https://tprm.example" class="btn btn-secondary btn-sm" data-adresse="tprm-platform" data-env="prod" '
        'data-garder-texte target="_blank" rel="noopener">Production '
    ) in infos  # plus caché
    assert 'data-env="uat" data-garder-texte hidden' in infos  # UAT pas réglé : toujours caché
    assert 'href="http://localhost:8796" data-adresse="tprm-platform-proto" data-env="proto"' in infos  # inchangé
    assert '<span class="badge badge-success statut">In production</span>' in infos  # le lien Prod fait le statut
    accueil = autre.get("/index.html").text
    assert 'href="http://vm-dev.example:8797" data-adresse="tprm-platform" data-env="dev" data-garder-texte' in accueil
    assert (
        '<a href="https://tprm.example" data-adresse="tprm-platform" data-env="prod" data-garder-texte '
        'target="_blank" rel="noopener">Production '
    ) in accueil
    assert 'data-adresse="e2e-mapping" data-env="prod" data-garder-texte hidden' in accueil
    assert '<article class="projet" data-statut="production" data-projet="tprm">' in accueil
    assert 'data-adresses="serveur"' in accueil  # hub.js ne remet pas celles de son localStorage par-dessus


@pytest.mark.exigence("EX-035")
def test_an_empty_field_takes_the_row_out_and_the_link_goes_back_to_localhost(settings: Settings):
    poste = navigateur(settings)
    enregistrer(
        poste,
        **{
            "dev:tprm-platform": "http://vm-dev.example:8797",
            "prod:tprm-platform": "https://tprm.example",
            "uat:tprm-platform": "https://uat.example",
            "proto:tprm-platform-proto": "http://vm-dev.example:8796",
            "dev:e2e-mapping": "http://vm-dev.example:8795",
        },
    )
    with Session(make_engine(settings.database_url)) as db:
        assert {(r.depot, r.env) for r in db.scalars(select(Address))} == {
            ("tprm-platform", "dev"),
            ("tprm-platform", "uat"),
            ("tprm-platform", "prod"),
            ("tprm-platform-proto", "proto"),
            ("e2e-mapping", "dev"),
        }
    reponse = enregistrer(
        poste, **{"dev:tprm-platform": "", "uat:tprm-platform": "", "prod:tprm-platform": "", "proto:tprm-platform-proto": ""}
    )
    assert reponse.headers["location"].endswith("?etat=ok")
    infos = poste.get("/projets/tprm.html").text
    assert 'href="http://localhost:8797" data-adresse="tprm-platform" data-env="dev"' in infos
    assert 'href="http://localhost:8796" data-adresse="tprm-platform-proto" data-env="proto"' in infos
    assert 'data-env="prod" data-garder-texte hidden' in infos and 'data-env="uat" data-garder-texte hidden' in infos
    with Session(make_engine(settings.database_url)) as db:
        assert [(r.depot, r.env, r.url) for r in db.scalars(select(Address))] == [
            ("e2e-mapping", "dev", "http://vm-dev.example:8795")
        ]  # l'autre projet garde les siennes


@pytest.mark.exigence("EX-035")
def test_an_address_must_be_http_and_the_form_must_carry_its_token(settings: Settings):
    poste = navigateur(settings)
    reponse = enregistrer(poste, **{"dev:tprm-platform": "vm-dev.example:8797"})
    assert reponse.status_code == 200
    assert 'id="etat">Une adresse commence par http:// ou https:// : vm-dev.example:8797</span>' in reponse.text
    assert 'value="vm-dev.example:8797"' not in reponse.text  # rien n'est gardé
    assert enregistrer(poste).status_code == 200 and "Aucun livrable dans le formulaire." in enregistrer(poste).text
    assert "Aucun livrable dans le formulaire." in enregistrer(poste, **{"int:tprm-platform": "http://vm/"}).text  # ancien nom
    assert enregistrer(poste, **{"dev:tprm-platform": "http://x/" + "a" * 500}).text.count("plus de 500") == 1
    refus = poste.post("/reglages/tprm", data={"csrf": "faux", "dev:tprm-platform": "http://vm/"})
    assert refus.status_code == 403 and "Le formulaire a expiré" in refus.text
    page = poste.get(REGLAGES).text
    inconnu = poste.post("/reglages/inconnu", data={"csrf": jeton(page), "dev:x": "http://vm/"})
    assert inconnu.status_code == 403 and "existe pas." in inconnu.text


@pytest.mark.exigence("EX-047")
def test_online_the_settings_do_not_exist(tmp_path: Path, monkeypatch):
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    assert jobs.main(["init-db"]) == 0
    with Session(make_engine(url)) as db:
        adresses.save(db, {"dev:tprm-platform": "http://vm-dev.example:8797"}, access.person(), datetime(2026, 10, 16))
        db.commit()
    en_ligne = navigateur(
        Settings(
            env="demo",
            database_url=url,
            secret_key="test",
            data_dir=str(tmp_path),
            liens_en_ligne="tprm-platform=https://demo.example/tprm/",
        )
    )
    assert "<!--hub:reglages-->" not in en_ligne.get(REGLAGES).text  # pas de crayon en ligne
    assert en_ligne.post("/reglages/tprm", data={"csrf": "x"}).status_code == 404
    infos = en_ligne.get("/projets/tprm.html").text
    assert 'href="https://demo.example/tprm/"' in infos and "vm-dev.example" not in infos and 'data-adresses="serveur"' not in infos
    assert 'data-env="uat"' not in infos and 'data-env="prod"' not in infos  # UAT et Prod : pas en ligne
    assert 'data-env="prod"' not in en_ligne.get("/index.html").text  # ni le badge Prod de l'accueil


def test_served_fills_a_page_as_build_writes_it():
    page = (
        '<main class="page"><a class="tag" href="http://localhost:1" data-adresse="x" data-env="dev">localhost:1</a>'
        '<a data-adresse="x" data-env="prod" data-garder-texte hidden>Prod</a>'
        '<a href="http://localhost:2" data-adresse="y" data-env="proto" data-garder-texte>Proto</a>'
        '<form><!--hub:csrf--><input type="url" name="dev:x" data-adresse="x" data-env="dev" value="http://localhost:1">'
        '<span class="small muted" id="etat"></span></form>'
    )
    out = adresses.served(page, {"x": {"dev": "http://vm:1", "prod": "https://p/"}, "y": {"proto": "http://vm:2"}}, "jeton", "Enregistré.")
    assert out.startswith('<main class="page" data-adresses="serveur">')
    assert '<a class="tag" href="http://vm:1" data-adresse="x" data-env="dev">vm:1</a>' in out  # libellé = l'adresse
    assert '<a href="https://p/" data-adresse="x" data-env="prod" data-garder-texte>Prod</a>' in out
    assert '<a href="http://vm:2" data-adresse="y" data-env="proto" data-garder-texte>Proto</a>' in out
    assert (
        '<input type="hidden" name="csrf" value="jeton"><input type="url" name="dev:x" data-adresse="x" data-env="dev" value="http://vm:1">'
    ) in out
    assert 'id="etat">Enregistré.</span>' in out
    assert adresses.served(page, {}, "jeton") == page.replace('<main class="page">', '<main class="page" data-adresses="serveur">').replace(
        "<!--hub:csrf-->", '<input type="hidden" name="csrf" value="jeton">'
    )
    assert not adresses.concerned("<p>rien</p>") and adresses.concerned(page)


def test_the_migrations_keep_every_address_set_before_the_four_links(tmp_path: Path, monkeypatch):
    """0005 : la prod d'un livrable devient Int (Prod), la dev d'un prototype devient Proto, la dev d'une implémentation
    reste Dev ; 0006 : Int (Prod) devient Prod. Rien n'est perdu."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import text

    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(jobs.ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(jobs.ROOT / "migrations"))
    command.upgrade(config, "0004")
    engine = make_engine(url)
    with engine.begin() as con:
        before = (
            ("tprm-platform", "dev", "http://vm-dev.example:8797"),
            ("tprm-platform", "prod", "https://tprm.example"),
            ("tprm-platform-proto", "dev", "http://vm-dev.example:8796"),
            ("e2e-mapping-proto", "prod", "https://e2e.example"),
        )
        for depot, env, where in before:
            con.execute(
                text(
                    "INSERT INTO hub_addresses (depot, env, url, changed_by, changed_at) VALUES (:d, :e, :u, 'Utilisateur', '2026-10-16')"
                ),
                {"d": depot, "e": env, "u": where},
            )
    command.upgrade(config, "head")
    with Session(engine) as db:
        assert adresses.read(db) == {
            "tprm-platform": {"dev": "http://vm-dev.example:8797", "prod": "https://tprm.example"},
            "tprm-platform-proto": {"proto": "http://vm-dev.example:8796"},
            "e2e-mapping-proto": {"prod": "https://e2e.example"},
        }  # gardée, lue par aucune page
    command.downgrade(config, "0005")
    with engine.begin() as con:
        assert sorted(con.execute(text("SELECT depot, env FROM hub_addresses")).all()) == [
            ("e2e-mapping-proto", "int"),
            ("tprm-platform", "dev"),
            ("tprm-platform", "int"),
            ("tprm-platform-proto", "proto"),
        ]
    command.downgrade(config, "0004")
    with engine.begin() as con:
        assert sorted(con.execute(text("SELECT depot, env FROM hub_addresses")).all()) == [
            ("e2e-mapping-proto", "prod"),
            ("tprm-platform", "dev"),
            ("tprm-platform", "prod"),
            ("tprm-platform-proto", "dev"),
        ]


@pytest.mark.exigence("EX-086", "EX-048")
def test_an_environment_unticked_is_hidden_and_the_status_says_the_highest_active(settings: Settings):
    """Bruno, 22/10/2026 : « TPRM a une adresse de production, mais il n'est pas en production » : le lien Prod reste
    réglé, décoché ; le menu « Accéder à... » et les boutons du projet ne le montrent plus, le badge dit l'environnement
    actif le plus élevé."""
    poste = navigateur(settings)
    form = crayon(poste.get(REGLAGES).text)
    assert '<input type="hidden" name="actifs" value="1">' in form and form.count('type="checkbox"') == 4
    assert 'name="actif:prod:tprm-platform" data-depot="tprm-platform" data-env-actif="prod" checked> Actif' in form

    tout = {
        "proto:tprm-platform-proto": "",
        "dev:tprm-platform": "",
        "uat:tprm-platform": "https://uat.example",
        "prod:tprm-platform": "https://tprm.example",
        "actifs": "1",
        "actif:proto:tprm-platform-proto": "on",
        "actif:dev:tprm-platform": "on",
        "actif:uat:tprm-platform": "on",
    }  # Prod décochée
    assert enregistrer(poste, **tout).headers["location"].endswith("?etat=ok")
    with Session(make_engine(settings.database_url)) as db:
        assert adresses.stored(db) == (
            {"tprm-platform": {"uat": "https://uat.example", "prod": "https://tprm.example"}},
            {("tprm-platform", "prod")},
        )
        assert adresses.read(db) == {"tprm-platform": {"uat": "https://uat.example", "prod": ""}}
    page = poste.get(REGLAGES).text
    form = crayon(page)
    assert 'value="https://tprm.example"' in form  # l'adresse reste, à recocher
    assert 'data-env-actif="prod"> Actif' in form and 'data-env-actif="uat" checked> Actif' in form
    assert 'href="https://tprm.example"' not in page.replace(form, "")  # aucun lien vers elle hors du crayon
    assert 'data-env="prod" data-garder-texte hidden' in page
    assert '<span class="badge badge-warning statut">En recette</span>' in page  # UAT, le plus élevé des actifs
    accueil = poste.get("/index.html").text
    assert '<article class="projet" data-statut="recette" data-projet="tprm">' in accueil
    assert '<label class="tile tuile-filtre" for="filtre-statut-recette"><span class="tile-label">En recette</span>' in accueil
    assert 'class="tiles tiles-5"' in accueil

    # Proto et Dev décochés, sans adresse à eux : une ligne sans adresse, le lien de l'atelier caché ; UAT décochée aussi
    enregistrer(
        poste,
        **{
            "proto:tprm-platform-proto": "",
            "dev:tprm-platform": "",
            "uat:tprm-platform": "https://uat.example",
            "prod:tprm-platform": "https://tprm.example",
            "actifs": "1",
        },
    )
    with Session(make_engine(settings.database_url)) as db:
        assert {(r.depot, r.env, r.url, r.active) for r in db.scalars(select(Address))} == {
            ("tprm-platform-proto", "proto", "", False),
            ("tprm-platform", "dev", "", False),
            ("tprm-platform", "uat", "https://uat.example", False),
            ("tprm-platform", "prod", "https://tprm.example", False),
        }
    accueil = poste.get("/index.html").text
    carte = accueil.split('data-projet="tprm">', 1)[1].split("</article>", 1)[0]
    assert '<details hidden class="menu-local acces-env">' in carte  # plus rien à ouvrir : le bouton disparaît
    assert 'data-statut="prototypage" data-projet="tprm"' in accueil  # Dev décoché, rien au-dessus

    # Tout recoché et vidé : plus aucune ligne, retour à l'adresse du poste
    enregistrer(
        poste,
        **{
            "proto:tprm-platform-proto": "",
            "dev:tprm-platform": "",
            "uat:tprm-platform": "",
            "prod:tprm-platform": "",
            "actifs": "1",
            "actif:proto:tprm-platform-proto": "on",
            "actif:dev:tprm-platform": "on",
            "actif:uat:tprm-platform": "on",
            "actif:prod:tprm-platform": "on",
        },
    )
    with Session(make_engine(settings.database_url)) as db:
        assert adresses.stored(db) == ({}, set())


@pytest.mark.exigence("EX-195")
def test_monitoring_and_release_read_every_link_set_active_or_not(settings: Settings, monkeypatch):
    """Bruno, 01/12/2026 : « à partir du moment où ils sont renseignés, qu'ils soient actifs ou pas, monitoring et
    release doivent afficher le statut » ; la case Actif ne dit que ce que le hub et le portail montrent."""
    from ia_project_hub import flotte
    from ia_project_hub.pages import Site

    poste = navigateur(settings)
    crayon(poste.get(REGLAGES).text)
    tout = {
        "proto:tprm-platform-proto": "",
        "dev:tprm-platform": "",
        "uat:tprm-platform": "https://uat.example",
        "prod:tprm-platform": "https://tprm.example",
        "actifs": "1",
        "actif:proto:tprm-platform-proto": "on",
        "actif:uat:tprm-platform": "on",
    }  # Dev (adresse du poste) et Prod décochés
    assert enregistrer(poste, **tout).headers["location"].endswith("?etat=ok")
    with Session(make_engine(settings.database_url)) as db:
        lus = adresses.monitored(db)
    assert lus == {"tprm-platform": {"dev": "", "uat": "https://uat.example", "prod": "https://tprm.example"}}
    site = Site(Path("."), {"tprm": "TPRM"}, {"tprm": {"prototype": "tprm-platform-proto", "implementation": "tprm-platform"}}, {}, {})
    assert [(x.env, x.url) for x in flotte.targets(site, lus)] == [("uat", "https://uat.example"), ("prod", "https://tprm.example")]

    monkeypatch.setattr(Settings, "is_production", property(lambda self: True))  # le hub de prod lit la prod (07/12/2026)
    vus: List[str] = []

    def lecteur(name: str, url: str, token: str):
        vus.append(url)
        return monitoring.Remote(name, url, monitoring.OK, {"status": "ok", "version": "0.1.0"}, "")

    page = TestClient(create_app(settings, monitor=lecteur))
    page.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    assert page.get("/monitoring.html").status_code == 200
    assert "https://tprm.example" in vus  # Prod décochée, lue quand même
    veilleur = TestClient(create_app(replace(settings, monitoring_token="t" * 32)))
    applis = veilleur.get("/health/flotte", headers={"X-Monitoring-Token": "t" * 32}).json()["applis"]
    assert ("prod", "https://tprm.example") in [(x["env"], x["url"]) for x in applis]  # le veilleur aussi


@pytest.mark.exigence("EX-090")
def test_a_project_with_only_a_prototype_has_its_dev_uat_and_prod_links(settings: Settings):
    """Bruno, 22/10/2026 : « je viens de déployer HC Monitoring en dev, et j'ai aucun endroit pour le mettre » : un projet
    sans implémentation a aussi Dev, UAT et Prod, sur le dépôt de son prototype, vides tant qu'il n'y en a pas (HC a
    eu son implémentation depuis : Purchase Order n'a qu'un prototype)."""
    poste = navigateur(settings)
    page = poste.get("/projets/po.html").text
    form = crayon(page)
    assert form.count('type="checkbox"') == 4
    for env in ("proto", "dev", "uat", "prod"):
        assert 'name="actif:%s:purchase-order-management-proto"' % env in form
    assert 'name="dev:purchase-order-management-proto" data-adresse="purchase-order-management-proto" data-env="dev" value=""' in form
    assert 'data-adresse="purchase-order-management-proto" data-env="dev" data-garder-texte hidden' in page  # rien de réglé : caché

    reponse = poste.post(
        "/reglages/po",
        data={
            "dev:purchase-order-management-proto": "https://hc-dev.example",
            "actifs": "1",
            "actif:dev:purchase-order-management-proto": "on",
            "csrf": jeton(page),
        },
        follow_redirects=False,
    )
    assert reponse.status_code == 303
    page = poste.get("/projets/po.html").text
    assert (
        '<a href="https://hc-dev.example" class="btn btn-secondary btn-sm" data-adresse="purchase-order-management-proto" '
        'data-env="dev" data-garder-texte target="_blank" rel="noopener">'
    ) in page  # montré, plus caché
    assert '<span class="badge badge-info statut">En développement</span>' in page
    assert 'data-statut="developpement" data-projet="po"' in poste.get("/index.html").text


@pytest.mark.exigence("EX-108")
def test_the_links_of_a_prototype_follow_its_new_implementation(settings: Settings):
    """28/10/2026 : HC Monitoring, déployé en dev depuis son prototype, a reçu son implémentation ; son lien Dev, réglé
    sur le prototype, passe à l'implémentation au démarrage (Proto reste ; un lien déjà réglé sur l'implémentation
    gagne)."""
    with Session(make_engine(settings.database_url)) as db:
        for depot, env, url in (
            ("hc-monitoring-proto", "proto", "https://p"),
            ("hc-monitoring-proto", "dev", "https://d"),
            ("hc-monitoring-proto", "prod", "https://old"),
            ("hc-monitoring", "prod", "https://new"),
        ):
            db.add(Address(depot=depot, env=env, url=url, active=True, changed_by="x", changed_at=datetime(2026, 10, 28)))
        db.commit()
    navigateur(settings)  # the application starts
    with Session(make_engine(settings.database_url)) as db:
        assert adresses.read(db) == {
            "hc-monitoring-proto": {"proto": "https://p", "prod": "https://old"},
            "hc-monitoring": {"dev": "https://d", "prod": "https://new"},
        }
        assert adresses.to_implementation(db, {"hc-monitoring-proto": "hc-monitoring"}) == 0


def test_the_monitoring_never_reads_a_prototype():
    from ia_project_hub import flotte
    from ia_project_hub.pages import Site

    site = Site(
        Path("."),
        {"hc": "HC", "tp": "TP"},
        {"hc": {"prototype": "p", "implementation": None}, "tp": {"prototype": "q", "implementation": "i"}},
        {},
        {"p": 1, "q": 2, "i": 3},
    )
    addresses = {"p": {"dev": "https://dev", "prod": "https://prod"}, "q": {"proto": "https://q"}, "i": {"prod": "https://i"}}
    assert [(x.project, x.env, x.url) for x in flotte.targets(site, addresses)] == [
        ("tp", "dev", "http://localhost:3"),
        ("tp", "prod", "https://i"),
    ]  # Bruno, 28/10/2026 : pas les proto


def test_served_hides_an_environment_switched_off():
    page = (
        '<main class="page"><details class="menu-local acces-env"><summary>Accéder</summary>'
        '<a href="http://localhost:1" data-adresse="x" data-env="dev" data-garder-texte>Dev</a>'
        '<a data-adresse="x" data-env="prod" data-garder-texte hidden>Prod</a></details>'
        '<input type="checkbox" name="actif:dev:x" data-depot="x" data-env-actif="dev" checked>'
    )
    out = adresses.served(page, {"x": {"prod": "https://p/"}}, off={("x", "dev")})
    assert '<a href="http://localhost:1" data-adresse="x" data-env="dev" data-garder-texte hidden>Dev</a>' in out
    assert '<a href="https://p/" data-adresse="x" data-env="prod" data-garder-texte>Prod</a>' in out  # Prod active, montrée
    assert '<details class="menu-local acces-env">' in out  # il reste Prod à ouvrir
    assert 'data-env-actif="dev">' in out and "checked" not in out
    tout_eteint = adresses.served(page, {}, off={("x", "dev"), ("x", "prod")})
    assert '<details hidden class="menu-local acces-env">' in tout_eteint


def test_the_status_is_the_highest_active_environment():
    from ia_project_hub import portail

    surveyed = {"a": "developpement", "b": "developpement", "c": "developpement", "d": "prototypage"}
    apps = {"a": "a-app", "b": "b-app", "c": "c-app", "d": None}
    links = {"a-app": {"uat": "https://uat", "prod": ""}, "b-app": {"dev": ""}, "c-app": {"prod": "https://p"}}
    assert portail.project_statuses(surveyed, apps, links, ["a-app"]) == {
        "a": "recette",  # une release passée en prod, mais Prod décochée
        "b": "prototypage",
        "c": "production",
        "d": "prototypage",
    }


def test_the_monitoring_does_not_read_an_environment_switched_off():
    from ia_project_hub import flotte
    from ia_project_hub.pages import Site

    site = Site(Path("."), {"tprm": "TPRM"}, {"tprm": {"prototype": "p", "implementation": "a"}}, {}, {"p": 1, "a": 2})
    assert flotte.address(site, {"a": {"dev": ""}}, "a", "dev") == ""  # pas de repli sur l'adresse du poste
    assert flotte.address(site, {}, "a", "dev") == "http://localhost:2"
    assert [x.env for x in flotte.targets(site, {"a": {"dev": "", "prod": "https://p"}, "p": {"proto": ""}})] == ["prod"]
