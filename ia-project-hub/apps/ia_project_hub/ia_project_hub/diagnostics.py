"""Server diagnostic: what the workstation or the server has, and what it is missing. Changes nothing."""

from __future__ import annotations

import asyncio
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Awaitable, Callable, List, Mapping, Optional

from bnp_shared import sso
from bnp_shared.config import NO_SECRET
from bnp_shared.db import make_engine
from bnp_shared.masking import hide
from ia_project_hub import llm, powerpoint, schema, synchro
from ia_project_hub.settings import Settings
from ia_project_hub.site import SITE

OK, WARN, FAIL = "ok", "warning", "failed"
SQLITE = "sqlite:///"
REACH_SECONDS = 15  # the language model: a token and the list of its models, or the reason why not


def database_file(database_url: str) -> str:
    """The file a SQLite database really reads, resolved from the folder the application was started in."""
    if not database_url.startswith(SQLITE):
        return ""  # a server database: the address may carry a password, and is never printed here
    return str(Path(database_url[len(SQLITE) :]).resolve())


@dataclass(frozen=True)
class Check:
    name: str
    state: str
    detail: str


def run_checks(settings: Settings, site: Path = SITE, model: bool = True) -> List[Check]:
    """model=False (/health/details, read by the Monitoring page in a few seconds): the language model is not called,
    only whether it is switched on and ready to be."""
    signed = sign_in(settings)
    checks = [Check("Environment", OK, settings.env), signed, *discovery(settings, signed)]
    checks.append(
        Check(  # the same line in every application, named after the setting (30/11/2026): the only way to be tech admin
            "TECH_ADMINS",
            OK if settings.tech_admins else (FAIL if settings.is_production else WARN),
            ", ".join(settings.tech_admins) or "none",
        )
    )
    checks.append(
        Check(
            "Secret key",
            FAIL if settings.secret_key == NO_SECRET and settings.is_production else (WARN if settings.secret_key == NO_SECRET else OK),
            "not set" if settings.secret_key == NO_SECRET else "set",
        )
    )
    pages = len(list(site.rglob("*.html"))) if site.is_dir() else 0
    checks.append(
        Check(
            "Pages",
            OK if (site / "index.html").is_file() else FAIL,
            "%d page(s) in %s" % (pages, site) if pages else "site/ is empty: run tools/build.py",
        )
    )
    try:
        engine = make_engine(settings.database_url)
        with engine.connect():
            pass
        engine.dispose()
        where = database_file(settings.database_url)
        checks.append(Check("Database", OK, "reachable%s" % (" - file %s" % where if where else "")))
        checks.append(database_schema(settings))
    except Exception as exc:  # noqa: BLE001  the point of a diagnostic is to report whatever went wrong
        checks.append(Check("Database", FAIL, type(exc).__name__))
    checks.append(language_model(settings, call=model))
    checks.append(requirements_sync(settings))
    if model:  # opening the template takes a moment: ia-project-hub check only, not the Monitoring page
        ready, detail = powerpoint.said()
        checks.append(Check("PowerPoint template", OK if ready else FAIL, detail))
    return checks


def requirements_sync(settings: Settings) -> Check:
    """Whether the requirements can go from one hub to the other (Tech admin > Synchronisation): HUB_SYNC_KEY, its
    length only, never the key. A key too short refuses every export and import, seen before only on that screen."""
    name, length = "Requirements sync", len(settings.sync_key)
    if not length:
        return Check(name, OK, "HUB_SYNC_KEY not set: no export nor import of requirements between two hubs")
    if length < synchro.MIN_KEY:
        return Check(
            name,
            WARN,
            "HUB_SYNC_KEY has %d characters, %d at least are needed: nothing is exported nor "
            "imported (ia-project-hub new-secret gives one)" % (length, synchro.MIN_KEY),
        )
    return Check(name, OK, "HUB_SYNC_KEY set (%d characters): the same key on the other hub" % length)


def database_schema(settings: Settings) -> Check:
    """Where the database stands against this version: up to date, behind (init-db not run), or ahead (a later version
    migrated it: this one started without migrating, 30/10/2026)."""
    found, mine = schema.current(settings.database_url), schema.known()
    later = [x for x in found if x not in mine]
    if later:
        return Check(
            "Database schema",
            WARN,
            "at %s, migrated by a later version (this one knows up to %s): left as it is, nothing dropped" % (", ".join(later), mine[0]),
        )
    if found != mine[:1]:
        return Check("Database schema", WARN, "at %s, this version at %s: run init-db" % (", ".join(found) or "nothing", mine[0]))
    return Check("Database schema", OK, "at %s" % mine[0])


def sign_in(settings: Settings) -> Check:
    """Nobody identified (AUTH_MODE=choose), or the SSO of the bank: does it answer, and the address to register with
    it. View as is normal outside production, the SSO compulsory in production (Bruno, 01/12/2026: « en dev, on peut
    avoir AUTH_MODE en choose ou en SSO ; à partir de la prod, c'est du SSO obligatoire »)."""
    if settings.auth_mode != "sso":
        if settings.is_production:
            return Check("Sign-in", FAIL, "nobody identified (AUTH_MODE=choose): the SSO is compulsory in production")
        return Check("Sign-in", OK, "View as (AUTH_MODE=choose): no SSO, allowed outside production")
    status, detail = sso.diagnose(settings)
    state = {sso.OK: OK, sso.WARNING: WARN}.get(status, FAIL)
    return Check("Sign-in", state, "SSO: %s" % detail)


def discovery(settings: Settings, signed: Check) -> List[Check]:
    """The address sso_cib reads the endpoints and keys of the identity provider from: the first thing to compare with
    what the team of the SSO gives when the sign-in fails. Same state as the sign-in line."""
    if settings.auth_mode != "sso":
        return []
    return [Check("SSO discovery", signed.state, "sso_cib reads %s" % hide(sso.discovery_url(settings)))]


def language_model(
    settings: Settings,
    environ: Optional[Mapping[str, str]] = None,
    library: Optional[str] = None,
    reach: Optional[Callable[[], Awaitable[List[str]]]] = None,
    call: bool = True,
) -> Check:
    """Whether the check of a new requirement can ask the model of the bank: switched on, cto-office installed, its
    settings present (names only), and the service answering with its models (a token is asked for on the way).

    call=False (/health/details, read by the Monitoring page, 30/10/2026, Bruno: « il faudrait voir dans le monitoring
    si llm enabled »): all but the service, which is not called; switched on with the stand-in or a setting missing is
    then said, not only « on »."""
    name = "Language model"
    if not settings.llm_enabled:
        return Check(name, OK, "LLM_ENABLED off: no check of a new requirement against the others")
    found = library or llm.library()
    if found == llm.ABSENT:
        return Check(name, FAIL, "LLM_ENABLED is on but cto-office is not installed")
    if found == llm.STANDIN:
        return Check(name, WARN, "stand-in of the development machine: the model is never called")
    env: Mapping[str, Any] = os.environ if environ is None else environ
    missing = llm.missing_variables(env)
    if missing:
        return Check(name, FAIL, "cto-office %s, settings missing: %s" % (llm.version(), ", ".join(missing)))
    absent = llm.missing_files(env)
    if absent:
        return Check(name, FAIL, "cto-office %s, no file at the path of: %s" % (llm.version(), ", ".join(absent)))
    if not call:
        return Check(name, OK, "LLM_ENABLED on, cto-office %s, settings present, not called here" % llm.version())
    try:
        models = asyncio.run(asyncio.wait_for((reach or llm.available_models)(), REACH_SECONDS))
    except Exception as exc:  # noqa: BLE001  token, proxy, certificate or service: the diagnostic reports, it never stops
        return Check(name, FAIL, "cto-office %s, the service did not answer: %s" % (llm.version(), type(exc).__name__))
    chosen = str(env.get(llm.MODEL, "")).strip()
    return Check(
        name,
        OK if chosen in models else WARN,
        "cto-office %s, %d model(s) offered, %s %s"
        % (llm.version(), len(models), llm.MODEL, "among them" if chosen in models else "not among them"),
    )


def render(checks: List[Check], as_json: bool = False) -> str:
    if as_json:
        return json.dumps([{"name": c.name, "state": c.state, "detail": c.detail} for c in checks], indent=2)
    width = max(len(c.name) for c in checks)
    return "\n".join("%-*s  %-8s  %s" % (width, c.name, c.state.upper(), c.detail) for c in checks)


def exit_code(checks: List[Check]) -> int:
    return 1 if any(c.state == FAIL for c in checks) else 0
