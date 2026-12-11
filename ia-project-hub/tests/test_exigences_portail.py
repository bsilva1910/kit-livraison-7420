"""Les exigences modifiées sur le portail (Bruno, 28/09/2026) : un administrateur ou le PO du projet en ajoute, en
modifie, en supprime ; un lecteur les voit sans pouvoir y toucher. La liste relevée dans le dépôt ne change pas : les
modifications vivent dans la base du hub et s'exportent pour être reportées dans docs/exigences.md."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from tests.tech import TECH, nommer_tech

from bnp_shared.auth import session_value
from ia_project_hub import jobs, langue, modifications
from ia_project_hub.settings import Settings
from ia_project_hub.site import SITE
from ia_project_hub.ui_web.app import create_app

BASE = modifications.surveyed(SITE)["tprm"]
PREMIERE = BASE[0]


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)  # le tech admin vient de TECH_ADMINS seul (30/11/2026)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path))


def navigateur(settings: Settings, login: str = "PO-TPRM") -> TestClient:
    """Le PO de TPRM (Camille Durand, seed-demo) : depuis le 20/10/2026, seul un PO du projet modifie ses exigences."""
    client = TestClient(create_app(settings))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")  # the tests read the French pages; the default is English
    client.cookies.set(settings.session_cookie, session_value(settings, login), domain="testserver.local")  # View as
    return client


def jeton(page: str) -> str:
    return page.split('name="csrf" value="', 1)[1].split('"', 1)[0]


def liste(client: TestClient) -> str:
    return client.get("/projets/tprm-exigences.html").text


def valeurs(x: dict, **autres: str) -> dict:
    return dict({champ: x.get(champ) or "" for champ in modifications.FIELDS}, **autres)


@pytest.mark.exigence("EX-010")
def test_sans_modification_la_liste_est_celle_du_releve_avec_les_boutons(settings: Settings):
    page = liste(navigateur(settings))
    fichier = (SITE / "projets" / "tprm-exigences.html").read_text(encoding="utf-8")
    numeros = re.findall(r'<td class="nowrap muted small">(EX(?:PO)?-\d+)</td>', fichier)
    assert len(numeros) > 20
    for numero in numeros:
        assert '<td class="nowrap muted small">%s</td>' % numero in page
    assert 'href="/exigences/tprm/ajouter"' in page and 'href="/exigences/tprm/%s"' % PREMIERE["numero"] in page
    assert "Exporter les modifications" not in page


def test_tout_le_monde_modifie_un_projet_inconnu_est_refuse(settings: Settings):
    client = navigateur(settings)
    assert client.get("/exigences/tprm/ajouter").status_code == 200
    assert client.get("/exigences/tprm/%s" % PREMIERE["numero"]).status_code == 200
    assert client.get("/exigences/inconnu/ajouter").status_code == 403


@pytest.mark.exigence("EX-015", "EX-020")
def test_ajouter_puis_supprimer(settings: Settings):
    po = navigateur(settings)
    formulaire = po.get("/exigences/tprm/ajouter").text
    suivant = modifications.next_number(BASE, {})
    reponse = po.post(
        "/exigences/tprm/ajouter",
        data=valeurs(PREMIERE, veux="exporter la liste en PDF", pour="la joindre au comité", csrf=jeton(formulaire)),
    )
    assert reponse.status_code == 200 and reponse.url.fragment == suivant  # hub.js shows it in the grid
    page = reponse.text
    assert "exporter la liste en PDF" in page and "Ajoutée le %s par Camille Durand" % datetime.now().strftime("%d/%m/%Y") in page
    assert 'data-datagrid-row class="a-faire" id="%s">' % suivant in page and "Exporter les modifications" in page
    export = po.get("/exigences/tprm/export.md")
    assert "attachment" in export.headers["content-disposition"]
    assert "## Ajoutées" in export.text and "| %s | %s | exporter la liste en PDF |" % (suivant, PREMIERE["role"]) in export.text
    formulaire = po.get("/exigences/tprm/%s" % suivant).text
    assert ">Supprimer<" in formulaire and 'name="raison"' not in formulaire
    assert "confirm(" not in formulaire  # never the box of the browser: the window of the kit (kit 0.8.0)
    page = po.post("/exigences/tprm/%s/supprimer" % suivant, data={"csrf": jeton(formulaire)}).text
    assert "exporter la liste en PDF" not in page and "Exporter les modifications" not in page


def test_un_champ_manquant_est_refuse(settings: Settings):
    admin = navigateur(settings)
    formulaire = admin.get("/exigences/tprm/ajouter").text
    reponse = admin.post("/exigences/tprm/ajouter", data=valeurs(PREMIERE, veux=" ", csrf=jeton(formulaire)))
    assert "sont nécessaires" in reponse.text
    assert 'name="persona" value="%s" checked' % PREMIERE["persona"] in reponse.text  # what was typed comes back
    assert admin.post("/exigences/tprm/ajouter", data=valeurs(PREMIERE, csrf="vieux")).status_code == 403


@pytest.mark.exigence("EX-021")
def test_modifier_ne_garde_que_ce_qui_change_et_revenir_au_texte_efface(settings: Settings, tmp_path: Path):
    admin = navigateur(settings)
    numero = PREMIERE["numero"]
    assert 'name="raison"' in admin.get("/exigences/tprm/%s" % numero).text  # la fiche : supprimer avec sa raison
    formulaire = admin.get("/exigences/tprm/%s/modifier" % numero).text
    assert 'name="persona" value="%s" checked' % PREMIERE["persona"] in formulaire
    assert '<input type="hidden" name="role" value="%s">' % PREMIERE["role"] in formulaire  # a surveyed role stays
    page = admin.post("/exigences/tprm/%s" % numero, data=valeurs(PREMIERE, veux="un texte reformulé", csrf=jeton(formulaire))).text
    assert "un texte reformulé" in page and "Modifiée le" in page
    with create_app(settings).state.session_factory() as db:
        ligne = modifications.changes(db, "tprm")[numero]
        assert ligne.want == "un texte reformulé" and ligne.role is None and ligne.persona is None
    admin.cookies.set(langue.COOKIE, "en", domain="testserver.local")  # the other language shows the same change
    assert "un texte reformulé" in liste(admin) and "Edited on" in liste(admin)
    admin.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    admin.post("/exigences/tprm/%s" % numero, data=valeurs(PREMIERE, csrf=jeton(formulaire)))
    with create_app(settings).state.session_factory() as db:
        assert modifications.changes(db, "tprm") == {}


@pytest.mark.exigence("EX-015", "EX-022")
def test_supprimer_une_exigence_du_depot_l_annule_avec_sa_raison_puis_la_retablir(settings: Settings):
    admin = navigateur(settings)
    numero = PREMIERE["numero"]
    formulaire = admin.get("/exigences/tprm/%s" % numero).text
    sans_raison = admin.post("/exigences/tprm/%s/supprimer" % numero, data={"csrf": jeton(formulaire), "raison": " "})
    assert "Une raison est nécessaire" in sans_raison.text
    page = admin.post("/exigences/tprm/%s/supprimer" % numero, data={"csrf": jeton(formulaire), "raison": "hors périmètre"}).text
    assert "annulée le %s par Camille Durand : hors périmètre" % datetime.now().strftime("%d/%m/%Y") in page
    assert "1 exigence(s) annulée(s), hors du total." in page or "exigence(s) annulée(s)" in page
    export = admin.get("/exigences/tprm/export.md").text
    assert "## Annulées" in export and "hors périmètre" in export
    formulaire = admin.get("/exigences/tprm/%s" % numero).text
    assert ">Rétablir<" in formulaire
    admin.post("/exigences/tprm/%s/retablir" % numero, data={"csrf": jeton(formulaire)})
    page = liste(admin)
    assert 'class="annulee" id="%s"' % numero not in page
    assert "Annulée le %s par Camille Durand" % datetime.now().strftime("%d/%m/%Y") in page  # the history keeps it
    assert "Rétablie le %s par Camille Durand" % datetime.now().strftime("%d/%m/%Y") in page
    assert admin.post("/exigences/tprm/%s/retablir" % numero, data={"csrf": jeton(formulaire)}).status_code == 404


def test_numero_inconnu_et_fichier_jamais_servi(settings: Settings):
    admin = navigateur(settings)
    assert admin.get("/exigences/tprm/EX-999").status_code == 404
    assert admin.get("/exigences.json").status_code == 404


@pytest.mark.exigence("EX-020")
def test_l_ajout_se_range_sous_son_persona_et_sa_fonction():
    derniere = max(i for i, x in enumerate(BASE) if x["persona"] == PREMIERE["persona"] and x["fonction"] == PREMIERE["fonction"])
    ligne = modifications.RequirementChange(
        project="tprm",
        number="EX-900",
        added=True,
        persona=PREMIERE["persona"],
        function=PREMIERE["fonction"],
        role="r",
        want="w",
        so_that="s",
        screen="",
        changed_by="X",
        changed_at=datetime(2026, 9, 28),
    )
    fusion = modifications.merged(BASE, {"EX-900": ligne}, langue.EN)
    assert fusion[derniere + 1]["numero"] == "EX-900" and fusion[derniere + 1]["note"] == "Added on 28 September 2026 by X"
    etrangere = modifications.RequirementChange(
        project="tprm",
        number="EX-901",
        added=True,
        persona="Nouveau",
        function="F",
        role="r",
        want="w",
        so_that="s",
        screen="",
        changed_by="X",
        changed_at=datetime(2026, 9, 28),
    )
    assert modifications.merged(BASE, {"EX-901": etrangere}, langue.FR)[-1]["numero"] == "EX-901"


@pytest.mark.exigence("EX-023")
def test_supprimer_pour_de_bon_se_confirme_dans_la_fenetre_du_kit_dans_la_langue_de_la_page(settings: Settings):
    """Kit 0.8.0 (10/10/2026) : la suppression d'une exigence ajoutée ici ne se défait pas ; elle se confirme dans la
    fenêtre du kit (data-confirm, bouton rouge : « irréversible »), jamais par window.confirm, titre, phrase et bouton
    dans la langue de la page."""
    client = navigateur(settings)
    formulaire = client.get("/exigences/tprm/ajouter").text
    suivant = modifications.next_number(BASE, {})
    client.post("/exigences/tprm/ajouter", data=valeurs(PREMIERE, veux="tout exporter", csrf=jeton(formulaire)))
    francais = client.get("/exigences/tprm/%s" % suivant).text
    bouton = re.search(r'<button class="btn btn-danger"[^>]*>Supprimer</button>', francais)
    assert bouton, francais
    assert 'data-confirm-title="Supprimer %s ?"' % suivant in bouton.group(0)
    assert 'data-confirm="%s, ajoutée sur ce portail, est retirée de la liste."' % suivant in bouton.group(0)
    assert 'data-confirm-ok="Supprimer définitivement"' in bouton.group(0)
    assert 'data-confirm-warning="Attention : cette action ne se défait pas."' in bouton.group(0)
    assert 'data-confirm-cancel="Annuler"' in bouton.group(0) and 'data-confirm-close="Fermer"' in bouton.group(0)
    assert "onclick" not in francais and "confirm(" not in francais
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    anglais = client.get("/exigences/tprm/%s" % suivant).text
    assert 'data-confirm-title="Delete %s?"' % suivant in anglais
    assert 'data-confirm="%s, added on this portal, is removed from the list."' % suivant in anglais
    assert 'data-confirm-ok="Delete for good"' in anglais
    assert 'data-confirm-warning="Warning: this cannot be undone."' in anglais and 'data-confirm-cancel="Cancel"' in anglais
    assert "theme.js" in anglais  # the window of the kit is drawn by theme.js, loaded by the frame of every page


@pytest.mark.exigence("EX-010")
def test_l_etat_d_une_exigence_est_un_badge_du_kit(settings: Settings):
    page = liste(navigateur(settings))
    assert 'class="badge badge-' in page and 'class="etat ' not in page
