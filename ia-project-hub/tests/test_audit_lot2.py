"""Lot 2 de l'audit du 02/12/2026 : les requêtes répétées par dépôt ou par projet, l'entrée Tech admin en vert, la recette."""

from __future__ import annotations

import re
import tomllib
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from tests.test_query_budget import read, read_logs, settings  # noqa: F401  (the same filled database)

from bnp_shared import queries
from ia_project_hub import langue, modifications, releases
from ia_project_hub.models import Release, RequirementChange, RequirementVersion
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

ROOT = Path(__file__).resolve().parents[1]
AT = datetime(2026, 12, 2, 9, 0)


def release(depot: str, version: str, prod: datetime | None = None) -> Release:
    return Release(
        project="tprm",
        depot=depot,
        version=version,
        filename="%s.zip" % version,
        size=1,
        sha256=version,
        uploaded_by="Tech",
        uploaded_at=AT,
        prod_fetched_at=prod,
    )


@pytest.fixture()
def client(settings: Settings) -> TestClient:  # noqa: F811
    found = TestClient(create_app(settings, monitor=read, logs_reader=read_logs))
    found.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    return found


@pytest.mark.exigence("EX-209")
@pytest.mark.parametrize("page", ["/index.html", "/projets/tprm.html", "/exigences/a-valider", "/admin/planning", "/admin/releases"])
def test_the_releases_are_not_read_once_per_repository(client: TestClient, page: str) -> None:
    client.get(page)
    with queries.counted() as found:
        assert client.get(page).status_code == 200
    # the Summary reads its incidents too (07/12/2026, one query, not per repository)
    ceiling = 17 if page == "/projets/tprm.html" else 16
    assert found.total <= ceiling, "%s: %d statements" % (page, found.total)


@pytest.mark.exigence("EX-209")
def test_the_releases_read_once_are_forgotten_at_each_write(settings: Settings) -> None:  # noqa: F811
    engine = create_engine(settings.database_url)
    with sessionmaker(engine, expire_on_commit=False)() as db:
        assert releases.in_prod(db, "govco") == [] and releases.of_depot(db, "govco") == []
        one = release("govco", "0.1.0")
        db.add(one)  # not flushed yet: a query would have seen it
        assert releases.of_depot(db, "govco") == [one] and releases.in_prod(db, "govco") == []
        one.prod_fetched_at = AT
        assert releases.in_prod(db, "govco") == [one]
        db.rollback()
        assert releases.of_depot(db, "govco") == [] and releases.in_prod(db, "govco") == []
        assert releases.in_prod(db, None) == []


@pytest.mark.exigence("EX-209")
def test_the_changes_of_several_projects_are_the_ones_of_each(settings: Settings) -> None:  # noqa: F811
    with Session(create_engine(settings.database_url)) as db:
        for project in ("tprm", "govco"):
            db.add(RequirementChange(project=project, number="EX-001", changed_by="T", changed_at=AT))
            for action in ("modifiee", "validee"):
                db.add(RequirementVersion(project=project, number="EX-001", action=action, by="T", at=AT))
        db.flush()
        known = modifications.read_together(db, ["tprm", "govco", "hub"])
        for project in ("tprm", "govco", "hub"):
            assert known[project] == (modifications.changes(db, project), modifications.history(db, project))


@pytest.mark.exigence("EX-210")
def test_the_tech_admin_entry_says_where_one_is(client: TestClient) -> None:
    there = client.get("/admin/acces").text
    elsewhere = client.get("/index.html").text
    entry = r'<summary class="active">Tech admin</summary>'
    assert re.search(entry, there) and not re.search(entry, elsewhere)


@pytest.mark.exigence("EX-211")
def test_the_screens_of_the_tech_admin_are_in_the_demonstration() -> None:
    demo = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["bnp-ui"]["demo"]
    assert "TECH_ADMINS=TECH" in demo["env"]


@pytest.mark.exigence("EX-211")
@pytest.mark.parametrize("folder", ["", "en/"])
def test_no_link_in_the_summary_of_a_source(folder: str) -> None:
    text = (ROOT / "site" / folder / "donnees-sources.html").read_text(encoding="utf-8")
    assert not [s for s in re.findall(r"<summary.*?</summary>", text, re.S) if "doc-titre" in s and "<a " in s]
    assert 'projets/snow.html">' in text
