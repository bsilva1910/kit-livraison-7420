"""Les jetons personnels du tech admin et la livraison par Cockpit (24/11/2026, Bruno : Cockpit envoie le zip et
demande le dev tout seul dès qu'il a installé la livraison, avec exactement la même trace qu'un dépôt à la main ;
décisions du même jour : un jeton personnel créé sur le hub, pas le jeton du monitoring, pour que la trace le nomme ;
demander le dev même quand la fenêtre aurait averti, l'avertissement tracé)."""

from __future__ import annotations

import logging
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from bnp_shared.db import make_engine
from ia_project_hub import access, jetons
from ia_project_hub.models import PersonalToken, ReleaseEvent
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app
from test_releases import DEV, VARIABLES, a_livrer, deposer, jeton, lu, navigateur, numeros, settings, zip_de

__all__ = ["settings"]  # the fixture, shared with test_releases


def creer(client: TestClient, nom: str = "Cockpit du Mac") -> str:
    page = client.get("/admin/jetons").text
    reponse = client.post("/admin/jetons", data={"csrf": jeton(page), "libelle": nom})
    assert reponse.status_code == 200
    return reponse.text.split("data-jeton>", 1)[1].split("<", 1)[0]


def envoyer(settings: Settings, token: str, *zips: tuple, lang: str = "fr"):
    client = TestClient(create_app(settings, monitor=lu))  # aucun cookie : ni View as, ni SSO, ni formulaire
    return client.post(
        "/api/releases/dev?lang=%s" % lang,
        headers={"Authorization": "Bearer " + token},
        files=[("zip", (nom, data, "application/zip")) for nom, data in zips],
    )


@pytest.mark.exigence("EX-161")
def test_un_jeton_personnel_se_cree_se_montre_une_fois_et_se_revoque(settings: Settings):
    client = navigateur(settings)
    page = client.get("/admin/jetons").text
    assert "Jetons personnels" in page and "Aucun jeton." in page and "Morgan Petit" in page
    assert 'href="/admin/jetons"' in client.get("/admin/releases").text  # dans le menu Tech admin
    token = creer(client)
    assert token.startswith("hub_") and len(token) > 40
    page = client.get("/admin/jetons").text
    assert token not in page and token[:10] + "..." in page and "Cockpit du Mac" in page and "Actif" in page
    with Session(make_engine(settings.database_url)) as db:
        row = db.query(PersonalToken).one()
        assert row.digest == jetons.digest(token) and token not in (row.digest, row.hint, row.label)
        assert (row.login, row.name, row.used_at) == ("TECH", "Morgan Petit", None)
    # Cockpit vérifie le jeton à son réglage : qui il nomme, rien ne change
    nu = TestClient(create_app(settings, monitor=lu))
    assert nu.get("/api/jeton", headers={"Authorization": "Bearer " + token}).json() == {"par": "Morgan Petit", "jeton": "Cockpit du Mac"}
    assert nu.get("/api/jeton?lang=fr").json()["detail"] == "Jeton personnel absent, inconnu ou révoqué."
    refus = client.post("/admin/jetons", data={"csrf": jeton(page), "libelle": "  "})
    assert "Nommer le jeton" in refus.text
    assert client.post("/admin/jetons", data={"csrf": "vieux", "libelle": "x"}).status_code == 403
    # révoqué : refusé ensuite, gardé à l'écran
    reponse = client.post("/admin/jetons/%d/revoquer" % row.id, data={"csrf": jeton(page)}, follow_redirects=False)
    page = client.get(reponse.headers["location"]).text
    assert "Jeton Cockpit du Mac révoqué." in page and "Révoqué" in page and "par Morgan Petit" in page
    assert "déjà révoqué" in client.post("/admin/jetons/%d/revoquer" % row.id, data={"csrf": jeton(page)}).text
    assert "Jeton inconnu." in client.post("/admin/jetons/999/revoquer", data={"csrf": jeton(page)}).text
    assert envoyer(settings, token, ("a.zip", zip_de())).status_code == 401
    assert nu.get("/api/jeton", headers={"Authorization": "Bearer " + token}).status_code == 401
    # un PO, un lecteur : rien ; releases éteintes : rien
    assert navigateur(settings, "PO-TPRM").get("/admin/jetons").status_code == 403
    assert navigateur(settings, "PO-TPRM").post("/admin/jetons", data={"csrf": "x", "libelle": "x"}).status_code == 403
    eteint = TestClient(create_app(replace(settings, release_asked=False), monitor=lu))
    assert eteint.get("/admin/jetons").status_code == 404
    page = eteint.get("/admin/acces").text
    assert eteint.post("/admin/jetons/1/revoquer", data={"csrf": jeton(page)}).status_code == 404
    assert eteint.post("/admin/jetons", data={"csrf": jeton(page), "libelle": "x"}).status_code == 404
    assert 'href="/admin/jetons"' not in eteint.get("/admin/acces").text
    assert "Personal tokens" in navigateur(settings, langue_choisie="en").get("/admin/jetons").text


@pytest.mark.exigence("EX-162", "EX-138")
def test_cockpit_depose_et_demande_le_dev_comme_a_la_main(settings: Settings, caplog):
    token = creer(navigateur(settings))
    with caplog.at_level(logging.INFO, logger="ia_project_hub.web"):
        reponse = envoyer(
            settings,
            token,
            ("tprm-platform-L80.zip", zip_de(version="0.80.0")),
            ("e2e.zip", zip_de("e2e-mapping", "0.23.0")),
            ("casse.zip", b"pas un zip"),
        )
    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["ok"] is False and corps["par"] == "Morgan Petit"  # un refus : pas tout à fait bon
    tprm, e2e, casse = corps["zips"]
    assert (tprm["depose"], tprm["demande_dev"], tprm["projet"], tprm["version"], tprm["raison"]) == (True, True, "tprm", "0.80.0", "")
    assert e2e["demande_dev"] and e2e["avertissements"] == [] and e2e["variables"] == []
    assert (casse["depose"], casse["demande_dev"], casse["raison"]) == (False, False, "Ce fichier n'est pas un zip.")
    # la trace d'un dépôt à la main : audit à son nom, marqué via Cockpit ; logs ; a-livrer.json
    assert {(x["depot"], x["version"], x["environnement"], x["demandee_par"]) for x in a_livrer(settings)} == {
        ("tprm-platform", "0.80.0", "dev", "Morgan Petit"),
        ("e2e-mapping", "0.23.0", "dev", "Morgan Petit"),
    }
    with Session(make_engine(settings.database_url)) as db:
        deposes = db.query(ReleaseEvent).filter_by(action="deposee").all()
        assert len(deposes) == 2 and all(x.by == "Morgan Petit" and x.detail.endswith(", via Cockpit") for x in deposes)
        demandes = db.query(ReleaseEvent).filter_by(action="dev").all()
        assert [(x.by, x.detail) for x in demandes] == [("Morgan Petit", "via Cockpit")] * 2
        assert db.query(PersonalToken).one().used_at is not None
    assert "Release tprm-platform 0.80.0 dropped by TECH" in caplog.text
    assert "Release tprm-platform 0.80.0 asked for dev by TECH" in caplog.text
    assert "Release API called by TECH with the personal token Cockpit du Mac" in caplog.text
    assert token not in caplog.text
    page = navigateur(settings).get("/projets/tprm-release.html").text
    assert "via Cockpit" in page and "Morgan Petit" in page
    # le même zip renvoyé : refusé comme à la main, rien de plus demandé
    corps = envoyer(settings, token, ("a.zip", zip_de(version="0.80.0"))).json()
    assert not corps["ok"] and "est déjà déposée" in corps["zips"][0]["raison"]
    english = envoyer(settings, token, ("a.zip", zip_de(version="0.80.0")), lang="en").json()
    assert "already" in english["zips"][0]["raison"]


@pytest.mark.exigence("EX-162", "EX-124", "EX-106")
def test_cockpit_demande_quand_meme_et_trace_l_avertissement(settings: Settings, monkeypatch):
    """Ce que la fenêtre aurait arrêté (la case décochée d'un retour en arrière, la fenêtre des variables) est demandé :
    l'avertissement part dans la réponse et dans l'audit."""
    client = navigateur(settings)
    token = creer(client)
    deposer(client, zip_de(version="0.80.0", migrations=("0001", "0002")))
    monkeypatch.setitem(DEV, "version", "0.80.0")
    corps = envoyer(settings, token, ("a.zip", zip_de(version="0.79.1", migrations=("0001",), variables=VARIABLES))).json()
    zip_ = corps["zips"][0]
    assert corps["ok"] and zip_["demande_dev"]
    assert "La 0.80.0 en service a migré la base en 0002, que la 0.79.1 ne connaît pas." in zip_["avertissements"][0]
    assert zip_["variables"] and "LLM_CIB_CLIENT_SECRET" in zip_["variables"]
    assert "variable(s) à reporter sur le serveur de dev : " in zip_["avertissements"][1]
    assert "LLM_CIB_CLIENT_SECRET" in zip_["variables_texte"]
    with Session(make_engine(settings.database_url)) as db:
        detail = db.query(ReleaseEvent).filter_by(action="dev").one().detail
    assert detail.startswith("Retour en arrière : base en 0002; Variables à reporter : ") and detail.endswith("; via Cockpit")
    # ce qui ne se demande pas reste refusé avec sa raison : une version plus ancienne envoyée avec une plus récente
    corps = envoyer(settings, token, ("b.zip", zip_de(version="0.81.0")), ("c.zip", zip_de(version="0.82.0"))).json()
    assert [x["demande_dev"] for x in corps["zips"]] == [False, True]
    assert corps["zips"][0]["raison"] == "Une version plus récente de tprm-platform est déposée avec celle-ci : 0.82.0."
    assert numeros(settings)[("tprm-platform", "0.81.0")]


@pytest.mark.exigence("EX-162")
def test_cockpit_sans_jeton_valide_est_refuse(settings: Settings, monkeypatch):
    client = navigateur(settings)
    token = creer(client)
    for entete in ({}, {"Authorization": "Bearer hub_faux"}, {"Authorization": "Bearer pas-du-hub"}, {"Authorization": "Basic " + token}):
        reponse = TestClient(create_app(settings, monitor=lu)).post(
            "/api/releases/dev", headers=entete, files=[("zip", ("a.zip", zip_de(), "application/zip"))]
        )
        assert reponse.status_code == 401 and reponse.headers["www-authenticate"] == "Bearer", entete
        assert reponse.json()["detail"] == "Personal token missing, unknown or revoked."  # sans lang : l'anglais
    assert not numeros(settings)
    # le cookie d'un tech admin ne suffit pas : l'API ne lit que le jeton
    assert client.post("/api/releases/dev", files=[("zip", ("a.zip", zip_de(), "application/zip"))]).status_code == 401
    # son propriétaire n'est plus tech admin : refusé
    monkeypatch.setattr(access, "with_rights", lambda db, user, admins: replace(user, role=access.READER))
    reponse = envoyer(settings, token, ("a.zip", zip_de()))
    assert reponse.status_code == 403 and "réservées au tech admin" in reponse.json()["detail"]
    assert not numeros(settings)
    eteint = replace(settings, release_asked=False)
    assert envoyer(eteint, token, ("a.zip", zip_de())).status_code == 404


@pytest.mark.exigence("EX-162")
def test_cockpit_passe_meme_quand_le_hub_demande_le_sso(settings: Settings, tmp_path: Path):
    """Le hub de production connecte par le SSO : un outil ne le traverse pas, le jeton suffit."""
    token = creer(navigateur(settings))
    sso = replace(
        settings, auth_mode="sso", sso_issuer_url="https://idp.example/realms/bank", sso_client_id="hub", sso_client_secret="hunter2"
    )
    reponse = envoyer(sso, token, ("a.zip", zip_de(version="0.80.0")))
    assert reponse.status_code == 200 and reponse.json()["ok"]
    assert TestClient(create_app(sso, monitor=lu)).get("/admin/jetons", follow_redirects=False).status_code == 303
