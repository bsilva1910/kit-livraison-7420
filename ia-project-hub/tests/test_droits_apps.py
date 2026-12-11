"""The rights of every application managed from the hub (07/12/2026, spec docs/superpowers/specs/2026-12-07-droits-partages-
design.md): the hub reads the catalogue of roles of each application of its own environment, kept five minutes; an
application on the shared layer of before is « pas encore branchée », never in error."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

from bnp_shared import sso
from bnp_shared.droits import NOT_REACHED, By, Reply
from ia_project_hub import access, droits_apps, jobs, langue
from ia_project_hub.flotte import Target
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

TOKEN = "k" * 32
CATALOGUE = {"schema": 1, "app": "tprm", "roles": [{"code": "roc", "label": "ROC", "admin": False, "dimensions": []}]}
TARGETS = [
    Target("tprm", "dev", "TPRM", "http://tprm-dev"),
    Target("tprm", "prod", "TPRM", "http://tprm-prod"),
    Target("govco", "dev", "GovCo", "http://govco-dev"),
    Target("hc", "dev", "HC Monitoring", "http://hc-dev"),
]


class Caller:
    """What answers in place of the applications: a reply by address, every call noted."""

    def __init__(self, replies: Dict[str, Reply]) -> None:
        self.replies = replies
        self.asked: List[Tuple[str, str, str, str, str]] = []

    def __call__(self, base_url: str, token: str, env: str, method: str, route: str, *_: Any, **__: Any) -> Reply:
        self.asked.append((base_url, token, env, method, route))
        return self.replies.get(base_url, NOT_REACHED)


def replies() -> Dict[str, Reply]:
    return {
        "http://tprm-dev": Reply(200, CATALOGUE, True),
        "http://tprm-prod": Reply(200, CATALOGUE, True),
        "http://govco-dev": Reply(404, None, True),
    }


def by_name(found: List[droits_apps.App]) -> Dict[str, droits_apps.App]:
    return {a.name: a for a in found}


@pytest.mark.exigence("EX-294")
def test_hub_dev_ne_lit_pas_la_prod():
    caller = Caller(replies())
    found = droits_apps.apps_of(TARGETS, "DEV", TOKEN, caller, 0.0, kept=droits_apps.Catalogues())
    assert sorted(a[0] for a in caller.asked) == ["http://govco-dev", "http://hc-dev", "http://tprm-dev"]
    assert all(a[1:] == (TOKEN, "dev", "GET", "catalogue") for a in caller.asked)
    tprm = by_name(found)["TPRM"]
    assert (tprm.project, tprm.url, tprm.plugged, tprm.catalogue, tprm.why) == ("tprm", "http://tprm-dev", True, CATALOGUE, "")
    assert [a.name for a in found] == ["TPRM", "GovCo", "HC Monitoring"]  # in the order of the targets


@pytest.mark.exigence("EX-294")
def test_application_d_avant_grisee():
    caller = Caller(dict(replies(), **{"http://hc-dev": Reply(401, None, True)}))
    found = by_name(droits_apps.apps_of(TARGETS, "dev", TOKEN, caller, 0.0, kept=droits_apps.Catalogues()))
    assert (found["GovCo"].plugged, found["GovCo"].catalogue, found["GovCo"].why) == (False, None, droits_apps.NOT_YET)
    assert droits_apps.NOT_YET == "pas encore branchée"
    assert (found["HC Monitoring"].plugged, found["HC Monitoring"].why) == (False, droits_apps.REFUSED)
    unreachable = by_name(droits_apps.apps_of(TARGETS, "dev", TOKEN, Caller({}), 0.0, kept=droits_apps.Catalogues()))
    assert {a.why for a in unreachable.values()} == {"injoignable"}
    odd = Caller({"http://tprm-dev": Reply(200, {"schema": 1}, True)})
    assert by_name(droits_apps.apps_of(TARGETS, "dev", TOKEN, odd, 0.0, kept=droits_apps.Catalogues()))["TPRM"].why == droits_apps.ODD


@pytest.mark.exigence("EX-294")
def test_catalogue_garde_5_min():
    kept = droits_apps.Catalogues()
    caller = Caller(replies())
    droits_apps.apps_of(TARGETS, "dev", TOKEN, caller, 1000.0, kept=kept)
    assert len(caller.asked) == 3
    again = droits_apps.apps_of(TARGETS, "dev", TOKEN, caller, 1000.0 + droits_apps.CATALOGUE_SECONDS - 1, kept=kept)
    assert len(caller.asked) == 4  # only the unreachable one is asked again
    assert by_name(again)["TPRM"].catalogue == CATALOGUE and by_name(again)["GovCo"].why == droits_apps.NOT_YET
    droits_apps.apps_of(TARGETS, "dev", TOKEN, caller, 1000.0 + droits_apps.CATALOGUE_SECONDS, kept=kept)
    assert len(caller.asked) == 7
    assert droits_apps.CATALOGUE_SECONDS == 300


@pytest.mark.exigence("EX-294")
def test_seuls_le_catalogue_et_le_404_sont_gardes():
    kept = droits_apps.Catalogues()
    caller = Caller(dict(replies(), **{"http://hc-dev": Reply(503, None, True), "http://tprm-dev": Reply(401, None, True)}))
    first = by_name(droits_apps.apps_of(TARGETS, "dev", TOKEN, caller, 0.0, kept=kept))
    assert (first["HC Monitoring"].why, first["TPRM"].why) == (droits_apps.ODD, droits_apps.REFUSED)
    caller.replies["http://tprm-dev"] = Reply(200, CATALOGUE, True)
    again = by_name(droits_apps.apps_of(TARGETS, "dev", TOKEN, caller, 10.0, kept=kept))
    assert sorted(a[0] for a in caller.asked[3:]) == ["http://hc-dev", "http://tprm-dev"]  # GovCo (404) is kept
    assert again["TPRM"].plugged and again["GovCo"].why == droits_apps.NOT_YET


@pytest.mark.exigence("EX-294")
def test_le_cache_distingue_les_environnements():
    kept = droits_apps.Catalogues()
    caller = Caller(replies())
    droits_apps.apps_of(TARGETS, "dev", TOKEN, caller, 0.0, kept=kept)
    droits_apps.apps_of([Target("tprm", "uat", "TPRM", "http://tprm-dev")], "uat", TOKEN, caller, 1.0, kept=kept)
    assert caller.asked[-1] == ("http://tprm-dev", TOKEN, "uat", "GET", "catalogue")


@pytest.mark.exigence("EX-294")
def test_sans_jeton_rien_lu():
    caller = Caller(replies())
    found = droits_apps.apps_of(TARGETS, "dev", "", caller, 0.0, kept=droits_apps.Catalogues())
    assert caller.asked == [] and len(found) == 3
    assert all(not a.plugged and a.catalogue is None and a.why == "pas de jeton de monitoring" for a in found)


def test_les_raisons_en_anglais():
    for why in (droits_apps.NOT_YET, droits_apps.UNREACHABLE, droits_apps.NO_TOKEN, droits_apps.REFUSED, droits_apps.ODD):
        assert why in langue.EN_TEXTES, why


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    return Settings(env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path), monitoring_token=TOKEN)


@pytest.mark.exigence("EX-294")
def test_l_appli_lit_les_applications_de_son_environnement(settings: Settings):
    seen: List[str] = []

    def caller(base_url: str, token: str, env: str, method: str, route: str, *_: Any, **__: Any) -> Reply:
        seen.append(env)
        return Reply(404, None, True)

    app = create_app(settings, rights_caller=caller)
    found = app.state.rights_apps()
    assert found and all(a.why == droits_apps.NOT_YET for a in found) and set(seen) == {"dev"}
    assert any(a.project == "hub" for a in found)  # the hub is an application of the contract too (task 10), through the caller
    seen.clear()
    online = create_app(replace(settings, liens_en_ligne="tprm-platform=https://x/tprm/"), rights_caller=caller)
    assert online.state.rights_apps() == [] and seen == []


# --- Task 7: who may act, and where ---

ROLES = [
    {"code": "admin", "label": "Admin", "admin": True, "dimensions": []},
    {"code": "roc", "label": "ROC", "admin": False, "dimensions": []},
]
TPRM_APP = droits_apps.App("tprm", "TPRM", "http://tprm-dev", True, {"schema": 1, "app": "tprm", "roles": ROLES}, "")
TECH = access.User("A12345", "Morgan Petit", role=access.TECH_ADMIN)


@pytest.mark.exigence("EX-295")
def test_lecteur_none():
    assert droits_apps.acting_as(access.User("B12345", "Sophie Bernard"), "tprm") is None


@pytest.mark.exigence("EX-295")
def test_po_seulement_ses_projets():
    po = access.User("C12345", "Camille Durand", role=access.PO, po_projects=frozenset({"tprm"}))
    assert droits_apps.acting_as(po, "tprm") == By("C12345", "Camille Durand", "po")
    assert droits_apps.acting_as(po, "govco") is None
    assert droits_apps.acting_as(TECH, "govco") == By("A12345", "Morgan Petit", "tech_admin")


@pytest.mark.exigence("EX-295")
def test_po_ne_voit_pas_les_roles_admin():
    assert [r["code"] for r in droits_apps.roles_for(TPRM_APP, By("C12345", "C", "po"))] == ["roc"]
    assert [r["code"] for r in droits_apps.roles_for(TPRM_APP, By("A12345", "M", "tech_admin"))] == ["admin", "roc"]
    unplugged = droits_apps.App("govco", "GovCo", "http://govco-dev", False, None, droits_apps.NOT_YET)
    assert droits_apps.roles_for(unplugged, By("A12345", "M", "tech_admin")) == []


@pytest.mark.exigence("EX-295")
def test_tech_admin_en_agissant_po_est_po():
    as_po = access.acting(TECH, access.PO, ["tprm", "govco"])
    assert droits_apps.acting_as(as_po, "tprm") == By("A12345", "Morgan Petit", "po")
    assert droits_apps.acting_as(access.acting(TECH, access.READER, []), "tprm") is None
    sso_user = replace(TECH, login="Morgan.Petit", identity=sso.Identity("Morgan.Petit", "morgan.petit", uid="A12345"))
    assert droits_apps.acting_as(sso_user, "tprm").uid == "A12345"  # the UID of the SSO, never the name


# --- Task 8: give and take away on several applications ---

PERSON = ("D12345", "Damien Roux", "damien.roux@groupe.example")
GOVCO_APP = droits_apps.App("govco", "GovCo", "http://govco-dev", True, {"schema": 1, "app": "govco", "roles": ROLES}, "")
HC_APP = droits_apps.App("hc", "HC Monitoring", "http://hc-dev", True, {"schema": 1, "app": "hc", "roles": ROLES}, "")


class Writer:
    """What answers the writes in place of the applications; checks the routes (the UID never in the address)."""

    def __init__(self, replies: Dict[str, Reply]) -> None:
        self.replies = replies
        self.asked: List[Dict[str, Any]] = []

    def __call__(
        self, base_url: str, token: str, env: str, method: str, route: str, payload: Any = None, by: Any = None, **kw: Any
    ) -> Reply:
        assert route in ("attribuer", "retirer", "personne") and method == "POST"
        assert "uid" not in base_url and PERSON[0] not in base_url
        self.asked.append({"url": base_url, "token": token, "env": env, "route": route, "payload": payload, "by": by})
        return self.replies.get(base_url, NOT_REACHED)


@pytest.mark.exigence("EX-296")
def test_onboarding_trois_applis_une_injoignable():
    writer = Writer({"http://tprm-dev": Reply(200, {"ok": True}, True), "http://govco-dev": Reply(200, {"ok": True}, True)})
    grants = [
        droits_apps.Grant("tprm", "roc", {"country": ["FR"]}),
        droits_apps.Grant("govco", "roc", {}),
        droits_apps.Grant("hc", "roc", {}),
    ]
    found = droits_apps.grant_all([TPRM_APP, GOVCO_APP, HC_APP], PERSON, grants, TECH, writer, TOKEN, "dev")
    assert [(o.project, o.state) for o in found] == [("tprm", "fait"), ("govco", "fait"), ("hc", "injoignable")]
    first = next(a for a in writer.asked if a["url"] == "http://tprm-dev")
    assert first["payload"] == {
        "uid": "D12345",
        "name": "Damien Roux",
        "email": "damien.roux@groupe.example",
        "role": "roc",
        "perimeter": {"country": ["FR"]},
    }
    assert first["by"] == By("A12345", "Morgan Petit", "tech_admin") and first["token"] == TOKEN and first["env"] == "dev"
    odd = Writer({"http://tprm-dev": Reply(500, None, True)})
    [outcome] = droits_apps.grant_all([TPRM_APP], PERSON, grants[:1], TECH, odd, TOKEN, "dev")
    assert (outcome.state, outcome.reason, outcome.values, outcome.app_reason) == ("injoignable", droits_apps.UNEXPECTED, (500,), "")
    assert outcome.said(langue.FR) == "réponse inattendue (500)" and outcome.said(langue.EN) == "unexpected answer (500)"


@pytest.mark.exigence("EX-296")
def test_raison_de_l_appli_rendue_telle_quelle():
    reason = "Team Finance is already managed by Julie Martin"
    writer = Writer({"http://tprm-dev": Reply(409, {"ok": False, "reason": reason}, True), "http://govco-dev": Reply(403, None, True)})
    grants = [droits_apps.Grant("tprm", "roc", {}), droits_apps.Grant("govco", "roc", {})]
    found = droits_apps.grant_all([TPRM_APP, GOVCO_APP], PERSON, grants, TECH, writer, TOKEN, "dev")
    assert [(o.state, o.app_reason, o.reason) for o in found] == [("refuse", reason, ""), ("refuse", "", droits_apps.NOT_ALLOWED)]
    assert found[0].said(langue.EN) == reason  # the reason of the application, as it gave it
    assert found[1].said(langue.EN) == "not allowed in this application"
    writer.replies["http://govco-dev"] = Reply(403, {"ok": False, "reason": "signature expired"}, True)
    outcome = droits_apps.revoke_one(GOVCO_APP, "D12345", "roc", TECH, writer, TOKEN, "dev")
    assert (outcome.state, outcome.app_reason) == ("refuse", "signature expired")
    writer.replies["http://govco-dev"] = Reply(401, {"ok": False, "reason": "signature too old"}, True)
    outcome = droits_apps.revoke_one(GOVCO_APP, "D12345", "roc", TECH, writer, TOKEN, "dev")
    assert (outcome.state, outcome.app_reason, outcome.said(langue.EN)) == ("refuse", "signature too old", "signature too old")
    assert writer.asked[-1]["payload"] == {"uid": "D12345", "role": "roc"} and writer.asked[-1]["route"] == "retirer"


@pytest.mark.exigence("EX-296")
def test_po_sur_autre_projet_interdit_sans_appel():
    po = access.User("C12345", "Camille Durand", role=access.PO, po_projects=frozenset({"tprm"}))
    writer = Writer({"http://tprm-dev": Reply(200, {"ok": True}, True), "http://govco-dev": Reply(200, {"ok": True}, True)})
    grants = [
        droits_apps.Grant("tprm", "admin", {}),  # a role that manages the others: not for a PO
        droits_apps.Grant("govco", "roc", {}),  # not their project
        droits_apps.Grant("hc", "roc", {}),
    ]
    unplugged = replace(HC_APP, plugged=False, catalogue=None, why=droits_apps.NOT_YET)
    found = droits_apps.grant_all([TPRM_APP, GOVCO_APP, unplugged], PERSON, grants, po, writer, TOKEN, "dev")
    assert [o.state for o in found] == ["interdit", "interdit", "interdit"] and writer.asked == []
    assert droits_apps.revoke_one(GOVCO_APP, "D12345", "roc", po, writer, TOKEN, "dev").state == "interdit"
    assert writer.asked == []
    unknown = droits_apps.grant_all([TPRM_APP], PERSON, [droits_apps.Grant("nowhere", "roc", {})], TECH, writer, TOKEN, "dev")
    assert [o.state for o in unknown] == ["interdit"] and writer.asked == []


@pytest.mark.exigence("EX-296")
def test_uid_jamais_dans_l_adresse():
    holding = {
        "uid": "D12345",
        "name": "Damien Roux",
        "email": "",
        "active": True,
        "role": "roc",
        "perimeter": {"country": ["FR"]},
        "granted_by": "A12345",
        "granted_at": "2026-12-08T09:00:00",
        "ended_at": None,
    }
    writer = Writer(
        {"http://tprm-dev": Reply(200, {"schema": 1, "holdings": [holding, {"broken": True}]}, True), "http://govco-dev": NOT_REACHED}
    )
    unplugged = replace(HC_APP, plugged=False, catalogue=None, why=droits_apps.NOT_YET)
    found = droits_apps.person_rights([TPRM_APP, GOVCO_APP, unplugged], "D12345", writer, TOKEN)
    assert list(found) == ["tprm"] and len(found["tprm"]) == 1
    held = found["tprm"][0]
    assert (held.uid, held.role, held.perimeter, held.active) == ("D12345", "roc", {"country": ["FR"]}, True)
    assert held.granted_at == datetime(2026, 12, 8, 9, 0) and held.ended_at is None
    assert {a["url"] for a in writer.asked} == {"http://tprm-dev", "http://govco-dev"}
    assert all(a["payload"] == {"uid": "D12345"} and a["route"] == "personne" for a in writer.asked)
    assert droits_apps.person_rights([TPRM_APP], "D12345", writer, "") == {}


def test_les_issues_en_anglais():
    for text in (droits_apps.NOT_ALLOWED, droits_apps.UNEXPECTED, droits_apps.FORBIDDEN, droits_apps.REFUSED_BY_APP):
        assert text in langue.EN_TEXTES, text


@pytest.mark.exigence("EX-296")
def test_catalogue_non_lu_injoignable_pas_interdit():
    writer = Writer({})
    grants = [droits_apps.Grant("tprm", "roc", {}), droits_apps.Grant("govco", "roc", {}), droits_apps.Grant("hc", "roc", {})]
    apps = [
        replace(TPRM_APP, plugged=False, catalogue=None, why=droits_apps.UNREACHABLE),
        replace(GOVCO_APP, plugged=False, catalogue=None, why=droits_apps.ODD),
        replace(HC_APP, plugged=False, catalogue=None, why=droits_apps.REFUSED),
    ]
    found = droits_apps.grant_all(apps, PERSON, grants, TECH, writer, TOKEN, "dev")
    assert [(o.state, o.reason) for o in found] == [
        ("injoignable", droits_apps.UNREACHABLE),
        ("injoignable", droits_apps.ODD),
        ("interdit", droits_apps.REFUSED),
    ]
    assert writer.asked == [] and found[1].said(langue.EN) == "unreadable catalogue"
    assert droits_apps.revoke_one(apps[0], "D12345", "roc", TECH, writer, TOKEN, "dev").state == "injoignable"
