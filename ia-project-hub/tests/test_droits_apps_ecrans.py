"""Les écrans des droits de toutes les applications (07/12/2026, droits partagés, tâche 9) : onglets de l'écran Droits
d'accès, au tech admin et au PO (ses projets seulement), 404 pour les autres et en ligne ; aucune valeur cochée d'avance,
un compte rendu par application, les injoignables réessayés avec le formulaire gardé ; l'UID jamais dans une adresse."""

from __future__ import annotations

import asyncio
import re
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from bnp_shared.auth import session_value
from bnp_shared.droits import NOT_REACHED, Reply
from ia_project_hub import access, droits_apps, jobs, langue
from ia_project_hub.droits_apps import App
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

TOKEN = "k" * 32
JOUR = datetime(2026, 12, 8, 9)
REGION = {"code": "region", "label": "Regions", "kind": "common", "choose": "list", "required": True}
GROUP = {"code": "group", "label": "Groups", "kind": "own", "choose": "list", "required": True}
PROVIDER = {"code": "provider", "label": "Providers", "kind": "own", "choose": "search", "required": False}


def catalogue(app: str, *roles: Dict[str, Any]) -> Dict[str, Any]:
    return {"schema": 1, "app": app, "roles": list(roles)}


APPS = [
    App(
        "tprm",
        "TPRM Platform",
        "http://tprm-dev",
        True,
        catalogue(
            "tprm",
            {"code": "admin", "label": "Admin", "admin": True, "dimensions": []},
            {"code": "roc", "label": "ROC", "admin": False, "dimensions": [REGION, PROVIDER]},
        ),
        "",
    ),
    App(
        "govco",
        "GovCo",
        "http://govco-dev",
        True,
        catalogue("govco", {"code": "contributor", "label": "Contributor", "admin": False, "dimensions": [GROUP]}),
        "",
    ),
    App(
        "comit",
        "Com'it",
        "http://comit-dev",
        True,
        catalogue("comit", {"code": "reader", "label": "Reader", "admin": False, "dimensions": []}),
        "",
    ),
    App("hc", "HC Monitoring", "http://hc-dev", False, None, droits_apps.NOT_YET),
]
HOLDING = {
    "uid": "D12345",
    "name": "Damien Roux",
    "email": "damien.roux@groupe.example",
    "active": True,
    "role": "roc",
    "perimeter": {"region": ["EMEA"]},
    "granted_by": "Morgan Petit",
    "granted_at": "2026-12-01T10:00:00",
    "ended_at": None,
}


class Apps:
    """What answers in place of the applications: GovCo refuses, Com'it does not answer (until told to), the others give."""

    def __init__(self) -> None:
        self.asked: List[Dict[str, Any]] = []
        self.comit_up = False

    def __call__(
        self, base_url: str, token: str, env: str, method: str, route: str, payload: Any = None, by: Any = None, **_: Any
    ) -> Reply:
        assert "D12345" not in base_url and "uid" not in base_url
        self.asked.append({"url": base_url, "env": env, "route": route, "payload": payload, "by": by})
        if route == "valeurs":
            return Reply(200, {"values": [{"code": "g1", "label": "Group one"}, {"code": "p1", "label": "Provider one"}]}, True)
        if route in ("personnes", "personne"):
            return Reply(200, {"schema": 1, "holdings": [HOLDING] if base_url == "http://tprm-dev" else []}, True)
        if base_url == "http://govco-dev":
            return Reply(409, {"ok": False, "reason": "Group closed"}, True)
        if base_url == "http://comit-dev" and not self.comit_up:
            return NOT_REACHED
        return Reply(200, {"ok": True}, True)

    def writes(self) -> List[Dict[str, Any]]:
        return [x for x in self.asked if x["route"] in ("attribuer", "retirer")]


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    with Session(create_engine(url)) as db:
        access.declare(db, JOUR, "C12345", "Camille Durand", access.PO, ["tprm"], ["tprm", "govco"])
        access.declare(db, JOUR, "B12345", "Sophie Bernard", access.READER)
        db.commit()
    return Settings(env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path), tech_admins_raw="TECH", monitoring_token=TOKEN)


def browser(settings: Settings, caller: Apps, login: str = "", lang: str = "fr") -> TestClient:
    client = TestClient(create_app(settings, rights_caller=caller))
    client.app.state.rights_apps = lambda: APPS  # type: ignore[attr-defined]
    client.cookies.set(langue.COOKIE, lang, domain="testserver.local")
    if login:
        client.cookies.set(settings.session_cookie, session_value(settings, login), domain="testserver.local")
    return client


def csrf(page: str) -> str:
    return re.search(r'name="csrf" value="([^"]+)"', page).group(1)  # type: ignore[union-attr]


def main(page: str) -> str:
    """The screen itself, without the header and the menus of the frame."""
    return page[page.index('<h1 class="page-title"') : page.index("</main>")]


def form_of(page: str, action: str) -> str:
    start = page.index('action="%s"' % action)
    return page[start : page.index("</form>", start)]


def given(client: TestClient, token: str, extra: Optional[Dict[str, Any]] = None, route: str = "donner") -> Any:
    data: Dict[str, Any] = {
        "csrf": token,
        "uid": "D12345",
        "name": "Damien Roux",
        "email": "damien.roux@groupe.example",
        "appli": ["tprm", "govco", "comit"],
        "role:tprm": "roc",
        "perimeter:tprm:roc:region": ["EMEA"],
        "role:govco": "contributor",
        "perimeter:govco:contributor:group": ["g1"],
        "role:comit": "reader",
        "env": "prod",  # never read: the environment of a write is the one of the hub
    }
    data.update(extra or {})
    return client.post("/admin/droits/" + route, data=data)


@pytest.mark.exigence("EX-297")
def test_lecteur_404(settings: Settings):
    caller = Apps()
    reader = browser(settings, caller, "B12345")
    for path in ("/admin/droits", "/admin/droits?vue=nouvelle", "/admin/droits?vue=application", "/admin/droits?vue=demandes"):
        assert reader.get(path).status_code == 404, path
    assert reader.get("/admin/droits/valeurs/tprm?dimension=provider&q=ab").status_code == 404
    page = reader.get("/index.html").text
    assert given(reader, csrf(page)).status_code == 404 and caller.writes() == []
    as_reader = browser(settings, caller)  # the tech admin acting as a reader
    as_reader.cookies.set("ia_project_hub_role", access.READER, domain="testserver.local")
    assert as_reader.get("/admin/droits").status_code == 404


@pytest.mark.exigence("EX-297")
def test_en_ligne_404(settings: Settings):
    online = browser(replace(settings, liens_en_ligne="tprm-platform=https://x/tprm/"), Apps())
    assert online.get("/admin/droits").status_code == 404
    assert online.get("/admin/droits?vue=nouvelle").status_code == 404
    assert "/admin/droits" not in online.get("/admin/acces").text


@pytest.mark.exigence("EX-297")
def test_onglets_de_l_ecran_droits_d_acces(settings: Settings):
    tech = browser(settings, Apps())
    hub = tech.get("/admin/acces").text
    assert 'class="tabs"' in hub and 'href="/admin/droits?vue=personne"' in hub and "IA Project Hub" in hub
    demandes = tech.get("/admin/droits?vue=demandes")
    assert demandes.status_code == 200 and "Aucune demande à vérifier." in demandes.text
    assert 'aria-current="page">À vérifier' in demandes.text
    apps = tech.get("/admin/droits?vue=application").text
    assert "Branchée" in apps and "pas encore branchée" in apps and "HC Monitoring" in apps


@pytest.mark.exigence("EX-299")
def test_aucune_valeur_cochee_dans_le_formulaire(settings: Settings):
    page = browser(settings, Apps()).get("/admin/droits?vue=nouvelle").text
    form = form_of(page, "/admin/droits/donner")
    assert 'name="appli" value="tprm"' in form and 'value="EMEA"' in form and 'value="g1"' in form  # lists filled
    assert " checked" not in form and " selected" not in form
    assert 'data-droits-url="/admin/droits/valeurs/tprm"' in form  # a search, nothing picked
    assert 'value="admin"' in form  # the tech admin may give the admin roles
    assert "HC Monitoring" in form and 'value="hc"' not in form  # not plugged: shown, never ticked


@pytest.mark.exigence("EX-299")
def test_compte_rendu_par_application(settings: Settings):
    caller = Apps()
    tech = browser(settings, caller)
    answer = given(tech, csrf(tech.get("/admin/droits?vue=nouvelle").text))
    assert answer.status_code == 200
    report = answer.text[answer.text.index("Compte rendu") :]
    tprm, govco, comit = (report[report.index(name) :] for name in ("TPRM Platform", "GovCo", "Com&#39;it"))
    assert "Fait" in tprm[:300] and "Refusé" in govco[:300] and "Group closed" in govco[:400] and "Injoignable" in comit[:300]
    writes = caller.writes()
    assert sorted(x["url"] for x in writes) == ["http://comit-dev", "http://govco-dev", "http://tprm-dev"]
    assert {x["env"] for x in writes} == {"dev"}  # settings.env, never the form
    tprm_write = next(x for x in writes if x["url"] == "http://tprm-dev")
    assert tprm_write["payload"]["perimeter"] == {"region": ["EMEA"]} and tprm_write["by"].as_ == "tech_admin"


@pytest.mark.exigence("EX-299")
def test_reessayer_garde_le_formulaire(settings: Settings):
    caller = Apps()
    tech = browser(settings, caller)
    answer = given(tech, csrf(tech.get("/admin/droits?vue=nouvelle").text)).text
    form = form_of(answer, "/admin/droits/reessayer")
    assert 'name="uid" value="D12345"' in form and "Damien Roux" in form
    assert 'value="comit" checked' in form and '<option value="reader" selected>' in form
    assert 'value="tprm"' not in form and 'value="govco"' not in form  # only what did not answer
    caller.comit_up = True
    caller.asked.clear()
    again = given(tech, csrf(answer), {"appli": ["comit"]}, route="reessayer")
    assert [x["url"] for x in caller.writes()] == ["http://comit-dev"]
    assert "Fait" in main(again.text) and "/admin/droits/reessayer" not in main(again.text)


@pytest.mark.exigence("EX-299")
def test_un_role_manquant_garde_le_formulaire(settings: Settings):
    caller = Apps()
    tech = browser(settings, caller)
    token = csrf(tech.get("/admin/droits?vue=nouvelle").text)
    answer = given(tech, token, {"role:comit": ""})
    assert answer.status_code == 400 and "Choisir un rôle pour Com&#39;it." in answer.text and caller.writes() == []
    assert 'value="tprm" checked' in answer.text
    assert given(tech, token, {"uid": "Damien"}).status_code == 400
    assert given(tech, token, {"appli": []}).status_code == 400 and caller.writes() == []


@pytest.mark.exigence("EX-300")
def test_po_ne_voit_que_ses_projets(settings: Settings):
    caller = Apps()
    po = browser(settings, caller, "C12345")
    apps = main(po.get("/admin/droits?vue=application").text)
    assert "TPRM Platform" in apps and "GovCo" not in apps and "IA Project Hub</a>" not in apps
    form = form_of(po.get("/admin/droits?vue=nouvelle").text, "/admin/droits/donner")
    assert 'value="roc"' in form and 'value="admin"' not in form and 'value="govco"' not in form
    answer = given(po, csrf(form), {"appli": ["tprm", "govco"]})
    assert [x["url"] for x in caller.writes()] == ["http://tprm-dev"] and caller.writes()[0]["by"].as_ == "po"
    assert "GovCo" not in main(answer.text)
    assert po.get("/admin/droits/valeurs/govco?dimension=group&q=").status_code == 404
    assert "/admin/droits?vue=application&amp;projet=tprm" in po.get("/projets/tprm.html").text
    assert "/admin/droits?vue=application" not in po.get("/projets/govco.html").text


@pytest.mark.exigence("EX-298")
def test_une_personne_cherchee_sans_uid_dans_l_adresse(settings: Settings):
    caller = Apps()
    tech = browser(settings, caller)
    token = csrf(tech.get("/admin/droits").text)
    found = tech.post("/admin/droits/chercher", data={"csrf": token, "q": "damien"}, follow_redirects=False)
    assert found.status_code == 303 and "D12345" not in found.headers["location"]
    assert not any(x["route"] == "personne" and "D12345" in x["url"] for x in caller.asked)
    page = tech.get(found.headers["location"]).text
    assert "Damien Roux" in page and "ROC" in page and "EMEA" in page and "Morgan Petit" in page
    assert "Aucun rôle dans cette application." in page and "pas encore branchée" in page
    assert 'data-confirm-title="Retirer le rôle ?"' in page
    p = urlsplit(found.headers["location"]).query.split("p=")[1]
    other = browser(settings, caller, "C12345")  # the token is for the person who searched
    assert "La recherche a expiré" in other.get("/admin/droits?vue=personne&p=" + p).text
    nobody = tech.post("/admin/droits/chercher", data={"csrf": token, "q": "zz"})
    assert "Personne ne porte ce nom" in nobody.text
    assert tech.post("/admin/droits/chercher", data={"csrf": token, "q": "z"}).status_code == 400
    new = tech.post("/admin/droits/chercher", data={"csrf": token, "q": "E54321"}, follow_redirects=False)
    assert new.status_code == 303 and "E54321" in tech.get(new.headers["location"]).text  # a UID nobody holds yet
    modify = tech.get("/admin/droits?vue=nouvelle&p=%s&projet=tprm&role=roc" % p).text
    assert 'value="tprm" checked' in modify and 'value="EMEA" checked' in modify  # the role as it is held


@pytest.mark.exigence("EX-298")
def test_retirer_un_role(settings: Settings):
    caller = Apps()
    tech = browser(settings, caller)
    token = csrf(tech.get("/admin/droits").text)
    where = tech.post("/admin/droits/chercher", data={"csrf": token, "uid": "D12345"}, follow_redirects=False).headers["location"]
    p = urlsplit(where).query.split("p=")[1]
    back = tech.post("/admin/droits/retirer", data={"csrf": token, "p": p, "projet": "tprm", "role": "roc"}, follow_redirects=False)
    assert back.status_code == 303 and "D12345" not in back.headers["location"]
    [write] = caller.writes()
    assert (write["route"], write["payload"], write["env"]) == ("retirer", {"uid": "D12345", "role": "roc"}, "dev")
    assert "Rôle retiré dans TPRM Platform." in tech.get(back.headers["location"]).text
    refused = tech.post("/admin/droits/retirer", data={"csrf": token, "p": p, "projet": "govco", "role": "contributor"})
    assert "GovCo : Group closed" in tech.get(refused.url).text or "Group closed" in refused.text
    expired = tech.post("/admin/droits/retirer", data={"csrf": token, "p": "nope", "projet": "tprm", "role": "roc"})
    assert expired.status_code == 400 and len(caller.writes()) == 2
    assert tech.post("/admin/droits/retirer", data={"csrf": "old", "p": p, "projet": "tprm", "role": "roc"}).status_code == 403


@pytest.mark.exigence("EX-299")
def test_la_recherche_d_une_valeur(settings: Settings):
    caller = Apps()
    tech = browser(settings, caller)
    found = tech.get("/admin/droits/valeurs/tprm?dimension=provider&q=pr").json()
    assert found["values"][0]["code"] == "g1" and caller.asked[-1]["route"] == "valeurs"
    assert tech.get("/admin/droits/valeurs/tprm?dimension=provider&q=p").json() == {"values": []}
    regions = tech.get("/admin/droits/valeurs/tprm?dimension=region&q=").json()["values"]
    assert {"code": "EMEA", "label": regions[0]["label"]} in regions or any(v["code"] == "EMEA" for v in regions)


@pytest.mark.exigence("EX-297")
def test_textes_traduits(settings: Settings):
    english = browser(settings, Apps(), lang="en")
    page = english.get("/admin/droits?vue=nouvelle").text
    assert "Give rights" in page and "Choose a role" in page and "Access rights" in page
    assert all(tab in page for tab in ("By person", "New person", "By application", "To check"))
    answer = given(english, csrf(page)).text
    assert "Report" in answer and "Done" in answer and "Unreachable" in answer and "Group closed" in answer


class OffTheLoop(Apps):
    """The applications, which refuse to be called on the event loop: a read there would freeze the whole hub, and the hub
    reading itself over HTTP could never answer (final review of the branch, 09/12/2026)."""

    def __call__(self, *args: Any, **kwargs: Any) -> Reply:
        off_the_loop()
        return super().__call__(*args, **kwargs)


def off_the_loop() -> None:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return
    raise AssertionError("called on the event loop")


@pytest.mark.exigence("EX-298")
@pytest.mark.exigence("EX-299")
def test_rien_n_est_lu_sur_la_boucle(settings: Settings):
    caller = OffTheLoop()
    tech = browser(settings, caller)

    def catalogues() -> List[App]:
        off_the_loop()
        return APPS

    tech.app.state.rights_apps = catalogues  # type: ignore[attr-defined]
    token = csrf(tech.get("/admin/droits").text)
    where = tech.post("/admin/droits/chercher", data={"csrf": token, "q": "damien"}, follow_redirects=False)
    assert where.status_code == 303
    p = urlsplit(where.headers["location"]).query.split("p=")[1]
    assert "Compte rendu" in given(tech, token).text
    back = tech.post("/admin/droits/retirer", data={"csrf": token, "p": p, "projet": "tprm", "role": "roc"}, follow_redirects=False)
    assert back.status_code == 303
    request = tech.post("/admin/droits/demande", data={"csrf": token, "projet": "tprm", "uid": "D12345"}, follow_redirects=False)
    assert request.status_code == 303
    word = tech.post(
        "/admin/droits/ignorer", data={"csrf": token, "projet": "tprm", "uid": "D12345", "mot": "Doublon"}, follow_redirects=False
    )
    assert word.status_code == 303
    assert {x["route"] for x in caller.writes()} == {"attribuer", "retirer"}


@pytest.mark.exigence("EX-298")
def test_message_anglais_sans_espace_avant_les_deux_points(settings: Settings):
    caller = Apps()
    tech = browser(settings, caller, lang="en")
    token = csrf(tech.get("/admin/droits").text)
    where = tech.post("/admin/droits/chercher", data={"csrf": token, "uid": "D12345"}, follow_redirects=False).headers["location"]
    p = urlsplit(where).query.split("p=")[1]
    refused = tech.post("/admin/droits/retirer", data={"csrf": token, "p": p, "projet": "govco", "role": "contributor"})
    assert "GovCo: Group closed" in refused.text


@pytest.mark.exigence("EX-297")
def test_lecteur_sans_jeton_csrf_404(settings: Settings):
    reader = browser(settings, Apps(), "B12345")
    for route in ("chercher", "donner", "retirer", "demande", "ignorer"):
        assert reader.post("/admin/droits/" + route, data={"csrf": "old"}).status_code == 404, route


@pytest.mark.exigence("EX-301")
def test_les_detenteurs_lus_s_ajoutent_a_ceux_gardes(settings: Settings):
    """Une application qui ne répond pas à cette lecture garde ses détenteurs jusqu'à la lecture suivante."""
    tech = browser(settings, Apps())
    tech.app.state.rights_holders = {"hc": ["gardé"]}  # type: ignore[attr-defined]
    assert tech.get("/admin/droits?vue=demandes").status_code == 200
    kept = tech.app.state.rights_holders  # type: ignore[attr-defined]
    assert kept["hc"] == ["gardé"] and kept["tprm"][0].uid == "D12345"
