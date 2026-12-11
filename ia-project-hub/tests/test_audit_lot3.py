"""Lot 3 de l'audit du 02/12/2026 : ce qu'une personne ou une application envoie ne bloque ni ne casse le portail."""

from __future__ import annotations

import json
import time
from dataclasses import replace
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from tests.test_query_budget import read_logs, settings  # noqa: F401 (the fixture)
from tests.test_sso import navigateur

from bnp_shared.monitoring import Remote
from ia_project_hub import access, adresses, agent, exigences, flotte, langue, modifications, pages, vitrine
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import NewProject
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app
from ia_project_hub.vitrine import read_state as really_read  # before conftest imitates it

AT = datetime(2026, 12, 3, 9, 0)
LECTRICE = User(login="L1", name="Lectrice", role=access.READER)


def seconds(work) -> float:
    started = time.perf_counter()
    work()
    return time.perf_counter() - started


@pytest.mark.exigence("EX-216")
def test_the_bold_of_a_long_text_stays_fast_and_says_the_same() -> None:
    assert seconds(lambda: exigences.mise_en_forme("**x " * 25_000)) < 1
    for text, html in (
        ("**a**", "<strong>a</strong>"),
        ("un **gras** et **deux**", "un <strong>gras</strong> et <strong>deux</strong>"),
        ("**a***", "<strong>a*</strong>"),
        ("**a*b**", "<strong>a*b</strong>"),
        ("** non **", "** non **"),
    ):
        assert exigences.mise_en_forme(text) == html, text


@pytest.mark.exigence("EX-216")
def test_the_labels_of_a_long_field_stay_fast_and_the_same() -> None:
    assert seconds(lambda: modifications.split_labels("a," * 400_000)) < 1
    known = ["Tous (GOC, ROC)", "GOC"]
    assert modifications.split_labels(" Tous (GOC, ROC), GOC ,, x y, GOCX,", known) == ["Tous (GOC, ROC)", "GOC", "x y", "GOCX"]
    assert modifications.split_labels("", known) == []


@pytest.mark.exigence("EX-216")
def test_a_field_too_long_is_refused() -> None:
    good = {"persona": "PO", "fonction": "Accueil", "veux": "voir"}
    assert modifications.cleaned(good)["veux"] == "voir"
    for field, longest in modifications.LONGEST.items():
        with pytest.raises(AdminError, match="dépasse"):
            modifications.cleaned({**good, field: "x" * (longest + 1)})


@pytest.mark.exigence("EX-217")
def test_the_interview_of_somebody_else_is_never_shown(settings: Settings) -> None:  # noqa: F811
    db = Session(create_engine(settings.database_url))
    row = NewProject(state="entretien", created_by="X", created_login="AUTRE", created_at=AT, changed_at=AT)
    row.conversation = json.dumps([{"qui": "personne", "texte": "un secret bien gardé"}])
    db.add(row)
    db.commit()
    number = row.id
    db.close()
    client = TestClient(create_app(replace(settings, llm_enabled=True), logs_reader=read_logs, llm_call=lambda *a, **k: "{}"))
    page = client.get("/index.html").text
    csrf = page.split('data-agent-csrf="')[1].split('"')[0]
    answer = client.post("/agent/%d/creer" % number, data={"csrf": csrf})
    assert answer.status_code == 200 and "secret" not in answer.text


@pytest.mark.exigence("EX-217")
def test_the_projects_in_framing_and_their_transcripts_are_counted(settings: Settings) -> None:  # noqa: F811
    with Session(create_engine(settings.database_url)) as db:
        for i in range(agent.MAX_FRAMING + 1):
            row = agent.start(db, LECTRICE, "fr", "bonjour", "quoi ?", AT)
            row.name = "Projet %d" % i
            db.flush()
            if i < agent.MAX_FRAMING:
                agent.create(db, LECTRICE, row.id, [], AT)
        with pytest.raises(AdminError, match="en cadrage"):
            agent.create(db, LECTRICE, row.id, [], AT)
        for i in range(agent.MAX_TRANSCRIPTS):
            agent.add_transcript(db, row, LECTRICE, "t%d" % i, "texte", AT)
        with pytest.raises(AdminError, match="transcripts au plus"):
            agent.add_transcript(db, row, LECTRICE, "de trop", "texte", AT)


@pytest.mark.exigence("EX-218")
def test_a_link_is_never_read_as_a_template() -> None:
    url = r"http://x/\042\076\074script\076"
    text = '<a href="http://localhost:1" data-adresse="govco" data-env="dev">x</a>'
    assert "<script" not in adresses.served(text, {"govco": {"dev": url}})
    adresses.served(text, {"govco": {"dev": r"http://x/\q"}})
    assert "<script" not in pages.online(text, {"govco": url}) and not adresses.readable(url)


@pytest.mark.exigence("EX-218")
@pytest.mark.parametrize("url", ["http://[", "http://a:port", "http://a:99999999", 'http://a/"x', "http://a/<b", "http:///x"])
def test_an_address_that_cannot_be_read_is_refused(settings: Settings, url: str) -> None:  # noqa: F811
    with Session(create_engine(settings.database_url)) as db, pytest.raises(AdminError, match="illisible"):
        adresses.save(db, {"dev:govco": url}, LECTRICE, AT)


@pytest.mark.exigence("EX-218")
def test_an_ordinary_address_is_kept() -> None:
    assert all(adresses.readable(u) for u in ("http://localhost:8801", "https://hub.example/x?a=b&c=d#e", "https://a.b/c'd"))


BAD = {
    "schema": 1,
    "status": "ok",
    "version": "²." + "9" * 5000,
    "started_at": "2026-12-03T09:00:00+02:00",
    "at": 12,
    "env": ["DEV"],
    "connectors": [1, "x", {"status": "error", "failures": "beaucoup", "calls": 10**5000}],
    "sources": 5,
    "checks": {"a": 1},
    "libraries": 3,
    "usage": {"days": "x", "users": float("inf"), "minutes": [1]},
    "database": {"kind": "postgres", "size": "gros", "schemas": 4},
}


@pytest.mark.exigence("EX-219")
def test_a_report_out_of_form_never_breaks_a_page(settings: Settings) -> None:  # noqa: F811
    def monitor(name: str, url: str, token: str) -> Remote:
        return Remote(name, url, "ok", BAD, "")

    with Session(create_engine(settings.database_url)) as db:
        adresses.save(db, {"%s:tprm-platform" % env: "https://%s.example" % env for env in ("dev", "uat", "prod")}, LECTRICE, AT)
        db.commit()
    client = TestClient(create_app(settings, monitor=monitor, logs_reader=read_logs))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    for page in (
        "/monitoring.html",
        "/admin/releases",
        "/projets/tprm.html",
        "/projets/tprm-architecture.html",
        "/projets/tprm-release.html",
    ):
        assert client.get(page).status_code == 200, page


@pytest.mark.exigence("EX-219")
def test_a_sane_report_is_left_as_it_is() -> None:
    good = {
        "schema": 1,
        "version": "0.34.0",
        "env": "DEV",
        "started_at": "2026-12-03T09:00:00",
        "at": None,
        "connectors": [{"status": "ok", "calls": 3, "failures": 0}],
        "sources": [],
        "usage": {"days": 30, "users": 4},
        "database": {"kind": "sqlite", "size": 12, "schemas": None},
    }
    assert flotte.sane(Remote("a", "u", "ok", good, "")).report == good
    assert flotte.sane(Remote("a", "u", "error", None, "x")).report is None
    assert flotte.sane(Remote("a", "u", "ok", BAD, "")).report["version"] == ""  # type: ignore[index]


@pytest.mark.exigence("EX-219")
@pytest.mark.parametrize("url", ["http://[", "http://a:port", "http://127.0.0.1:99999999"])
def test_the_weather_never_raises_on_an_address(url: str) -> None:
    assert really_read(url, 0.2) == vitrine.UNKNOWN


@pytest.mark.exigence("EX-220")
@pytest.mark.parametrize(("address", "secure"), [("https://hub.example/sso/callback", True), ("", False)])
def test_the_cookie_is_secure_when_the_registered_address_is_https(
    settings: Settings,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    address: str,
    secure: bool,
) -> None:
    signed = replace(
        settings,
        auth_mode="sso",
        sso_issuer_url="https://idp.example/realms/bank",
        sso_client_id="hub",
        sso_client_secret="hunter2",
        app_base_url="http://testserver",
        sso_redirect_uri=address,
    )
    client = navigateur(signed, monkeypatch)  # the container sees http, as behind the proxy of the bank
    cookies = client.get("/sso/login").headers.get_list("set-cookie")
    assert cookies and all(("; secure" in c.lower()) is secure for c in cookies if "_flow" in c or "_sso" in c)


@pytest.mark.exigence("EX-216")
def test_a_label_never_leaves_the_script_of_the_form(settings: Settings) -> None:  # noqa: F811
    client = TestClient(create_app(settings, logs_reader=read_logs))
    text = client.get("/exigences/tprm/ajouter").text
    inside = text.split('id="exig-ecrans-json">')[1].split("</script>")[0]
    assert "<" not in inside and json.loads(inside)["ecrans"]
