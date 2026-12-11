"""Les demandes à vérifier et le hub sur le contrat des droits (07/12/2026, droits partagés, tâche 10) : un accès refusé
dans l'environnement du hub ou une demande du portail devient une demande, fermée quand la personne a un rôle dans
l'application ou ignorée avec un mot ; plus aucun incident d'accès ; le hub sert lui-même /health/droits/*."""

from __future__ import annotations

import json
import re
import secrets
import time
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from bnp_shared import droits
from bnp_shared.auth import session_value
from bnp_shared.droits import Holding, Reply
from ia_project_hub import acces_demandes, access, droits_apps, droits_hub, incidents_suivi, jobs, langue, refus, tableau_de_bord
from ia_project_hub.droits_apps import App
from ia_project_hub.models import AccessRefusal, AccessRequest, Incident, Person, RightsRequestIgnored, RoleHistory
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

TOKEN = "k" * 32
NOW = datetime(2026, 12, 8, 10)
LIGNE = "%s INFO tprm.access Came without rights: Damien Roux (UID d12345, user name DROUX) - nobody declared"
APPS = [
    App(
        "tprm",
        "TPRM Platform",
        "http://tprm-dev",
        True,
        {"schema": 1, "app": "tprm", "roles": [{"code": "reader", "label": "Reader", "admin": False, "dimensions": []}]},
        "",
    ),
    App("govco", "GovCo", "http://govco-dev", False, None, droits_apps.NOT_YET),
]


def holding(uid: str, active: bool = True) -> Holding:
    return Holding(uid, "Damien Roux", "", active, "reader", {}, "Morgan Petit", NOW, None if active else NOW)


def refused(db: Session, at: datetime, project: str = "tprm", env: str = "dev") -> None:
    refus.record(db, refus.parsed(project, env, [LIGNE % at.strftime("%d/%m/%Y %H:%M:%S")]))
    db.flush()


class Apps:
    """In place of the applications: TPRM says who holds a role (nobody until told), and gives every role asked."""

    def __init__(self) -> None:
        self.holders: List[Dict[str, Any]] = []
        self.asked: List[str] = []

    def __call__(self, base_url: str, token: str, env: str, method: str, route: str, payload: Any = None, by: Any = None) -> Reply:
        assert "D12345" not in base_url
        self.asked.append(route)
        if route in ("personnes", "personne"):
            return Reply(200, {"schema": 1, "holdings": self.holders}, True)
        return Reply(200, {"ok": True}, True)


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    with Session(create_engine(url)) as db:
        access.declare(db, NOW, "C12345", "Camille Durand", access.PO, ["tprm"], ["tprm", "govco", "hub"])
        access.declare(db, NOW, "B12345", "Sophie Bernard", access.READER)
        db.commit()
    return Settings(env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path), tech_admins_raw="TECH", monitoring_token=TOKEN)


@pytest.fixture()
def db(settings: Settings):
    with Session(create_engine(settings.database_url)) as session:
        yield session


def browser(settings: Settings, caller: Apps, login: str = "") -> TestClient:
    client = TestClient(create_app(settings, rights_caller=caller))
    client.app.state.rights_apps = lambda: APPS  # type: ignore[attr-defined]
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    if login:
        client.cookies.set(settings.session_cookie, session_value(settings, login), domain="testserver.local")
    return client


def csrf(page: str) -> str:
    return re.search(r'name="csrf" value="([^"]+)"', page).group(1)  # type: ignore[union-attr]


@pytest.mark.exigence("EX-301")
def test_refus_devient_demande(settings: Settings, db: Session):
    refused(db, NOW - timedelta(hours=2))
    refused(db, NOW - timedelta(hours=1))
    refused(db, NOW - timedelta(hours=1), env="prod")  # another environment: the hub of prod sees it
    refused(db, NOW - timedelta(hours=1), project="snow")  # an application the person does not manage
    db.commit()
    [one] = droits_apps.requests(db, APPS, "DEV", NOW)
    assert (one.uid, one.name, one.project, one.times, one.source) == ("D12345", "Damien Roux", "tprm", 2, "logs")
    assert one.since == NOW - timedelta(hours=2) and one.last == NOW - timedelta(hours=1)
    assert len(droits_apps.requests(db, None, "dev", NOW)) == 2  # every application
    caller = Apps()
    page = browser(settings, caller).get("/admin/droits?vue=demandes").text
    assert "Damien Roux" in page and "TPRM Platform" in page and "Accès refusé" in page
    assert "personnes" in caller.asked  # the people of the applications read together, once
    assert "d12345" not in "".join(re.findall(r'(?:href|action)="([^"]*)"', page)).lower()  # never a UID in an address
    # the PO of tprm sees it, a reader never
    assert "Damien Roux" in browser(settings, caller, "C12345").get("/admin/droits?vue=demandes").text
    assert browser(settings, caller, "B12345").get("/admin/droits?vue=demandes").status_code == 404


@pytest.mark.exigence("EX-301")
def test_demande_fermee_quand_role_donne(settings: Settings, db: Session):
    refused(db, NOW - timedelta(hours=1))
    db.commit()
    assert droits_apps.requests(db, APPS, "dev", NOW, {"tprm": [holding("D12345", active=False)]})  # ended: still open
    assert droits_apps.requests(db, APPS, "dev", NOW, {"tprm": [holding("d12345")]}) == []
    caller = Apps()
    caller.holders = [{"uid": "D12345", "name": "Damien Roux", "email": "", "active": True, "role": "reader", "perimeter": {}}]
    client = browser(settings, caller)
    page = client.get("/admin/droits?vue=demandes").text
    assert "Aucune demande à vérifier." in page
    assert client.app.state.rights_holders["tprm"][0].uid == "D12345"  # type: ignore[attr-defined] - kept for the dashboard


@pytest.mark.exigence("EX-301")
def test_ignorer_avec_un_mot(settings: Settings, db: Session):
    refused(db, NOW - timedelta(hours=1))
    db.commit()
    client = browser(settings, Apps())
    token = csrf(client.get("/admin/droits?vue=demandes").text)
    sans = client.post("/admin/droits/ignorer", data={"csrf": token, "uid": "D12345", "projet": "tprm", "mot": "  "})
    assert sans.status_code == 400 and "Dire en un mot pourquoi la demande est ignorée." in sans.text
    assert client.post("/admin/droits/ignorer", data={"csrf": token, "uid": "D12345", "projet": "snow", "mot": "x"}).status_code == 404
    done = client.post("/admin/droits/ignorer", data={"csrf": token, "uid": "D12345", "projet": "tprm", "mot": "Stagiaire parti"})
    assert done.status_code == 200 and "Demande ignorée." in done.text and "Aucune demande à vérifier." in done.text
    [row] = db.scalars(select(RightsRequestIgnored)).all()
    assert (row.uid, row.project, row.word, row.by) == ("D12345", "tprm", "Stagiaire parti", "TECH")
    with pytest.raises(access.AdminError):
        droits_apps.ignore(db, "D12345", "tprm", "", "x", NOW)
    refused(db, datetime.now() + timedelta(minutes=1))  # a new attempt after the word: the request is back
    db.commit()
    assert [x.times for x in droits_apps.requests(db, APPS, "dev", datetime.now() + timedelta(minutes=2))] == [1]


@pytest.mark.exigence("EX-288")
def test_plus_d_incident_acces(db: Session):
    for minutes in (50, 30, 10):
        refused(db, NOW - timedelta(minutes=minutes), env="prod")
    assert incidents_suivi.propose(db, NOW, {"tprm": "TPRM Platform"}) == 0
    assert db.query(Incident).count() == 0 and db.query(AccessRefusal).count() == 3


@pytest.mark.exigence("EX-293")
def test_propositions_acces_ouvertes_closes(db: Session):
    row = Incident(key="acces:tprm:D12345", name="TPRM", env="prod", kind="appli", cause="", started_at=NOW, seen_at=NOW)
    row.origin, row.category, row.state, row.title = "hub", "acces", "propose", "Accès refusé"
    db.add(row)
    db.flush()
    assert incidents_suivi.dismiss_access(db, NOW) == [row.id]
    assert (row.state, row.resolution_code) == ("pas_un_incident", "demande_acces") and db.query(Incident).count() == 1
    assert incidents_suivi.dismiss_access(db, NOW) == []


@pytest.mark.exigence("EX-301")
def test_demande_portail_notee_ouverte(settings: Settings, db: Session):
    found = AccessRequest(project="tprm", login="D12345", name="Damien Roux", email="", reason="Je suis ROC")
    found.trial, found.asked_at, found.state = False, NOW, acces_demandes.WAITING
    found.word = found.decided_by = found.opened_by = ""
    db.add(found)
    db.commit()
    [one] = droits_apps.requests(db, APPS, "dev", NOW)
    assert (one.uid, one.project, one.source, one.times) == ("D12345", "tprm", "portail", 1)
    client = browser(settings, Apps())
    page = client.get("/admin/droits?vue=demandes").text
    assert "Demande du portail" in page
    token = csrf(page)
    moved = client.post(
        "/admin/droits/demande", data={"csrf": token, "uid": "D12345", "name": "Damien Roux", "projet": "tprm"}, follow_redirects=False
    )
    assert moved.status_code == 303 and "D12345" not in moved.headers["location"] and "vue=nouvelle" in moved.headers["location"]
    form = client.get(urlsplit(moved.headers["location"]).path + "?" + urlsplit(moved.headers["location"]).query).text
    assert 'value="D12345"' in form and 'value="Damien Roux"' in form and 'name="appli" value="tprm" checked' in form
    assert client.post("/admin/droits/demande", data={"csrf": token, "uid": "D12345", "projet": "snow"}).status_code == 404
    given = client.post(
        "/admin/droits/donner", data={"csrf": token, "uid": "D12345", "name": "Damien Roux", "appli": ["tprm"], "role:tprm": "reader"}
    )
    assert given.status_code == 200
    db.expire_all()
    row = db.get(AccessRequest, found.id)
    assert (row.state, row.opened_by, row.decided_by) == (acces_demandes.OPENED, "TECH", "TECH")
    assert droits_apps.requests(db, APPS, "dev", NOW) == []
    assert acces_demandes.opened_by_rights(db, "tprm", "D12345", "x", NOW) == 0  # nothing left to open


@pytest.mark.exigence("EX-302")
def test_tuile_demandes_a_verifier(settings: Settings, db: Session):
    refused(db, NOW - timedelta(hours=1))
    refused(db, NOW - timedelta(hours=1), project="govco", env="prod")
    db.commit()
    found = tableau_de_bord.build(db, NOW, sso=False, tech_admins=["TECH"], sync=[], live=[], models=None, unread={}, env="DEV")
    assert found.access_requests == 1 and found.refusals.week == 1 and found.env == "dev"
    assert [(x.count, x.href) for x in found.todo] == [(1, "/admin/droits?vue=demandes")]
    held = {"tprm": [holding("D12345")]}
    assert (
        tableau_de_bord.build(
            db, NOW, sso=False, tech_admins=[], sync=[], live=[], models=None, unread={}, env="dev", holders=held
        ).access_requests
        == 0
    )
    client = browser(settings, Apps())
    page = client.get("/admin").text
    assert "1 demande(s) d&#39;accès à vérifier" in page and 'href="/admin/droits?vue=demandes"' in page


def signed(client: TestClient, name: str, payload: Dict[str, Any], env: str = "dev", now: float = 0.0) -> Any:
    body = json.dumps(payload).encode()
    path = droits.PATHS[name]
    headers = droits.sign(TOKEN, "POST", path, env, body, now or time.time(), secrets.token_hex(16))
    return client.post(path, content=body, headers=dict(headers, **{"Content-Type": "application/json"}))


TECH_BY = {"uid": "TECH", "name": "Morgan Petit", "as": "tech_admin"}


@pytest.mark.exigence("EX-303")
def test_hub_sert_son_contrat(settings: Settings, db: Session):
    client = TestClient(create_app(settings))
    assert client.get(droits.PATHS["catalogue"]).status_code == 401
    catalogue = client.get(droits.PATHS["catalogue"], headers={"X-Monitoring-Token": TOKEN})
    assert catalogue.status_code == 200 and catalogue.headers["cache-control"] == "no-store"
    roles = {r["code"]: r for r in catalogue.json()["roles"]}
    assert set(roles) == {"po", "reader"} and roles["po"]["admin"] is True  # never tech admin
    assert roles["po"]["dimensions"] == [{"code": "project", "label": "Projets", "kind": "own", "choose": "list", "required": True}]
    values = client.get(droits.PATHS["valeurs"] + "?dimension=project&q=", headers={"X-Monitoring-Token": TOKEN}).json()["values"]
    assert "tprm" in {v["code"] for v in values}
    people = client.get(droits.PATHS["personnes"], headers={"X-Monitoring-Token": TOKEN}).json()["holdings"]
    assert {(h["uid"], h["role"]) for h in people} >= {("C12345", "po"), ("B12345", "reader")} and "TECH" not in {h["uid"] for h in people}

    done = signed(
        client,
        "attribuer",
        {"uid": "D12345", "name": "Damien Roux", "email": "", "role": "po", "perimeter": {"project": ["tprm"]}, "by": TECH_BY},
    )
    assert done.status_code == 200 and done.json()["holding"]["perimeter"] == {"project": ["tprm"]}
    assert access.load_user(db, "D12345").po_projects == frozenset({"tprm"})  # type: ignore[union-attr]
    refused_ = signed(client, "attribuer", {"uid": "D12345", "role": "po", "perimeter": {"project": ["nope"]}, "by": TECH_BY})
    assert refused_.status_code == 409 and "unknown project" in refused_.json()["reason"]
    po = {"uid": "C12345", "name": "Camille Durand", "as": "po"}
    assert signed(client, "attribuer", {"uid": "E12345", "role": "po", "perimeter": {"project": ["tprm"]}, "by": po}).status_code == 403
    assert signed(client, "attribuer", {"uid": "TECH", "role": "reader", "perimeter": {}, "by": TECH_BY}).status_code == 409
    assert signed(client, "attribuer", {"uid": "D12345", "role": "reader", "perimeter": {}, "by": TECH_BY}, env="prod").status_code == 403

    assert signed(client, "retirer", {"uid": "D12345", "role": "po", "by": TECH_BY}).status_code == 200
    db.expire_all()
    assert db.get(Person, "D12345").ended_at is not None and access.load_user(db, "D12345") is None  # type: ignore[union-attr]
    [held] = client.post(droits.PATHS["personne"], json={"uid": "D12345"}, headers={"X-Monitoring-Token": TOKEN}).json()["holdings"]
    assert (held["active"], held["role"], held["perimeter"]) == (False, "po", {"project": ["tprm"]})
    assert signed(client, "retirer", {"uid": "D12345", "role": "po", "by": TECH_BY}).status_code == 200  # again: nothing
    assert signed(client, "attribuer", {"uid": "D12345", "role": "reader", "perimeter": {}, "by": TECH_BY}).status_code == 200
    db.expire_all()
    assert db.get(Person, "D12345").ended_at is None and access.load_user(db, "D12345").role == access.READER  # type: ignore[union-attr]
    actions = [
        (h.role, h.action, h.by_as) for h in db.scalars(select(RoleHistory).where(RoleHistory.uid == "D12345").order_by(RoleHistory.id))
    ]
    assert actions == [("po", "donner", "tech_admin"), ("po", "retirer", "tech_admin"), ("reader", "donner", "tech_admin")]
    online = TestClient(create_app(replace(settings, liens_en_ligne="tprm-platform=https://x/tprm/")))
    assert online.get(droits.PATHS["catalogue"], headers={"X-Monitoring-Token": TOKEN}).status_code == 404


@pytest.mark.exigence("EX-303")
def test_le_store_du_hub(settings: Settings, db: Session):
    store = droits_hub.HubStore(lambda: Session(create_engine(settings.database_url)), lambda: {"tprm": "TPRM"}, ["TECH"], lambda: NOW)
    by = droits.By("TECH", "Morgan Petit", "tech_admin")
    with pytest.raises(droits.AccessError):
        store.grant("TECH", "", "", "reader", {}, by)  # their own rights, and TECH_ADMINS
    with pytest.raises(droits.AccessError):
        store.grant("not a uid", "", "", "reader", {}, by)
    with pytest.raises(droits.AccessError):
        store.values("other", "")
    held = store.grant("D12345", "Damien", "", "reader", {}, by)
    assert held.active and held.role == "reader" and held.granted_by == "Morgan Petit"
    store.grant("D12345", "Damien", "", "po", {"project": ["tprm"]}, by)  # one role per person: reader ends
    roles = [(h.role, h.action) for h in db.scalars(select(RoleHistory).where(RoleHistory.uid == "D12345").order_by(RoleHistory.id))]
    assert roles == [("reader", "donner"), ("reader", "retirer"), ("po", "donner")]
    store.revoke("D12345", "reader", by)  # not the role held: nothing
    assert store.holding("D12345")[0].active
    with pytest.raises(droits.AccessError, match="^refused: Unreadable e-mail address: pas un mail$"):  # the contract in English
        store.grant("D12345", "Damien", "pas un mail", "reader", {}, by)
    access.remove(db, "C12345", access.User("TECH", "Morgan Petit", role=access.TECH_ADMIN), ["TECH"], NOW)
    db.commit()
    assert db.get(Person, "C12345") is not None and access.load_user(db, "C12345") is None  # kept, ended
    assert "C12345" not in {u.login for u in access.people(db)} and [u.login for u in access.pos_of(db, "tprm")] == ["D12345"]


@pytest.mark.exigence("EX-303")
def test_un_po_ne_retrograde_pas_un_autre_po(settings: Settings, db: Session):
    """Revue de la tâche 10 : donner Lecteur remplace le rôle ; un PO ne fait pas d'un autre PO un lecteur."""
    client = TestClient(create_app(settings))
    po = {"uid": "F12345", "name": "Paul Fort", "as": "po"}
    answer = signed(client, "attribuer", {"uid": "C12345", "role": "reader", "perimeter": {}, "by": po})
    assert answer.status_code == 409 and "PO" in answer.json()["reason"]
    db.expire_all()
    assert access.load_user(db, "C12345").role == access.PO  # type: ignore[union-attr]
    assert signed(client, "attribuer", {"uid": "B12345", "role": "reader", "perimeter": {}, "by": po}).status_code == 200


def hub_app() -> App:
    labels = droits.catalogue(droits_hub.CATALOG, droits_hub.APP, ())
    return App("hub", "IA Project Hub", "http://hub-dev", True, labels, "")


@pytest.mark.exigence("EX-303")
def test_le_catalogue_du_hub_en_anglais(settings: Settings):
    caller = Apps()
    client = browser(settings, caller)
    client.app.state.rights_apps = lambda: [hub_app()]  # type: ignore[attr-defined]
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    page = client.get("/admin/droits?vue=nouvelle").text
    assert ">Reader</option>" in page and "Projects" in page and ">Lecteur<" not in page and "Projets" not in page
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    page = client.get("/admin/droits?vue=nouvelle").text
    assert ">Lecteur</option>" in page and "Projets" in page


@pytest.mark.exigence("EX-303")
def test_view_as_d_une_personne_terminee(settings: Settings, db: Session):
    access.remove(db, "C12345", access.User("TECH", "Morgan Petit", role=access.TECH_ADMIN), ["TECH"], NOW)
    db.commit()
    with Session(create_engine(settings.database_url)) as fresh:  # read as nobody declared
        assert access.load_user(fresh, "C12345") is None
        assert access.with_rights(fresh, access.person("C12345"), ["TECH"]).role == access.READER
    client = browser(settings, Apps(), "C12345")
    home = client.get("/")  # View as: like any login nobody declared, the first UID of TECH_ADMINS, a new choice
    assert home.status_code == 200 and "Camille Durand" not in home.text
    assert settings.session_cookie in home.headers.get("set-cookie", "")
    nobody = browser(replace(settings, tech_admins_raw=""), Apps(), "C12345")  # without TECH_ADMINS: a reader
    page = nobody.get("/").text
    assert '<span class="user-menu-role">Lecteur</span>' in page and "Camille Durand" not in page
    assert nobody.get("/admin/droits").status_code == 404
