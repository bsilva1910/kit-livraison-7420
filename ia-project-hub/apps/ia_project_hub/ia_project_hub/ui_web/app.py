"""Web application: the pages written by tools/build.py, the same for everybody, and the screens that change the
requirements of a project, and the addresses of the deliverables (Settings tab, kept in the database since 16/10/2026).
A new requirement can be challenged by the language model of the bank in the light of the specifications and the other
requirements of its project (llm.py, 19-20/10/2026): already there, in conflict, or to complete.

Everybody sees every page; who changes what is in access.py (20/10/2026): a PO the requirements of their projects, a
tech admin the access rights (Tech admin menu) and the links of the projects (Settings tab), a reader nothing. A tech
admin switches to another role in the account menu (cookie <app>_role) and acts with it. With the SSO of the bank
(AUTH_MODE=sso, as GovCo: bnp_shared.sso and sso_cib) a page opened by nobody goes to the identity provider and comes
back to the address registered with it (OIDC_REDIRECT_URI, /sso/callback by default: settings.callback_path); the
person it vouches for has the rights declared for them, a reader's otherwise, for as long as a session lasts
(SESSION_HOURS). Without it (AUTH_MODE=choose, the workstation and the development server of the bank) View as picks a
person declared, the first tech admin by default. Style sheets, scripts, logos, /health and the language never ask
for a sign-in.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import hmac
import html
import json
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, AsyncIterator, Awaitable, Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple
from urllib.parse import quote, urlencode

import bnp_ui
import bnp_ui.env
from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.datastructures import UploadFile as StarletteUpload
from starlette.middleware.gzip import GZipMiddleware

from bnp_shared import acces, droits, logs, monitoring, sso, survey, usage
from bnp_shared.auth import AuthenticationError, login_from_session, session_value
from bnp_shared.db import make_engine, make_session_factory
from bnp_shared.diagnostics import Check as SharedCheck
from bnp_shared.monitoring import Remote
from ia_project_hub import (
    access,
    adresses,
    agent,
    attendues,
    avatars,
    avent,
    avis,
    bonhomme,
    branding,
    diagnostics,
    droits_apps,
    droits_hub,
    espace,
    exigences,
    flotte,
    idees,
    incidents,
    incidents_suivi,
    jetons,
    langue,
    llm,
    machine,
    meteo_heures,
    modifications,
    pages,
    passerelle,
    planning,
    portail,
    powerpoint,
    refus,
    releases,
    saison,
    sapin,
    sondage,
    statuts,
    synchro,
    tableau_de_bord,
    visites,
    vitrine,
    voeux,
)
from ia_project_hub import site as site_files
from ia_project_hub.access import AdminError, User
from ia_project_hub.corps import BodyLimit
from ia_project_hub.models import Feedback, Incident, Release, ReleaseEvent
from ia_project_hub.pages import SETTINGS_PAGE, Site, contacted, fill, marked, online, snow_preview, snowed
from ia_project_hub.settings import Settings, load_settings
from ia_project_hub.site import SITE, page_file
from ia_project_hub.ui_web import (
    avent_jeux,
    console,
    demandes,
    droits_apps_page,
    espace_routes,
    idees_page,
    pages_portail,
    passerelle_page,
    personnage,
    tableau_de_bord_page,
    tournee_web,
)

APP_VERSION = bnp_ui.app_version(__file__)  # pyproject.toml: the delivery number since 12/10/2026
LOG = logging.getLogger("ia_project_hub.web")
HERE = Path(__file__).resolve().parent
# The templates of the hub, then the macros of the kit UI ({% import "bnp_ui/kit.html" as kit %}, kit 0.8.0).
TEMPLATES = Environment(loader=FileSystemLoader([str(HERE / "templates"), bnp_ui.templates_dir()]), autoescape=select_autoescape(["html"]))
TEMPLATES.globals.update(
    t=langue.t,
    tn=langue.tn,
    nom_de=langue.name,
    langues=langue.LANGUES,
    probleme=lambda lang, problem: flotte.said(problem, lambda x: langue.t(lang, x)),
    sans_reglages=flotte.why_no_settings,
    ennuis=lambda lang, line: flotte.troubles(line, lambda x: langue.t(lang, x)),
    etat_lu=lambda lang, status: flotte.state(status, lambda x: langue.t(lang, x)),
    mal_place=flotte.misplaced,
    # une version en service lue au monitoring, en ligne de la page Monitoring : son badge ouvre ce qui ne va pas
    lu=lambda remote, env, project: flotte.line(remote, flotte.Target(project, env, remote.name, remote.url)),
)
TEMPLATES.filters["mise_en_forme"] = lambda text: Markup(exigences.mise_en_forme(text))  # noqa: S704  it escapes first
# Written by build.py, read at every request, with the changes of the requirements: never kept by a shared cache.
NO_CACHE = {"Cache-Control": "no-cache, private"}
COUNTS_SECONDS = 30  # the counters of the Tech admin menu, kept that long (07/12/2026)
# The list of requirements of a project, drawn by build.py between these marks: redrawn here with the changes.
REQUIREMENTS = re.compile(r"<!--hub:exigences:([\w-]+)-->.*?<!--/hub:exigences-->", re.S)
NEVER_SERVED = (
    "01-transcript-vers-proto.md.gz",
    "02-proto-vers-implementation.md.gz",  # read by the agent (agent.py)
    "pages-projets.json",
    "exigences.json",
    "contexte-ia.json",
    "planning.json",
    "portail.json",  # read by the CTO Office Portal (vitrine.py)
)
# The page of a workshop transcript: not online (Bruno, 26/10/2026), like the links to it
TRANSCRIPT_PAGE = re.compile(r"(^|/)[\w-]+-transcript-[\w-]+\.html$")
# The end of the cards of the home page (build.py): the projects in framing go just before
HOME_CARDS = "</div><!--/hub:projets-->"
RELEASE_PAGE = re.compile(r"(^|/)[\w-]+-release\.html$")
# A way back from the SSO that fails (an expired round trip, as GovCo saw on 15/10/2026) starts the sign-in again by
# itself, once: this cookie, set on the way out, says it was tried; a second failure shows why.
RETRY_SECONDS = sso.FLOW_SECONDS


# The screenshot a PO gives as proof of a validation (Bruno, 30/10/2026): an image, recognised by its first bytes
PROOF_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}
PROOF_MAGIC = ((".png", b"\x89PNG\r\n\x1a\n"), (".jpg", b"\xff\xd8\xff"), (".webp", b"RIFF"), (".gif", b"GIF8"))
PROOF_MAX = 5 * 1024 * 1024

# Saved at once with the test case the model proposed (workshop of 21/10/2026, 00:33:15: « si tu veux le modifier après »)
WITH_EXPECTED = "L'IA n'a rien à redire : l'exigence est enregistrée avec le résultat attendu qu'elle propose, à relire."


def create_app(
    settings: Optional[Settings] = None,
    site: Path = SITE,
    llm_call: Optional[llm.Caller] = None,
    monitor: flotte.Reader = monitoring.read_remote,
    logs_reader: flotte.LogsReader = monitoring.read_logs,
    access_reader: Optional[vitrine.AccessReader] = None,
    state_reader: Optional[vitrine.StateReader] = None,
    advent_day: Optional[Callable[[], date]] = None,
    gateway: Optional[passerelle.Gateway] = None,
    rights_caller: Optional[droits_apps.Caller] = None,
) -> FastAPI:
    """llm_call: what answers in place of the language model of the bank (the tests); monitor: what reads the
    /health/details of an application, logs_reader: its /health/logs, access_reader: its /health/acces, state_reader:
    its /health/info for the weather of the portal (the tests);
    advent_day: the day of the advent calendar (the tests); gateway: the gateway of the language model, its list and
    its call of one model (the tests: given, it is read even without the real cto-office); rights_caller: what asks an
    application its rights (bnp_shared.droits.call, the tests)."""
    settings = settings or load_settings()
    logs.setup(settings)
    LOG.info(
        "Application started: environment %s, sign-in %s, pages %s, journal %s",
        settings.env,
        settings.auth_mode,
        site,
        logs.file_of(settings),
    )

    monitor = flotte.checked(monitor)  # whatever an application answers, the pages read a sane report

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        """While the application runs, with the releases on: a-livrer.json read every SWEEP_SECONDS (sweeping)."""
        task = asyncio.create_task(sweeping()) if settings.release_enabled else None
        watch = asyncio.create_task(watching())  # the server read every five minutes (the weather page, 01/12/2026)
        try:
            yield
        finally:
            for running in (task, watch):
                if running is not None:
                    running.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await running

    app = FastAPI(title="IA Project Hub", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    # Compressed answers (audit of 26/11/2026): the Requirements tab of TPRM weighs 778 KB, 67 KB compressed; level 6,
    # nearly as small as 9 and several times faster for a page of a megabyte. Zips and images are left as they are.
    app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=6)
    app.state.settings = settings
    app.state.session_factory = make_session_factory(make_engine(settings.database_url))

    def may_send(request: Request) -> bool:
        """Whether a heavy body is read at all (corps.py): a tech admin, or the token of one; the route says the rest."""
        try:
            if request.url.path.endswith("/api/releases/dev"):
                return by_token(request)[0].is_tech_admin
            return who(request).is_tech_admin
        except access.SignInNeeded, access.AccessDenied, LookupError, PermissionError:
            return False

    app.add_middleware(BodyLimit, may_send=may_send)
    base = settings.root_path
    # where the portal runs, from ENVIRONMENT: tab title and icon, band and badge (kit 0.12.0, Bruno 26/10/2026)
    env_mark = bnp_ui.env.mark("app", settings.env)

    def seasoned(text: str, base: str, fresh: bool = False) -> str:
        """pages.seasoned, which names the hub itself too except online."""
        return pages.seasoned(text, base, fresh, settings.online_links is None)

    def session() -> Session:
        s: Session = app.state.session_factory()
        return s

    def published(db: Session) -> None:
        """a-livrer.json written again in the folder of the releases, after each change Jenkins must know about."""
        try:
            releases.publish(db, settings, datetime.now())
            db.commit()  # what the job wrote back in it, kept in the audit (29/10/2026)
        except OSError as exc:
            LOG.warning("a-livrer.json not written: %s", exc)

    def sweep() -> bool:
        """What the job wrote in a-livrer.json, read without waiting for a Release page (Bruno, 30/10/2026: « il
        faudrait lire rapidement que c'est livré, et que le fichier à livrer soit vide pour que le job n'ait rien à
        faire ») : the delivery kept, historique.json up to date, a-livrer.json written again (empty when nothing is
        left). True when it was written again."""
        try:
            with session() as db:
                if releases.harvest(db, settings, datetime.now()):
                    published(db)
                    return True
        except (OSError, SQLAlchemyError) as exc:
            LOG.warning("a-livrer.json not read: %s", exc)
        return False

    async def sweeping() -> None:
        while True:
            await asyncio.sleep(releases.SWEEP_SECONDS)
            await asyncio.to_thread(sweep)

    app.state.sweep_releases = sweep
    processor = machine.Processor()
    bases: Dict[str, Dict[str, Any]] = {}  # project -> its database, as its details said it last; kept when it does not answer

    def read_machine() -> bool:
        """One reading of the server of the hub and of every database, written (machine.py). True when written."""
        try:
            with session() as db:
                machine.keep(db, machine.take(machine.merged(bases.values()), settings.data_dir, processor, datetime.now()))
            return True
        except (OSError, SQLAlchemyError) as exc:
            LOG.warning("Server not read: %s", exc)
            return False

    uses: Dict[str, object] = {}  # project -> the « usage » of its details, kept like its base (door 21)
    models_on: Dict[str, bool] = {}  # project -> its language model answers, as its details said it last (outils_ia.py)
    healths: Dict[str, vitrine.Health] = {}  # project -> what its details said last, replaced entry by entry
    models_used: Dict[str, Mapping[str, object]] = {}  # project -> {"models": ...} of its details (passerelle.used)

    def read_links(apps: Sequence[Mapping[str, object]], found: Site, addresses: Mapping[str, Mapping[str, str]]) -> Dict[str, str]:
        """The address at which the weather reads each application of the portal: its card (Prod link) on the hub of
        production and online; elsewhere its link in the environment of the hub (07/12/2026, Bruno: « le portail de dev
        montre le dev »), the address of the workstation for the dev; none set: not read."""
        if settings.own_env == "prod" or settings.online_links is not None:
            return {str(a["cle"]): str(a["url"]) for a in apps}
        out = {}
        for one in apps:
            key = str(one["cle"])
            url = flotte.address(found, addresses, found.deployed(key), settings.own_env, bool(found.implementation(key)))
            if url:
                out[key] = url
        return out

    def read_healths() -> None:
        """The details of each application of the portal, for the rules of its weather (vitrine.judged): its errors of
        the last 24 hours, its connectors, its sources. In the background, with the monitoring token of the server; the
        hub reads its own journal."""
        try:
            with session() as db:
                addresses = adresses.read(db)
        except SQLAlchemyError as exc:
            LOG.warning("Weather not read: %s", exc)
            return
        found = Site.read(site)
        listed = site_files.decoded(site / "portail.json", {}) or {}
        shown = vitrine.shown(listed, found.projects, found.deployed, addresses, settings.online_links)
        now = datetime.now()
        named = {str(a["cle"]): str(a.get("nom") or a["cle"]) for a in shown}

        def weigh(key: str, report: Mapping[str, object]) -> None:
            base_found = machine.base_of(report.get("database"), named.get(key, "IA Hub"))
            if base_found is not None:
                bases[key] = base_found
            if report.get("usage") is not None:
                uses[key] = report["usage"]

        for gone in [key for key in bases if key != "hub" and key not in named]:
            del bases[gone]
        weigh("hub", {"database": monitoring.database_of(settings), "usage": usage.report(settings)})
        own = monitoring.models_of(settings)  # the model of the hub itself, as its own details say it
        if own is not None:
            models_used["hub"] = {"models": own}
        else:
            models_used.pop("hub", None)
        for gone in [key for key in models_used if key != "hub" and key not in named]:
            del models_used[gone]
        healths["hub"] = vitrine.health_of(monitoring.errors_of(settings, now), now)
        others = [(k, u) for k, u in read_links(shown, found, addresses).items() if k != "hub"] if settings.monitoring_token else []
        if not others:
            models_down()
            return
        with ThreadPoolExecutor(max_workers=min(16, len(others))) as pool:
            remotes = list(pool.map(lambda x: monitor(x[0], x[1], settings.monitoring_token), others))
        for (key, _), remote in zip(others, remotes, strict=True):
            if remote.report and remote.detailed:
                healths[key] = vitrine.health_of(remote.report, now)
                models_on[key] = flotte.model_of(remote.report)[0] == "ok"
                if "models" in remote.report:
                    models_used[key] = {"models": remote.report["models"]}
                else:
                    models_used.pop(key, None)
                weigh(key, remote.report)
            else:
                healths.pop(key, None)
        models_down()

    def models_down() -> None:
        """The models each application uses that the last reading of the gateway confirms down (07/12/2026), on its
        health: the reading of five minutes ago at most (read_gateway comes after read_healths)."""
        down = passerelle.down_by_app(app.state.gateway_reading, passerelle.used(models_used))  # used() reads a copy
        for key, health in list(healths.items()):
            if health.models_down != down.get(key, ()):
                healths[key] = replace(health, models_down=down.get(key, ()))

    app.state.read_healths = read_healths

    app.state.refusals_unread = {}  # « GovCo (prod) » -> why its logs were not read, said under the refusals

    def read_refusals() -> None:
        """The comings without rights written in the journal of each application (refus.py), read at its /health/logs
        with the monitoring token, every five minutes in the background (dashboard of the tech admin, 07/12/2026). The
        journal of the hub is not read; online: nothing. Without the token every application is said not read, never
        « no refusal » (review of 07/12/2026); an error here never stops the other background reads."""
        if settings.online_links is not None:
            return
        try:
            refusals_read()
        except Exception:  # remote data: a journal read wrong must not end the loop of watching
            LOG.exception("Refusals not read")

    def refusals_read() -> None:
        try:
            with session() as db:
                addresses = adresses.monitored(db)
        except SQLAlchemyError as exc:
            LOG.warning("Refusals not read: %s", exc)
            return
        found = [x for x in flotte.targets(Site.read(site), addresses, (), settings.own_env) if x.project and x.project != "hub"]
        if not found or not settings.monitoring_token:
            app.state.refusals_unread = {"%s (%s)" % (x.name, x.env): "MONITORING_TOKEN" for x in found}
            return
        with ThreadPoolExecutor(max_workers=min(16, len(found))) as pool:
            reads = list(pool.map(lambda x: logs_reader(x.url, settings.monitoring_token), found))
        read: List[refus.Refusal] = []
        unread: Dict[str, str] = {}
        for target, logs_read in zip(found, reads, strict=True):
            if logs_read.problem or logs_read.running is False:
                unread["%s (%s)" % (target.name, target.env)] = logs_read.problem or "did not start"
            else:
                read.extend(refus.parsed(target.project, target.env, logs_read.journal))
        app.state.refusals_unread = unread
        try:
            with session() as db:
                added = refus.record(db, read)
                refus.purge(db, datetime.now())
                db.commit()
            if added:
                LOG.info("Refusals: %d coming(s) without rights read in the journals", added)
        except SQLAlchemyError as exc:
            LOG.warning("Refusals not kept: %s", exc)

    app.state.read_refusals = read_refusals
    app.state.rights_holders = {}  # who holds a role in each application, read in the background (droits partagés)

    def read_rights_holders() -> None:
        """Who holds a role in each application of the environment of the hub, every five minutes (a request to check
        closes once a role is held, the tile of the dashboard counts the others). Online or without the token: nothing;
        an error here never stops the other background reads."""
        if settings.online_links is not None or not settings.monitoring_token:
            return
        try:
            apps = app.state.rights_apps()
            app.state.rights_holders = droits_apps.holders_of(apps, rights_caller or droits.call, settings.monitoring_token)
        except Exception:  # remote data: an answer read wrong must not end the loop of watching
            LOG.exception("Rights of the applications not read")

    app.state.read_rights_holders = read_rights_holders

    def follow_incidents() -> None:
        """What closes by itself (incidents_suivi.py, 07/12/2026): resolved a week ago, closed. Online: nothing. An error
        here never stops the other background reads."""
        if settings.online_links is not None:
            return
        try:
            with session() as db:
                closed = incidents_suivi.close_old(db, datetime.now())
                db.commit()
            if closed:
                LOG.info("Incidents: %d closed a week after their resolution", closed)
        except Exception:  # never the end of the loop of watching
            LOG.exception("Incidents not followed")

    app.state.follow_incidents = follow_incidents

    def propose_incidents() -> None:
        """The proposals of the hub (incidents_suivi.propose, 07/12/2026): errors and slowness of production, after the
        weather samples were read (an access refused is never one). Online: nothing. An error here never stops the loop of watching."""
        if settings.online_links is not None:
            return
        try:
            with session() as db:
                names = {"hub": "IA Project Hub", **Site.read(site).projects}
                made = incidents_suivi.propose(db, datetime.now(), names)
                db.commit()
            if made:
                LOG.info("Incidents: %d proposal(s) made", made)
        except Exception:  # never the end of the loop of watching
            LOG.exception("Proposals not made")

    app.state.propose_incidents = propose_incidents

    def sample_weather() -> None:
        """The weather of each application in production now, kept for the hours of the dashboard (meteo_heures.py,
        07/12/2026): the same rules as the weather page, read like it (the states of a minute ago at most). An error
        here never stops the other background reads."""
        try:
            weather_sampled()
        except Exception:  # remote data: a reading wrong must not end the loop of watching
            LOG.exception("Weather of the hour not taken")

    def weather_sampled() -> None:
        now = datetime.now()
        try:
            with session() as db:
                addresses = adresses.read(db)
                opened = incidents.under_way(db, technical_only=True)
        except SQLAlchemyError as exc:
            LOG.warning("Weather of the hour not read: %s", exc)
            return
        found = Site.read(site)
        listed = site_files.decoded(site / "portail.json", {}) or {}
        apps = vitrine.shown(listed, found.projects, found.deployed, addresses, settings.online_links)
        if not apps:
            return
        readings = states.of(read_links(apps, found, addresses))
        vitrine.weather(apps, readings, opened, [], now, healths)
        taken = {}
        for one in apps:
            key, weather = str(one["cle"]), one["meteo"]
            health = healths.get(key)
            taken[key] = (str(weather["etat"]), weather["ms"], health.errors if health is not None else None)  # type: ignore[index]
        try:
            with session() as db:
                meteo_heures.take(db, taken, now)
                meteo_heures.purge(db, now)
                db.commit()
        except SQLAlchemyError as exc:
            LOG.warning("Weather of the hour not kept: %s", exc)

    app.state.sample_weather = sample_weather
    app.state.gateway_reading = None  # the last passerelle.Reading, for the weather (None: the gateway is not read)

    def gateway_on() -> bool:
        """Whether the hub reads the gateway: its model on, never online, and the real cto-office (a gateway given by
        the tests lifts this last lock only)."""
        if not settings.llm_enabled or settings.online_links is not None:
            return False
        return gateway is not None or llm.library() not in (llm.ABSENT, llm.STANDIN)

    async def read_gateway() -> Optional[passerelle.Reading]:
        """One reading of the gateway of the language model (passerelle.py) and its incidents, after read_healths:
        the models used are those the details of the applications said. None when the gateway is not read. The weather
        of the applications follows at once (models_down): an outage shows at the reading that confirms it."""
        if not gateway_on():
            return None
        now = datetime.now()
        using = passerelle.used(models_used)
        reading: Optional[passerelle.Reading] = None
        try:
            with session() as db:
                reading = await passerelle.read(db, using, now, gateway or passerelle.DEFAULT, app.state.gateway_reading)
                await asyncio.to_thread(passerelle.incidents_of, db, reading, using, now)
        except Exception as exc:  # noqa: BLE001 - whatever happens, the watching goes on (the server, the weather)
            LOG.warning("Gateway of the language model not read (%s)", type(exc).__name__)
            reading = None  # nothing known: a confirmed outage is not shown for ever while the readings keep failing
        app.state.gateway_reading = reading
        models_down()
        return reading

    app.state.read_gateway = read_gateway

    async def watching() -> None:
        await asyncio.sleep(machine.FIRST)
        while True:
            await asyncio.to_thread(read_healths)  # first: the databases of the reading of the server come from it
            await read_gateway()  # the models the applications said they use (07/12/2026)
            await asyncio.to_thread(read_refusals)  # the comings without rights, for the dashboard (07/12/2026)
            await asyncio.to_thread(read_rights_holders)  # who holds a role: the requests to check close (07/12/2026)
            await asyncio.to_thread(sample_weather)  # the weather of the hour, for the dashboard (07/12/2026)
            await asyncio.to_thread(follow_incidents)  # the incidents that close by themselves (07/12/2026)
            await asyncio.to_thread(propose_incidents)  # the proposals of the hub, after refusals and weather (07/12/2026)
            await asyncio.to_thread(read_machine)
            await asyncio.sleep(machine.EVERY)

    app.state.read_machine = read_machine

    try:  # a project given its implementation after its prototype was deployed: its links follow (28/10/2026)
        with session() as db:
            pairs = [((d or {}).get("prototype"), (d or {}).get("implementation")) for d in Site.read(site).depots.values()]
            if adresses.to_implementation(db, {p: i for p, i in pairs if p and i}):
                db.commit()
    except SQLAlchemyError as exc:
        LOG.warning("Links not moved to the implementations: %s", exc)

    if settings.release_enabled:  # the zips of before 26/10/2026 to their project's folder, a-livrer.json up to date
        try:
            with session() as db:
                moved = releases.tidy(db, settings)
                if moved:
                    LOG.info("Releases: %d zip(s) moved to the folder of their project", moved)
                published(db)
        except (OSError, SQLAlchemyError) as exc:
            LOG.warning("Releases not tidied: %s", exc)

    role_cookie = settings.app + "_role"

    def signed(request: Request) -> User:
        """The person looking, with the rights declared for them, before any switch of role: the one the SSO vouched
        for (with the SSO, nobody signed in is sent to it: SignInNeeded), or the one picked with View as, otherwise
        the first UID of TECH_ADMINS, otherwise anybody, a reader (no fictive tech admin since 30/11/2026)."""
        if getattr(request.state, "signed", None) is not None:
            return request.state.signed
        with session() as db:
            if settings.auth_mode == "sso":
                identity = sso.identity_of(settings, request.cookies.get(sso.identity_cookie(settings)))
                if identity is None:
                    raise access.SignInNeeded()
                user = access.signed_in(identity)
            else:
                try:
                    login = login_from_session(settings, request.cookies.get(settings.session_cookie))
                except AuthenticationError:
                    login = ""  # nobody chosen yet, or the choice expired
                request.state.people = access.people(db, settings.tech_admins)  # the list of View as, read once (menu)
                known = {u.login: u for u in request.state.people}
                found = known.get(login) if login else None
                if found is None:
                    found = access.first_tech_admin(db, settings.tech_admins)
                    if found is not None:
                        request.state.new_session = session_value(settings, found.login)
                user = found or access.person()
            user = access.with_rights(db, user, settings.tech_admins)
        request.state.signed = user
        return user

    def who(request: Request) -> User:
        """The person looking, with the role they act with: a tech admin may have switched to PO or to reader."""
        user = signed(request)
        return access.acting(user, request.cookies.get(role_cookie, ""), Site.read(site).projects)

    def retry_cookie() -> str:
        return sso.flow_cookie(settings).replace("_flow", "_retry")

    def over_https(request: Request) -> bool:
        """The address registered at the SSO counts too: behind the proxy of the bank, the container sees http."""
        return request.url.scheme == "https" or settings.callback_url.startswith("https://")

    def keep(request: Request, response: Response, name: str, value: str, seconds: int) -> None:
        """The cookies of the sign-in: never read by a script, never sent cross-site, Secure over HTTPS."""
        response.set_cookie(name, value, max_age=seconds, httponly=True, samesite="lax", secure=over_https(request))

    def csrf(user: User) -> str:
        return hmac.new(settings.secret_key.encode(), ("csrf:" + user.login).encode(), hashlib.sha256).hexdigest()[:32]

    def language(request: Request) -> str:
        return langue.of(request.cookies.get(langue.COOKIE))

    def menu(request: Request, user: User) -> str:
        lang = language(request)
        projects = Site.read(site).projects  # once for the page, never once per person of the list (audit of 26/11/2026)
        choices = []
        if settings.view_as:
            people = getattr(request.state, "people", None)
            if people is None:
                with session() as db:
                    people = access.people(db, settings.tech_admins)
            choices = [(u.login, "%s - %s" % (langue.name(u, lang), role_label(u, lang, projects))) for u in people]
        return TEMPLATES.get_template("menu_compte.html").render(
            user=user,
            base=base,
            contact=settings.contact_mail,
            sso_label=settings.sso_label,
            langue=lang,
            retour=base + request.url.path,
            ui_version=bnp_ui.__version__,
            app_version=APP_VERSION,
            csrf=csrf(user),
            role=role_label(user, lang, projects),
            choix=choices,
            roles=access.ROLE_LABELS,
            env_mark=env_mark,
            a_valider=any(user.may_edit(k) for k in projects),
            personnage=characters.badge(request, user),  # door 9 of the advent calendar: the head instead of the initials
            a_repondre=requests_of.to_answer(user),
            aide=settings.online_links is None
            and any(user.may_edit(k) for k in projects)
            and espace.opened(espace.HELP, (advent_day or date.today)(), user.is_tech_admin),
        )

    def role_label(user: User, lang: str, projects: Optional[Mapping[str, str]] = None) -> str:
        """« PO : TPRM, GovCo », « Lecteur », « Tech admin »."""
        label = langue.t(lang, access.ROLE_LABELS[user.role])
        if user.role == access.PO and not user.switched:
            projects = Site.read(site).projects if projects is None else projects
            label += langue.t(lang, " : ") + ", ".join(projects.get(k, k) for k in projects if k in user.po_projects)
        return label

    menu_counts: Dict[str, Any] = {}

    def admin_counts() -> Dict[str, Tuple[int, str]]:
        """The counters of the Tech admin menu (07/12/2026): open incidents, releases waiting, requests to accept, for
        the tech admin only. Kept COUNTS_SECONDS for every page of the menu: one reading, not three on each page."""
        now = time.monotonic()
        if menu_counts and now - menu_counts["at"] < COUNTS_SECONDS:
            return dict(menu_counts["found"])
        with session() as db:
            opened = select(func.count()).select_from(Incident).where(Incident.state.in_(incidents.OPEN)).scalar_subquery()
            proposed = select(func.count()).select_from(Incident).where(Incident.state == "propose").scalar_subquery()
            asked = select(func.count()).select_from(agent.NewProject).where(agent.NewProject.state == agent.REQUEST).scalar_subquery()
            open_count, proposed_count, asked_count = db.execute(select(opened, proposed, asked)).one()
            incident_count = (int(open_count), "danger") if open_count else (int(proposed_count or 0), "info")
            found = {"/admin/incidents": incident_count, console.PLANNING: (int(asked_count or 0), "info")}
            if settings.release_enabled:
                found["/admin/releases"] = (len(releases.waiting(db)), "warning")
        menu_counts.update(at=now, found=found)
        return dict(found)

    def console_families() -> List[console.Family]:
        """The families of the console of the tech admin (07/12/2026), for the side menu and the header."""
        offline = settings.online_links is None
        return console.families(offline, settings.release_enabled, (advent_day or date.today)().month in (11, 12), passerelle.PATH)

    def admin_entry(lang: str, user: User, active: str = "") -> str:
        """The Tech admin entry of the header, for a tech admin only (and not while they act with another role): the
        dashboard, then one link per family of the console (07/12/2026, Bruno: « le menu est illisible, interminable »),
        with their counters; the screens themselves are in the side menu of the console (console.nav)."""
        if not user.is_tech_admin:
            return ""
        counts = admin_counts() if settings.online_links is None else {}
        return console.entry(console_families(), active, counts, base, lambda x: langue.t(lang, x))

    def models_entry(lang: str, user: User, active: str = "") -> str:
        """The page « Modèles IA » in the header, for every person signed in (07/12/2026); never online: no gateway.
        The tech admin finds it in the Exploitation family of their menu instead."""
        if settings.online_links is not None or user.is_tech_admin:
            return ""
        path = passerelle.PATH
        return '<a href="%s%s"%s>%s</a>' % (base, path, ' aria-current="page"' if path == active else "", langue.t(lang, "Modèles IA"))

    def hub_entries(lang: str, user: User, active: str = "", portal: bool = True) -> str:
        """The entries the application adds to the menu of the hub: the CTO Office Portal, the advent calendar in
        December (Bruno, 01/12/2026: « rajouter portail et calendrier de l'Avent dans le menu de l'IA Hub »), then the
        Tech admin menu. portal false: no Portal, the calendar before its first door (the portal is its gift)."""
        entries = [("/portal", "Portail")] if portal else []
        today = (advent_day or date.today)()
        calendar = avent.on_portal(today)
        if calendar and not sapin.shown(today):
            entries.append(("/adventcalendar", "Calendrier de l'avent"))
        links = "".join(
            '<a href="%s%s"%s>%s</a>' % (base, path, ' aria-current="page"' if path == active else "", langue.t(lang, label))
            for path, label in entries
        )
        if calendar and sapin.shown(today):
            # the tree of the 5th door on a page of its own, under the calendar (Bruno, 07/12/2026: « il serait mieux
            # sur une page dédiée et le rajouter au menu en haut du calendrier »)
            pages = [("/adventcalendar", "Les portes"), (sapin.PAGE, "Le sapin")]
            links += '<details><summary%s>%s</summary><div class="appbar-menu" role="menu">%s</div></details>' % (
                ' class="active"' if active in {path for path, _ in pages} else "",
                langue.t(lang, "Calendrier de l'avent"),
                "".join(
                    '<a href="%s%s"%s>%s</a>' % (base, path, ' class="active"' if path == active else "", langue.t(lang, label))
                    for path, label in pages
                ),
            )
        return links + models_entry(lang, user, active) + admin_entry(lang, user, active)

    def with_agent(text: str, user: User, lang: str) -> str:
        """The shortcut of the little man (Ctrl+Shift+B) in the page, for hub.js: only with the model of the bank,
        never online (agent.available); without it, why he does not come (data-agent-off), said by the shortcut. And
        the tech admin tries the snow on demand before its day (pages.snow_preview)."""
        return agent_marked(snow_preview(text, user.may_switch), user, lang)

    def agent_marked(text: str, user: User, lang: str) -> str:
        if agent.available(settings, llm_call):
            return text.replace("<body", '<body data-agent="%s/agent" data-agent-csrf="%s"' % (base, csrf(user)), 1)
        why = agent.unavailable(settings, llm_call, user.is_tech_admin)
        if not why:
            return text
        return text.replace("<body", '<body data-agent-off="%s"' % exigences.e(langue.t(lang, why)), 1)

    def screen(
        request: Request, user: User, title: str, template: str, status: int = 200, fresh: bool = False, **values: object
    ) -> HTMLResponse:
        lang = language(request)
        body = TEMPLATES.get_template(template).render(user=user, base=base, csrf=csrf(user), langue=lang, **values)
        active = {
            "acces.html": "/admin/acces",
            "droits_apps.html": "/admin/acces",
            "monitoring.html": "/monitoring.html",
            "logs.html": "/admin/logs",
            "logs_reglages.html": "/admin/logs",
            "incidents.html": "/admin/incidents",
            "tableau_de_bord.html": "/admin",
            "releases.html": "/admin/releases",
            "synchro.html": "/admin/synchro",
            "planning.html": "/admin/planning",
            "planning_projet.html": "/admin/planning",
            "saison.html": "/admin/saison",
            "jetons.html": "/admin/jetons",
            "avis_mois.html": "/admin/avis",
            "avent_vrai_faux.html": "/adventcalendar",
            "ia_admin.html": "/admin/ia",
            "demandes_bonhomme.html": "/admin/demandes",
            "passerelle.html": passerelle.PATH,
        }
        here = active.get(template, "")
        entries = hub_entries(lang, user, here)
        frame = Site.read(langue.folder(site, lang)).frame(base, langue.t(lang, title), body, menu(request, user), entries)
        if user.is_tech_admin and console.lit(here) in console.paths(console_families()):  # the console (07/12/2026)
            counts = admin_counts() if settings.online_links is None else {}
            frame = console.framed(frame, console.nav(console_families(), here, counts, base, lambda x: langue.t(lang, x)))
        return HTMLResponse(
            contacted(marked(seasoned(with_agent(frame, user, lang), base, fresh), env_mark, lang), settings.contact_mail, lang),
            status_code=status,
            headers=NO_CACHE,
        )

    def refusal(request: Request, user: User, status: int, title: str, message: str, *values: object) -> HTMLResponse:
        """A refusal, title and message in French (the English comes from langue.EN_TEXTES), message % values."""
        lang = language(request)
        said_here = langue.t(lang, message) % values if values else langue.t(lang, message)
        return screen(
            request,
            user,
            title,
            "refus.html",
            status=status,
            titre=langue.t(lang, title),
            message=said_here,
            ton="warning" if status in (401, 403) else "neutral",
        )

    def said(request: Request, exc: AdminError) -> str:
        return langue.t(language(request), exc.text) % exc.values if exc.values else langue.t(language(request), exc.text)

    def delivery(release: Release) -> int:
        """The delivery a release carries, 0.<n>.0 as from a major version on (releases.delivery_of)."""
        return releases.delivery_of(release, Site.read(site).majors.get(release.depot))

    def in_prod(db: Session, project: str) -> int:
        """The latest delivery of the deployed repository of a project (implementation, else prototype) that went to
        production."""
        return max((delivery(r) for r in releases.in_prod(db, Site.read(site).deployed(project))), default=0)

    def requirements(request: Request, db: Session, project: str, lang: str = "", known: Optional[Tuple[Any, Any]] = None) -> list:
        """The requirements of a project in the language of the page, with the changes made on the portal, their
        history, and those that went to production. known: its changes and history, already read
        (modifications.read_together)."""
        lang = lang or language(request)
        listed = modifications.surveyed(langue.folder(site, lang)).get(project, [])
        changed, versions = known or (modifications.changes(db, project), modifications.history(db, project))
        return modifications.merged(listed, changed, lang, versions, in_prod(db, project))

    def requirements_part(request: Request, db: Session, project: str) -> str:
        lang = language(request)
        listed = requirements(request, db, project)
        user = who(request)
        editing = user.may_edit(project)
        form_id = "valider-%s" % project

        def actions(x: exigences.Exigence) -> str:
            # the card of the requirement, read only, for everybody; from it the PO edits, deletes, validates (Bruno,
            # 30/10/2026)
            tick = (
                portail.tick(x["numero"], form_id, lambda text: langue.t(lang, text))
                if editing and x["etat"] in ("a-valider", "a-revoir")
                else ""
            )
            return '%s<a class="btn btn-secondary btn-sm" href="%s/exigences/%s/%s">%s</a>' % (
                tick,
                base,
                project,
                exigences.e(x["numero"]),
                langue.t(lang, "Ouvrir"),
            )

        export = (
            '<a class="btn btn-secondary" href="%s/exigences/%s/export.md" data-no-busy>%s</a>'
            % (base, project, langue.t(lang, "Exporter les modifications"))
            if modifications.changes(db, project)
            else ""
        )
        add = (
            '<a class="btn" href="%s/exigences/%s/ajouter">%s</a>' % (base, project, langue.t(lang, "Ajouter une exigence"))
            if editing
            else ""
        )
        waiting = sum(1 for x in listed if x["etat"] in ("a-valider", "a-revoir"))
        validate = validation_form(form_id, project, user, lang, "exigences") if editing and waiting else ""
        notice = {
            "ok": "",
            "valide": langue.t(lang, "Exigences validées."),
            "verifiee": langue.t(lang, "L'IA n'a rien à redire : l'exigence est enregistrée."),
            "verifiee-attendu": langue.t(lang, WITH_EXPECTED),
            "rien": langue.t(lang, "Aucune exigence cochée."),
        }.get(request.query_params.get("etat", ""), "")
        tools = '<div class="form-actions exig-outils">%s%s%s</div>' % (validate, export, add) if export or add or validate else ""
        if notice:
            tools = '<div class="alert alert-success">%s</div>' % exigences.e(notice) + tools
        return exigences.rendre(
            listed, project, lambda x: langue.t(lang, x), lambda x, n: langue.tn(lang, x, n), lang == langue.EN, actions, tools
        )

    def counted(lang: str, text: str) -> Tuple[str, str]:
        """A text that counts, singular and plural, still with its %d: filled by hub.js."""
        found = langue.EN_TEXTES.get(text, text) if lang == langue.EN else text
        return (found[0], found[1]) if isinstance(found, tuple) else (found, found)

    def validation_form(form_id: str, project: str, user: User, lang: str, back: str) -> str:
        """The PO validates in one go the requirements delivered in dev they ticked (workshop of 21/10/2026). Bruno,
        30/10/2026: the bar shows up only once a box is ticked (hub.js, data-selection) and says how many and which;
        « Valider la sélection » opens a window that names who signs off, with a justification for them all. Sending
        back is one requirement at a time, with its own reason, from its card. back: the tab it returns to."""

        def t(text: str) -> str:
            return exigences.e(langue.t(lang, text))

        one, many = counted(lang, "%d exigence(s) sélectionnée(s)")
        # Bruno, 30/11/2026: « Valider tout », what the filters of the page leave, in one go (hub.js, data-valider-tout)
        return (
            '<button type="button" class="btn btn-secondary" data-valider-tout="%(id)s">%(all)s</button>'
            '<form id="%(id)s" method="post" action="%(base)s/exigences/%(p)s/valider" class="exig-valider" '
            'data-selection hidden><input type="hidden" name="csrf" value="%(csrf)s">'
            '<input type="hidden" name="retour" value="%(back)s">'
            '<strong data-selection-compte data-un="%(one)s" data-plusieurs="%(many)s"></strong>'
            '<span class="small muted" data-selection-liste></span>'
            '<button type="button" class="btn" data-dialog-open="%(id)s-fenetre">%(validate)s</button>'
            '<dialog class="modal" id="%(id)s-fenetre" aria-labelledby="%(id)s-titre">'
            '<div class="drawer-head"><h2 id="%(id)s-titre">%(validate)s</h2>'
            '<button type="button" class="btn btn-ghost" data-dialog-close>%(close)s</button></div>'
            '<div class="drawer-body"><p><strong data-selection-compte data-un="%(one)s" data-plusieurs="%(many)s">'
            '</strong> <span class="muted" data-selection-liste></span></p><p class="small">%(signoff)s</p>'
            '<label class="field wide"><span>%(why)s</span><textarea class="input" name="justification" rows="3">'
            '</textarea></label><div class="form-actions"><button type="button" class="btn btn-secondary" '
            'data-dialog-close>%(cancel)s</button><button class="btn" name="decision" value="valider">%(validate)s'
            "</button></div></div></dialog></form>"
            % {
                "id": form_id,
                "base": base,
                "p": project,
                "csrf": csrf(user),
                "back": back,
                "one": exigences.e(one),
                "many": exigences.e(many),
                "validate": t("Valider la sélection"),
                "all": t("Valider tout"),
                "close": t("Fermer"),
                "cancel": t("Annuler"),
                "why": t("Justification (facultative)"),
                "signoff": exigences.e(
                    langue.t(lang, "Sign-off : %s, %s") % (langue.name(user, lang), portail.moment(datetime.now(), lang == langue.EN))
                ),
            }
        )

    def requirements_page(project: str, number: str = "", **query: str) -> str:
        found = {k: v for k, v in query.items() if v}
        return "%s/projets/%s-exigences.html%s%s" % (base, project, "?" + urlencode(found) if found else "", "#" + number if number else "")

    def known(request: Request, project: str) -> User:
        if project not in Site.read(site).projects:
            raise access.AccessDenied("Cette page n'existe pas.")
        return who(request)

    def editor(request: Request, project: str) -> User:
        """The person, when they change the requirements of this project: its PO, or a tech admin."""
        user = known(request, project)
        if not user.may_edit(project):
            raise access.AccessDenied("Seul un PO du projet modifie ses exigences.")
        return user

    def choices(listed: list) -> dict:
        """What the form offers (workshop of 21/10/2026), lists only: the personas of the project (a new persona is
        decided in a workshop, not typed here), the screens of each persona, the sub-screens of each screen."""
        personas: Dict[str, None] = {}
        screens: Dict[str, Dict[str, None]] = {}
        subs: Dict[str, Dict[str, None]] = {}
        surveyed_personas = [str(y["persona"]) for y in listed if not y.get("ajoutee_ici")]
        for y in listed:
            names = modifications.split_labels(str(y["persona"]), surveyed_personas) if y.get("ajoutee_ici") else [str(y["persona"])]
            for name in names:
                personas.setdefault(name, None)
                screens.setdefault(name, {}).setdefault(str(y["fonction"]), None)
            mine = subs.setdefault(str(y["fonction"]), {})
            for sub in str(y.get("ecran") or "").split(","):
                if sub.strip() and not sub.strip().startswith("/"):
                    mine.setdefault(sub.strip(), None)
        return {
            "personas": list(personas),
            "ecrans": {k: list(v) for k, v in screens.items()},
            "sous_ecrans": {k: list(v) for k, v in subs.items()},
        }

    def requirement_screen(
        request: Request, db: Session, user: User, project: str, number: str, x: dict, error: str = "", check: Optional[dict] = None
    ) -> HTMLResponse:
        lang = language(request)
        listed = requirements(request, db, project)
        name = Site.read(site).projects[project]
        title = (langue.t(lang, "Modifier %s") % number) if number else langue.t(lang, "Ajouter une exigence")
        offered = choices(listed)
        chosen = (
            modifications.split_labels(str(x.get("persona") or ""), offered["personas"])
            if not number or x.get("ajoutee_ici")
            else [str(x.get("persona") or "")]
        )
        chosen = [p for p in chosen if p in offered["personas"]]
        screen_now = str(x.get("fonction") or "")
        screens = list(dict.fromkeys(s for p in (chosen or offered["personas"]) for s in offered["ecrans"].get(p, [])))
        if screen_now and screen_now not in screens:
            screens.append(screen_now)
        ticked = [p.strip() for p in str(x.get("ecran") or "").split(",") if p.strip()]
        sub_screens = list(dict.fromkeys(offered["sous_ecrans"].get(screen_now, []) + ticked))
        neighbours = [
            {
                "numero": y["numero"],
                "persona": y["persona"],
                "ecran": y["fonction"],
                "sous": y.get("ecran") or "",
                "phrase": exigences.phrase(y, lang == langue.EN),
                "etat": langue.t(lang, exigences.ETATS[str(y["etat"])]),
            }
            for y in listed
            if y["etat"] != "annulee" and y["numero"] != number
        ]
        return screen(
            request,
            user,
            "%s - %s" % (name, title),
            "exigence.html",
            titre="%s - %s" % (name, title),
            x=x,
            numero=number,
            erreur=error,
            retour=card_page(project, number) if number else requirements_page(project),
            action="%s/exigences/%s/%s" % (base, project, number or "ajouter"),
            choix=offered,
            choisis=chosen,
            ecrans=screens,
            sous_ecrans=sub_screens,
            coches=ticked,
            voisines=neighbours,
            ia=settings.llm_enabled,
            verif=check,
            hors_prod=settings.env.upper() if not settings.is_production else "",
            ecrans_json=json.dumps({"ecrans": offered["ecrans"], "sous": offered["sous_ecrans"]}, ensure_ascii=False).replace(
                "<", "\\u003c"
            ),
        )

    def posted(form: Any) -> Dict[str, str]:
        """The fields of the form of a requirement: one persona or several, the screen, the sub-screens ticked, « I
        want », « so that », the expected result; the role, kept as it is for a surveyed one."""
        personas = [" ".join(str(p).split()) for p in form.getlist("persona")]
        subs = [" ".join(str(p).split()) for p in form.getlist("ecran")]
        found = {
            "persona": ", ".join(dict.fromkeys(p for p in personas if p)),
            "ecran": ", ".join(dict.fromkeys(p for p in subs if p)),
            **{field: str(form.get(field, "")) for field in ("fonction", "role", "veux", "pour", "attendu")},
        }
        # what cleaned() will refuse is not worked on at its full length
        return {field: value[: 2 * modifications.LONGEST[field]] for field, value in found.items()}

    def other_language(lang: str) -> str:
        return langue.FR if lang == langue.EN else langue.EN

    def labels(project: str, lang: str) -> Dict[str, Dict[str, str]]:
        """Persona, screen, sub-screen and role of the surveyed list in the other language, by their label in this one:
        what is picked from a list is never sent to the model."""
        here = {str(x["numero"]): x for x in modifications.surveyed(langue.folder(site, lang)).get(project, [])}
        there = modifications.surveyed(langue.folder(site, other_language(lang))).get(project, [])
        out: Dict[str, Dict[str, str]] = {f: {} for f in ("persona", "fonction", "ecran", "role")}
        for y in there:
            mine = here.get(str(y["numero"]))
            if mine is not None:
                for f in out:
                    out[f].setdefault(str(mine.get(f) or ""), str(y.get(f) or ""))
        return out

    async def translated(project: str, lang: str, fields: Dict[str, str], user: User) -> Tuple[Dict[str, str], bool]:
        """The fields in the other language: the labels picked from the lists as the other list says them, the rest by
        the language model (Bruno, 21/10/2026: translated at once at the save). (translation, complete)."""
        known_labels = labels(project, lang)
        # a role taken from its persona starts with a small letter (modifications.role_of): its translation too
        roles = dict(
            known_labels["persona"], **{modifications.role_of(k): modifications.role_of(v) for k, v in known_labels["persona"].items()}
        )
        mapped: Dict[str, List[str]] = {}
        ask: Dict[str, str] = {}
        for field, value in fields.items():
            if not value:
                continue
            pool = known_labels.get(field, {})
            if field == "role":  # the roles of several personas are joined by « ou » (modifications.roles_of)
                parts = value.split(modifications.OR[lang]) if value not in pool else [value]
            elif field in ("persona", "ecran"):
                parts = modifications.split_labels(value, list(pool))
            else:
                parts = [value]
            found = [pool.get(p) or (roles.get(p) if field == "role" else None) for p in parts]
            mapped[field] = [str(f) for f in found if f]
            unknown = [p for p, f in zip(parts, found, strict=True) if not f]
            if unknown:  # a persona typed, a new screen: the model says them, after those of the lists
                ask[field] = ", ".join(unknown)
        answer = await llm.translate(settings, ask, lang, actor=user.login, about=project, call=llm_call) if ask else {}
        out = {
            f: (modifications.OR[other_language(lang)] if f == "role" else ", ").join(
                found + ([answer[f]] if answer and f in answer else [])
            )
            for f, found in mapped.items()
        }
        return {f: v for f, v in out.items() if v}, not ask or bool(answer)

    def project_context(project: str) -> llm.Context:
        """The initial need and the specification documents of a project (site/contexte-ia.json, by build.py)."""
        return llm.context(site_files.decoded(site / "contexte-ia.json", {}).get(project) or {})

    def check_view(lang: str, verdict: llm.Verdict, listed: list, new: Dict[str, str], project: str, read: llm.Context) -> dict:
        """What the screen shows of the verdict: each requirement already there, in conflict or related with its
        sentence and why, the questions, the new one as typed (to keep it), the place of the first one named in the
        list (to keep the existing one), and what the model read."""
        by_number = {str(x["numero"]): x for x in listed}

        def shown(pairs: list) -> list:
            return [
                {
                    "numero": number,
                    "phrase": exigences.phrase(by_number[number], lang == langue.EN),
                    "raison": reason,
                    "ajoutee_ici": bool(by_number[number].get("ajoutee_ici")),
                    "modifier": "%s/exigences/%s/%s" % (base, project, number),
                }
                for number, reason in pairs
            ]

        named = verdict.conflicts + verdict.duplicates
        return {
            "echec": langue.t(lang, verdict.failure) if verdict.failure else "",
            "conflits": shown(verdict.conflicts),
            "doublons": shown(verdict.duplicates),
            "liees": shown(verdict.related),
            "questions": verdict.questions,
            "nombre": len(listed),
            "documents": read.documents,
            "laisses": read.left_out,
            "proposition": verdict.proposal is not None,
            "nouvelle": new,
            "existante": requirements_page(project, named[0][0]) if named else "",
        }

    def checked(request: Request, token: str) -> User:
        user = who(request)
        if not hmac.compare_digest(token, csrf(user)):
            raise access.AccessDenied("Le formulaire a expiré : recharger la page et recommencer.")
        return user

    @app.exception_handler(access.SignInNeeded)
    def _sign_in(request: Request, exc: access.SignInNeeded) -> Response:
        """AUTH_MODE=sso, nobody signed in on this browser: a page goes to the SSO and comes back to itself. A form
        cannot be replayed after the round trip: it says so instead."""
        if request.method == "GET":
            then = base + request.url.path + ("?" + request.url.query if request.url.query else "")
            return RedirectResponse("%s%s?%s" % (base, sso.START_PATH, urlencode({"then": then})), status_code=303)
        return refusal(
            request, access.person(), 401, "Connexion expirée", "Votre connexion a expiré : recharger la page pour vous reconnecter."
        )

    @app.get(sso.START_PATH, include_in_schema=False)
    def sso_start(request: Request, then: str = "") -> Response:
        """Send the browser to the SSO of the bank. The flow is kept in a signed cookie until it comes back."""
        if settings.auth_mode != "sso":
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        try:
            address, flow = sso.start(settings, then or base + "/")
        except sso.SsoError as exc:
            return refusal(request, access.person(), 503, "Connexion impossible", "Le SSO ne répond pas : %s", exc)
        response = RedirectResponse(address, status_code=303)
        keep(request, response, sso.flow_cookie(settings), flow, sso.FLOW_SECONDS)
        return response

    def sso_callback(request: Request) -> Response:
        """The way back from the SSO, at settings.callback_path (the path of the address registered with it): the
        person it vouches for is kept in a signed cookie for as long as a session lasts. Nobody is refused: the hub
        has no roles. A failure starts the sign-in again once, then says why."""
        if settings.auth_mode != "sso":
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        try:
            identity, then = sso.finish(settings, dict(request.query_params), request.cookies.get(sso.flow_cookie(settings)))
        except sso.SsoError as exc:
            response: Response
            if request.cookies.get(retry_cookie()):
                LOG.warning("SSO sign-in failed again, shown: %s", exc)
                response = refusal(
                    request,
                    access.person(),
                    401,
                    "Connexion refusée",
                    "Le SSO n'a pas confirmé votre identité : %s Recharger la page pour réessayer.",
                    exc,
                )
                response.delete_cookie(retry_cookie())
            else:
                LOG.warning("SSO sign-in failed, started again: %s", exc)
                response = RedirectResponse(base + sso.START_PATH, status_code=303)
                keep(request, response, retry_cookie(), "1", RETRY_SECONDS)
            response.delete_cookie(sso.flow_cookie(settings))
            return response
        LOG.info("Signed in through the SSO: %s, UID %s", identity.login, identity.uid or "none")
        with session() as db:  # when, under what, and the e-mail address it gives (the Teams link of a PO declared)
            if access.remember(db, access.signed_in(identity), datetime.now()):
                db.commit()
            elif identity.uid not in settings.tech_admins:  # shown on the Access rights screen (26/10/2026)
                logs.no_rights(LOG, identity.uid, identity.login, identity.name, "declared under no UID, a reader")
                access.note_unknown(db, access.signed_in(identity), datetime.now())
                db.commit()
        response = RedirectResponse(then, status_code=303)
        keep(request, response, sso.identity_cookie(settings), sso.identity_value(settings, identity), settings.session_hours * 3600)
        response.delete_cookie(sso.flow_cookie(settings))
        response.delete_cookie(retry_cookie())
        return response

    app.add_api_route(settings.callback_path, sso_callback, methods=["GET"], include_in_schema=False)

    @app.middleware("http")
    async def _headers(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        response = await call_next(request)
        value = getattr(request.state, "new_session", None)
        if value:  # a workstation opened as the first tech admin keeps that person from one page to the next
            response.set_cookie(settings.session_cookie, value, httponly=True, samesite="lax", max_age=settings.session_hours * 3600)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        return response

    @app.get("/health", include_in_schema=False)
    def health() -> dict:
        return {"status": "ok"}

    @app.get(bnp_ui.season.PATH, include_in_schema=False)
    def season_answer() -> Response:
        """The season of the Seasonal theme for everybody (30/10/2026): read by theme.js in the pages of the hub and of
        every application, from their own address (hence Access-Control-Allow-Origin *: nothing in it but the name of a
        season). Open without signing in, like /health/info; a database that does not answer says auto (the calendar)."""
        try:
            with session() as db:
                found = saison.answer(db)
        except SQLAlchemyError:
            LOG.warning("Season read failed: the calendar of the kit answers", exc_info=True)
            found = bnp_ui.season.answer(bnp_ui.season.AUTO)
        return JSONResponse(found, headers={"Access-Control-Allow-Origin": "*", "Cache-Control": "no-cache"})

    @app.get("/health/info", include_in_schema=False)
    def health_info() -> dict:
        """The card of bnp-shared, open to anyone (28/10/2026): up, version, ENVIRONMENT, SSO or not, libraries."""
        return monitoring.info(settings, APP_VERSION)

    @app.get("/health/details", include_in_schema=False)
    def health_details(request: Request) -> Response:
        """The report of bnp-shared: for a tool that presents the monitoring token of the server, or the tech admin."""
        if not monitoring.token_ok(settings, request.headers):
            try:
                allowed = signed(request).is_tech_admin
            except access.SignInNeeded:  # a tool is never sent to the SSO: it reads /health/info instead
                allowed = False
            if not allowed:
                return JSONResponse({"detail": "monitoring token or tech admin"}, status_code=403)
        checks = [
            SharedCheck(x.name, monitoring.ERROR if x.state == diagnostics.FAIL else x.state, x.detail)
            for x in diagnostics.run_checks(settings, site, model=False)
        ]  # failed is the hub's word for error
        return JSONResponse(monitoring.report(settings, APP_VERSION, checks, [], [], datetime.now()))

    @app.get("/health/logs", include_in_schema=False)
    def health_logs(request: Request) -> Response:
        """The output of the start and the end of the technical journal (bnp-shared 0.22.0, 20/11/2026), to the same
        callers as the details; when the hub does not start, its rescue page answers at this address."""
        if not monitoring.token_ok(settings, request.headers):
            try:
                allowed = signed(request).is_tech_admin
            except access.SignInNeeded:
                allowed = False
            if not allowed:
                return JSONResponse({"detail": "monitoring token or tech admin"}, status_code=403)
        return JSONResponse(logs.report(settings, APP_VERSION))

    hub_rights = droits_hub.HubStore(session, lambda: Site.read(site).projects, settings.tech_admins, datetime.now)
    rights_nonces = droits.Nonces()  # one process, like the applications (a single uvicorn)

    def rights_route(path: str) -> Callable[[Request], Awaitable[Response]]:
        async def answered(request: Request) -> Response:
            """The shared rights contract served by the hub for itself (droits partagés, 07/12/2026): reads at the
            monitoring token, writes signed (bnp_shared.droits.answer); never online. Nothing of a body is logged here."""
            if settings.online_links is not None:
                return JSONResponse({"detail": "Not Found"}, status_code=404)
            body = await request.body() if request.method == "POST" else b""
            status, content = await asyncio.to_thread(
                droits.answer,
                settings,
                droits_hub.CATALOG,
                droits_hub.APP,
                (),
                hub_rights,
                settings.tech_admins,
                request.method,
                path,
                dict(request.query_params),
                dict(request.headers),
                body,
                time.time(),
                rights_nonces,
            )
            return JSONResponse(content, status_code=status, headers={"Cache-Control": "no-store"})

        return answered

    for rights_path in droits.PATHS.values():
        app.add_api_route(rights_path, rights_route(rights_path), methods=["GET", "POST"], include_in_schema=False)

    @app.get("/assets/logo-banque.png", include_in_schema=False)
    def bank_logo() -> Response:
        """The bank's logo dropped in config/branding/; without it the fictive logo of the page (assets/logo.svg), served
        here rather than a 404 that each page wrote in the console (26/11/2026); the onerror of the page stays for the
        pages opened from a folder."""
        path = branding.logo_file() or page_file("assets/logo.svg", site)
        if path is None:
            return Response(status_code=404)
        return FileResponse(path, headers={"Cache-Control": "no-cache"})

    @app.get("/assets/logo-banque-dark.png", include_in_schema=False)
    def bank_logo_dark() -> Response:
        """The same for the dark mode of the kit: logo-dark.* of config/branding/ when it is there, otherwise the bank's
        logo for a white background; without either, the fictive logo for a dark background (assets/logo-dark.svg)."""
        path = branding.dark_logo_file() or page_file("assets/logo-dark.svg", site)
        if path is None:
            return Response(status_code=404)
        return FileResponse(path, headers={"Cache-Control": "no-cache"})

    @app.get("/presentation/{name}.pptx", include_in_schema=False)
    def carousel_powerpoint(request: Request, name: str) -> Response:
        """The PowerPoint of a carousel of the showcase (button of its controls), in the language it shows (?lang=),
        else the one of the portal, with the template of the bank dropped in config/branding/ (powerpoint.py)."""
        user = who(request)
        description = powerpoint.carousel(site, name)
        if description is None:
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        lang = request.query_params.get("lang", "")
        lang = lang if lang in description else language(request)
        title = powerpoint.file_name(description, lang, name)
        disposition = "attachment; filename=\"%s.pptx\"; filename*=UTF-8''%s" % (name, quote(title))
        plan = powerpoint.plan_of(site, name)
        if plan is not None:
            LOG.info("Editable PowerPoint of %s in %s for %s", name, lang, user.login)
            return Response(
                powerpoint.from_plan(plan, lang),
                media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                headers={"Content-Disposition": disposition, "Cache-Control": "no-store"},
            )
        template = powerpoint.template_file()
        try:
            data = powerpoint.build(description, lang, site / "presentation" / "diapos", template)
        except Exception as exc:  # noqa: BLE001 - a template PowerPoint cannot use is said, the portal goes on
            LOG.warning(
                "PowerPoint of %s not built with %s: %s", name, template.name if template else "the neutral template", type(exc).__name__
            )
            return refusal(
                request,
                user,
                500,
                "PowerPoint impossible",
                "Le modèle PowerPoint de config/branding/ n'a pas pu servir : ia-project-hub check dit pourquoi.",
            )
        LOG.info("PowerPoint of %s in %s for %s", name, lang, user.login)
        return Response(
            data,
            media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            headers={"Content-Disposition": disposition, "Cache-Control": "no-store"},
        )

    @app.post("/langue", include_in_schema=False)
    def choose_language(request: Request, langue_choisie: str = Form(langue.EN, alias="langue"), retour: str = Form("")) -> Response:
        """Back to the same page, in the language chosen; the choice stays for a year, per browser."""
        safe = retour.startswith(base + "/") and not retour.startswith("//") and "\\" not in retour  # never another site
        target = retour if safe else base + "/index.html"
        response = RedirectResponse(target, status_code=303)
        response.set_cookie(langue.COOKIE, langue.of(langue_choisie), samesite="lax", max_age=365 * 24 * 3600)
        if settings.online_links is None:
            espace_routes.remember_language(session, signed, settings, request, langue.of(langue_choisie), (advent_day or date.today)())
        return response

    def back_to(retour: str) -> str:
        """The page the person came from, never another site."""
        safe = retour.startswith(base + "/") and not retour.startswith("//") and "\\" not in retour
        return retour if safe else base + "/index.html"

    @app.post("/view-as", include_in_schema=False)
    def view_as(request: Request, login: str = Form(""), token: str = Form("", alias="csrf")) -> Response:
        """Look at the portal as another person declared (AUTH_MODE=choose only: with the SSO, a tech admin switches of
        role instead); the switch of role is dropped."""
        if not settings.view_as:
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        try:
            checked(request, token)
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        with session() as db:
            target = {u.login: u for u in access.people(db, settings.tech_admins)}.get(login)
        if target is None:
            return refusal(request, who(request), 404, "Personne inconnue", "Personne n'est déclaré sous %s.", login)
        LOG.info("View as %s", target.login)
        response = RedirectResponse(base + "/index.html", status_code=303)
        response.set_cookie(
            settings.session_cookie,
            session_value(settings, target.login),
            httponly=True,
            samesite="lax",
            max_age=settings.session_hours * 3600,
        )
        response.delete_cookie(role_cookie)
        return response

    @app.post("/role", include_in_schema=False)
    def switch_role(request: Request, role: str = Form(""), retour: str = Form(""), token: str = Form("", alias="csrf")) -> Response:
        """A tech admin acts as PO of every project or as a reader, then comes back to their own role (account menu)."""
        try:
            user = checked(request, token)
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        if not signed(request).is_tech_admin:
            return refusal(request, user, 403, "Action refusée", "Le changement de rôle est réservé au tech admin.")
        if role not in access.ROLE_LABELS:
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        LOG.info("Tech admin %s acts as %s", user.login, role)
        response = RedirectResponse(back_to(retour), status_code=303)
        if role == access.TECH_ADMIN:
            response.delete_cookie(role_cookie)
        else:
            response.set_cookie(role_cookie, role, httponly=True, samesite="lax", max_age=settings.session_hours * 3600)
        return response

    def admin_only(request: Request) -> User:
        user = who(request)
        if not user.is_tech_admin:
            raise access.AccessDenied("Les droits d'accès sont gérés par le tech admin.")
        return user

    def season_screen(request: Request, user: User, message: str = "", erreur: str = "") -> HTMLResponse:
        lang = language(request)
        with session() as db:
            chosen, row = saison.read(db), saison.stored(db)
        day, french = date.today(), lang != langue.EN
        name = (lambda s: s.nom) if french else (lambda s: s.label)  # noqa: E731
        today = bnp_ui.season.BY_KEY[bnp_ui.season.of(day)]
        return screen(
            request,
            user,
            "Thème de saison",
            "saison.html",
            fresh=bool(message),
            choix=bnp_ui.season.choices(day.year, french),
            choisi=chosen,
            aujourd_hui="%s, %s" % (name(today), langue.t(lang, "jusqu'au %s") % bnp_ui.season.until(day).strftime("%d/%m")),
            saisons=[(s.key, name(s)) for s in bnp_ui.season.SEASONS],
            message=message,
            erreur=erreur,
            par=row.changed_by if row is not None else "",
            le=portail.moment(row.changed_at, lang == langue.EN) if row is not None else "",
        )

    @app.get("/admin/saison", include_in_schema=False)
    def season_home(request: Request, message: str = "", erreur: str = "") -> Response:
        """The Thème de saison screen of the tech admin: which season Seasonal shows, for everybody, in the hub and in
        every application."""
        try:
            user = admin_only(request)
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Accès réservé", str(exc))
        return season_screen(request, user, message=message[:300], erreur=erreur[:300])

    @app.post("/admin/saison", include_in_schema=False)
    def season_choose(request: Request, choice: str = Form("", alias="saison"), token: str = Form("", alias="csrf")) -> Response:
        try:
            checked(request, token)
            user = admin_only(request)
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        with session() as db:
            try:
                saison.save(db, choice, user, datetime.now())
                db.commit()
            except AdminError as exc:
                db.rollback()
                return season_screen(request, user, erreur=said(request, exc))
        LOG.info("Season of the Seasonal theme set to %s by %s", choice, user.login)
        done = langue.t(language(request), "Thème de saison enregistré.")
        return RedirectResponse(base + "/admin/saison?" + urlencode({"message": done}), status_code=303)

    @app.get("/admin/acces", include_in_schema=False)
    def access_rights(
        request: Request, modifier: str = "", message: str = "", erreur: str = "", declarer: str = "", nom: str = "", email: str = ""
    ) -> Response:
        """The Access rights screen of the tech admin: who is PO of which projects, who is a reader, who is tech admin."""
        try:
            user = admin_only(request)
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Accès réservé", str(exc))
        english = language(request) == langue.EN
        with session() as db:
            people = access.people(db, settings.tech_admins)
            # who signed in through the SSO under a UID nobody declared, and the person declared who looks like them
            strangers = [
                {
                    "uid": x.uid,
                    "recu": x.received,
                    "nom": x.name,
                    "email": x.email,
                    "fois": x.count,
                    "le": portail.moment(x.last_at, english),
                    "sosie": like,
                }
                for x, like in access.unknown_sign_ins(db)
            ]
        editing = next((u for u in people if u.login == modifier), None) if modifier else None
        seen = {u.login: portail.moment(u.seen_at, english) for u in people if u.seen_at}
        prefill = {"login": access.uid_of(declarer), "name": nom, "email": email} if declarer and not editing else {}
        return screen(
            request,
            user,
            "Droits d'accès",
            "acces.html",
            personnes=people,
            projets=Site.read(site).projects,
            roles=access.ROLE_LABELS,
            declares=access.DECLARED,
            edition=editing,
            message=message,
            erreur=erreur,
            sso=settings.auth_mode == "sso",
            vu_le=seen,
            inconnus=strangers,
            prerempli=prefill,
            onglet_droits="hub" if settings.online_links is None else "",
            tech=True,
        )

    def to_rights(message: str = "", erreur: str = "") -> Response:
        query = urlencode({k: v for k, v in (("message", message), ("erreur", erreur)) if v})
        return RedirectResponse(base + "/admin/acces" + ("?" + query if query else ""), status_code=303)

    @app.post("/admin/acces", include_in_schema=False)
    def declare_person(
        request: Request,
        login: str = Form(""),
        name: str = Form(""),
        role: str = Form(""),
        projets: List[str] = Form([]),
        email: str = Form(""),
        token: str = Form("", alias="csrf"),
    ) -> Response:
        try:
            checked(request, token)
            user = admin_only(request)
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        with session() as db:
            try:
                declared = access.declare(
                    db,
                    datetime.now(),
                    login,
                    name,
                    role,
                    projets,
                    Site.read(site).projects,
                    by=user,
                    tech_admins=settings.tech_admins,
                    email=email,
                    uid_only=True,
                )
                db.commit()
            except AdminError as exc:
                db.rollback()
                return to_rights(erreur=said(request, exc))
        LOG.info("Access rights of %s set by %s: %s %s", declared.login, user.login, declared.role, ",".join(sorted(declared.po_projects)))
        return to_rights(message=langue.t(language(request), "%s enregistré.") % declared.name)

    @app.post("/admin/acces/retirer", include_in_schema=False)
    def remove_person(request: Request, login: str = Form(""), token: str = Form("", alias="csrf")) -> Response:
        try:
            checked(request, token)
            user = admin_only(request)
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        with session() as db:
            try:
                access.remove(db, login, user, settings.tech_admins)
                db.commit()
            except AdminError as exc:
                db.rollback()
                return to_rights(erreur=said(request, exc))
        LOG.info("Access rights of %s removed by %s", login, user.login)
        return to_rights(message=langue.t(language(request), "%s retiré : lecteur désormais.") % login)

    def sync_admin(request: Request) -> User:
        """The synchronisation of the requirements between two hubs: a tech admin, never online (26/10/2026)."""
        if settings.online_links is not None:
            raise LookupError()
        return admin_only(request)

    def sync_screen(
        request: Request, user: User, status: int = 200, apercu: Optional[synchro.Plan] = None, message: str = "", erreur: str = ""
    ) -> HTMLResponse:
        lang = language(request)
        english = lang == langue.EN
        with session() as db:
            done = [
                {
                    "sens": langue.t(lang, synchro.DIRECTIONS[x.direction]),
                    "source": x.source,
                    "exporte": portail.moment(x.exported_at, english),
                    "exporte_par": x.exported_by,
                    "par": x.by,
                    "le": portail.moment(x.at, english),
                    "projets": x.projects,
                    "detail": synchro.detail(x.detail, lambda k: langue.t(lang, k)),
                    "empreinte": x.sha256[:12],
                }
                for x in synchro.journal(db)
            ]
            names = Site.read(site).projects
        lignes = []
        if apercu is not None:
            for x in apercu.items:
                here = x.here
                lignes.append(
                    {
                        "cle": x.key,
                        "projet": names.get(x.project, x.project),
                        "numero": x.number,
                        "cible": x.target,
                        "type": langue.t(lang, synchro.KINDS[x.kind]),
                        "ton": synchro.TONES[x.kind],
                        "coche": x.ticked,
                        "cochable": x.kind not in ("same", "unknown"),
                        "veux": x.row.get("want") or "",
                        "persona": x.row.get("persona") or "",
                        "annulee": x.row.get("cancelled_reason") or "",
                        "validee": bool(x.row.get("validated_at")),
                        "par": x.row.get("changed_by"),
                        "le": portail.moment(x.row.get("changed_at"), english),  # type: ignore[arg-type]
                        "ici_veux": (here.want or "") if here is not None else "",
                        "ici_par": here.changed_by if here is not None else "",
                        "ici_le": portail.moment(here.changed_at, english) if here is not None else "",
                    }
                )
        return screen(
            request,
            user,
            "Synchronisation",
            "synchro.html",
            status=status,
            pret=synchro.ready(settings),
            source=synchro.source_of(settings),
            projets=Site.read(site).projects,
            apercu=apercu,
            lignes=lignes,
            journal=done,
            message=message,
            erreur=erreur,
            jours=synchro.MAX_DAYS,
            exporte=portail.moment(apercu.bundle.exported_at, english) if apercu else "",
        )

    @app.get("/admin/synchro", include_in_schema=False)
    def sync_home(request: Request, message: str = "", erreur: str = "") -> Response:
        try:
            user = sync_admin(request)
        except LookupError:
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Accès réservé", str(exc))
        return sync_screen(request, user, message=message[:300], erreur=erreur[:300])

    def to_sync(message: str = "", erreur: str = "") -> Response:
        query = urlencode({k: v for k, v in (("message", message), ("erreur", erreur)) if v})
        return RedirectResponse(base + "/admin/synchro" + ("?" + query if query else ""), status_code=303)

    @app.post("/admin/synchro/exporter", include_in_schema=False)
    def sync_export(request: Request, projets: List[str] = Form([]), token: str = Form("", alias="csrf")) -> Response:
        """The signed file of the changes of the projects ticked, to drop on the other hub."""
        try:
            checked(request, token)
            user = sync_admin(request)
        except LookupError:
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        now = datetime.now()
        with session() as db:
            try:
                data = synchro.export(db, settings, [k for k in Site.read(site).projects if k in projets], user, now)
                db.commit()
            except AdminError as exc:
                db.rollback()
                return to_sync(erreur=said(request, exc))
        LOG.info("Requirements of %s exported by %s", ",".join(projets), user.login)
        name = "exigences-%s-%s.json" % (settings.env, now.strftime("%Y%m%d-%H%M"))
        return Response(
            data, media_type="application/json", headers=dict(NO_CACHE, **{"Content-Disposition": 'attachment; filename="%s"' % name})
        )

    def sync_plan(db: Session, data: bytes) -> synchro.Plan:
        bundle = synchro.read(settings, data, datetime.now())
        return synchro.plan(db, bundle, modifications.surveyed(site), Site.read(site).projects)

    @app.post("/admin/synchro/apercu", include_in_schema=False)
    async def sync_preview(
        request: Request, upload: UploadFile = File(..., alias="fichier"), token: str = Form("", alias="csrf")
    ) -> Response:
        """The file dropped, checked: what an import would do, change by change. Nothing is written."""
        try:
            checked(request, token)
            user = sync_admin(request)
        except LookupError:
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        data = await upload.read(synchro.MAX_BYTES + 1)
        with session() as db:
            try:
                found = sync_plan(db, data)
            except AdminError as exc:
                LOG.warning("Requirements import refused for %s: %s", user.login, exc.text)
                return sync_screen(request, user, 400, erreur=said(request, exc))
        return sync_screen(request, user, apercu=found)

    @app.post("/admin/synchro/importer", include_in_schema=False)
    async def sync_import(request: Request) -> Response:
        """The changes ticked on the preview; the file, carried by the preview, is checked again."""
        try:
            sync_admin(request)  # before the form is read: the file it carries may be heavy
            # the file is a field of the form: a field stops at 1 Mo unless told (an export with one screenshot is
            # more); three bytes for one at most once written in the address form
            form = await request.form(max_part_size=3 * synchro.MAX_BYTES)
            user = checked(request, str(form.get("csrf", "")))
        except LookupError:
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        with session() as db:
            try:
                found = sync_plan(db, str(form.get("fichier", "")).encode("utf-8"))
                done = synchro.apply(db, settings, found, [str(x) for x in form.getlist("choix")], user, datetime.now())
                db.commit()
            except AdminError as exc:
                db.rollback()
                return to_sync(erreur=said(request, exc))
        LOG.info("Requirements imported from %s by %s: %s", found.bundle.source, user.login, done)
        return to_sync(message=langue.tn(language(request), "%d exigence(s) importée(s).", sum(done.values())))

    # The Planning of the tech admin (26/10/2026, Bruno: « j'ai beaucoup de sujets en parallèle et il devient difficile
    # de ne pas en oublier »): every project on one time axis, what the survey knows and what is set by hand
    # (planning.py). Not online: the survey of the workstation and the handovers to the bank mean nothing there.
    def planning_admin(request: Request) -> User:
        if settings.online_links is not None:
            raise LookupError()
        user = who(request)
        if not user.is_tech_admin:
            raise access.AccessDenied("Le planning est réservé au tech admin.")
        return user

    def day_of(lang: str) -> Callable[[Optional[date]], str]:
        english = lang == langue.EN
        return lambda d: portail.day(datetime(d.year, d.month, d.day), english) if d is not None else "-"

    def planning_line(row: planning.Row, lang: str, today: date) -> Dict[str, object]:
        """What the table and the screen of a project say of it, in the language of the page."""
        day = day_of(lang)
        follow = row.follow
        last_workshop = row.last_workshop
        repositories = [
            {
                "depot": r.depot,
                "nom": r.name,
                "role": langue.t(lang, "Prototype") if r.role == "prototype" else langue.t(lang, "Implémentation"),
                "derniere": r.last.number if r.last else None,
                "le": day(r.last.day) if r.last else "-",
                "type": langue.t(lang, "Métier") if r.last and r.last.kind == "metier" else langue.t(lang, "Technique"),
                "titre": r.last.title if r.last else "",
                "a_pousser": r.unpushed,
                "transferee": r.handed.delivery if r.handed else None,
                "transferee_le": day(r.handed.day) if r.handed else "",
                "en_attente": len(r.pending),
                "numeros": [x.number for x in reversed(r.deliveries)][:40],
            }
            for r in row.repositories
        ]
        return {
            "cle": row.key,
            "nom": row.name,
            "statut": langue.t(lang, statuts.LIBELLES.get(row.status, statuts.LIBELLES[statuts.PROTOTYPAGE])),
            "statut_ton": statuts.TONS.get(row.status, "neutral"),
            "etat": row.state,
            "etat_libelle": langue.t(lang, planning.STATES.get(row.state, planning.NOT_SET)),
            "etat_ton": planning.TONES.get(row.state, "neutral"),
            "etape": follow.next_step if follow else "",
            "echeance": day(follow.due_on) if follow and follow.due_on else "",
            "echeance_iso": follow.due_on.isoformat() if follow and follow.due_on else "",
            "echeance_dans": row.due_in(today),
            "termine": row.state == "termine",
            "prochain": day(follow.next_workshop) if follow and follow.next_workshop else "",
            "prochain_iso": follow.next_workshop.isoformat() if follow and follow.next_workshop else "",
            "dernier_atelier": day(last_workshop.day) if last_workshop else "",
            "dernier_atelier_num": last_workshop.number if last_workshop else "",
            "ateliers": len(row.workshops),
            "transcripts": sum(1 for w in row.workshops if w.transcript),
            "depots": repositories,
            "en_attente": row.pending,
            "note": row.last_note.text if row.last_note else "",
            "note_le": day(row.last_note.at.date()) if row.last_note else "",
            "modifie": "%s, %s" % (follow.changed_by, day(follow.changed_at.date())) if follow else "",
        }

    def planning_rows(db: Session, lang: str) -> Tuple[Dict[str, object], List[planning.Row]]:
        survey = planning.surveyed(langue.folder(site, lang))
        return survey, planning.rows(db, survey, Site.read(site).projects, statuses(db))

    def planning_refused(request: Request, exc: Exception) -> Response:
        if isinstance(exc, LookupError):
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        return refusal(request, who(request), 403, "Accès réservé", str(exc))

    @app.get("/admin/planning", include_in_schema=False)
    def planning_home(request: Request) -> Response:
        try:
            user = planning_admin(request)
        except (LookupError, access.AccessDenied) as exc:
            return planning_refused(request, exc)
        lang = language(request)
        months = portail.MONTHS_EN if lang == langue.EN else portail.MONTHS
        today = date.today()
        with session() as db:
            survey, found = planning_rows(db, lang)
        drawn = planning.chart(
            found,
            today,
            day_of(lang),
            lambda x: langue.t(lang, x),
            lambda x, n: langue.tn(lang, x, n),
            lambda d, first: months[d.month - 1] + (" %d" % d.year if first or d.month == 1 else ""),
        )
        return screen(
            request,
            user,
            "Planning",
            "planning.html",
            lignes=[planning_line(r, lang, today) for r in found],
            graphe=drawn,
            tuiles=planning.tiles(found, today),
            proche=planning.SOON_DAYS,
            releve=day_of(lang)(planning.iso(survey.get("releve_le"))),
        )

    @app.get("/admin/planning/{project}", include_in_schema=False)
    def planning_project(request: Request, project: str, message: str = "", erreur: str = "") -> Response:
        try:
            user = planning_admin(request)
        except (LookupError, access.AccessDenied) as exc:
            return planning_refused(request, exc)
        lang = language(request)
        today = date.today()
        with session() as db:
            _, found = planning_rows(db, lang)
            row = next((r for r in found if r.key == project), None)
            if row is None:
                return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
            entries = [
                {
                    "le": portail.moment(x.at, lang == langue.EN),
                    "par": x.by,
                    "type": x.kind,
                    "texte": planning.said(x, lambda k: langue.t(lang, k), day_of(lang)),
                }
                for x in planning.journal(db, project)
            ]
        return screen(
            request,
            user,
            row.name,
            "planning_projet.html",
            ligne=planning_line(row, lang, today),
            etats=planning.STATES,
            journal=entries,
            aujourdhui=today.isoformat(),
            message=message[:300],
            erreur=erreur[:300],
            maximum=planning.MAX_STEP,
        )

    def planning_change(request: Request, project: str, token: str, change: Callable[[Session, User], object], done: str) -> Response:
        """A change of the Planning of a project, then back to its screen with what was said."""
        try:
            checked(request, token)
            user = planning_admin(request)
        except (LookupError, access.AccessDenied) as exc:
            return planning_refused(request, exc)
        back = base + "/admin/planning/%s?" % project
        with session() as db:
            try:
                change(db, user)
                db.commit()
            except AdminError as exc:
                db.rollback()
                return RedirectResponse(back + urlencode({"erreur": said(request, exc)}), status_code=303)
        LOG.info("Planning of %s changed by %s: %s", project, user.login, done)
        return RedirectResponse(back + urlencode({"message": langue.t(language(request), "Enregistré.")}), status_code=303)

    @app.post("/admin/planning/{project}", include_in_schema=False)
    def planning_save(
        request: Request,
        project: str,
        etat: str = Form(""),
        etape: str = Form(""),
        echeance: str = Form(""),
        prochain: str = Form(""),
        token: str = Form("", alias="csrf"),
    ) -> Response:
        names = Site.read(site).projects
        return planning_change(
            request,
            project,
            token,
            lambda db, user: planning.save(db, project, names, etat, etape, echeance, prochain, user, datetime.now()),
            "follow-up",
        )

    @app.post("/admin/planning/{project}/note", include_in_schema=False)
    def planning_note(request: Request, project: str, texte: str = Form(""), token: str = Form("", alias="csrf")) -> Response:
        names = Site.read(site).projects
        return planning_change(
            request, project, token, lambda db, user: planning.note(db, project, names, texte, user, datetime.now()), "note"
        )

    @app.post("/admin/planning/{project}/transfert", include_in_schema=False)
    def planning_handover(
        request: Request,
        project: str,
        depot: str = Form(""),
        livraison: str = Form(""),
        jour: str = Form(""),
        token: str = Form("", alias="csrf"),
    ) -> Response:
        names, survey = Site.read(site).projects, planning.surveyed(site)
        return planning_change(
            request,
            project,
            token,
            lambda db, user: planning.hand_over(db, project, names, survey, depot, livraison, jour, user, datetime.now()),
            "handover %s %s" % (depot, livraison),
        )

    @app.get("/exigences/{project}/export.md", include_in_schema=False)
    def export_requirements(request: Request, project: str) -> Response:
        with session() as db:
            try:
                known(request, project)
            except access.AccessDenied as exc:
                return refusal(request, who(request), 403, "Action refusée", str(exc))
            base_fr = modifications.surveyed(site).get(project, [])
            text = modifications.export(Site.read(site).projects[project], base_fr, modifications.changes(db, project), datetime.now())
        return PlainTextResponse(
            text,
            media_type="text/markdown; charset=utf-8",
            headers=dict(NO_CACHE, **{"Content-Disposition": 'attachment; filename="exigences-%s.md"' % project}),
        )

    def my_page(project: str = "", number: str = "", **query: str) -> str:
        found = {k: v for k, v in query.items() if v}
        return "%s/exigences/a-valider%s" % (base, "?" + urlencode(found) if found else "")

    @app.get("/exigences/a-valider", include_in_schema=False)
    def my_requirements(request: Request) -> Response:
        """What the PO has to answer, all their projects together (workshop of 21/10/2026, 00:37:16: « une visualisation
        de tous les requirements qui sont à valider par lui », « my requirements »): the requirements delivered in dev
        that wait for them, and those they sent back; validated or sent back from here, project by project. Functional
        ones only: a technical requirement goes to production on its tests (00:16:33)."""
        user = who(request)
        lang = language(request)
        projects = Site.read(site).projects
        mine = [k for k in projects if user.may_edit(k)]
        if not mine:
            return refusal(request, user, 403, "Action refusée", "Réservé aux PO.")
        groups = []
        with session() as db:
            known = modifications.read_together(db, mine)
            for project in mine:
                waiting = [
                    x
                    for x in requirements(request, db, project, known=known[project])
                    if x["etat"] in ("a-valider", "a-revoir") and exigences.type_exigence(x) == "fonctionnelle"
                ]
                if not waiting:
                    continue
                form_id = "valider-%s" % project
                groups.append(
                    {
                        "cle": project,
                        "nom": projects[project],
                        "id": form_id,
                        "formulaire": validation_form(form_id, project, user, lang, "mes"),  # its texts are escaped
                        "lignes": [
                            {
                                "numero": x["numero"],
                                "phrase": exigences._phrase_html(x, lang == langue.EN, gras=False),
                                "texte": exigences.phrase(x, lang == langue.EN),
                                "recherche": exigences.recherche(x),
                                "persona": x["persona"],
                                "ecran": x["fonction"],
                                "etat": langue.t(lang, exigences.ETATS[str(x["etat"])]),
                                "ton": exigences.TONS[str(x["etat"])],
                                "detail": x.get("detail") or "",
                                "livraison": x.get("livraison"),
                                # the screens before / after, where the PO validates (Damien, 26/10/2026)
                                "captures": exigences.avant_apres(
                                    x.get("captures") or [],
                                    lambda s: langue.t(lang, s),
                                    lambda s, n: langue.tn(lang, s, n),
                                    base + "/captures/",
                                ),
                            }
                            for x in waiting
                        ],
                    }
                )
        notice = {"valide": "Exigences validées.", "revoir": "Exigences renvoyées à revoir.", "rien": "Aucune exigence cochée."}.get(
            request.query_params.get("etat", ""), ""
        )
        return screen(
            request,
            user,
            "Mes exigences à valider",
            "a_valider.html",
            groupes=groups,
            aide_coche=portail.TICK_HELP,
            notice=langue.t(lang, notice) if notice else "",
        )

    @app.post("/exigences/{project}/valider", include_in_schema=False)
    async def requirements_validate(request: Request, project: str) -> Response:
        """The PO validates, in one go, the requirements delivered in dev they tried (workshop of 21/10/2026), with a
        justification for them all; from the Requirements tab, the delivery that brought them or My requirements to
        validate. Sending back is one at a time, from the card of the requirement (Bruno, 30/10/2026)."""
        form = await request.form()
        back = {"livraisons": deliveries_page, "mes": my_page}.get(str(form.get("retour", "")), requirements_page)
        with session() as db:
            try:
                checked(request, str(form.get("csrf", "")))
                user = editor(request, project)
            except access.AccessDenied as exc:
                return refusal(request, who(request), 403, "Action refusée", str(exc))
            numbers = [str(n) for n in form.getlist("numeros")]
            if not numbers:
                return RedirectResponse(back(project, etat="rien"), status_code=303)
            try:
                done = modifications.validate(
                    db, project, requirements(request, db, project), numbers, user, datetime.now(), str(form.get("justification", ""))
                )
                db.commit()
            except AdminError as exc:
                db.rollback()
                return refusal(request, user, 400, "Action refusée", said(request, exc))
            LOG.info("%d requirement(s) of %s validated by %s", done, project, user.login)
        return RedirectResponse(back(project, etat="valide"), status_code=303)

    def deliveries_page(project: str, number: str = "", **query: str) -> str:
        found = {k: v for k, v in query.items() if v}
        return "%s/projets/%s-livraisons.html%s" % (base, project, "?" + urlencode(found) if found else "")

    @app.get("/exigences/{project}/{number}", include_in_schema=False)
    def requirement_view(request: Request, project: str, number: str) -> Response:
        """The card of a requirement, read only, for everybody (Bruno, 30/10/2026); its PO edits it, deletes it with a
        reason, validates it or sends it back from there, each in a window. « ajouter » is the form of a new one."""
        if number == "ajouter":
            return requirement_form(request, project, number)
        with session() as db:
            try:
                user = known(request, project)
                x = modifications.find(requirements(request, db, project), number)
            except access.AccessDenied as exc:
                return refusal(request, who(request), 403, "Action refusée", str(exc))
            except AdminError as exc:
                return refusal(request, who(request), 404, "Page introuvable", said(request, exc))
            lang = language(request)
            name = Site.read(site).projects[project]
            notice = {
                "valide": "Exigence validée.",
                "revoir": "Exigence renvoyée à revoir.",
                "modifiee": "Exigence enregistrée.",
                "retablie": "Exigence rétablie.",
            }.get(request.query_params.get("etat", ""), "")
            title = "%s - %s" % (name, number)
            return screen(
                request,
                user,
                title,
                "exigence_vue.html",
                titre=title,
                f=card_of(lang, project, x),
                numero=number,
                cle=project,
                x=x,
                peut=user.may_edit(project),
                signoff=langue.t(lang, "Sign-off : %s, %s") % (langue.name(user, lang), portail.moment(datetime.now(), lang == langue.EN)),
                fonctionnalite=functionality(db, project, x),
                notice=langue.t(lang, notice) if notice else "",
                erreur=request.query_params.get("erreur", ""),
                liste=requirements_page(project, number),
            )

    @app.get("/exigences/{project}/{number}/fiche", include_in_schema=False)
    def requirement_card(request: Request, project: str, number: str) -> Response:
        """The card alone, frozen, for the window that opens on a requirement of the Deliveries tab or of My
        requirements to validate (hub.js, data-fiche): all it says, who validated it, when and why."""
        with session() as db:
            try:
                known(request, project)
                x = modifications.find(requirements(request, db, project), number)
            except access.AccessDenied, AdminError:
                return PlainTextResponse("", status_code=404)
            lang = language(request)
            body = TEMPLATES.get_template("exigence_fenetre.html").render(
                base=base, langue=lang, f=card_of(lang, project, x), cle=project, numero=number
            )
        return HTMLResponse(body, headers=NO_CACHE)

    @app.get("/exigences/{project}/{number}/justificatif", include_in_schema=False)
    def requirement_proof(request: Request, project: str, number: str) -> Response:
        """The screenshot the PO gave as proof when validating (Bruno, 30/10/2026): for whoever reads the project."""
        with session() as db:
            try:
                known(request, project)
            except access.AccessDenied:
                return PlainTextResponse("", status_code=404)
            row = modifications.changes(db, project).get(number)
            found = proof_file(project, row.validation_capture) if row is not None and row.validation_capture else None
        if found is None:
            return PlainTextResponse("", status_code=404)
        return FileResponse(
            found,
            media_type=PROOF_TYPES[found.suffix.lower()],
            headers={"Cache-Control": "private, max-age=3600", "Content-Disposition": "inline"},
        )

    @app.get("/exigences/{project}/{number}/modifier", include_in_schema=False)
    def requirement_form(request: Request, project: str, number: str) -> Response:
        with session() as db:
            try:
                user = editor(request, project)
            except access.AccessDenied as exc:
                return refusal(request, who(request), 403, "Action refusée", str(exc))
            if number == "ajouter":
                return requirement_screen(request, db, user, project, "", dict.fromkeys(modifications.FIELDS, ""))
            try:
                x = modifications.find(requirements(request, db, project), number)
            except AdminError as exc:
                return refusal(request, user, 404, "Page introuvable", said(request, exc))
            return requirement_screen(request, db, user, project, number, x)

    @app.post("/exigences/{project}/{number}/valider", include_in_schema=False)
    async def requirement_validate(request: Request, project: str, number: str) -> Response:
        """The PO signs off one requirement in its window (Bruno, 30/10/2026): who and when are taken from the session
        and the clock, the justification is required, a screenshot of the delivery may go with it as proof."""
        form = await request.form()
        with session() as db:
            try:
                checked(request, str(form.get("csrf", "")))
                user = editor(request, project)
            except access.AccessDenied as exc:
                return refusal(request, who(request), 403, "Action refusée", str(exc))
            now = datetime.now()
            saved_as = ""
            try:
                note = " ".join(str(form.get("justification", "")).split())
                if not note:
                    raise AdminError("Une justification est nécessaire pour valider une exigence.")
                upload = form.get("justificatif")
                if isinstance(upload, StarletteUpload) and upload.filename:  # what request.form() gives
                    saved_as = keep_proof(project, number, now, upload.filename, await upload.read(PROOF_MAX + 1))
                modifications.validate(db, project, requirements(request, db, project), [number], user, now, note, saved_as)
                db.commit()
            except AdminError as exc:
                db.rollback()
                if saved_as:
                    with contextlib.suppress(OSError):
                        (proofs_dir(project) / saved_as).unlink()
                return RedirectResponse(card_page(project, number, erreur=said(request, exc)), status_code=303)
            LOG.info("Requirement %s of %s validated by %s%s", number, project, user.login, " with a proof" if saved_as else "")
        return RedirectResponse(card_page(project, number, etat="valide"), status_code=303)

    @app.post("/exigences/{project}/{number}/revoir", include_in_schema=False)
    def requirement_review(
        request: Request, project: str, number: str, raison: str = Form(""), token: str = Form("", alias="csrf")
    ) -> Response:
        """The PO sends one requirement back « à revoir », with its own reason (Bruno, 30/10/2026: one at a time)."""
        with session() as db:
            try:
                checked(request, token)
                user = editor(request, project)
            except access.AccessDenied as exc:
                return refusal(request, who(request), 403, "Action refusée", str(exc))
            try:
                modifications.review(db, project, requirements(request, db, project), [number], user, datetime.now(), raison)
                db.commit()
            except AdminError as exc:
                db.rollback()
                return RedirectResponse(card_page(project, number, erreur=said(request, exc)), status_code=303)
            LOG.info("Requirement %s of %s sent back by %s", number, project, user.login)
        return RedirectResponse(card_page(project, number, etat="revoir"), status_code=303)

    def card_page(project: str, number: str, **query: str) -> str:
        found = {k: v for k, v in query.items() if v}
        return "%s/exigences/%s/%s%s" % (base, project, number, "?" + urlencode(found) if found else "")

    def proofs_dir(project: str) -> Path:
        return synchro.proofs_dir(settings, project)

    def proof_file(project: str, name: str) -> Optional[Path]:
        folder = proofs_dir(project).resolve()
        found = (folder / name).resolve()
        if found.parent != folder or found.suffix.lower() not in PROOF_TYPES or not found.is_file():
            return None
        return found

    def keep_proof(project: str, number: str, now: datetime, filename: str, data: bytes) -> str:
        """A screenshot given as proof of a validation: an image (PNG, JPEG, WebP or GIF, read in its first bytes,
        not its name), 5 Mo at most, kept under DATA_DIR/justificatifs/<project>/; returns its name there."""
        if len(data) > PROOF_MAX:
            raise AdminError("Le justificatif dépasse %d Mo.", PROOF_MAX // (1024 * 1024))
        kind = next((ext for ext, magic in PROOF_MAGIC if data.startswith(magic) and (ext != ".webp" or data[8:12] == b"WEBP")), None)
        if kind is None:
            raise AdminError("Le justificatif doit être une image (PNG, JPEG, WebP ou GIF).")
        if not modifications.NUMBER.fullmatch(number):
            raise AdminError("Exigence inconnue : %s.", number)
        folder = proofs_dir(project)
        folder.mkdir(parents=True, exist_ok=True)
        name = "%s-%s%s" % (number, now.strftime("%Y%m%d-%H%M%S"), kind)
        (folder / name).write_bytes(data)
        return name

    def functionality(db: Session, project: str, x: Mapping[str, object]) -> str:
        """Where the PO sees the requirement at work (Bruno, 30/10/2026: « View the functionality »): the Dev link of
        the project (its implementation, else its prototype), else its Proto link, at the screen the requirement
        names by an address (« /admin »); "" when the project has no active link."""
        found = Site.read(site)
        deployed = found.deployed(project)
        prototype = (found.depots.get(project) or {}).get("prototype")
        links = settings.online_links
        root = ""
        for depot, env in ((deployed, "dev"), (prototype, "proto")):
            if not depot:
                continue
            if links is not None:
                root = links.get(depot, "")
            else:
                stored = adresses.read(db).get(depot, {}).get(env)
                own_default = env == "proto" or depot != prototype  # a prototype's Dev has no address by default
                root = (
                    stored
                    if stored is not None
                    else ("http://localhost:%d" % found.ports[depot] if own_default and depot in found.ports else "")
                )
            if root:
                break
        if not root:
            return ""
        path = next(
            (
                p.strip()
                for p in str(x.get("ecran") or "").split(",")
                if p.strip().startswith("/") and not re.search(r"[{}<>:\s]", p.strip())
            ),
            "",
        )
        return root.rstrip("/") + path if path else root

    def card_of(lang: str, project: str, x: Mapping[str, object]) -> Dict[str, object]:
        """What the card of a requirement says, frozen (Bruno, 30/10/2026): its sentence and its fields, its state and
        why, who validated it, when and why, with the proof; who sent it back or cancelled it, and why; its screens
        before and after, its history. Texts already escaped where they are HTML."""
        english = lang == langue.EN

        def t(text: str) -> str:
            return langue.t(lang, text)

        def tn(text: str, n: int) -> str:
            return langue.tn(lang, text, n)

        def signed(found: object, why: str) -> Optional[Dict[str, str]]:
            if not isinstance(found, dict):
                return None
            return {
                "par": str(found.get("par") or ""),
                "quand": portail.moment(found.get("le"), english),
                "pourquoi": str(found.get(why) or ""),
            }

        found = x.get("validation")
        validation = signed(found, "justification")
        if validation is not None and isinstance(found, dict) and found.get("justificatif"):
            validation["justificatif"] = "%s/exigences/%s/%s/justificatif" % (base, project, x["numero"])
        state = str(x["etat"])
        carried = x.get("livraisons")
        deliveries = [int(pair[0]) for pair in carried] if isinstance(carried, list) else []
        return {
            "numero": x["numero"],
            "phrase": exigences._phrase_html(x, english),
            "etat": t(exigences.ETATS[state]),
            "ton": exigences.TONS[state],
            "type": t(exigences.TYPES[exigences.type_exigence(x)]),
            "persona": x.get("persona") or "",
            "ecran": x.get("fonction") or "",
            "sous": x.get("ecran") or "",
            "attendu": x.get("attendu") or "",
            "note": x.get("note") or "",
            "detail": x.get("detail") or "",
            "dates": exigences.dates(x, t, english),
            "tests": int(x.get("tests") or 0),  # type: ignore[call-overload]
            "livraisons": deliveries or ([x["livraison"]] if isinstance(x.get("livraison"), int) else []),
            "validation": validation,
            "renvoi": signed(x.get("renvoi"), "raison"),
            "annulation": signed(x.get("annulation"), "raison"),
            "captures": exigences.avant_apres(x.get("captures") or [], t, tn, base + "/captures/"),  # type: ignore[arg-type]
            "historique": exigences.historique(x, t, english),
        }

    def written_in(project: str, form_lang: str, values: Dict[str, str]) -> Tuple[str, Dict[str, str]]:
        """The language a new requirement is written in, and its fields in that language: the portal opens in English,
        a French PO writes in French (21/10/2026). The text typed decides, the page breaks a tie; the labels picked
        from the lists of the page are then said as the list of the text says them."""
        lang = modifications.guess_language(" ".join(values.get(f, "") for f in ("veux", "pour", "attendu")), form_lang)
        if lang == form_lang:
            return lang, values
        pool = labels(project, form_lang)
        out = dict(values)
        for field in ("persona", "fonction", "ecran", "role"):
            parts = (
                modifications.split_labels(values.get(field, ""), list(pool[field]) + list(pool["persona"]))
                if field != "fonction"
                else [values.get(field, "")]
            )
            out[field] = ", ".join(pool[field].get(p) or (pool["persona"].get(p) if field == "role" else None) or p for p in parts if p)
        return lang, out

    async def saved(
        request: Request, db: Session, user: User, project: str, number: str, values: Dict[str, str], links: Sequence[str] = ()
    ) -> str:
        """Add or change a requirement, translated at once into the other language; returns its number. links: the
        existing ones the PO confirmed as related to an added one."""
        lang = language(request)
        if number == "ajouter":
            lang, values = written_in(project, lang, values)
        base_lang = modifications.surveyed(langue.folder(site, lang)).get(project, [])
        if not values.get("role") and values.get("persona"):
            values = dict(values, role=modifications.roles_of(values["persona"], base_lang, lang))
        now = datetime.now()
        if number == "ajouter":
            clean = modifications.cleaned(values)
            other, complete = await translated(project, lang, clean, user)
            return modifications.add(db, project, base_lang, user, now, values, lang, other, complete, links)
        fields = modifications.changed_fields(base_lang, modifications.changes(db, project), number, values)
        other, complete = await translated(project, lang, fields, user)
        modifications.edit(db, project, base_lang, number, user, now, values, lang, other, complete)
        return number

    @app.post("/exigences/{project}/{number}", include_in_schema=False)
    async def requirement_save(request: Request, project: str, number: str) -> Response:
        form = await request.form()
        values = posted(form)
        added = number == "ajouter"
        with session() as db:
            try:
                checked(request, str(form.get("csrf", "")))
                user = editor(request, project)
            except access.AccessDenied as exc:
                return refusal(request, who(request), 403, "Action refusée", str(exc))
            try:
                number = await saved(request, db, user, project, number, values)
                db.commit()
            except AdminError as exc:
                db.rollback()
                shown = dict(values, annulee_ici=False, ajoutee_ici=number == "ajouter", etat="")
                return requirement_screen(request, db, user, project, "" if number == "ajouter" else number, shown, said(request, exc))
            LOG.info("Requirement %s of %s saved by %s", number, project, user.login)
        if added:
            return RedirectResponse(requirements_page(project, number), status_code=303)
        return RedirectResponse(card_page(project, number, etat="modifiee"), status_code=303)

    @app.post("/exigences/{project}/ajouter/verifier", include_in_schema=False)
    async def requirement_check(request: Request, project: str) -> Response:
        """The new requirement, not saved, challenged by the language model with the specifications and the active
        requirements of its project; the same screen comes back with the verdict, and the proposal of the model in the
        form when there is one."""
        form = await request.form()
        values = posted(form)
        lang = language(request)
        with session() as db:
            try:
                checked(request, str(form.get("csrf", "")))
                user = editor(request, project)
            except access.AccessDenied as exc:
                return refusal(request, who(request), 403, "Action refusée", str(exc))
            try:
                new = modifications.cleaned(values)
            except AdminError as exc:
                return requirement_screen(request, db, user, project, "", dict(values, ajoutee_ici=True), said(request, exc))
            active = [x for x in requirements(request, db, project) if x["etat"] != "annulee"]
        read = project_context(project)
        verdict = await llm.review(settings, new, active, lang, actor=user.login, about=project, project=read, call=llm_call)
        proposed = verdict.expected if verdict.expected and not new.get("attendu") else ""
        if proposed:  # left empty: the test case the model proposes, to read again and change at will (00:33:15)
            values = dict(values, attendu=proposed)
        if verdict.clear and not verdict.related:  # nothing to say: it is posted (workshop of 21/10/2026, 00:36:20)
            with session() as db:
                try:
                    number = await saved(request, db, user, project, "ajouter", values)
                    db.commit()
                except AdminError as exc:
                    db.rollback()
                    return requirement_screen(request, db, user, project, "", dict(values, ajoutee_ici=True), said(request, exc))
            LOG.info("Requirement %s of %s checked and saved by %s", number, project, user.login)
            return RedirectResponse(
                requirements_page(project, number, etat="verifiee-attendu" if proposed else "verifiee"), status_code=303
            )
        with session() as db:
            shown = dict(new, ajoutee_ici=True, **({"attendu": proposed} if proposed else {}))
            return requirement_screen(
                request,
                db,
                user,
                project,
                "",
                dict(shown, **(verdict.proposal or {})),
                check=check_view(lang, verdict, active, dict(new, attendu=proposed or new.get("attendu", "")), project, read),
            )

    @app.post("/exigences/{project}/ajouter/garder", include_in_schema=False)
    async def requirement_keep(request: Request, project: str) -> Response:
        """Keep the new requirement as typed: it is added, and each existing one that was ticked goes, cancelled with the
        number of the new one as its reason (deleted when it was added on the portal): annuler = in conflict with it,
        remplacer = repeated by it; lier = related to it, noted on the new one (workshop of 21/10/2026, 00:36:57)."""
        form = await request.form()
        values = posted(form)
        lang = language(request)
        with session() as db:
            try:
                checked(request, str(form.get("csrf", "")))
                user = editor(request, project)
            except access.AccessDenied as exc:
                return refusal(request, who(request), 403, "Action refusée", str(exc))
            base_lang = modifications.surveyed(langue.folder(site, lang)).get(project, [])
            now = datetime.now()
            active = {str(x["numero"]) for x in requirements(request, db, project) if x["etat"] != "annulee"}
            dropped = set(map(str, form.getlist("annuler"))) | set(map(str, form.getlist("remplacer")))
            links = [n for n in dict.fromkeys(map(str, form.getlist("lier"))) if n in active and n not in dropped]
            try:
                number = await saved(request, db, user, project, "ajouter", values, links)
                gone = {str(old): langue.t(lang, "En opposition avec %s") for old in form.getlist("annuler")}
                gone.update({str(old): langue.t(lang, "Remplacée par %s") for old in form.getlist("remplacer") if str(old) not in gone})
                for old, reason in gone.items():
                    modifications.remove(db, project, base_lang, old, user, now, reason % number)
                db.commit()
            except AdminError as exc:
                db.rollback()
                return requirement_screen(request, db, user, project, "", dict(values, ajoutee_ici=True), said(request, exc))
            LOG.info("Requirement %s of %s saved by %s, %d existing removed", number, project, user.login, len(gone))
        return RedirectResponse(requirements_page(project, number), status_code=303)

    @app.post("/exigences/{project}/{number}/supprimer", include_in_schema=False)
    def requirement_remove(
        request: Request, project: str, number: str, raison: str = Form(""), token: str = Form("", alias="csrf")
    ) -> Response:
        with session() as db:
            try:
                checked(request, token)
                user = editor(request, project)
            except access.AccessDenied as exc:
                return refusal(request, who(request), 403, "Action refusée", str(exc))
            base_lang = modifications.surveyed(langue.folder(site, language(request))).get(project, [])
            try:
                deleted = modifications.remove(db, project, base_lang, number, user, datetime.now(), raison)
                db.commit()
            except AdminError as exc:
                db.rollback()
                try:
                    modifications.find(requirements(request, db, project), number)
                except AdminError:
                    return refusal(request, user, 404, "Page introuvable", said(request, exc))
                return RedirectResponse(card_page(project, number, erreur=said(request, exc)), status_code=303)
            LOG.info("Requirement %s of %s %s by %s", number, project, "deleted" if deleted else "cancelled", user.login)
        return RedirectResponse(requirements_page(project, "" if deleted else number), status_code=303)

    @app.post("/exigences/{project}/{number}/retablir", include_in_schema=False)
    def requirement_restore(request: Request, project: str, number: str, token: str = Form("", alias="csrf")) -> Response:
        with session() as db:
            try:
                checked(request, token)
                user = editor(request, project)
                modifications.restore(db, project, number, user, datetime.now())
                db.commit()
            except access.AccessDenied as exc:
                return refusal(request, who(request), 403, "Action refusée", str(exc))
            except AdminError as exc:
                db.rollback()
                return refusal(request, user, 404, "Page introuvable", said(request, exc))
            LOG.info("Requirement %s of %s restored by %s", number, project, user.login)
        return RedirectResponse(card_page(project, number, etat="retablie"), status_code=303)

    # ---- The little man of the hub (Ctrl+Shift+B, Bruno 18/11/2026): agent.py ----

    def agent_window(
        request: Request, user: User, row: Optional[agent.NewProject], error: str = "", created: str = "", **more: Any
    ) -> HTMLResponse:
        lang = language(request)
        proposal = None
        if row is not None and row.state == agent.INTERVIEW and row.name:
            with session() as db:
                alike = agent.twin(row.name, agent_known(agent.framing(db) + agent.requests_of(db, user)))
            need = Markup(agent.need_html(row.need))  # noqa: S704  escaped
            proposal = {"name": row.name, "subject": row.subject, "personas": agent.card_personas(row), "need": need, "twin": alike}
        body = TEMPLATES.get_template("agent_fenetre.html").render(
            base=base,
            csrf=csrf(user),
            langue=lang,
            fil=agent.conversation_of(row) if row is not None else [],
            erreur=error,
            etat=row.state if row is not None else "",
            numero=row.id if row is not None else 0,
            proposition=proposal,
            cree=created,
            max_message=agent.MAX_MESSAGE,
            sujets=agent.TOPICS,
            couverts=agent.covered_of(row),
            finir=agent.FINISH,
            ignore=agent.UNKNOWN,
            sans_reponse=agent.unanswered(row),
            contact=settings.contact_mail,
            projets=Site.read(site).projects,
            **more,
        )
        return HTMLResponse(body, headers=NO_CACHE)

    def agent_known(framing: Sequence[agent.NewProject]) -> List[Dict[str, str]]:
        """What a new idea is compared with: the projects and those in framing, with what they are about."""
        written = site_files.decoded(site / "contexte-ia.json", {}) or {}
        about = {key: str((value or {}).get("besoin") or "") for key, value in written.items() if isinstance(value, dict)}
        return agent.existing(Site.read(site).projects, framing, about)

    def agent_open(request: Request, token: str) -> User:
        if not agent.available(settings, llm_call):
            raise access.AccessDenied("")
        return checked(request, token)

    @app.post("/agent", include_in_schema=False)
    def agent_start(request: Request, nouveau: str = Form(""), token: str = Form("", alias="csrf")) -> Response:
        """The window opens: the little man introduces himself and asks his first question (no model needed yet), or takes
        up the interview this person left open; nouveau=1: another idea."""
        try:
            user = agent_open(request, token)
        except access.AccessDenied:
            return PlainTextResponse("", status_code=404)
        lang = language(request)
        now = datetime.now()
        with session() as db:
            left = None if nouveau else agent.resume(db, user, now)
            if left is not None and (agent.begun(left) or left.lang == lang):
                return agent_window(request, user, left, repris=agent.begun(left))
            if nouveau:
                agent.abandon(db, user, now)
            row = agent.start(db, user, lang, langue.t(lang, agent.GREETING), langue.t(lang, agent.FIRST_QUESTION), now)
            db.commit()
            LOG.info("Agent opened by %s (interview %d)", user.login, row.id)
            return agent_window(request, user, row)

    agent_busy: Set[int] = set()  # the interviews whose answer is being prepared: one at a time (a double Enter)

    @app.post("/agent/{number}", include_in_schema=False)
    async def agent_answer(
        request: Request,
        number: int,
        message: str = Form(""),
        fin: str = Form(""),
        reessayer: str = Form(""),
        token: str = Form("", alias="csrf"),
    ) -> Response:
        try:
            user = agent_open(request, token)
        except access.AccessDenied:
            return PlainTextResponse("", status_code=404)
        text = " ".join(message.split())[: agent.MAX_MESSAGE] if "\n" not in message else message.strip()[: agent.MAX_MESSAGE]
        lang = language(request)
        finish = bool(fin)  # « J'ai tout dit » : the model concludes with what it has
        with session() as db:
            try:
                row = agent.interview(db, user, number)
            except AdminError as exc:
                return agent_window(request, user, None, said(request, exc))
            interview_lang = row.lang or lang
            spoken = agent.conversation_of(row)
            if finish and not text and not agent.begun(row):
                return agent_window(request, user, row, langue.t(lang, agent.NOTHING_SAID))
            if reessayer and agent.unanswered(row):
                text = spoken[-1]["texte"]  # the model did not answer: the same message, asked again
                finish = finish or text == langue.t(interview_lang, agent.FINISH)
            elif finish and not text:
                text = langue.t(interview_lang, agent.FINISH)
            if not text:
                return agent_window(request, user, row)
            if number in agent_busy:
                return agent_window(request, user, row, langue.t(lang, agent.BUSY))
            if not (agent.unanswered(row) and spoken[-1]["texte"] == text):
                spoken = spoken + [{"qui": "personne", "texte": text}]
            known = agent_known(agent.framing(db) + agent.requests_of(db, user))
            before = agent.covered_of(row)
        agent_busy.add(number)
        try:
            turn = await agent.reply(
                settings,
                spoken,
                known,
                interview_lang,
                actor=user.login,
                call=llm_call,
                before=before,
                finish=finish,
                ask=lambda question: langue.t(interview_lang, question),
            )
            with session() as db:
                try:
                    row = agent.interview(db, user, number)
                except AdminError as exc:  # left for another idea in another tab meanwhile
                    return agent_window(request, user, None, said(request, exc))
                agent.answer(row, text, turn, datetime.now())
                db.commit()
                same = next((x for x in known if turn.existing and x["id"] == turn.existing), None)
                return agent_window(request, user, row, langue.t(lang, turn.failure) if turn.failure else "", existant=same)
        finally:
            agent_busy.discard(number)

    @app.post("/agent/{number}/preciser", include_in_schema=False)
    def agent_more(request: Request, number: int, token: str = Form("", alias="csrf")) -> Response:
        """The person wants to say more before creating the project: the interview goes on."""
        try:
            user = agent_open(request, token)
        except access.AccessDenied:
            return PlainTextResponse("", status_code=404)
        with session() as db:
            try:
                row = agent.interview(db, user, number)
            except AdminError as exc:
                return agent_window(request, user, None, said(request, exc))
            if row.name:
                agent.reopen(row, datetime.now(), langue.t(row.lang, agent.WHAT_MORE))
                db.commit()
            return agent_window(request, user, row)

    @app.post("/agent/{number}/creer", include_in_schema=False)
    def agent_create(request: Request, number: int, token: str = Form("", alias="csrf")) -> Response:
        try:
            user = agent_open(request, token)
        except access.AccessDenied:
            return PlainTextResponse("", status_code=404)
        with session() as db:
            try:
                row = agent.create(db, user, number, list(Site.read(site).projects), datetime.now())
                db.commit()
            except AdminError as exc:
                db.rollback()
                found = db.get(agent.NewProject, number)  # never the interview of somebody else
                return agent_window(request, user, found if found and found.created_login == user.login else None, said(request, exc))
            LOG.info("Request %s sent by %s through the agent", row.key, user.login)
            return agent_window(request, user, row, created=str(row.key))

    def framing_cards(db: Session, user: User, lang: str) -> str:
        """The end of the cards of the home page: the projects in framing, drawn like the others, then, apart, the
        requests of the person that nobody accepted yet (theirs alone; a tech admin has all of them in their menu)."""
        counts = agent.transcript_counts(db)
        shown = request_cards(db, agent.framing(db), counts, lang)
        mine = request_cards(db, agent.requests_of(db, user), counts, lang)
        title = exigences.e(langue.t(lang, "Mes demandes"))
        apart = '\n<section class="mes-demandes"><h2>%s</h2>\n<div class="projets">%s</div></section>' % (title, mine) if mine else ""
        return shown + HOME_CARDS + apart

    def request_cards(db: Session, rows: Sequence[agent.NewProject], counts: Dict[int, int], lang: str) -> str:
        english = lang == langue.EN
        out = []
        for row in rows:
            waiting = row.state == agent.REQUEST
            found = agent.card(db, row, counts)
            href = "%s/cadrage/%s" % (base, exigences.e(found.key))
            figures = "<div><dt>%s</dt><dd>%d</dd></div><div><dt>%s</dt><dd>%d</dd></div>" % (
                exigences.e(langue.t(lang, "Personas")),
                len(found.personas),
                exigences.e(langue.t(lang, "Transcripts")),
                found.transcripts,
            )
            out.append(
                '<article class="projet"%s data-projet="%s">\n  <div class="projet-head">'
                '<span class="projet-nom"><a href="%s">%s</a></span></div>\n  <span class="etiquettes">'
                '<span class="badge badge-%s statut">%s</span></span>\n  <p class="projet-sujet">%s</p>\n'
                '  <dl class="chiffres-carte">%s</dl>\n  <div class="projet-pied"><span class="small muted">%s</span>\n'
                '    <a class="btn btn-secondary btn-sm" href="%s">%s</a></div>\n</article>'
                % (
                    "" if waiting else ' data-statut="%s"' % statuts.CADRAGE,  # a request is not counted by the tiles
                    exigences.e(found.key),
                    href,
                    exigences.e(found.name),
                    "warning" if waiting else statuts.TONS[statuts.CADRAGE],
                    exigences.e(langue.t(lang, "À valider par l'équipe" if waiting else statuts.LIBELLES[statuts.CADRAGE])),
                    exigences.e(found.subject),
                    figures,
                    exigences.e(langue.t(lang, "Proposé le %s par %s") % (portail.day(found.created_at, english), found.created_by)),
                    href,
                    exigences.e(langue.t(lang, "Ouvrir")),
                )
            )
        return "".join(out)

    def framing_screen(request: Request, key: str, message: str = "", error: str = "", status: int = 200) -> Response:
        user = who(request)
        if settings.online_links is not None:
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        lang = language(request)
        english = lang == langue.EN
        with session() as db:
            try:
                row = agent.of_key(db, key, user)
            except AdminError:
                return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
            found = agent.card(db, row)
            listed = [
                {"id": x.id, "name": x.name, "by": x.by, "le": portail.day(x.at, english), "taille": len(x.text)}
                for x in agent.transcripts(db, row)
            ]
            text = agent.dev_prompt(site, found, agent.transcripts(db, row))
            return screen(
                request,
                user,
                found.name,
                "cadrage.html",
                status=status,
                projet=found,
                cree_le=portail.day(found.created_at, english),
                besoin=Markup(agent.need_html(found.need)),  # noqa: S704  escaped
                modifiable=agent.may_change(user, row),
                en_attente=row.state == agent.REQUEST,
                validable=row.state == agent.REQUEST and user.is_tech_admin,
                transcripts=listed,
                prompt=text,
                fil=agent.conversation_of(row),
                message=message,
                erreur=error,
            )

    def framing_page(key: str, **query: str) -> str:
        return "%s/cadrage/%s%s" % (base, key, "?" + urlencode(query) if query else "")

    @app.get("/cadrage/{key}", include_in_schema=False)
    def framing_home(request: Request, key: str, message: str = "", erreur: str = "") -> Response:
        return framing_screen(request, key, message[:300], erreur[:300])

    @app.get("/cadrage/{key}/prompt.md", include_in_schema=False)
    def framing_prompt(request: Request, key: str) -> Response:
        user = who(request)
        if settings.online_links is not None:
            return PlainTextResponse("", status_code=404)
        with session() as db:
            try:
                row = agent.of_key(db, key, user)
            except AdminError:
                return PlainTextResponse("", status_code=404)
            text = agent.dev_prompt(site, agent.card(db, row), agent.transcripts(db, row))
        return PlainTextResponse(
            text,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="%s-prompt-prototype.md"' % key, **NO_CACHE},
        )

    async def framing_change(request: Request, key: str, change: Callable[[Session, User, Any, Any], Awaitable[str]]) -> Response:
        form = await request.form()
        try:
            user = checked(request, str(form.get("csrf", "")))
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        if settings.online_links is not None:
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        with session() as db:
            try:
                row = agent.of_key(db, key, user)
                done = await change(db, user, row, form)
                db.commit()
            except AdminError as exc:
                db.rollback()
                return framing_screen(request, key, error=said(request, exc), status=400)
        return RedirectResponse(framing_page(key, message=langue.t(language(request), done)), status_code=303)

    @app.post("/cadrage/{key}", include_in_schema=False)
    async def framing_save(request: Request, key: str) -> Response:
        async def change(db: Session, user: User, row: Any, form: Any) -> str:
            agent.save_need(row, user, str(form.get("nom", "")), str(form.get("sujet", "")), str(form.get("besoin", "")), datetime.now())
            return "Enregistré."

        return await framing_change(request, key, change)

    @app.post("/cadrage/{key}/transcripts", include_in_schema=False)
    async def framing_transcript(request: Request, key: str) -> Response:
        async def change(db: Session, user: User, row: Any, form: Any) -> str:
            text, name = str(form.get("texte", "") or ""), str(form.get("nom", "") or "")
            upload = form.get("fichier")
            if isinstance(upload, StarletteUpload) and upload.filename:
                data = await upload.read(agent.MAX_TRANSCRIPT * 4 + 1)
                text = agent.transcript_text(data, upload.filename)
                name = name or upload.filename
            agent.add_transcript(db, row, user, name, text, datetime.now())
            return "Transcript ajouté."

        return await framing_change(request, key, change)

    @app.post("/cadrage/{key}/valider", include_in_schema=False)
    async def framing_accept(request: Request, key: str) -> Response:
        async def change(db: Session, user: User, row: Any, form: Any) -> str:
            agent.accept(row, user, datetime.now())
            LOG.info("Request %s accepted by %s", key, user.login)
            return "Demande validée : le projet est sur l'accueil, en cadrage."

        return await framing_change(request, key, change)

    @app.get("/admin/demandes", include_in_schema=False)
    def requests_home(request: Request) -> Response:
        """Every request made to Bruno that waits for a tech admin, apart from the home page (Bruno, 03/12/2026)."""
        user = who(request)
        if settings.online_links is not None:
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        if not user.is_tech_admin:
            return refusal(request, user, 403, "Accès réservé", "Seul le tech admin voit toutes les demandes.")
        english = language(request) == langue.EN
        with session() as db:
            listed = [
                {"key": x.key, "name": x.name, "subject": x.subject, "by": x.created_by, "le": portail.day(x.created_at, english)}
                for x in agent.requests(db)
            ]
        return screen(request, user, "Demandes", "demandes_bonhomme.html", demandes=listed)

    @app.post("/cadrage/{key}/supprimer", include_in_schema=False)
    async def framing_delete(request: Request, key: str) -> Response:
        """Its creator or a tech admin removes the project in framing (Bruno, 18/11/2026); back to the home page."""
        form = await request.form()
        try:
            user = checked(request, str(form.get("csrf", "")))
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        if settings.online_links is not None:
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        with session() as db:
            try:
                row = agent.of_key(db, key, user)
            except AdminError:
                return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
            try:
                agent.delete(row, user, datetime.now())
            except AdminError as exc:
                return framing_screen(request, key, error=said(request, exc), status=400)
            db.commit()
        LOG.info("Project %s in framing deleted by %s", key, user.login)
        return RedirectResponse("%s/index.html" % base, status_code=303)

    @app.post("/cadrage/{key}/transcripts/{number}/retirer", include_in_schema=False)
    async def framing_transcript_remove(request: Request, key: str, number: int) -> Response:
        async def change(db: Session, user: User, row: Any, form: Any) -> str:
            agent.remove_transcript(db, row, user, number)
            return "Transcript retiré."

        return await framing_change(request, key, change)

    def addresses_now() -> adresses.Addresses:
        """The links Monitoring reads: every one set, active or not (adresses.monitored, 01/12/2026)."""
        with session() as db:
            return adresses.monitored(db)

    catalogues = droits_apps.Catalogues()  # the catalogues of the rights of the applications, kept five minutes

    def rights_apps() -> List[droits_apps.App]:
        """The applications of the environment of the hub and their catalogue of rights (07/12/2026); never online."""
        if settings.online_links is not None:
            return []
        found = [x for x in flotte.targets(Site.read(site), addresses_now()) if x.project]  # the hub too (task 10)
        caller = rights_caller or droits.call
        return droits_apps.apps_of(found, settings.env, settings.monitoring_token, caller, time.monotonic(), catalogues)

    app.state.rights_apps = rights_apps

    @app.get("/monitoring.html", include_in_schema=False)
    def fleet(request: Request, env: str = "") -> Response:
        """The state of every application of the projects (their links) and of HUB_MONITORING, read now; for the tech
        admin (Tech admin menu, 21/10/2026); not online: nothing to read there. env: one environment only (Bruno,
        01/12/2026: « un filtre DEV/PROD »), the others not read."""
        user = who(request)
        if settings.online_links is not None:
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        if not user.is_tech_admin:
            return refusal(request, user, 403, "Accès réservé", "Le monitoring est réservé au tech admin.")
        env = env if env in dict(flotte.ENVS) else ""
        lines = flotte.read(settings, monitor, Site.read(site), addresses_now(), env)
        return screen(request, user, "Applications", "monitoring.html", lignes=lines, etat=flotte.overall(lines), filtre=env)

    @app.get("/admin/logs", include_in_schema=False)
    def app_logs(
        request: Request,
        appli: str = "",
        env: str = "",
        vue: str = "",
        niveau: str = "",
        q: str = "",
        erreurs: str = "",
        tout: str = "",
    ) -> Response:
        """The logs of one application in one environment (20/11/2026), read now at its /health/logs with the monitoring
        token: the end of its technical journal, by level and by words searched, and apart (vue) the output of its
        start and its settings (03/12/2026). An application that did not start answers from its rescue page and opens
        on the output of its start, the successful calls of the health checks hidden unless tout (07/12/2026). For the
        tech admin; not online."""
        user = who(request)
        if settings.online_links is not None:
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        if not user.is_tech_admin:
            return refusal(request, user, 403, "Accès réservé", "Les logs sont réservés au tech admin.")
        found = flotte.targets(Site.read(site), addresses_now(), settings.monitored, settings.own_env)
        if appli and not env:  # chosen in the list, without an environment: its last one, production when it has it
            env = next((x.envs[-1][0] for x in flotte.groups(found) if x.key == appli), "")
        chosen = flotte.target_of(found, appli, env)
        read = logs_reader(chosen.url, settings.monitoring_token) if chosen else None
        start, hidden = flotte.startup_view(read, everything=bool(tout)) if read else ([], 0)
        journal = logs.view(read.journal, niveau or ("error" if erreurs else ""), q) if read else None
        return screen(
            request,
            user,
            "Logs",
            "logs.html",
            applis=flotte.groups(found),
            choisie=chosen,
            lu=read,
            env_dit=dict(flotte.ENVS).get(env, ""),
            vue=vue if vue in ("journal", "demarrage", "reglages") else "demarrage" if read and read.running is False else "journal",
            demarrage=start,
            masquees=hidden,
            tout=bool(tout),
            essai=flotte.tried_since(read) if read else False,
            journal=journal,
            comptes={
                "journal": (logs.view(read.journal) if q else journal).counts[""] if read and journal else 0,
                "demarrage": len(start),
                "reglages": len(read.variables) if read else 0,
            },
        )

    @app.get("/admin/logs/reglages", include_in_schema=False)
    def app_settings_compared(request: Request, appli: str = "") -> Response:
        """The settings of one application in each of its environments side by side, the differences first said
        (Bruno, 01/12/2026: « l'écart de réglages entre dev et prod »): read now at each /health/logs, in parallel;
        secrets never shown. For the tech admin; not online."""
        user = who(request)
        if settings.online_links is not None:
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        if not user.is_tech_admin:
            return refusal(request, user, 403, "Accès réservé", "Les logs sont réservés au tech admin.")
        # dev and prod side by side, like the sync: an exception to a hub reading its own environment (07/12/2026)
        found = [x for x in flotte.targets(Site.read(site), addresses_now(), settings.monitored) if flotte.key_of(x) == appli]
        with ThreadPoolExecutor(max_workers=max(1, len(found))) as pool:
            reads = list(pool.map(lambda x: logs_reader(x.url, settings.monitoring_token), found))
        rows = flotte.compared(reads)
        return screen(
            request,
            user,
            "Logs",
            "logs_reglages.html",
            appli=appli,
            nom=found[0].name if found else appli,
            colonnes=[(dict(flotte.ENVS).get(x.env, "") or x.name, r) for x, r in zip(found, reads, strict=True)],
            lignes=sorted(rows, key=lambda x: not x.differs),
            ecarts=sum(1 for x in rows if x.differs),
        )

    @app.get("/health/flotte", include_in_schema=False)
    def watchdog_fleet(request: Request) -> Response:
        """What the watchdog run by Jenkins checks (23/11/2026): the applications, the maintenance windows, the
        deliveries under way; at the monitoring token only, never online."""
        if settings.online_links is not None or not monitoring.token_ok(settings, request.headers):
            return JSONResponse({"detail": "monitoring token"}, status_code=403)
        with session() as db:
            found = incidents.fleet(db, Site.read(site), adresses.monitored(db), settings.monitored, datetime.now(), settings.own_env)
        return JSONResponse(found, headers={"Cache-Control": "no-store"})

    @app.post("/health/incidents", include_in_schema=False)
    async def watchdog_pass(request: Request) -> Response:
        """The pass of the watchdog and its incidents (23/11/2026), at the monitoring token only."""
        if settings.online_links is not None or not monitoring.token_ok(settings, request.headers):
            return JSONResponse({"detail": "monitoring token"}, status_code=403)
        try:
            body = json.loads(await request.body() or b"{}")
        except ValueError:
            return JSONResponse({"detail": "JSON"}, status_code=400)
        with session() as db:
            try:
                count = incidents.record(db, body, datetime.now(), Site.read(site).projects)
                db.commit()
            except AdminError as exc:
                db.rollback()
                return JSONResponse({"detail": exc.text % exc.values if exc.values else exc.text}, status_code=400)
        LOG.info("Watchdog pass received: %d incident(s)", count)
        return JSONResponse({"recus": count})

    @app.post("/health/atelier", include_in_schema=False)
    async def atelier_request(request: Request) -> Response:
        """The Atelier IA declares the application its PO makes (10/12/2026): a request of a new project, at the
        monitoring token only, never online. The PO is the one the Atelier knows."""
        if settings.online_links is not None or not monitoring.token_ok(settings, request.headers):
            return JSONResponse({"detail": "monitoring token"}, status_code=403)
        raw = await request.body()
        try:
            body = json.loads(raw.decode("utf-8")) if len(raw) <= 64_000 else None
        except ValueError:
            body = None
        if not isinstance(body, dict):
            return JSONResponse({"detail": "JSON"}, status_code=400)
        with session() as db:
            try:
                row = agent.declared(db, body, list(Site.read(site).projects), datetime.now())
                db.commit()
            except AdminError as exc:
                db.rollback()
                return JSONResponse({"detail": exc.text % exc.values if exc.values else exc.text}, status_code=400)
            answer = {"cle": row.key, "etat": row.state, "adresse": "/cadrage/%s" % row.key}
        LOG.info("Atelier IA declared the project %s", answer["cle"])
        return JSONResponse(answer, headers={"Cache-Control": "no-store"})

    @app.post(survey.HUB_PATH, include_in_schema=False)
    async def survey_of_application(request: Request) -> Response:
        """The survey of the month offered inside another application (bnp-shared 0.36.0, 03/12/2026), at the monitoring
        token only, never online; the person is the one that application knows. Nothing of an answer is logged."""
        if settings.online_links is not None or not monitoring.token_ok(settings, request.headers):
            return JSONResponse({"detail": "monitoring token"}, status_code=403)
        raw = await request.body()
        try:
            body = json.loads(raw.decode("utf-8")) if len(raw) <= 2 * survey.MAX_BODY else None
        except ValueError:
            body = None

        def work() -> Tuple[int, Dict[str, object]]:
            with session() as db:
                try:
                    found, kept = sondage.asked(db, body, today(), datetime.now())
                    db.commit()
                except AdminError as exc:
                    db.rollback()
                    text = langue.t(langue.EN, exc.text)
                    return 400, {"detail": text % exc.values if exc.values else text}
            if kept and isinstance(body, dict):
                LOG.info("Survey of %s answered in %s", sondage.month_of(today()), re.sub(r"[^A-Za-z0-9_-]", "", str(body.get("app", ""))))
            return 200, found

        status, content = await asyncio.to_thread(work)
        return JSONResponse(content, status_code=status, headers={"Cache-Control": "no-store"})

    def incidents_choices() -> Dict[str, str]:
        """The applications a maintenance window names: the hub, then those of the Monitoring page."""
        found = flotte.groups(flotte.targets(Site.read(site), addresses_now(), settings.monitored, settings.own_env))
        return {"hub": "IA Hub", **{x.key: x.name for x in found}}

    def incidents_screen(request: Request, user: User, message: str = "", erreur: str = "", status: int = 200) -> HTMLResponse:
        lang, now = language(request), datetime.now()
        english = lang == langue.EN
        with session() as db:
            rows = incidents.history(db, now)
            windows = incidents.maintenances(db, now - timedelta(days=7))[-30:]
            seen = incidents.last_pass(db, now)
            lines = [incident_line(x, now, english) for x in rows]
            plages = [
                {
                    "x": m,
                    "debut": portail.moment(m.starts_at, english),
                    "fin": portail.moment(m.ends_at, english),
                    "en_cours": m.starts_at <= now < m.ends_at,
                    "finie": m.ends_at <= now,
                }
                for m in windows
            ]
            counted = incidents.tiles(rows, now)
        mttr = counted["retablissement"]
        proposed = [x for x in lines if x["x"].state == "propose"]
        under_way = sorted((x for x in lines if x["x"].state in incidents.OPEN), key=lambda x: (x["x"].priority, x["x"].started_at))
        done = [x for x in lines if x["x"].state not in incidents.OPEN and x["x"].state != "propose"]
        return screen(
            request,
            user,
            "Incidents",
            "incidents.html",
            status=status,
            propositions=proposed,
            en_cours=under_way,
            historique=done,
            ouvrir=request.query_params.get("ouvrir") == "1",  # from the dashboard (07/12/2026)
            plages=plages,
            tuiles=counted,
            retablissement=incidents.said_duration(mttr, english) if mttr is not None else "",
            passage=seen,
            passage_le=portail.moment(seen.at, english) if seen.at else "",
            passage_depuis=incidents.said_duration(incidents.duration(seen.at, None, now), english) if seen.at else "",
            choix=incidents_choices(),
            envs=flotte.ENVS[1:],
            natures=incidents.KINDS,
            causes=incidents.CAUSES,
            actions_dites=incidents.ACTIONS,
            teams_dits=incidents.TOLD,
            **incident_words(),
            message=message,
            erreur=erreur,
            maintenant=now.strftime("%Y-%m-%dT%H:%M"),
        )

    def incident_words() -> Dict[str, Any]:
        return {
            "etats": incidents.STATES,
            "categories": incidents.CATEGORIES,
            "origines": incidents.ORIGIN_LABELS,
            "codes_resolu": incidents.RESOLVED_CODES,
            "codes_pas": incidents.NOT_INCIDENT_CODES,
        }

    def incident_line(x: Incident, now: datetime, english: bool) -> Dict[str, Any]:
        return {
            "x": x,
            "debut": portail.moment(x.started_at, english),
            "fin": portail.moment(x.ended_at, english) if x.ended_at else "",
            "duree": incidents.said_duration(incidents.duration(x.started_at, x.ended_at, now), english),
            "actions": incidents.entries(x.actions),
            "teams": incidents.entries(x.told),
        }

    def tech_admin_names(db: Session) -> Dict[str, str]:
        return {p.login: p.name or p.login for p in access.people(db, settings.tech_admins) if p.role == access.TECH_ADMIN}

    def incident_card(request: Request, user: User, number: int, reading: bool, message: str = "", erreur: str = "") -> Response:
        lang, now = language(request), datetime.now()
        english = lang == langue.EN
        with session() as db:
            row = db.get(Incident, number)
            # the PO reads only what is an incident of his project: no proposal, nothing requalified (final review)
            hidden = not row.project or not user.may_edit(row.project) or row.state not in incidents.COUNTED if row else True
            if row is None or (reading and hidden):
                return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
            notes = incidents_suivi.notes_of(db, number)
            admins = {} if reading else tech_admin_names(db)
            line = incident_line(row, now, english)
        return screen(
            request,
            user,
            "Incident n° %d" % number,
            "incident_fiche.html",
            l=line,
            notes=[{"n": n, "le": portail.moment(n.at, english)} for n in notes],
            lecture=reading,
            admins=admins,
            moment=lambda when: portail.moment(when, english) if when else "",
            natures=incidents.KINDS,
            causes=incidents.CAUSES,
            actions_dites=incidents.ACTIONS,
            teams_dits=incidents.TOLD,
            **incident_words(),
            message=message,
            erreur=erreur,
        )

    @app.get("/admin/incidents", include_in_schema=False)
    def incidents_home(request: Request, message: str = "", erreur: str = "") -> Response:
        """The Incidents screen of the tech admin (23/11/2026): the proposals to validate, what is under way, the history,
        the watchdog and the maintenance windows (07/12/2026: the follow-up, incidents_suivi.py)."""
        user = who(request)
        if settings.online_links is not None:
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        if not user.is_tech_admin:
            return refusal(request, user, 403, "Accès réservé", "Les incidents sont réservés au tech admin.")
        return incidents_screen(request, user, message=message[:300], erreur=erreur[:300])

    @app.get("/admin/incidents/{number}", include_in_schema=False)
    def incident_page(request: Request, number: int, message: str = "", erreur: str = "") -> Response:
        """The card of an incident for the tech admin, with its gestures (07/12/2026)."""
        user = who(request)
        if settings.online_links is not None:
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        if not user.is_tech_admin:
            return refusal(request, user, 403, "Accès réservé", "Les incidents sont réservés au tech admin.")
        return incident_card(request, user, number, False, message[:300], erreur[:300])

    @app.get("/incidents/{number}", include_in_schema=False)
    def incident_read(request: Request, number: int) -> Response:
        """The card of an incident for the PO of its project, to read only (07/12/2026); the tech admin goes to his own."""
        user = who(request)
        if settings.online_links is not None:
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        if user.is_tech_admin:
            return RedirectResponse("%s/admin/incidents/%d" % (base, number), status_code=303)
        return incident_card(request, user, number, True)

    async def incidents_change(request: Request, change: Callable[[Session, User, Any], Any], back: str = "/admin/incidents") -> Response:
        """A gesture of the tech admin; change returns its message, or (message, the page to go back to)."""
        form = await request.form()
        user = who(request)
        if settings.online_links is not None:
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        try:
            checked(request, str(form.get("csrf", "")))
            user = admin_only(request)
        except access.AccessDenied as exc:
            return refusal(request, user, 403, "Action refusée", str(exc))
        with session() as db:
            try:
                done = change(db, user, form)
                db.commit()
            except AdminError as exc:
                db.rollback()
                return RedirectResponse(base + back + "?" + urlencode({"erreur": said(request, exc)}), status_code=303)
        text, back = done if isinstance(done, tuple) else (done, back)
        return RedirectResponse(base + back + "?" + urlencode({"message": langue.t(language(request), text)}), status_code=303)

    def level(form: Any, name: str) -> int:
        try:
            return int(str(form.get(name, "")))
        except ValueError:
            raise AdminError("Impact et urgence vont de 1 (haut) à 3 (bas).") from None

    @app.post("/admin/incidents/ouvrir", include_in_schema=False)
    async def incident_open(request: Request) -> Response:
        def change(db: Session, user: User, form: Any) -> Tuple[str, str]:
            appli, env = str(form.get("appli", "")), str(form.get("env", ""))
            if appli not in incidents_choices():
                raise AdminError("Application inconnue.")
            row = incidents_suivi.open_incident(
                db,
                key=appli if appli == "hub" and not env else "%s:%s" % (appli, env or "prod"),
                project=incidents.project_of_key(appli, Site.read(site).projects),
                env=env,
                category=str(form.get("categorie", "")),
                impact=level(form, "impact"),
                urgency=level(form, "urgence"),
                title=str(form.get("titre", "")),
                detail=str(form.get("detail", "")),
                starts=str(form.get("debut", "")),
                user=user,
                now=datetime.now(),
            )
            LOG.info("Incident %d opened by %s", row.id, user.login)
            return "Incident ouvert.", "/admin/incidents/%d" % row.id

        return await incidents_change(request, change)

    def gesture(number: int, what: str, act: Callable[[Session, User, Any, datetime], Any], message: str, back: str = "card") -> Callable:
        async def route(request: Request) -> Response:
            def change(db: Session, user: User, form: Any) -> str:
                act(db, user, form, datetime.now())
                LOG.info("Incident %d: %s by %s", number, what, user.login)
                return message

            where = "/admin/incidents/%d" % number if back == "card" else "/admin/incidents"
            return await incidents_change(request, change, where)

        return route

    @app.post("/admin/incidents/{number}/valider", include_in_schema=False)
    async def incident_validate(request: Request, number: int) -> Response:
        act = lambda db, user, form, now: incidents_suivi.validate(db, number, str(form.get("categorie", "")), user, now)  # noqa: E731
        return await gesture(number, "validated", act, "Proposition validée.", "list")(request)

    @app.post("/admin/incidents/{number}/reclasser", include_in_schema=False)
    async def incident_reclassify(request: Request, number: int) -> Response:
        act = lambda db, user, form, now: incidents_suivi.reclassify(db, number, str(form.get("categorie", "")), user, now)  # noqa: E731
        where = "card" if str((await request.form()).get("retour", "")) == "fiche" else "list"
        return await gesture(number, "reclassified", act, "Catégorie changée.", where)(request)

    @app.post("/admin/incidents/{number}/ecarter", include_in_schema=False)
    async def incident_dismiss(request: Request, number: int) -> Response:
        def act(db: Session, user: User, form: Any, now: datetime) -> Any:
            return incidents_suivi.not_an_incident(db, number, str(form.get("code", "")), str(form.get("note", "")), user, now)

        return await gesture(number, "dismissed", act, "Proposition écartée : ce n'était pas un incident.", "list")(request)

    @app.post("/admin/incidents/{number}/champs", include_in_schema=False)
    async def incident_fields(request: Request, number: int) -> Response:
        def act(db: Session, user: User, form: Any, now: datetime) -> Any:
            if form.get("categorie"):  # the Classement form of the card says the category too (07/12/2026)
                incidents_suivi.reclassify(db, number, str(form.get("categorie", "")), user, now)
            return incidents_suivi.set_fields(
                db,
                number,
                impact=level(form, "impact"),
                urgency=level(form, "urgence"),
                assigned_to=str(form.get("assigne", "")),
                user=user,
                now=now,
                tech_admins=tech_admin_names(db),
            )

        return await gesture(number, "fields changed", act, "Incident mis à jour.")(request)

    @app.post("/admin/incidents/{number}/etat", include_in_schema=False)
    async def incident_move(request: Request, number: int) -> Response:
        act = lambda db, user, form, now: incidents_suivi.move(db, number, str(form.get("etat", "")), user, now)  # noqa: E731
        return await gesture(number, "moved", act, "Incident mis à jour.")(request)

    @app.post("/admin/incidents/{number}/note", include_in_schema=False)
    async def incident_note(request: Request, number: int) -> Response:
        act = lambda db, user, form, now: incidents_suivi.add_note(db, number, str(form.get("texte", "")), user, now)  # noqa: E731
        return await gesture(number, "note added", act, "Note ajoutée.")(request)

    @app.post("/admin/incidents/{number}/resoudre", include_in_schema=False)
    async def incident_resolve(request: Request, number: int) -> Response:
        def act(db: Session, user: User, form: Any, now: datetime) -> Any:
            return incidents_suivi.resolve(db, number, str(form.get("code", "")), str(form.get("note", "")), user, now)

        return await gesture(number, "resolved", act, "Incident résolu.")(request)

    @app.post("/admin/incidents/{number}/pas-un-incident", include_in_schema=False)
    async def incident_not_one(request: Request, number: int) -> Response:
        def act(db: Session, user: User, form: Any, now: datetime) -> Any:
            return incidents_suivi.not_an_incident(db, number, str(form.get("code", "")), str(form.get("note", "")), user, now)

        return await gesture(number, "not an incident", act, "Requalifié : ce n'était pas un incident.")(request)

    @app.post("/admin/incidents/maintenance", include_in_schema=False)
    async def maintenance_declare(request: Request) -> Response:
        def change(db: Session, user: User, form: Any) -> str:
            row = incidents.declare(
                db,
                str(form.get("appli", "")),
                str(form.get("env", "")),
                str(form.get("debut", "")),
                str(form.get("fin", "")),
                str(form.get("raison", "")),
                incidents_choices(),
                user,
                datetime.now(),
            )
            LOG.info("Maintenance of %s %s declared by %s", row.key, row.env or "all", user.login)
            return "Maintenance enregistrée."

        return await incidents_change(request, change)

    @app.post("/admin/incidents/maintenance/{number}/annuler", include_in_schema=False)
    async def maintenance_cancel(request: Request, number: int) -> Response:
        def change(db: Session, user: User, form: Any) -> str:
            incidents.cancel(db, number, datetime.now())
            LOG.info("Maintenance %d cancelled by %s", number, user.login)
            return "Maintenance annulée."

        return await incidents_change(request, change)

    @app.post("/admin/incidents/{number}/clore", include_in_schema=False)
    async def incident_close(request: Request, number: int) -> Response:
        """Kept for the pages opened before 07/12/2026: resolved, « Corrigé », with what was done."""

        def act(db: Session, user: User, form: Any, now: datetime) -> Any:
            return incidents_suivi.resolve(db, number, "corrige", str(form.get("note", "")), user, now)

        return await gesture(number, "resolved", act, "Incident résolu.", "list")(request)

    def statuses(db: Session) -> Dict[str, str]:
        """The status of every project as this server knows it: its highest active environment (portail.project_statuses)."""
        known_site = Site.read(site)
        deployed = {key: known_site.deployed(key) for key in known_site.projects}
        released = {r.depot for key in known_site.projects for r in releases.in_prod(db, known_site.deployed(key))}
        return portail.project_statuses(known_site.statuses, deployed, adresses.read(db), released)

    def rights_link(user: User, key: str, lang: str) -> str:
        """Under the PO of the Summary, for its PO and the tech admin: the rights of its application (07/12/2026)."""
        if settings.online_links is not None or key == "hub" or not Site.read(site).deployed(key):
            return ""
        if not droits_apps_page.may_see(user, [key]):
            return ""
        return ' <a class="small" href="%s/admin/droits?vue=application&amp;projet=%s">%s</a>' % (
            base,
            quote(key),
            html.escape(langue.t(lang, "Gérer les droits de l'application")),
        )

    def project_parts(request: Request, db: Session, user: User, text: str, notice: str, error: str) -> str:
        """The marks of build.py only the server fills (portail.py): statuses, PO, requirement figures, production
        builds, connectors, use of the production instance, releases."""
        lang = language(request)
        english = lang == langue.EN

        def t(x: str) -> str:
            return langue.t(lang, x)

        known_site = Site.read(site)
        if HOME_CARDS in text and statuts.TUILES.search(text) and not online_here_too():
            text = text.replace(HOME_CARDS, framing_cards(db, user, lang), 1)
        if statuts.BADGE.search(text) or statuts.CARTE.search(text):
            text = statuts.redessiner(text, statuses(db), t, accueil=bool(statuts.TUILES.search(text)))
        text = portail.PO.sub(lambda m: portail.pos(access.pos_of(db, m.group(1)), t) + rights_link(user, m.group(1), lang), text)
        text = exigences.KPI.sub(lambda m: exigences.kpis(requirements(request, db, m.group(1)), m.group(1), t), text)
        text = portail.PROD.sub(
            lambda m: portail.prod_builds(
                [r.prod_fetched_at for r in releases.in_prod(db, known_site.deployed(m.group(1))) if r.prod_fetched_at],
                english,
                m.group(2) or "",
                t,
                lambda x, n: langue.tn(lang, x, n),
            ),
            text,
        )
        online_here = settings.online_links is not None
        archi = portail.ARCHI.search(text)
        count = portail.CONNECTOR_COUNT.search(text)
        use = portail.USAGE.search(text)
        # the applications read once for the whole page, never one batch after the other (audit of 26/11/2026: the
        # Summary read the production twice, 6 s when it does not answer). The Prod link has no address of the
        # workstation: read with the others, it is the one the use of the production asks for (set only).
        marked_here = next((m.group(1) for m in (archi, count, use) if m), "")
        read = (
            flotte.of_project(settings, known_site, adresses.read(db), marked_here, (settings.own_env,), monitor)
            if marked_here and not online_here
            else {}
        )
        if archi and not online_here:
            where, remote = next(((env, r) for env, r in read.items() if r.report), next(iter(read.items()), ("", None)))
            text = portail.ARCHI.sub(
                lambda m: (
                    "<!--hub:archi:%s-->%s<!--/hub:archi-->"
                    % (m.group(1), portail.connectors(remote, dict(flotte.ENVS).get(where, where), t))
                ),
                text,
                count=1,
            )
        if count and not online_here:
            remote = next((r for r in read.values() if r.report), next(iter(read.values()), None))
            text = portail.CONNECTOR_COUNT.sub(
                lambda m: portail.connector_count(remote, m.group(2), t, lambda x, n: langue.tn(lang, x, n)), text, count=1
            )
        if use and not online_here:
            # counted as soon as it is delivered, shown on the 21st of December (door 21); the tech admin before
            show_use = espace.opened(espace.USAGE, (advent_day or date.today)(), user.is_tech_admin)
            text = portail.USAGE.sub(lambda m: portail.usage(read.get("prod"), t) if show_use else "", text, count=1)
        given = portail.AVIS.search(text)
        if given:
            text = text.replace(given.group(0), feedback_part(db, user, given.group(1), lang))
        known = portail.INCIDENTS.search(text)
        if known:
            text = text.replace(known.group(0), incidents_part(db, user, known.group(1), lang))
        if portail.LIVREES.search(text) or portail.VALIDATE_HERE.search(text) or portail.PROD_DELIVERIES.search(text):
            text = deliveries_parts(request, db, user, text)
        release = portail.RELEASE.search(text)
        if release:
            text = portail.RELEASE.sub(lambda m: release_part(request, db, user, m.group(1), notice, error), text, count=1)
        return portail.frame_for(text, user, settings.release_enabled)

    def feedback_part(db: Session, user: User, project: str, lang: str) -> str:
        """The feedback given on the CTO Office Portal (door 6 of the advent calendar), on the Summary of its project: for
        its PO and the tech admin only, never online; before the 6th of December, the trials of the tech admin."""
        trial = avis.trying((advent_day or date.today)())
        if settings.online_links is not None or not user.may_edit(project) or (trial and not user.is_tech_admin):
            return ""
        found = avis.received(db, project, trial)
        if not found and not vitrine.prod_link(project, Site.read(site).deployed, adresses.read(db)):
            return ""  # not on the portal, and nothing was ever said of it
        english = lang == langue.EN
        return TEMPLATES.get_template("avis_recus.html").render(
            langue=lang, recus=found, apercu=trial, PREMIERS=10, jour=lambda when: portail.day(when, english)
        )

    def incidents_part(db: Session, user: User, project: str, lang: str) -> str:
        """The incidents of a project on its Summary (07/12/2026, Bruno: « le PO doit les voir mais c'est les tech admins de
        la plateforme qui gèrent »): for its PO and the tech admin, never online; nothing when it never had any."""
        if settings.online_links is not None or not user.may_edit(project):
            return ""
        under_way, past = incidents_suivi.of_project(db, project)
        if not under_way and not past:
            return ""
        english = lang == langue.EN
        return TEMPLATES.get_template("incidents_projet.html").render(
            langue=lang,
            en_cours=under_way,
            passes=past,
            ouverts=incidents.OPEN,
            lien="../admin/incidents/" if user.is_tech_admin else "../incidents/",
            moment=lambda when: portail.moment(when, english),
            **incident_words(),
        )

    def online_here_too() -> bool:
        return settings.online_links is not None

    def deliveries_parts(request: Request, db: Session, user: User, text: str) -> str:
        """The Deliveries tab as the server knows it (workshop of 21/10/2026): the requirements each delivery brought,
        with their state, and for the PO the form to validate them or send them back; each release that went to
        production and what it brought."""
        lang = language(request)
        english = lang == langue.EN

        def t(x: str) -> str:
            return langue.t(lang, x)

        def tn(x: str, n: int) -> str:
            return langue.tn(lang, x, n)

        found = portail.VALIDATE_HERE.search(text) or portail.LIVREES.search(text) or portail.PROD_DELIVERIES.search(text)
        project = found.group(1) if found else ""
        listed = requirements(request, db, project)
        by_number = {str(x["numero"]): x for x in listed}
        page = "%s-exigences.html" % project
        editing = user.may_edit(project)
        form_id = "valider-livraisons-%s" % project if editing else ""
        cards = "%s/exigences/%s/" % (base, project)  # the frozen card of each, in a window (hub.js, data-fiche)
        text = portail.LIVREES.sub(
            lambda m: portail.delivered([n for n in m.group(2).split(",") if n], by_number, t, tn, english, page, form_id, cards), text
        )
        notice = {
            "valide": t("Exigences validées."),
            "revoir": t("Exigences renvoyées à revoir."),
            "rien": t("Aucune exigence cochée."),
        }.get(request.query_params.get("etat", ""), "")
        waiting = any(x["etat"] in ("a-valider", "a-revoir") for x in listed)
        tools = (
            '<div class="form-actions exig-outils">%s</div>' % validation_form(form_id, project, user, lang, "livraisons")
            if editing and waiting
            else ""
        )
        if notice:
            tools = '<div class="alert alert-success">%s</div>' % exigences.e(notice) + tools
        text = portail.VALIDATE_HERE.sub(lambda m: tools, text, count=1)
        depot = Site.read(site).deployed(project)
        taken = [(r.version, delivery(r), r.prod_fetched_at) for r in releases.in_prod(db, depot) if r.prod_fetched_at is not None]
        text = portail.PROD_DELIVERIES.sub(lambda m: portail.prod_deliveries(taken, listed, t, tn, english, page, cards), text)
        return portail.PROD_COUNT.sub(lambda m: str(len(taken)), text)

    def rendered(request: Request, path: str, notice: str = "", error: str = "") -> Response:
        """A page of site/ for the person: the markers filled, the addresses of the deliverables set (pencil of the
        Summary tab), the requirements redrawn with their changes, what only the server knows (portail.py); online,
        the links sent to the demos of caravelio instead."""
        folder = langue.folder(site, language(request))
        found = None if path.lstrip("/").split("/", 1)[0] == langue.DOSSIER_EN else page_file(path, folder)
        if found is None and folder != site and path.lstrip("/").split("/", 1)[0] != langue.DOSSIER_EN:
            found = page_file(path, site)  # shared by both languages: assets, carousels, prototypes
        hidden = found is None or found.name.startswith("_") or found.name in NEVER_SERVED
        hidden = hidden or path.lstrip("/").startswith("presentation/diapos/")  # read by the PowerPoint, never served
        hidden = hidden or bool(SETTINGS_PAGE.search(path))  # Settings pages of before 21/10/2026, left on a disk
        hidden = hidden or (settings.online_links is not None and bool(TRANSCRIPT_PAGE.search(path)))
        if found is not None and not hidden and found.suffix != ".html":
            if found.suffix == ".mp4":
                who(request)  # a video names people: signed in, like the page that plays it
            return FileResponse(found, headers={"Cache-Control": "no-cache"})  # style sheets, scripts, images: for all
        user = who(request)
        if found is None or hidden:
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        if RELEASE_PAGE.search(path) and not (settings.release_enabled and user.is_tech_admin):
            if not settings.release_enabled:
                return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
            return refusal(request, user, 403, "Accès réservé", "Les releases sont réservées au tech admin.")
        text = fill(found.read_text(encoding="utf-8"), menu(request, user), hub_entries(language(request), user))
        text = snowed(text, base, lambda name: fingerprint(site / "assets" / name))
        links = settings.online_links
        if links is not None:
            text = portail.TRANSCRIPT.sub("", portail.SETTINGS.sub("", online(text, links)))
        said_here = "" if RELEASE_PAGE.search(path) else error or notice  # the Release tab says its own
        if said_here:  # back from the pencil: it stays open with its message
            text = text.replace('<details class="menu-local reglages-crayon">', '<details class="menu-local reglages-crayon" open>', 1)
        with_addresses = links is None and adresses.concerned(text)
        with session() as db:
            if with_addresses:
                kept, off = adresses.stored(db)
                text = adresses.served(text, kept, csrf(user), said_here, off)
            if REQUIREMENTS.search(text):
                text = REQUIREMENTS.sub(lambda m: requirements_part(request, db, m.group(1)), text)
            text = project_parts(request, db, user, text, notice, error)
        response = HTMLResponse(
            contacted(
                marked(seasoned(with_agent(text, user, language(request)), base), env_mark, language(request)),
                settings.contact_mail,
                language(request),
            ),
            headers=NO_CACHE,
        )
        home = path.strip("/") in ("", "index.html")
        return with_survey(request, response, user, "/index.html") if home else response

    def summary_page(project: str) -> str:
        return "projets/%s.html" % project

    @app.post("/reglages/{project}", include_in_schema=False)
    async def addresses_save(request: Request, project: str) -> Response:
        """The pencil of the Summary tab of a project (21/10/2026; a Settings tab before): the addresses of its
        deliverables, kept for everybody on this server. The fields proto:<depot> / dev:<depot> / uat:<depot> /
        prod:<depot> are read from the whole form: the deliverables of a project are not known here."""
        posted = await request.form()
        form = {str(k): str(v) for k, v in posted.multi_items()}
        token = form.pop("csrf", "")
        if settings.online_links is not None:
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        try:
            user = checked(request, token)
            known(request, project)
            if not user.is_tech_admin:
                raise access.AccessDenied("Les liens des projets sont réglés par le tech admin.")
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        with session() as db:
            try:
                adresses.save(db, form, user, datetime.now())
                db.commit()
            except AdminError as exc:
                db.rollback()
                return rendered(request, summary_page(project), error=said(request, exc))
            LOG.info("Addresses of %s saved by %s", project, user.login)
        return RedirectResponse("%s/%s?etat=ok" % (base, summary_page(project)), status_code=303)

    # --- Releases (workshop of 21/10/2026): the production hub, the tech admin, the Jenkins job of the integrator ---

    def release_state(
        lang: str,
        release: Release,
        env: str,
        running: Mapping[str, str],
        wrong: Mapping[str, str] = {},
        forced: bool = False,  # noqa: B006 (read only)
        done: Optional[ReleaseEvent] = None,
        later: str = "",
        failure: Optional[ReleaseEvent] = None,
        short: bool = False,
        skipped: bool = False,
        started: Mapping[str, datetime] = {},  # noqa: B006 (read only)
        now: Optional[datetime] = None,
    ) -> Tuple[str, str]:
        """Where a release stands in an environment, to the minute: failed (failure: noted by the tech admin,
        30/10/2026), forced again and not delivered nor started since
        (29/10/2026), in service since it was delivered (the monitoring answers its version; the time the job wrote,
        else the time the hub first saw it), running there with the ENVIRONMENT of another one (wrong:
        flotte.misplaced, 28/10/2026), replaced by a later one that runs there now (later: releases.replaced_by),
        delivered by the job (done: livree_le of a-livrer.json, 29/10/2026), taken by Jenkins, asked, or nothing."""
        english = lang == langue.EN
        taken, asked = releases.fetched_at(release, env), releases.asked_at(release, env)
        when = done.at if done is not None else taken

        def said(long: str, plain: str, at: Optional[datetime]) -> str:
            # short (the Release page of the menu, 30/11/2026): the word alone, the moment goes on the line below
            return langue.t(lang, plain) if short or at is None else langue.t(lang, long) % portail.moment(at, english)

        if failure is not None:
            return said("Échec le %s", "Échec", failure.at), "danger"
        if forced and asked is not None and taken is None and done is None:
            return said("Relivraison forcée le %s", "Relivraison forcée", asked), "warning"
        if running.get(env) == release.version and wrong.get(env):
            return langue.t(lang, "En service avec ENVIRONMENT=%s") % wrong[env], "danger"
        if running.get(env) == release.version and not (forced and taken is None):
            if done is not None or when is None:  # the time of the job is on the line below (delivered_line)
                return langue.t(lang, "En service"), "success"
            return said("En service depuis le %s", "En service", when), "success"
        if later and (taken is not None or done is not None):
            return langue.t(lang, "Remplacée par %s") % later, "neutral"
        if skipped:  # asked, never delivered, a later one asked since: never asked forever (Bruno, 30/11/2026)
            return langue.t(lang, "Sautée"), "neutral"
        if done is not None and taken is None:
            # delivered by the job long enough ago, and the application did not start again since, or answers another
            # version (Bruno, 01/12/2026: the hub of dev noted delivered at 00:13, still the 0.454 started at 19:00)
            if now is not None and now - done.at > releases.STUCK_AFTER:
                began = started.get(env)
                if began is None or began < done.at:
                    return langue.t(lang, "Livrée, pas redémarrée"), "danger"
                if running.get(env) and running[env] != release.version:
                    return langue.t(lang, "Livrée, la %s répond") % running[env], "danger"
            return langue.t(lang, "Livrée"), "info"
        if taken is not None:
            return said("Livrée le %s", "Livrée", taken), "info"
        if asked is not None:
            return said("Demandée le %s", "Demandée", asked), "warning"
        return "", "neutral"

    def delivered_line(lang: str, done: Optional[ReleaseEvent]) -> str:
        """Under the state of a release, when the job wrote it delivered (Bruno, 30/10/2026: « il faut rajouter le
        livré le dans la release actuelle »), or the tech admin noted it delivered by hand; "" otherwise."""
        if done is None:
            return ""
        said = "Livrée à la main le %s par %s" if done.action.endswith("-manuelle") else "Livrée le %s par %s"
        return langue.t(lang, said) % (portail.moment(done.at, lang == langue.EN), done.by)

    def noted(db: Session, release: Release, env: str) -> str:
        """What the tech admin noted on the latest request (delivered by hand, failed), under its state; "" if nothing."""
        request = releases.last_request(db, release, env)
        if request is None:
            return ""
        found = releases.after(db, release, request, (env + "-manuelle", env + "-echec"))
        return found.detail if found is not None else ""

    def window(lang: str, version: str, env: str, force: bool, back: Sequence[str], running: str, warn: str) -> Optional[Dict[str, str]]:
        """The window of a request: forced again in dev, the dev validated for prod (29/10/2026), back to a version
        that does not know every migration of the one in service (30/10/2026), said before asking; None: no window."""
        t = langue.t
        backwards = (
            t(
                lang,
                "La %s en service a migré la base en %s, que la %s ne connaît pas. La base reste telle "
                "quelle, rien n'est supprimé ; si cette version ne sait pas démarrer sur une base plus "
                "récente, elle s'arrêtera au démarrage.",
            )
            % (running, ", ".join(back), version)
            if back
            else ""
        )
        if force:
            found = {
                "titre": t(lang, "Version %s déjà livrée en dev") % version,
                "texte": t(
                    lang,
                    "La version %s a déjà été livrée en dev. Forcer une nouvelle livraison ? Jenkins "
                    "la livrera même si le dev tourne déjà cette version.",
                )
                % version,
                "ok": t(lang, "Forcer la relivraison"),
            }
        elif env == "prod":
            found = {
                "titre": t(lang, "Le dev de la version %s est-il validé ?") % version,
                "texte": t(lang, "Si oui, la version part pour la prod dans a-livrer.json, marquée dev validé.") + " " + warn,
                "ok": t(lang, "Oui, demander en prod"),
            }
        elif back:
            return {"titre": t(lang, "Retour en arrière de la base"), "texte": backwards, "ok": t(lang, "Demander quand même")}
        else:
            return None
        if back:
            found["texte"] += " " + backwards
        return found

    def running_of(read: Mapping[str, Remote], placed: bool = False) -> Dict[str, str]:
        """The version each environment answers; placed: only where the application runs with the ENVIRONMENT of
        that environment, the only ones a release is in service in (28/10/2026: a prod in DEV is not the prod)."""
        return {
            env: str((r.report or {}).get("version", ""))
            for env, r in read.items()
            if r.report and not (placed and flotte.misplaced(env, r))
        }

    def wrong_of(read: Mapping[str, Remote]) -> Dict[str, str]:
        return {env: found for env, r in read.items() if (found := flotte.misplaced(env, r))}

    def synced(
        request: Request, db: Session, project: str, found: Sequence[Release], read: Mapping[str, Remote], listed: Optional[list] = None
    ) -> Optional[Dict[str, object]]:
        """Dev and prod in step or not, read at the monitoring, and the button that brings prod up to the version in
        service in dev, behind a window that says what goes and that every functional requirement it brings is
        validated by the PO (Bruno, 02/12/2026: « un badge qui indique si prod et dev sont synchronisés, et un bouton pour
        mettre à niveau prod »). None: the repository has no prod link."""
        lang, t = language(request), langue.t
        if "prod" not in read:
            return None
        running = running_of(read, placed=True)
        dev, prod = running.get("dev", ""), running.get("prod", "")
        line: Dict[str, object] = {"dev": dev, "prod": prod, "titre": "", "cible": None}
        if not dev or not prod:
            unread = ", ".join(env for env, v in (("dev", dev), ("prod", prod)) if not v)
            return dict(line, etat=t(lang, "Synchro non lue"), ton="neutral", titre=t(lang, "Version non lue en %s.") % unread)
        if dev == prod:
            return dict(line, etat=t(lang, "Dev et prod synchronisés"), ton="success", titre="%s = %s" % (dev, prod))

        def key(version: str) -> Tuple[int, ...]:
            return tuple(int(part) for part in version.split(".") if part.isascii() and part.isdigit() and len(part) < 10)

        title = t(lang, "Dev en %s, prod en %s.") % (dev, prod)
        if key(prod) > key(dev):
            return dict(line, etat=t(lang, "Dev en retard sur la prod"), ton="warning", titre=title)
        line.update(etat=t(lang, "Prod en retard sur le dev"), ton="warning", titre=title)
        target = next((x for x in found if x.version == dev), None)
        if target is None or target.purged_at is not None:
            return dict(line, bloque=t(lang, "Le zip de la %s n'est plus sur le hub : le déposer à nouveau.") % dev)
        if any(env == "prod" and x.id == target.id for env, x in releases.waiting(db, project)):
            return dict(line, attente=t(lang, "Mise à niveau demandée"))
        held = modifications.blocking(listed if listed is not None else requirements(request, db, project), delivery(target))
        if held:
            shown = ", ".join(held[:12]) + (" ..." if len(held) > 12 else "")
            return dict(
                line,
                bloquantes=len(held),
                bloque=langue.tn(lang, "Attend la validation du PO : %d exigence(s)", len(held)) + " (" + shown + ")",
            )
        back = releases.unknown_to(settings, db, target, prod)
        text = t(
            lang,
            "La prod passe de la %s à la %s, la version en service en dev. Toutes les exigences fonctionnelles qu'elle "
            "livre doivent être validées par le PO : c'est le cas. La version part pour la prod dans a-livrer.json, "
            "marquée dev validé.",
        ) % (prod, dev)
        if back:
            text += " " + t(lang, "Attention : la %s ne connaît pas les migrations %s de la base de la prod.") % (dev, ", ".join(back))
        return dict(
            line,
            cible=target.id,
            fenetre={"titre": t(lang, "Mettre la prod à niveau en %s ?") % dev, "texte": text, "ok": t(lang, "Mettre à niveau la prod")},
        )

    def started_of(read: Mapping[str, Remote]) -> Dict[str, datetime]:
        """When each environment started, from its card (bnp-shared 0.16.0): a forced release is in service once the
        application started again after it (29/10/2026)."""
        found = {}
        for env, r in read.items():
            with contextlib.suppress(KeyError, TypeError, ValueError):
                found[env] = datetime.fromisoformat(str((r.report or {})["started_at"]))
        return found

    def read_fleet(
        db: Session, known_site: Site, projects: Sequence[str], envs: Sequence[str], set_only: bool = False
    ) -> Tuple[Dict[str, Dict[str, Remote]], Dict[str, Dict[str, Remote]]]:
        """What the projects answer in these environments, and what each repository answers, for its releases: the one
        deployed, what the monitoring of its project read; a prototype with releases, its Proto link as its dev (Bruno,
        03/11/2026: « le statut soit le même entre un proto et une implémentation »). All in one batch (audit of
        26/11/2026)."""
        protos = [
            depot for key in projects if (depot := (known_site.depots.get(key) or {}).get("prototype")) and releases.of_depot(db, depot)
        ]
        read, of_protos = flotte.with_prototypes(settings, known_site, adresses.monitored(db), projects, envs, protos, monitor, set_only)
        found = {depot: dict(envs) for key, envs in read.items() if (depot := known_site.deployed(key))}
        for depot, remote in of_protos.items():
            found.setdefault(depot, {})["dev"] = remote
        return read, found

    def variables_checked(
        lang: str, found: Sequence[Release], depots: Mapping[str, Mapping[str, Remote]]
    ) -> Dict[Tuple[int, str], attendues.Verdict]:
        """The settings of each release in service in dev or prod, compared with what it declares (Bruno, 01/12/2026: « dans
        le statut de la release, quand on met running, un petit warning : attention, problème de variable »): the .env.example
        of its zip against the settings its container gives at /health/logs (bnp-shared 0.29.0), all read at once. Nothing
        without the monitoring token, nor where the release does not run with the ENVIRONMENT of its environment."""
        jobs = []
        for x in found:
            there = depots.get(x.depot) or {}
            running = running_of(there, placed=True)
            jobs += [(x, env, there[env].url) for env in ("dev", "prod") if running.get(env) == x.version and there[env].url]
        if not jobs or not settings.monitoring_token:
            return {}
        with ThreadPoolExecutor(max_workers=min(16, len(jobs))) as pool:
            reads = list(pool.map(lambda j: logs_reader(j[2], settings.monitoring_token), jobs))
        out: Dict[Tuple[int, str], attendues.Verdict] = {}
        for (x, env, _), read in zip(jobs, reads, strict=True):
            meant = [] if x.purged_at is not None else attendues.declared(attendues.example_of(releases.file_of(settings, x)))
            if read.problem:
                out[(x.id, env)] = attendues.unread(flotte.said(read.problem, lambda text: langue.t(lang, text)))
            elif not read.variables:
                out[(x.id, env)] = attendues.unread(langue.t(lang, flotte.why_no_settings(read)))
            elif not meant:
                why = "zip purgé : rien à comparer" if x.purged_at is not None else "pas de .env.example dans le zip"
                out[(x.id, env)] = attendues.unread(langue.t(lang, why))
            else:
                new = releases.to_add(releases.variables_text(settings, x))
                out[(x.id, env)] = attendues.compare(meant, read.variables, new)
        return out

    def mark_seen(db: Session, known_site: Site, depots: Mapping[str, Mapping[str, Remote]]) -> bool:
        """The requests the monitoring answers, repository by repository (releases.seen)."""
        return any(
            [
                releases.seen(
                    db, known_site.project_of(depot) or "", depot, running_of(envs, placed=True), datetime.now(), started_of(envs)
                )
                for depot, envs in depots.items()
            ]
        )

    def release_part(request: Request, db: Session, user: User, project: str, notice: str, error: str) -> str:
        """The Release tab of a project: versions in service, dropping a zip, asking for dev then prod (never for an
        environment that already runs it), what Jenkins reads, the audit."""
        lang = language(request)
        english = lang == langue.EN
        known_site = Site.read(site)
        reads, depots = read_fleet(db, known_site, [project], ("dev", "uat", "prod"))
        read = reads[project]
        kept = releases.harvest(db, settings, datetime.now())  # what the job wrote back in a-livrer.json
        if mark_seen(db, known_site, depots) or kept:
            db.commit()
            published(db)
        listed: Dict[str, List[Dict[str, object]]] = {}
        listed_now = requirements(request, db, project)
        waiting = modifications.blocking(listed_now, max((delivery(x) for x in releases.of_project(db, project)), default=0))
        done = "Exigences fonctionnelles livrées toutes validées ; les techniques passent par leurs tests."
        warn = (
            langue.tn(lang, "%d exigence(s) fonctionnelle(s) pas encore validée(s) : la production attend le PO.", len(waiting))
            + " "
            + ", ".join(waiting[:12])
            if waiting
            else langue.t(lang, done)
        )
        opened = request.query_params.get("variables", "")  # the release just dropped: its variables at once
        checked = variables_checked(lang, releases.of_project(db, project), depots)
        for x in releases.of_project(db, project):
            running, wrong = running_of(depots.get(x.depot, {})), wrong_of(depots.get(x.depot, {}))
            steps = {}
            held = modifications.blocking(listed_now, delivery(x))
            for env in ("dev", "prod"):
                job, failure = releases.delivered(db, x, env), releases.failed(db, x, env)
                state, tone = release_state(
                    lang,
                    x,
                    env,
                    running,
                    wrong,
                    releases.forced(db, x, env),
                    job,
                    releases.replaced_by(db, x, env, running),
                    failure,
                    skipped=releases.skipped(db, x, env),
                    started=started_of(depots.get(x.depot, {})),
                    now=datetime.now(),
                )
                # delivered in dev already: asked again, it is forced, after a window that says so (29/10/2026)
                force = env == "dev" and x.purged_at is None and releases.delivered_in_dev(x, running)
                may = (
                    x.purged_at is None
                    and running.get(env) != x.version
                    and (env == "dev" or x.dev_asked_at is not None or running.get("dev") == x.version)
                )
                if env == "prod" and held and may and x.prod_fetched_at is None:  # the PO has not validated all it brings
                    state, tone, may = langue.tn(lang, "Attend la validation du PO : %d exigence(s)", len(held)), "warning", False
                button = langue.t(
                    lang,
                    (
                        "Forcer la relivraison"
                        if force
                        else "Redemander"
                        if releases.asked_at(x, env)
                        else "Demander en dev"
                        if env == "dev"
                        else "Demander en prod"
                    ),
                )
                back = releases.unknown_to(settings, db, x, running.get(env)) if may or force else []
                steps[env] = {
                    "etat": state,
                    "ton": tone,
                    "controle": checked.get((x.id, env)) if tone == "success" else None,
                    "peut": may or force,
                    "forcer": force,
                    "bouton": button,
                    "livree": delivered_line(lang, job),
                    "note": noted(db, x, env),
                    "noter": releases.asked_at(x, env) is not None,
                    "fenetre": window(lang, x.version, env, force, back, running.get(env, ""), warn),
                }
            listed.setdefault(x.depot, []).append(
                dict(
                    steps,
                    id=x.id,
                    version=x.version,
                    depot=x.depot,
                    deposee=portail.moment(x.uploaded_at, english),
                    par=x.uploaded_by,
                    purgee=x.purged_at is not None,
                    variables=releases.variables(settings, x),
                    ouvrir=release_page(project) if opened == str(x.id) else "",
                )
            )
        # an implementation and its prototype are separate technical projects: the implementation first, each with
        # its releases, the most recent first (Bruno, 26/10/2026)
        parts = [
            {
                "titre": langue.t(lang, title),
                "depot": depot,
                "liste": listed.pop(depot, []),
                "synchro": synced(request, db, project, releases.of_depot(db, depot), depots.get(depot, {}), listed_now),
            }
            for title, depot in (
                ("Implémentation", known_site.implementation(project)),
                ("Prototype", (known_site.depots.get(project) or {}).get("prototype")),
            )
            if depot
        ]
        parts += [{"titre": depot, "depot": depot, "liste": rows} for depot, rows in listed.items()]  # a repository gone
        envs = [(env, langue.t(lang, name)) for env, name in (("dev", "Développement"), ("uat", "UAT"), ("prod", "Production"))]
        names = dict(envs)
        answers = dict(depots.get(known_site.deployed(project) or "", read))
        prototype = (known_site.depots.get(project) or {}).get("prototype")
        if prototype != known_site.deployed(project) and prototype in depots:  # behind the implementation: its own line
            envs.insert(0, ("proto", langue.t(lang, "Prototype")))
            answers["proto"] = depots[prototype]["dev"]
        jenkins_reads = [
            {
                "env": names.get(env, env),
                "version": x.version,
                "zip": releases.relative(x),
                "demandee": portail.moment(releases.asked_at(x, env), english),
            }
            for env, x in releases.waiting(db, project)
        ]  # what a-livrer.json holds (29/10/2026)

        def stamped(when: object) -> str:
            return portail.moment(datetime.fromisoformat(str(when)), english) if when else ""

        states = {
            "livree": ("Livrée", "info"),
            "en_service": ("En service", "success"),
            "remplacee": ("Remplacée", "neutral"),
            "echec": ("Échec", "danger"),
        }
        past = [
            dict(
                line,
                env=names.get(str(line["environnement"]), line["environnement"]),
                demandee=stamped(line["demandee_le"]),
                livree=stamped(line["livree_le"]),
                echec=stamped(line["echec_le"]),
                en_service=stamped(line["en_service_le"]),
                etat=langue.t(lang, states[str(line["statut"])][0]),
                ton=states[str(line["statut"])][1],
            )
            for line in releases.history(db, project)
        ]  # historique.json, for this project (29/10/2026)
        trail = [
            {
                "quand": portail.moment(ev.at, english),
                "version": r.version,
                "action": langue.t(lang, releases.ACTIONS.get(ev.action, ev.action)),
                "par": ev.by,
                "detail": re.sub(r"(\d+),(\d) Mo\b", r"\1.\2 MB", ev.detail)
                .replace(releases.BACK, "Going back: database at")
                .replace(releases.TO_SET, "Variables to set:")
                if english
                else ev.detail,
            }
            for ev, r in releases.events(db, project)
        ]  # the size, written in French when the zip was dropped
        return TEMPLATES.get_template("release.html").render(
            t=langue.t,
            tn=langue.tn,
            langue=lang,
            base=base,
            csrf=csrf(user),
            projet=project,
            envs=envs,
            lus=answers,
            parties=parts,
            a_livrer_projet=jenkins_reads,
            passees=past,
            audit=trail,
            message=notice,
            erreur=error,
            a_livrer=str(releases.folder(settings) / releases.INDEX),
            historique=releases.HISTORY,
            maintenant=datetime.now().strftime("%Y-%m-%dT%H:%M"),
            interventions=releases.INTERVENTIONS,
        )

    def release_page(project: str, **query: str) -> str:
        found = {k: v for k, v in query.items() if v}
        return "%s/projets/%s-release.html%s" % (base, project, "?" + urlencode(found) if found else "")

    def release_admin(request: Request, project: str = "") -> User:
        if not settings.release_enabled:
            raise LookupError()
        user = who(request)
        if project:
            known(request, project)
        if not user.is_tech_admin:
            raise access.AccessDenied("Les releases sont réservées au tech admin.")
        return user

    @app.get("/admin/releases", include_in_schema=False)
    def release_home(request: Request) -> Response:
        """The Release entry of the Tech admin menu: drop zips, the project of each is recognised, a window asks for
        dev those that can be (03/11/2026); the latest releases."""
        try:
            user = release_admin(request)
        except LookupError:
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Accès réservé", str(exc))
        lang = language(request)
        english = lang == langue.EN
        known_site = Site.read(site)
        names = known_site.projects
        query = request.query_params
        kept_ids, refused = query.getlist("depose"), [x[:300] for x in query.getlist("refus")]
        # closed, the window of the variables leaves the address of the zips just dropped (data-close-url)
        without = "%s/admin/releases?%s" % (base, urlencode([("depose", x) for x in kept_ids] + [("refus", x) for x in refused]))
        with session() as db:
            # the latest releases of each repository, all together, the most recent first (Bruno, 26/10/2026)
            depots = [
                (key, depot)
                for key in names
                for depot in dict.fromkeys(
                    d
                    for d in ((known_site.depots.get(key) or {}).get("implementation"), (known_site.depots.get(key) or {}).get("prototype"))
                    if d
                )
            ]
            # one line per repository (Bruno, 30/11/2026: « le tableau de release est vraiment horrible », a prod request
            # updated an old line further down): the latest zip, then the release asked last in dev and in prod, the
            # line of the latest activity first; the history of each stays on the Release tab of its project
            of_depots = {depot: releases.of_depot(db, depot) for _, depot in depots}
            with_zip = [key for key in names if known_site.deployed(key)]
            read, depots_read = read_fleet(db, known_site, with_zip, ("dev", "uat", "prod"))
            kept = releases.harvest(db, settings, datetime.now())  # what the job wrote back in a-livrer.json
            if mark_seen(db, known_site, depots_read) or kept:
                db.commit()
                published(db)
            checked = variables_checked(lang, [x for _, depot in depots for x in of_depots[depot]], depots_read)
            rows = []
            for key, depot in depots:
                found = of_depots[depot]
                if not found:
                    continue
                running, wrong = running_of(depots_read.get(depot, {})), wrong_of(depots_read.get(depot, {}))
                latest, moments = found[0], [found[0].uploaded_at]
                states: Dict[str, Optional[Dict[str, object]]] = {}
                for env in ("dev", "prod"):
                    asked = [x for x in found if releases.asked_at(x, env) is not None]
                    if not asked:
                        states[env] = None
                        continue
                    x = max(asked, key=lambda r: (releases.asked_at(r, env), r.id))
                    done, failure = releases.delivered(db, x, env), releases.failed(db, x, env)
                    state, tone = release_state(
                        lang,
                        x,
                        env,
                        running,
                        wrong,
                        releases.forced(db, x, env),
                        done,
                        releases.replaced_by(db, x, env, running),
                        failure,
                        short=True,
                        skipped=releases.skipped(db, x, env),
                        started=started_of(depots_read.get(depot, {})),
                        now=datetime.now(),
                    )
                    at = failure.at if failure is not None else (done.at if done is not None else None) or releases.fetched_at(x, env)
                    moments += [m for m in (releases.asked_at(x, env), at) if m is not None]
                    states[env] = {
                        "version": x.version,
                        "etat": state,
                        "ton": tone,
                        "controle": checked.get((x.id, env)) if tone == "success" else None,
                        "quand": delivered_line(lang, done)
                        if done is not None and failure is None
                        else portail.moment(at or releases.asked_at(x, env), english),
                        "note": noted(db, x, env),
                    }
                rows.append(
                    dict(
                        states,
                        id=latest.id,
                        projet=key,
                        nom=names.get(key, key),
                        version=latest.version,
                        depot=depot,
                        deposee=portail.moment(latest.uploaded_at, english),
                        par=latest.uploaded_by,
                        variables=releases.variables(settings, latest),
                        ouvrir=without if str(latest.id) in query.getlist("variables") else "",
                        activite=max(moments),
                        synchro=synced(request, db, key, found, depots_read.get(depot, {})),
                    )
                )
            rows.sort(key=lambda r: (r["activite"], r["id"]), reverse=True)
            just_dropped = [x for x in (db.get(Release, int(n)) for n in kept_ids if n.isdigit()) if x is not None]
            zips = dropped_lines(request, db, known_site, depots_read, just_dropped)
        envs = [(env, langue.t(lang, name)) for env, name in (("dev", "Développement"), ("uat", "UAT"), ("prod", "Production"))]
        services = [{"projet": key, "nom": names.get(key, key), "lus": read.get(key, {})} for key in with_zip]
        return screen(
            request,
            user,
            "Release",
            "releases.html",
            lignes=rows,
            services=services,
            envs=envs,
            zips=zips,
            refus=refused,
            message=query.get("message", "")[:300],
            erreurs=[x[:300] for x in query.getlist("erreur")],
        )

    def dropped_lines(
        request: Request, db: Session, known_site: Site, depots: Mapping[str, Mapping[str, Remote]], dropped: Sequence[Release]
    ) -> List[Dict[str, object]]:
        """The lines of the window that follows zips dropped on the Release page: ticked when they can be asked for dev,
        not ticked when the base would go back (the window of a request says it, EX-124), no box when they cannot."""
        lang, lines = language(request), []
        for x in dropped:
            running = running_of(depots.get(x.depot, {}))
            obstacle = releases.not_for_dev(x, running, dropped)
            back = releases.unknown_to(settings, db, x, running.get("dev")) if obstacle is None else []
            warned = window(lang, x.version, "dev", False, back, running.get("dev", ""), "")
            lines.append(
                {
                    "id": x.id,
                    "projet": x.project,
                    "nom": known_site.projects.get(x.project, x.project),
                    "depot": x.depot,
                    "version": x.version,
                    "raison": said(request, obstacle) if obstacle else "",
                    "retour": warned["texte"] if warned else "",
                    "variables": bool(releases.variables(settings, x)),
                }
            )
        return lines

    async def dropped(request: Request, project: str, upload: UploadFile, token: str) -> Response:
        try:
            checked(request, token)
            user = release_admin(request, project)
        except LookupError:
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))

        # the zip read, its digest, written, its migrations read, a-livrer.json written again: in a thread, never in
        # the loop of the server, which would make every page, /health and /saison.json wait (audit of 26/11/2026)
        def work() -> Response:
            data = upload.file.read(releases.MAX_BYTES + 1)
            with session() as db:
                try:
                    release = releases.drop(db, settings, Site.read(site), upload.filename or "", data, user, datetime.now(), project)
                    db.commit()
                    published(db)  # a purge may take a zip Jenkins was to deliver
                except AdminError as exc:
                    db.rollback()
                    return RedirectResponse(release_page(project, erreur=said(request, exc)), status_code=303)
                LOG.info("Release %s %s dropped by %s", release.depot, release.version, user.login)
                done = langue.t(language(request), "Version %s de %s déposée.") % (release.version, release.depot)
                opened = str(release.id) if releases.variables(settings, release) else ""  # nothing to set, no window
                return RedirectResponse(release_page(release.project, message=done, variables=opened), status_code=303)

        return await asyncio.to_thread(work)

    @app.post("/releases/deposer", include_in_schema=False)
    async def release_drop_any(
        request: Request, uploads: List[UploadFile] = File(..., alias="zip"), token: str = Form("", alias="csrf")
    ) -> Response:
        """Zips dropped on the Release page of the menu (03/11/2026): each one kept or refused on its own, then the page,
        with the window that asks them for dev and, on top of it, the variables each one brings (EX-106)."""
        try:
            checked(request, token)
            user = release_admin(request)
        except LookupError:
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))

        # the zip read, its digest, written, its migrations read, a-livrer.json written again: in a thread, never in
        # the loop of the server, which would make every page, /health and /saison.json wait (audit of 26/11/2026)
        def work() -> Response:
            back: List[Tuple[str, str]] = []
            variables: List[Tuple[str, str]] = []
            with session() as db:
                for upload in uploads:
                    data = upload.file.read(releases.MAX_BYTES + 1)
                    try:
                        release = releases.drop(db, settings, Site.read(site), upload.filename or "", data, user, datetime.now())
                        db.commit()
                    except AdminError as exc:
                        db.rollback()
                        back.append(("refus", langue.t(language(request), "%s : %s") % (upload.filename or "", said(request, exc))))
                        continue
                    LOG.info("Release %s %s dropped by %s", release.depot, release.version, user.login)
                    back.append(("depose", str(release.id)))
                    if releases.variables(settings, release):
                        variables.append(("variables", str(release.id)))
                published(db)  # a purge may take a zip Jenkins was to deliver
            return RedirectResponse("%s/admin/releases?%s" % (base, urlencode(back + variables)), status_code=303)

        return await asyncio.to_thread(work)

    @app.post("/releases/demander-dev", include_in_schema=False)
    def release_ask_dropped(request: Request, ids: List[int] = Form([], alias="release"), token: str = Form("", alias="csrf")) -> Response:
        """The window that follows zips dropped on the Release page: the releases ticked asked for dev, each under the
        rules of a request made from its project, each refused on its own; a-livrer.json written once."""
        try:
            checked(request, token)
            user = release_admin(request)
        except LookupError:
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        lang = language(request)
        known_site = Site.read(site)
        asked, refused = [], []
        with session() as db:
            ticked = [x for x in (db.get(Release, n) for n in dict.fromkeys(ids)) if x is not None]
            projects = list(dict.fromkeys(x.project for x in ticked))
            read, depots = read_fleet(db, known_site, projects, ("dev", "prod"))
            releases.harvest(db, settings, datetime.now())
            mark_seen(db, known_site, depots)
            for x in ticked:
                running = running_of(depots.get(x.depot, {}))
                label = "%s %s" % (x.depot, x.version)
                try:
                    obstacle = releases.not_for_dev(x, running, ticked)
                    if obstacle is not None:
                        raise obstacle
                    releases.ask(
                        db, x, "dev", user, datetime.now(), (), running, unknown=releases.unknown_to(settings, db, x, running.get("dev"))
                    )
                except AdminError as exc:
                    refused.append(langue.t(lang, "%s : %s") % (label, said(request, exc)))
                    continue
                asked.append(label)
                LOG.info("Release %s %s asked for dev by %s", x.depot, x.version, user.login)
            db.commit()
            published(db)
        if not ticked:
            refused.append(langue.t(lang, "Aucune release cochée."))
        done = langue.tn(lang, "%d version(s) demandée(s) en dev :", len(asked)) + " " + ", ".join(asked) if asked else ""
        said_back = ([("message", done)] if done else []) + [("erreur", x) for x in refused]
        return RedirectResponse("%s/admin/releases?%s" % (base, urlencode(said_back)), status_code=303)

    def tokens_screen(
        request: Request, user: User, created: str = "", created_label: str = "", message: str = "", erreur: str = ""
    ) -> HTMLResponse:
        english = language(request) == langue.EN
        with session() as db:
            rows = [
                {
                    "id": x.id,
                    "libelle": x.label,
                    "debut": x.hint,
                    "nom": x.name,
                    "login": x.login,
                    "cree": portail.moment(x.created_at, english),
                    "utilise": portail.moment(x.used_at, english) if x.used_at else "",
                    "revoque": portail.moment(x.revoked_at, english) if x.revoked_at else "",
                    "revoque_par": x.revoked_by,
                }
                for x in jetons.listed(db)
            ]
        return screen(
            request,
            user,
            "Jetons personnels",
            "jetons.html",
            jetons=rows,
            nouveau=created,
            nouveau_nom=created_label,
            moi=user.name,
            message=message,
            erreur=erreur,
        )

    @app.get("/admin/jetons", include_in_schema=False)
    def tokens_home(request: Request, message: str = "") -> Response:
        """The personal tokens of the tech admins (24/11/2026): what lets Cockpit drop a zip and ask for dev in their
        name, without a browser (the SSO of the production hub cannot be gone through by a tool)."""
        try:
            user = release_admin(request)
        except LookupError:
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Accès réservé", str(exc))
        return tokens_screen(request, user, message=message[:300])

    @app.post("/admin/jetons", include_in_schema=False)
    def tokens_create(request: Request, label: str = Form("", alias="libelle"), token: str = Form("", alias="csrf")) -> Response:
        """A new token for the tech admin who asks, shown once, on this answer only (never in an address)."""
        try:
            checked(request, token)
            user = release_admin(request)
        except LookupError:
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        with session() as db:
            try:
                row, created = jetons.create(db, user, label, datetime.now())
                db.commit()
            except AdminError as exc:
                db.rollback()
                return tokens_screen(request, user, erreur=said(request, exc))
            LOG.info("Personal token %s (%s...) created by %s", row.label, row.hint, user.login)
            return tokens_screen(request, user, created=created, created_label=row.label)

    @app.post("/admin/jetons/{token_id}/revoquer", include_in_schema=False)
    def tokens_revoke(request: Request, token_id: int, token: str = Form("", alias="csrf")) -> Response:
        try:
            checked(request, token)
            user = release_admin(request)
        except LookupError:
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        with session() as db:
            try:
                row = jetons.revoke(db, token_id, user, datetime.now())
                db.commit()
            except AdminError as exc:
                db.rollback()
                return tokens_screen(request, user, erreur=said(request, exc))
            LOG.info("Personal token %s (%s...) of %s revoked by %s", row.label, row.hint, row.login, user.login)
            done = langue.t(language(request), "Jeton %s révoqué.") % row.label
        return RedirectResponse(base + "/admin/jetons?" + urlencode({"message": done}), status_code=303)

    def by_token(request: Request) -> Tuple[User, str]:
        """The tech admin a tool acts as, by their personal token (Authorization: Bearer, 24/11/2026), with the rights
        they have now, and the label of the token. LookupError: the releases are off; PermissionError: no token, or
        not one of the hub, or revoked; access.AccessDenied: its owner is no longer tech admin."""
        if not settings.release_enabled:
            raise LookupError()
        with session() as db:
            row = jetons.find(db, jetons.presented(request.headers), datetime.now())
            if row is None:
                raise PermissionError()
            login, name, label = row.login, row.name, row.label
            db.commit()  # its last use
            user = access.with_rights(db, access.person(login, name), settings.tech_admins)
        if not user.is_tech_admin:
            raise access.AccessDenied("Les releases sont réservées au tech admin.")
        return user, label

    def token_refusal(
        request: Request, call: Callable[[Request], Tuple[User, str]]
    ) -> Tuple[str, Optional[Response], Optional[Tuple[User, str]]]:
        """The language of the answer (?lang=fr|en), and the refusal of a call without a valid token, or its owner."""
        lang = langue.of(request.query_params.get("lang") or request.cookies.get(langue.COOKIE))
        try:
            return lang, None, call(request)
        except LookupError:
            return lang, JSONResponse({"detail": langue.t(lang, "Cette page n'existe pas.")}, status_code=404), None
        except PermissionError:
            return (
                lang,
                JSONResponse(
                    {"detail": langue.t(lang, "Jeton personnel absent, inconnu ou révoqué.")},
                    status_code=401,
                    headers={"WWW-Authenticate": "Bearer"},
                ),
                None,
            )
        except access.AccessDenied as exc:
            return lang, JSONResponse({"detail": langue.t(lang, str(exc))}, status_code=403), None

    @app.get("/api/jeton", include_in_schema=False)
    def token_check(request: Request) -> Response:
        """Whom a personal token acts as (Cockpit, when its address and token are set): nothing changes."""
        _, refused, found = token_refusal(request, by_token)
        if refused is not None or found is None:
            return refused or Response(status_code=500)
        return JSONResponse({"par": found[0].name, "jeton": found[1]}, headers=NO_CACHE)

    @app.post("/api/releases/dev", include_in_schema=False)
    async def release_api(request: Request, uploads: List[UploadFile] = File(..., alias="zip")) -> Response:
        """Cockpit drops the zips of a delivery and asks for dev, in one call, with a personal token (24/11/2026, Bruno:
        the job of the integrator reads a-livrer.json every quarter of an hour, and dropping by hand made him miss it).
        Each zip as on the Release page (releases.drop, then releases.ask for dev, the audit and the journal of a drop
        by hand, marked « via Cockpit »), but asked even when the window would have stopped: a database going back
        (EX-124) and the variables to set (EX-106) are said in the answer and kept in the audit (Bruno's choice). What
        cannot be asked is refused with its reason, as in the window: zip purged, asked already, delivered in dev
        already (forcing stays on the Release tab), an older version of a repository sent with a newer one. The answer,
        in JSON, says for each zip whether it was dropped, asked, why not, and the variables to set. ?lang=fr|en."""
        lang, refused, found = token_refusal(request, by_token)
        if refused is not None or found is None:
            return refused or Response(status_code=500)
        user, label = found

        def told(exc: AdminError) -> str:
            return langue.t(lang, exc.text) % exc.values if exc.values else langue.t(lang, exc.text)

        # the zip read, its digest, written, its migrations read, the monitoring read, a-livrer.json written again: in a thread, never in
        # the loop of the server, which would make every page, /health and /saison.json wait (audit of 26/11/2026)
        def work() -> Response:
            LOG.info("Release API called by %s with the personal token %s", user.login, label)
            known_site = Site.read(site)
            lines: List[Dict[str, Any]] = []
            kept: List[Tuple[Release, Dict[str, Any]]] = []
            with session() as db:
                for upload in uploads:
                    line: Dict[str, Any] = {
                        "fichier": upload.filename or "",
                        "depose": False,
                        "release": None,
                        "projet": "",
                        "depot": "",
                        "version": "",
                        "demande_dev": False,
                        "raison": "",
                        "avertissements": [],
                        "variables": [],
                        "variables_texte": "",
                    }
                    lines.append(line)
                    data = upload.file.read(releases.MAX_BYTES + 1)
                    try:
                        release = releases.drop(
                            db, settings, known_site, upload.filename or "", data, user, datetime.now(), via=releases.VIA_COCKPIT
                        )
                        db.commit()
                    except AdminError as exc:
                        db.rollback()
                        line["raison"] = told(exc)
                        continue
                    LOG.info("Release %s %s dropped by %s", release.depot, release.version, user.login)
                    line.update(depose=True, release=release.id, projet=release.project, depot=release.depot, version=release.version)
                    kept.append((release, line))
                published(db)  # a purge may take a zip Jenkins was to deliver
                dropped_now = [x for x, _ in kept]
                projects = list(dict.fromkeys(x.project for x in dropped_now))
                read, depots = read_fleet(db, known_site, projects, ("dev", "prod"))
                releases.harvest(db, settings, datetime.now())
                mark_seen(db, known_site, depots)
                for x, line in kept:
                    running = running_of(depots.get(x.depot, {}))
                    to_set = releases.to_add(releases.variables_text(settings, x))
                    line.update(variables=to_set, variables_texte=releases.variables(settings, x))
                    warned: List[str] = []
                    try:
                        obstacle = releases.not_for_dev(x, running, dropped_now)
                        if obstacle is not None:
                            raise obstacle
                        back = releases.unknown_to(settings, db, x, running.get("dev"))
                        shown = window(lang, x.version, "dev", False, back, running.get("dev", ""), "")
                        if shown:
                            warned.append(shown["texte"])
                        if to_set:
                            warned.append(
                                langue.tn(lang, "%d variable(s) à reporter sur le serveur de dev :", len(to_set)) + " " + ", ".join(to_set)
                            )
                        releases.ask(
                            db,
                            x,
                            "dev",
                            user,
                            datetime.now(),
                            (),
                            running,
                            unknown=back,
                            notes=(["%s %s" % (releases.TO_SET, ", ".join(to_set))] if to_set else []) + [releases.VIA_COCKPIT],
                        )
                    except AdminError as exc:
                        line["raison"] = told(exc)
                        continue
                    LOG.info("Release %s %s asked for dev by %s", x.depot, x.version, user.login)
                    line.update(demande_dev=True, avertissements=warned)
                db.commit()
                published(db)
            return JSONResponse({"ok": all(line["demande_dev"] for line in lines), "par": user.name, "zips": lines}, headers=NO_CACHE)

        return await asyncio.to_thread(work)

    @app.post("/releases/{project}/deposer", include_in_schema=False)
    async def release_drop(
        request: Request, project: str, upload: UploadFile = File(..., alias="zip"), token: str = Form("", alias="csrf")
    ) -> Response:
        return await dropped(request, project, upload, token)

    @app.post("/releases/{project}/{release_id}/{env}", include_in_schema=False)
    def release_ask(
        request: Request,
        project: str,
        release_id: int,
        env: str,
        token: str = Form("", alias="csrf"),
        force: str = Form("", alias="forcer"),
        dev_ok: str = Form("", alias="dev_valide"),
        back: str = Form("", alias="retour"),
    ) -> Response:
        """Ask for dev or prod: the Jenkins job finds it in releases/a-livrer.json. forcer: the dev again, although it
        was delivered there (its window said so); dev_valide: the window of prod said the dev was validated."""
        try:
            checked(request, token)
            user = release_admin(request, project)
        except LookupError:
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))

        # the button that brings prod up to dev on the Release page of the menu comes back there (02/12/2026)
        def after_ask(**query: str) -> str:
            if back == "admin":  # the dashboard of the tech admin (07/12/2026)
                return "%s/admin" % base
            if back != "menu":
                return release_page(project, **query)
            return "%s/admin/releases?%s" % (base, urlencode(query))

        with session() as db:
            try:
                release = releases.get(db, release_id, project)
                waiting = modifications.blocking(requirements(request, db, project), delivery(release)) if env == "prod" else []
                known_site = Site.read(site)
                _, depots = read_fleet(db, known_site, [project], ("dev", "prod"))
                releases.harvest(db, settings, datetime.now())
                mark_seen(db, known_site, depots)
                here = running_of(depots.get(release.depot, {}))
                releases.ask(
                    db,
                    release,
                    env,
                    user,
                    datetime.now(),
                    waiting,
                    here,
                    force=force == "1",
                    dev_ok=dev_ok == "1",
                    unknown=releases.unknown_to(settings, db, release, here.get(env)),
                )
                db.commit()
                published(db)
            except AdminError as exc:
                db.rollback()
                return RedirectResponse(after_ask(erreur=said(request, exc)), status_code=303)
            LOG.info("Release %s %s asked for %s by %s", release.depot, release.version, env, user.login)
            done = langue.t(language(request), "Version %s demandée en %s.") % (release.version, env)
        return RedirectResponse(after_ask(message=done), status_code=303)

    @app.post("/releases/{project}/{release_id}/{env}/intervention", include_in_schema=False)
    def release_intervene(
        request: Request,
        project: str,
        release_id: int,
        env: str,
        token: str = Form("", alias="csrf"),
        kind: str = Form("", alias="type"),
        when: str = Form("", alias="quand"),
        note: str = Form(""),
    ) -> Response:
        """A delivery the tech admin notes by hand on the latest request of a release (30/10/2026): delivered by hand
        or failed, when, and what happened; the request leaves a-livrer.json."""
        try:
            checked(request, token)
            user = release_admin(request, project)
        except LookupError:
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        with session() as db:
            try:
                release = releases.get(db, release_id, project)
                try:
                    moment = datetime.fromisoformat(when) if when.strip() else None
                except ValueError:
                    raise AdminError("Date et heure illisibles : %s.", when[:40]) from None
                releases.intervene(db, release, env, kind, note, user, datetime.now(), moment)
                db.commit()
                published(db)
            except AdminError as exc:
                db.rollback()
                return RedirectResponse(release_page(project, erreur=said(request, exc)), status_code=303)
            LOG.info("Release %s %s noted %s in %s by %s", release.depot, release.version, kind, env, user.login)
            done = langue.t(language(request), "Intervention notée sur la %s en %s.") % (release.version, env)
        return RedirectResponse(release_page(project, message=done), status_code=303)

    def fingerprint(path: Path) -> str:
        """8 characters of the SHA-1 of a file of the site (as build.py), so that a new version is not read from the cache."""
        return hashlib.sha1(path.read_bytes()).hexdigest()[:8] if path.is_file() else "0"  # noqa: S324 - not a secret

    # The head of the pages (style sheets and scripts with their fingerprint), for the CTO Office Portal
    head_of_frame = re.compile(r"<head>.*?</head>", re.S)
    appbar_of_frame = re.compile(r'<header class="appbar">.*?</header>', re.S)
    accesses = vitrine.Accesses(access_reader) if access_reader else vitrine.Accesses()
    states = vitrine.States(state_reader) if state_reader else vitrine.States()

    def portal_head(folder: Path, title: str) -> Markup:
        """The head of the pages of the site (style sheets and scripts with their fingerprint), with its own title."""
        frame = (folder / "_cadre.html").read_text(encoding="utf-8") if (folder / "_cadre.html").is_file() else ""
        head = head_of_frame.search(frame)
        head_text = (head.group(0) if head else '<head><meta charset="utf-8"></head>').replace("__BASE__", base)
        head_text = re.sub(r"<title>.*?</title>", "<title>%s</title>" % html.escape(title), head_text, count=1, flags=re.S)
        return Markup(head_text)  # noqa: S704  written by build.py

    def today() -> date:
        """The day of the server (advent_day in the tests): the weather opens in production at 0 h on WEATHER_FROM."""
        return (advent_day or date.today)()

    def portal_switch(request: Request, user: Optional[User]) -> Optional[bool]:
        """The switch of the tech admin on the portal (Bruno, 01/12/2026: « je dois avoir un switch à chaque fois en tant
        que tech admin »), while something is hidden from the users in production: True = the view of the users, False =
        the preview; None for anybody else, or when nothing is hidden (outside production)."""
        doors = (
            avis.shown(today()),
            idees.shown(today()),
            bonhomme.shown(today()),
            not pages_portail.to_come(today()),
            requests_of.everything_shown(),
        )
        hidden = not vitrine.weather_in_prod(today()) or (settings.online_links is None and not all(doors))
        if user is None or not user.is_tech_admin or not settings.is_production or not hidden:
            return None
        return request.cookies.get(vitrine.VIEW_COOKIE) == vitrine.USERS_VIEW

    def portal_menu(request: Request, user: Optional[User], lang: str) -> Dict[str, object]:
        """The right of the header of the portal as in the hub (Bruno, 02/12/2026: « la même forme de menu que l'IA hub
        avec le badge à droite et la gestion des thèmes »): the account menu (theme, language, role, View as) and the
        Tech admin menu; for somebody not signed in, a menu with the theme and the language only."""
        view = bool(portal_switch(request, user))
        pages = {page: pages_portail.visible(page, settings, user, today(), view) for page in pages_portail.PAGES}
        if user is None:
            shown_to_all = settings.online_links is None and espace.opened(espace.USAGE, today(), False)
            box = settings.online_links is None and idees.shown(today())  # the idea box sends to the SSO (door 7)
            return {"compte": "", "admin": "", "env_mark": env_mark, "usage": shown_to_all, "boite": box, "pages_portail": pages}
        return {
            "pages_portail": pages,
            "boite": idees_page.open_to(idea_hub, request, user),
            "compte": Markup(menu(request, user)),  # noqa: S704  rendered by the templates of the application
            "admin": Markup(admin_entry(lang, user)),  # noqa: S704  written here
            "env_mark": env_mark,
            "usage": settings.online_links is None and espace.opened(espace.USAGE, today(), user.is_tech_admin),
        }

    @app.post("/portal/vue", include_in_schema=False)
    def portal_view(vue: str = Form(""), retour: str = Form("")) -> Response:
        """The switch of the tech admin: the view of the users, or the preview; back to the same page of the portal."""
        safe = retour.startswith(base + "/portal") and back_to(retour) == retour  # never another site
        response = RedirectResponse(retour if safe else base + "/portal", status_code=303)
        if vue == vitrine.USERS_VIEW:
            response.set_cookie(vitrine.VIEW_COOKIE, vitrine.USERS_VIEW, samesite="lax", httponly=True, max_age=30 * 24 * 3600)
        else:
            response.delete_cookie(vitrine.VIEW_COOKIE)
        return response

    def portal_apps(
        folder: Path, user: Optional[User], now: datetime, users_view: bool = False
    ) -> Tuple[List[vitrine.App], Optional[Dict[str, int]], bool]:
        """The applications of the portal, with their weather (door 3 of the advent calendar) when it shows: for everybody
        outside production; in production, hidden until Bruno says so (01/12/2026: « je voudrais le tester en dev mais
        en prod je veux le cacher pour le moment », until vitrine.WEATHER_FROM), in preview for the tech admin only, and not
        for a tech admin acting as somebody else (« bien être sûr de la vue qu'auront les utilisateurs »); nobody else
        makes an application be read. Returns the applications, how many in each state (None when the weather does not
        show), the preview."""
        listed = site_files.decoded(folder / "portail.json", {}) or {}
        found = Site.read(site)
        shown = not settings.is_production or vitrine.weather_in_prod(today())
        preview = not shown and user is not None and user.is_tech_admin and not users_view
        with session() as db:
            addresses = adresses.read(db)
            opened, windows = (
                (incidents.under_way(db, technical_only=True), incidents.maintenances(db, now)) if shown or preview else ([], [])
            )
        apps = vitrine.shown(listed, found.projects, found.deployed, addresses, settings.online_links)
        if not shown and not preview:
            return apps, None, False
        readings = states.of(read_links(apps, found, addresses))
        return apps, vitrine.weather(apps, readings, opened, windows, now, healths), preview

    def weather_helpers(lang: str, now: datetime) -> Dict[str, object]:
        english = lang == langue.EN
        return {
            "heure": lambda when: vitrine.hour(when, english),
            "jour_mois": lambda when: vitrine.day_month(when, english),
            "aujourd_hui": now.date(),
        }

    def with_accesses(request: Request, apps: List[vitrine.App], user: Optional[User], lang: str, found: Site) -> None:
        """The access of the person to each application (bnp-shared 0.28.0), in "acces" and "sans_acces"; nothing asked
        without the SSO or online. The hub says its own."""
        identity = (
            sso.identity_of(settings, request.cookies.get(sso.identity_cookie(settings)))
            if user is not None and settings.auth_mode == "sso" and settings.online_links is None
            else None
        )
        told = (  # the other applications say the roles of the person (bnp-shared 0.28.0); nothing asked without the SSO
            accesses.of(
                {str(a["cle"]): str(a["url"]) for a in apps if a["cle"] != "hub"},
                acces.Who(identity.uid, identity.login, identity.email),
                settings.monitoring_token,
            )
            if identity is not None
            else {}
        )
        for app_shown in apps:
            app_shown["acces"], app_shown["sans_acces"] = "", False
            if app_shown["cle"] == "hub":  # its own access, which the hub knows
                app_shown["acces"] = role_label(user, lang, found.projects) if user is not None else ""
                continue
            said = told.get(str(app_shown["cle"]))
            if said is not None and said.known:
                app_shown["acces"] = vitrine.access_label(said, langue.t(lang, access.ROLE_LABELS[access.TECH_ADMIN]))
            elif said is not None:
                app_shown["sans_acces"] = True

    def portal_feedback(
        request: Request, user: Optional[User], lang: str, apps: List[vitrine.App], users_view: bool
    ) -> Optional[Dict[str, object]]:
        """The thumbs of the cards (door 6 of the advent calendar, avis.py): for everybody from the 6th of December, the
        tech admin alone before, in preview; nothing online, nobody reads them there. None when they do not show."""
        preview = not avis.shown(today())
        tech = user is not None and user.is_tech_admin and not users_view
        if not apps or settings.online_links is not None or (preview and not tech):
            return None
        mine: Dict[str, Feedback] = {}
        login = user.login if user is not None else ""
        if login:
            with session() as db:
                mine = avis.mine(db, login, preview)
        sign_in = base + "/index.html"  # without the SSO, nobody picked yet: View as, in the account menu of the hub
        if settings.auth_mode == "sso":
            sign_in = "%s%s?%s" % (base, sso.START_PATH, urlencode({"then": base + "/portal"}))
        return {
            "miens": mine,
            "jeton": csrf(user) if user is not None and login else "",
            "connexion": sign_in,
            "apercu": preview,
            "ouverture": portail.day(datetime(avent.YEAR, avent.MONTH, avis.DAY), lang == langue.EN),
            "mot_max": avis.WORD_MAX,
            "appli": request.query_params.get("appli", ""),
            "message": {
                "ok": langue.t(lang, "Votre avis est enregistré. Merci !"),
                "retire": langue.t(lang, "Votre avis est retiré."),
            }.get(request.query_params.get("avis", ""), ""),
            "erreur": request.query_params.get("avis_erreur", "")[:300],
        }

    def feedback_allowed(request: Request, user: User, key: str) -> bool:
        """Whether a person may give a feedback on that application: shown that day, and on the portal."""
        if settings.online_links is not None or not avis.shown(today(), user.is_tech_admin):
            return False
        listed = site_files.decoded(langue.folder(site, language(request)) / "portail.json", {}) or {}
        found = Site.read(site)
        with session() as db:
            addresses = adresses.read(db)
        return key in [a["cle"] for a in vitrine.shown(listed, found.projects, found.deployed, addresses)]

    def feedback_change(request: Request, key: str, token: str, change: Callable[[Session, User], None], done: str) -> Response:
        """A feedback given, changed or taken back, then the card it is on. The word is never written in the log."""
        try:
            user = checked(request, token)
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        if not feedback_allowed(request, user, key):
            return refusal(request, user, 404, "Page introuvable", "Cette application n'est pas sur le portail.")
        told = {"appli": key, "avis": done}
        with session() as db:
            try:
                change(db, user)
                db.commit()
            except AdminError as exc:
                db.rollback()
                told = {"appli": key, "avis_erreur": said(request, exc)}
        if "avis" in told:
            LOG.info("Feedback on %s: %s by %s", key, "taken back" if done == "retire" else "given", user.login)
        return RedirectResponse("%s/portal?%s#avis-%s" % (base, urlencode(told), key), status_code=303)

    @app.post("/portal/{key}/avis", include_in_schema=False)
    def portal_feedback_give(
        request: Request,
        key: str,
        pouce: str = Form(""),
        mot: Optional[str] = Form(None),
        token: str = Form("", alias="csrf"),
    ) -> Response:
        """Thumbs up or down on an application (one click, the word untouched), or both from the window of the card."""

        def change(db: Session, user: User) -> None:
            avis.give(db, user, key, pouce, mot, datetime.now(), avis.trying(today()))

        return feedback_change(request, key, token, change, "ok")

    @app.post("/portal/{key}/avis/retirer", include_in_schema=False)
    def portal_feedback_take_back(request: Request, key: str, token: str = Form("", alias="csrf")) -> Response:
        def change(db: Session, user: User) -> None:
            avis.take_back(db, user, key, datetime.now(), avis.trying(today()))

        return feedback_change(request, key, token, change, "retire")

    def with_survey(request: Request, response: HTMLResponse, user: Optional[User], path: str) -> HTMLResponse:
        """The survey of the month (sondage.py), in a window that opens by itself over the page for a person signed in who
        has not answered nor put it off, once a day (a cookie); ?sondage=1 opens it again (a tech admin, any day:
        a trial outside the survey). Never online."""
        wanted = request.query_params.get("sondage", "")
        open_now = sondage.opened(today())
        login = user.login if user is not None else ""
        if user is None or not login or settings.online_links is not None or not (open_now or user.is_tech_admin):
            return response
        refused = request.query_params.get("sondage_erreur", "")[:300]
        if wanted != "merci":
            offered = open_now and request.cookies.get(sondage.COOKIE) != today().isoformat()
            if not (wanted == "1" or refused or offered):
                return response
            if open_now:
                with session() as db:
                    asked_for = wanted == "1" or refused  # closed or put off, it opens again when asked for
                    if sondage.answered(db, login, today()) if asked_for else not sondage.waited(db, login, today()):
                        return response
        part = TEMPLATES.get_template("sondage.html").render(
            base=base,
            langue=language(request),
            csrf=csrf(user),
            retour=base + path,
            merci=wanted == "merci",
            a_fermer=bool(wanted or refused),
            essai=not open_now,
            erreur=refused,
            questions=sondage.QUESTIONS,
            etoiles=sondage.STARS,
            mot_max=sondage.WORD_MAX,
        )
        page = bytes(response.body).decode("utf-8").replace("</body>", part + "</body>", 1)
        out = HTMLResponse(page, status_code=response.status_code, headers=NO_CACHE)
        if wanted != "merci" and open_now:
            keep(request, out, sondage.COOKIE, today().isoformat(), sondage.OFFERED)
        return out

    @app.post("/sondage/choix", include_in_schema=False)
    def survey_choice(request: Request, choix: str = Form(""), token: str = Form("", alias="csrf")) -> Response:
        """« Répondre plus tard » or the window closed (hub.js): nothing to show; a trial keeps nothing."""
        try:
            user = checked(request, token)
        except access.AccessDenied:
            return Response(status_code=403)
        if settings.online_links is not None or not sondage.opened(today()):
            return Response(status_code=404)
        with session() as db:
            try:
                sondage.put_off(db, user.login, choix, today())
            except AdminError:
                return Response(status_code=400)
            db.commit()
        return Response(status_code=204)

    @app.post("/sondage", include_in_schema=False)
    def survey_answer(
        request: Request,
        overall: str = Form(""),
        easy: str = Form(""),
        useful: str = Form(""),
        mot: str = Form(""),
        retour: str = Form(""),
        token: str = Form("", alias="csrf"),
    ) -> Response:
        """The answer to the survey of the month; nothing of it is written in the log. Outside the survey, a trial of a
        tech admin."""
        try:
            user = checked(request, token)
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        if settings.online_links is not None or not (sondage.opened(today()) or user.is_tech_admin):
            return refusal(request, user, 404, "Page introuvable", "Le sondage est fermé.")
        told = {"sondage": "merci"}
        with session() as db:
            try:
                sondage.answer(db, user, {"overall": overall, "easy": easy, "useful": useful}, mot, today(), datetime.now())
                db.commit()
            except AdminError as exc:
                db.rollback()
                told = {"sondage_erreur": said(request, exc)}
        if "sondage" in told:
            LOG.info("Survey of %s answered by %s", sondage.month_of(today()), user.login)
        back = retour if retour in (base + "/portal", base + "/index.html") else base + "/portal"  # never another site
        return RedirectResponse("%s?%s" % (back, urlencode(told)), status_code=303)

    @app.get("/admin/avis", include_in_schema=False)
    def survey_report(request: Request, mois: str = "") -> Response:
        """The report of the monthly survey, for the tech admin (never online)."""
        try:
            user = admin_only(request)
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Accès réservé", str(exc))
        if settings.online_links is not None:
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        lang, day = language(request), today()
        english = lang == langue.EN
        with session() as db:
            listed = sondage.months(db)
            chosen = next((str(m["mois"]) for m in listed if m["mois"] == mois), str(listed[0]["mois"]) if listed else "")
            found = sondage.answers(db, chosen) if chosen else []
            sources = sondage.by_source(db, chosen) if chosen else []
            thumbs = avis.counts(db)
        open_now = sondage.opened(day)
        first, last = sondage.window(max(day, sondage.START))
        if day > last:
            first, last = sondage.window((day.replace(day=1) + timedelta(days=32)).replace(day=1))
        texts = [portail.day(datetime(d.year, d.month, d.day), english) for d in (first, last)]

        def figure(value: float) -> str:
            return ("%.1f" % value).replace(".", "." if english else ",")

        listed_site = Site.read(site)
        projects = listed_site.projects
        named = {(listed_site.deployed(k) or "").replace("-", "_"): name for k, name in projects.items()}
        named[""] = "IA Project Hub"
        said_window = langue.t(lang, "Prochain sondage : du %s au %s")
        if open_now:
            said_window = langue.t(lang, "Sondage ouvert du %s au %s")
        return screen(
            request,
            user,
            "Avis du mois",
            "avis_mois.html",
            mois=listed,
            choisi=chosen,
            reponses=found,
            sources=sources,
            nom_appli=lambda key: named.get(key.replace("-", "_"), key) or "IA Project Hub",
            pouces=[(projects[k], k, *thumbs[k]) for k in projects if k in thumbs],
            questions=sondage.QUESTIONS,
            etoiles=sondage.STARS,
            ouvert=open_now,
            fenetre=said_window % tuple(texts),
            nom_mois=lambda m: "%s %s" % ((portail.MONTHS_EN if english else portail.MONTHS)[int(m[5:]) - 1], m[:4]),
            note=figure,
            ecart=lambda value: ("+" if value > 0 else "") + figure(value),
            jour=lambda when: portail.day(when, english),
        )

    def usage_page(request: Request, user: Optional[User], rows: Callable[[str], Dict[str, object]]) -> Response:
        """The dashboard of use of the portal (door 21): figures only; rows(prefix of a project) gives what is known."""
        lang = language(request)
        folder = langue.folder(site, lang)
        apps, meteo, _preview = portal_apps(folder, user, datetime.now(), False)
        body = TEMPLATES.get_template("portail_usage.html").render(
            base=base,
            langue=lang,
            head=portal_head(folder, langue.t(lang, "Usage des applications") + " - CTO Office Portal"),
            lignes=[(a, rows(str(a["cle"]))) for a in apps],
            meteo=meteo,
            bascule=None,
            **portal_menu(request, user, lang),
            connexion="",
            hub=base + "/index.html",
            calendrier=base + "/adventcalendar" if avent.on_portal(today()) else "",
            apercu=not avent.revealed(espace.USAGE, today()),
            jour=lambda text: portail.day(datetime.fromisoformat(text), lang == langue.EN),
        )
        text = marked(seasoned(snow_preview(body, user is not None and user.may_switch), base), env_mark, lang)
        return HTMLResponse(contacted(text, settings.contact_mail, lang), headers=NO_CACHE)

    @app.get("/portal", include_in_schema=False)
    def cto_portal(request: Request) -> Response:
        """CTO Office Portal (Bruno, 30/11/2026): the applications in production, their link, their documents and who
        they are for. Open to everybody (« accès libre pour le portail »): with the SSO, nobody is sent to it; who is
        signed in sees whether they may use the hub. Each application opens in a new tab."""
        lang = language(request)
        folder = langue.folder(site, lang)
        try:
            user: Optional[User] = who(request)
        except access.SignInNeeded:
            user = None
        found = Site.read(site)
        now = datetime.now()
        switch = portal_switch(request, user)
        apps, meteo, weather_preview = portal_apps(folder, user, now, bool(switch))
        with_accesses(request, apps, user, lang, found)
        sign_in = "%s%s?%s" % (base, sso.START_PATH, urlencode({"then": "%s/portal?%s=1" % (base, bonhomme.OPEN)}))
        mascot = bonhomme.on_portal(settings, user, today(), bool(switch), llm_call, sign_in)
        body = TEMPLATES.get_template("portail.html").render(
            bonhomme=mascot,
            base=base,
            langue=lang,
            head=portal_head(folder, "CTO Office Portal"),
            apps=apps,
            avis=portal_feedback(request, user, lang, apps, bool(switch)),
            demandes=requests_of.on_cards(request, user, lang, bool(switch)),
            meteo=meteo,
            meteo_apercu=weather_preview,
            bascule=switch,
            **weather_helpers(lang, now),
            **portal_menu(request, user, lang),
            user=user,
            connexion="%s%s?%s" % (base, sso.START_PATH, urlencode({"then": base + "/portal"}))
            if settings.auth_mode == "sso" and user is None
            else "",
            hub=base + "/index.html",
            calendrier=base + "/adventcalendar" if avent.on_portal((advent_day or date.today)()) else "",
        )
        if mascot is not None and user is not None:
            body = agent_marked(body, user, lang)
            if request.query_params.get(bonhomme.OPEN):
                body = body.replace("<body", "<body data-agent-ouvrir", 1)
        response = HTMLResponse(
            contacted(
                marked(seasoned(snow_preview(body, user is not None and user.may_switch), base), env_mark, lang),
                settings.contact_mail,
                lang,
            ),
            headers=NO_CACHE,
        )
        return with_survey(request, response, user, "/portal")

    @app.get("/portal/meteo", include_in_schema=False)
    def cto_weather(request: Request) -> Response:
        """The weather of the applications (door 3 of the advent calendar, 3 December 2026): the state of each
        application in production, its incident under way and its next maintenance, on a page of its own. Open to
        everybody like the portal from the 3rd of December; before, the tech admin only, in preview (404 for the others)."""
        lang = language(request)
        folder = langue.folder(site, lang)
        try:
            user: Optional[User] = who(request)
        except access.SignInNeeded:
            user = None
        now = datetime.now()
        switch = portal_switch(request, user)
        apps, meteo, preview = portal_apps(folder, user, now, bool(switch))
        if meteo is None:
            return Response(status_code=404)
        names = {"hub": "IA Project Hub", **{str(a["cle"]): str(a.get("nom") or a["cle"]) for a in apps}}
        with session() as db:  # the days before, the server and the models of the gateway, three queries
            lived = incidents.lived_since(db, now - timedelta(days=vitrine.DAYS), technical_only=True)
            vitrine.days_before(apps, lived, now)
            server = machine.sky(machine.recent(db, now), now)
            models = passerelle.weather_of(db, app.state.gateway_reading, passerelle.used(models_used), now, lived, names)
        english = lang == langue.EN
        model_counts = passerelle.counts_of(models)
        body = TEMPLATES.get_template("portail_meteo_page.html").render(
            ciel=vitrine.sky_of({state: n + model_counts.get(state, 0) for state, n in meteo.items()}),
            modeles=models,
            modeles_comptes=model_counts,
            regles={"erreurs": vitrine.MANY_ERRORS, "lente": vitrine.SLOW_MS},
            serveur=server,
            environnement="PROD" if settings.is_production else settings.env.upper(),
            maintenant=now,
            taille=lambda value: machine.size(value, english),
            duree=lambda value: machine.lasted(value, english),
            nombre=lambda value, digits=0: (
                ("{:,.%df}" % digits).format(value).replace(",", " " if not english else ",").replace(".", "," if not english else ".")
            ),
            base=base,
            langue=lang,
            head=portal_head(folder, langue.t(lang, "Météo des applications") + " - CTO Office Portal"),
            apps=apps,
            meteo=meteo,
            meteo_apercu=preview,
            bascule=switch,
            **weather_helpers(lang, now),
            **portal_menu(request, user, lang),
            user=user,
            connexion="%s%s?%s" % (base, sso.START_PATH, urlencode({"then": base + "/portal/meteo"}))
            if settings.auth_mode == "sso" and user is None
            else "",
            hub=base + "/index.html",
            calendrier=base + "/adventcalendar" if avent.on_portal((advent_day or date.today)()) else "",
        )
        return HTMLResponse(
            contacted(
                marked(seasoned(snow_preview(body, user is not None and user.may_switch), base), env_mark, lang),
                settings.contact_mail,
                lang,
            ),
            headers=NO_CACHE,
        )

    espace_routes.install(  # before /portal/{key}: /portal/usage is its own page
        app,
        settings,
        espace_routes.Tools(
            session=session,
            site=lambda: Site.read(site),
            signed=signed,
            who=who,
            checked=checked,
            screen=screen,
            refusal=refusal,
            said=said,
            language=language,
            today=today,
            version=APP_VERSION,
            uses=uses,
            usage_page=usage_page,
            head=avatars.svg_de,  # the face of the Christmas character (door 9)
        ),
    )

    def portal_page(request: Request, user: User, template: str, title: str, path: str, **values: object) -> Response:
        """A page of the portal, with the header of the others (pages_portail.py)."""
        lang = language(request)
        switch = portal_switch(request, user)
        folder = langue.folder(site, lang)
        body = TEMPLATES.get_template(template).render(
            base=base,
            langue=lang,
            head=portal_head(folder, title + " - CTO Office Portal"),
            meteo=not settings.is_production or vitrine.weather_in_prod(today()) or (user.is_tech_admin and not switch),
            bascule=switch,
            user=user,
            connexion="",
            hub=base + "/index.html",
            calendrier=base + "/adventcalendar" if avent.on_portal(today()) else "",
            retour=base + path,
            **portal_menu(request, user, lang),
            **values,
        )
        text = marked(seasoned(snow_preview(body, user.may_switch), base), env_mark, lang)
        return HTMLResponse(contacted(text, settings.contact_mail, lang), headers=NO_CACHE)

    def portal_listed(lang: str) -> List[vitrine.App]:
        """The applications of the portal, without their weather."""
        listed = site_files.decoded(langue.folder(site, lang) / "portail.json", {}) or {}
        found = Site.read(site)
        with session() as db:
            return vitrine.shown(listed, found.projects, found.deployed, adresses.read(db), settings.online_links)

    if agent.available(settings, llm_call):
        models_on["hub"] = True
    pages_portail.register(
        app,
        settings,
        site,
        base=base,
        session=session,
        today=today,
        who=who,
        checked=checked,
        language=language,
        said=said,
        refusal=refusal,
        screen=screen,
        users_view=lambda request, user: bool(portal_switch(request, user)),
        apps_of=portal_listed,
        page_of=portal_page,
        models_on=models_on,
    )

    def dashboard_of(request: Request, user: User) -> tableau_de_bord.Dashboard:
        """What the dashboard of the tech admin shows (07/12/2026): the monitoring read now, once for the page (dev and
        prod of each project, like the Release page), the weather of the production, the models; the rest from the base."""
        now = datetime.now()
        known_site = Site.read(site)
        apps, _, _ = portal_apps(site, user, now)
        sync: List[Dict[str, object]] = []
        with session() as db:
            with_zip = [key for key in known_site.projects if known_site.deployed(key)]
            read, depots_read = read_fleet(db, known_site, with_zip, ("dev", "prod"))
            if settings.release_enabled:
                for key in with_zip:
                    depot = known_site.deployed(key) or ""
                    line = synced(request, db, key, releases.of_depot(db, depot), depots_read.get(depot, {}))
                    if line is None:
                        continue
                    behind = any(line.get(k) for k in ("cible", "attente", "bloque"))
                    if not line["dev"] or not line["prod"]:
                        late = "non-lue"  # never counted in sync (review of 07/12/2026)
                    else:
                        late = "prod" if behind else ("dev" if line["dev"] != line["prod"] else "")
                    sync.append(dict(line, cle=key, nom=known_site.projects.get(key, key), retard=late))
            live = []
            for one in apps:
                key, found_weather = str(one["cle"]), one.get("meteo")
                weather: Mapping[str, object] = found_weather if isinstance(found_weather, dict) else {}
                health = healths.get(key)
                live.append(
                    {
                        "cle": key,
                        "nom": str(one.get("nom") or key),
                        "etat": str(weather.get("etat", vitrine.UNKNOWN)),
                        "ms": weather.get("ms"),
                        "erreurs": health.errors if health is not None else None,
                        "version": running_of(read.get(key, {}), placed=True).get("prod", ""),
                    }
                )
            models = None
            if app.state.gateway_reading is not None:
                found = passerelle.counts_of(passerelle.weather_of(db, app.state.gateway_reading, passerelle.used(models_used), now))
                models = (found[vitrine.AVAILABLE] + found[vitrine.LIGHT], sum(found.values()))
            return tableau_de_bord.build(
                db,
                now,
                sso=settings.auth_mode == "sso",
                tech_admins=settings.tech_admins,
                sync=sync,
                live=live,
                models=models,
                unread=app.state.refusals_unread,
                names=known_site.projects,
                requests=admin_counts().get(console.PLANNING, (0, ""))[0],
                env=settings.own_env,
                holders=app.state.rights_holders,
            )

    tableau_de_bord_page.register(  # the dashboard of the tech admin (07/12/2026)
        app,
        settings,
        tableau_de_bord_page.Tools(who=who, refusal=refusal, screen=screen, gather=dashboard_of, language=language),
    )

    droits_apps_page.register(  # the rights of every application, tabs of the Access rights screen (07/12/2026)
        app,
        settings,
        droits_apps_page.Tools(
            who=who,
            checked=checked,
            refusal=refusal,
            screen=screen,
            language=language,
            rights_apps=lambda: app.state.rights_apps(),  # the tests put theirs
            caller=lambda: rights_caller or droits.call,
            projects=lambda: Site.read(site).projects,
            session=session,
            keep=lambda found: setattr(
                app.state, "rights_holders", {**app.state.rights_holders, **found}
            ),  # merged: one unanswered keeps its holders
        ),
        base,
    )

    passerelle_page.register(  # the page « Modèles IA » (07/12/2026)
        app,
        settings,
        base=base,
        session=session,
        who=who,
        checked=checked,
        language=language,
        said=said,
        refusal=refusal,
        screen=screen,
        used=lambda: passerelle.used(models_used),
        names=lambda: {"hub": "IA Project Hub", **Site.read(site).projects},
        read=gateway_on,
    )

    def idea_apps(request: Request) -> Dict[str, str]:
        listed = site_files.decoded(langue.folder(site, language(request)) / "portail.json", {}) or {}
        found = Site.read(site)
        with session() as db:
            addresses = adresses.read(db)
        return {str(a["cle"]): str(a["nom"]) for a in vitrine.shown(listed, found.projects, found.deployed, addresses)}

    def idea_page(request: Request, user: User, title: str, template: str, status: int, **values: object) -> Response:
        """A page of the portal, signed in or not yet named (View as)."""
        lang = language(request)
        sign_in = base + "/index.html"  # without the SSO, nobody picked yet: View as, in the account menu of the hub
        sheet = '<link rel="stylesheet" href="%s/assets/idees.css?v=%s"><script src="%s/assets/idees.js?v=%s" defer></script></head>' % (
            base,
            fingerprint(site / "assets" / "idees.css"),
            base,
            fingerprint(site / "assets" / "idees.js"),
        )
        head = portal_head(langue.folder(site, lang), title + " - CTO Office Portal").replace("</head>", Markup(sheet), 1)  # noqa: S704
        body = TEMPLATES.get_template(template).render(
            base=base,
            langue=lang,
            head=head,
            meteo=not settings.is_production or vitrine.weather_in_prod(today()),
            bascule=portal_switch(request, user),
            user=user,
            connexion="",
            se_connecter=sign_in,
            hub=base + "/index.html",
            calendrier=base + "/adventcalendar" if avent.on_portal(today()) else "",
            **portal_menu(request, user, lang),
            **values,
        )
        return HTMLResponse(
            contacted(marked(seasoned(snow_preview(body, user.may_switch), base), env_mark, lang), settings.contact_mail, lang),
            status_code=status,
            headers=NO_CACHE,
        )

    idea_hub = idees_page.Hub(
        session=session,
        who=who,
        checked=checked,
        refusal=refusal,
        said=said,
        language=language,
        csrf=csrf,
        today=today,
        apps=idea_apps,
        names=lambda request: Site.read(langue.folder(site, language(request))).projects,
        users_view=lambda request, user: bool(portal_switch(request, user)),
        page=idea_page,
        base=base,
        online=settings.online_links is not None,
    )
    idees_page.add(app, idea_hub)  # door 7 of the advent calendar

    @app.get("/portal/{key}", include_in_schema=False)
    def cto_portal_app(request: Request, key: str) -> Response:
        """The page of an application of the CTO Office Portal (Bruno, 01/12/2026): what it does, for whom, its guided
        tour and its documents (on the card, they were too much). 404 for an application that is not in production."""
        return portal_screen(request, key, "portail_appli.html")

    def portal_screen(request: Request, key: str, template: str, status: int = 200, **values: object) -> Response:
        """A page of an application of the portal, in its frame; 404 when the application is not in production."""
        lang = language(request)
        folder = langue.folder(site, lang)
        try:
            user: Optional[User] = who(request)
        except access.SignInNeeded:
            user = None
        found = Site.read(site)
        now = datetime.now()
        switch = portal_switch(request, user)
        apps, meteo, preview = portal_apps(folder, user, now, bool(switch))
        chosen = [a for a in apps if a["cle"] == key]
        if not chosen:
            return Response(status_code=404)
        with_accesses(request, chosen, user, lang, found)
        body = TEMPLATES.get_template(template).render(
            **values,
            base=base,
            langue=lang,
            head=portal_head(folder, "%s - CTO Office Portal" % chosen[0]["nom"]),
            app=chosen[0],
            demandes=requests_of.on_cards(request, user, lang, bool(switch)),
            meteo=meteo,
            bascule=switch,
            **weather_helpers(lang, now),
            **portal_menu(request, user, lang),
            user=user,
            connexion="%s%s?%s" % (base, sso.START_PATH, urlencode({"then": base + request.url.path}))
            if settings.auth_mode == "sso" and user is None
            else "",
            hub=base + "/index.html",
            calendrier=base + "/adventcalendar" if avent.on_portal((advent_day or date.today)()) else "",
        )
        return HTMLResponse(
            contacted(
                marked(seasoned(snow_preview(body, user is not None and user.may_switch), base), env_mark, lang),
                settings.contact_mail,
                lang,
            ),
            headers=NO_CACHE,
            status_code=status,
        )

    advent_hub = avent_jeux.Hub(
        templates=TEMPLATES,
        base=base,
        site=site,
        online=settings.online_links is not None,
        today=today,
        session=session,
        language=language,
        who=who,
        checked=checked,
        csrf=csrf,
        said=said,
        refusal=refusal,
        screen=screen,
    )
    avent_jeux.mount(app, advent_hub)  # the election (11th door) and « Vrai ou faux : l'IA » (23rd)

    def portal_app(request: Request, user: User, key: str) -> Optional[vitrine.App]:
        """An application of the portal with the access of the person, None when it is not on the portal."""
        lang, found = language(request), Site.read(site)
        listed = site_files.decoded(langue.folder(site, lang) / "portail.json", {}) or {}
        with session() as db:
            addresses = adresses.read(db)
        chosen = [a for a in vitrine.shown(listed, found.projects, found.deployed, addresses) if a["cle"] == key]
        with_accesses(request, chosen, user, lang, found)
        return chosen[0] if chosen else None

    requests_of = demandes.register(  # the questions to the PO and the access requests (doors 10 and 19)
        app,
        demandes.Tools(
            settings=settings,
            base=base,
            known=lambda: Site.read(site),
            session=session,
            who=who,
            checked=checked,
            csrf=csrf,
            language=language,
            today=today,
            screen=screen,
            refusal=refusal,
            said=said,
            portal_screen=portal_screen,
            portal_app=portal_app,
            users_view=lambda request, user: bool(portal_switch(request, user)),
        ),
    )

    @app.get("/adventcalendar", include_in_schema=False)
    def advent_calendar(request: Request) -> Response:
        """The advent calendar of the IA Factory (Bruno, 30/11/2026): one door a day from the 1st to the 24th of
        December, opened on its day (Paris time); nothing of a closed door is written in the page. Open to everybody,
        through the SSO like every page (Bruno, 30/11/2026: « tout le monde se connecte vu que c'est du SSO »): the
        person is named, their doors kept, their first name ready; a tech admin previews every door with ?apercu=1."""
        lang = language(request)
        folder = langue.folder(site, lang)
        user: User = who(request)  # nobody signed in through the SSO: sent to it, back here (SignInNeeded)
        day = (advent_day or date.today)()
        preview = request.query_params.get("apercu") == "1" and user is not None and user.may_switch
        frame = (folder / "_cadre.html").read_text(encoding="utf-8") if (folder / "_cadre.html").is_file() else ""
        head = head_of_frame.search(frame)
        head_text = (head.group(0) if head else '<head><meta charset="utf-8"></head>').replace("__BASE__", base)
        title = langue.t(lang, "Le calendrier de l'avent de l'IA Factory")
        head_text = re.sub(r"<title>.*?</title>", "<title>%s</title>" % title, head_text, count=1, flags=re.S)
        sheet = '<link rel="stylesheet" href="%s/assets/avent.css?v=%s">' % (base, fingerprint(site / "assets" / "avent.css"))
        head_text = head_text.replace("</head>", sheet + "</head>", 1)
        coming = avent.next_day(day)
        english = lang == langue.EN
        wanted = avent.prod_wanted(day, preview)
        prod: Dict[str, str] = {}
        if wanted:  # the Prod link of a project given by an open door (the 22nd), as the portal reads it
            with session() as db:
                addresses = adresses.read(db)
            found = Site.read(site)
            prod = {key: vitrine.prod_link(key, found.deployed, addresses, settings.online_links) for key in wanted}
        doors = avent.doors(day, lang, base, preview, prod)
        login = user.login if user is not None else ""
        seen: Set[int] = set()
        if login:  # the doors this person opened, in one query
            with session() as db:
                seen = visites.opened(db, login)
        for door in doors:  # « le 7 décembre 2026 », said on a closed door
            door["date"] = portail.day(datetime(avent.YEAR, avent.MONTH, int(str(door["jour"]))), english)
        # the header of the hub, its menu, the account badge and the themes (Bruno, 02/12/2026: « que le calendrier
        # de l'avent reprenne la barre de menu du ia hub avec le badge et la gestion des thèmes »)
        hub_frame = Site.read(folder).frame(
            base, title, "", menu(request, user), hub_entries(lang, user, "/adventcalendar", avent.opened_until(day) > 0 or preview)
        )
        bar = appbar_of_frame.search(hub_frame)
        calendar = TEMPLATES.get_template("avent.html")
        body = calendar.render(
            entete=Markup(bar.group(0)) if bar else "",  # noqa: S704  written by build.py and the templates
            base=base,
            langue=lang,
            head=Markup(head_text),  # noqa: S704  written by build.py
            portes=doors,
            ouvertes=avent.opened_until(day),
            du_jour=avent.current(day),
            nombre=len(avent.DAYS),
            prochaine=portail.day(datetime(coming.year, coming.month, coming.day), english) if coming else "",
            apercu=preview,
            peut_apercu=user is not None and user.may_switch and not preview and coming is not None,
            annee=avent.YEAR,
            attente=(date(avent.YEAR, avent.MONTH, 1) - day).days,
            v_js=fingerprint(site / "assets" / "avent.js"),
            user=user,
            hub=base + "/index.html",
            connecte=bool(login),
            csrf=csrf(user) if login and user is not None else "",
            vues=set() if preview else seen,
            **avent_jeux.parts(advent_hub, request, user, day, preview),
        )
        return HTMLResponse(
            contacted(
                marked(seasoned(with_agent(body, user, lang), base), env_mark, lang),
                settings.contact_mail,
                lang,
            ),
            headers=NO_CACHE,
        )

    def advent_page(
        request: Request, user: User, title: str, template: str, here: str = "/adventcalendar", **values: object
    ) -> HTMLResponse:
        """A page in the world of the calendar, in the header of the hub, with its own sheet and script (template.css, .js)."""
        lang = language(request)
        folder, name = langue.folder(site, lang), template.removesuffix(".html")
        sheets = "".join(
            '<link rel="stylesheet" href="%s/assets/%s.css?v=%s">' % (base, sheet, fingerprint(site / "assets" / (sheet + ".css")))
            for sheet in ("avent", name)
        )
        entries = hub_entries(lang, user, here, avent.opened_until(today()) > 0)
        bar = appbar_of_frame.search(Site.read(folder).frame(base, langue.t(lang, title), "", menu(request, user), entries))
        body = TEMPLATES.get_template(template).render(
            entete=Markup(bar.group(0)) if bar else "",  # noqa: S704  written by build.py and the templates
            base=base,
            langue=lang,
            head=Markup(str(portal_head(folder, langue.t(lang, title))).replace("</head>", sheets + "</head>", 1)),  # noqa: S704  idem
            v_ciel=fingerprint(site / "assets" / "avent.js"),
            v_js=fingerprint(site / "assets" / (name + ".js")),
            connecte=bool(user.login),
            csrf=csrf(user),
            **values,
        )
        text = marked(seasoned(with_agent(body, user, lang), base), env_mark, lang)
        return HTMLResponse(contacted(text, settings.contact_mail, lang), headers=NO_CACHE)

    characters = personnage.Hub(
        base=base,
        site=site,
        online=settings.online_links is not None,
        today=today,
        session=session,
        who=who,
        checked=checked,
        language=language,
        said=said,
        refusal=refusal,
        back_to=back_to,
        page=advent_page,
    )
    personnage.routes(app, characters)

    @app.get("/adventcalendar/voeux", include_in_schema=False)
    def advent_card(request: Request) -> Response:
        """The greeting card of the IA Factory, door 24 of the advent calendar (voeux.py): from the 24th of December, to
        the people signed in like the calendar; a tech admin sees it before with ?apercu=1; never online."""
        lang = language(request)
        folder = langue.folder(site, lang)
        user: User = who(request)
        preview = request.query_params.get("apercu") == "1" and user.may_switch
        if settings.online_links is not None or not voeux.shown((advent_day or date.today)(), preview):
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        title = langue.t(lang, "Carte de vœux")
        sheets = "".join(
            '<link rel="stylesheet" href="%s/assets/%s?v=%s">' % (base, name, fingerprint(site / "assets" / name))
            for name in ("avent.css", "voeux.css")
        )
        head_text = str(portal_head(folder, title)).replace("</head>", sheets + "</head>", 1)
        hub_frame = Site.read(folder).frame(base, title, "", menu(request, user), hub_entries(lang, user, "/adventcalendar", True))
        bar = appbar_of_frame.search(hub_frame)
        with session() as db:
            drawn = voeux.scene(db, user.login, trials=preview and user.is_tech_admin)
        body = TEMPLATES.get_template("voeux.html").render(
            entete=Markup(bar.group(0)) if bar else "",  # noqa: S704  written by build.py and the templates
            head=Markup(head_text),  # noqa: S704  written by build.py
            base=base,
            langue=lang,
            apercu=preview,
            mot=voeux.words(lang),
            v_avent=fingerprint(site / "assets" / "avent.js"),
            v_js=fingerprint(site / "assets" / "voeux.js"),
            **drawn,
        )
        return HTMLResponse(
            contacted(marked(seasoned(with_agent(body, user, lang), base), env_mark, lang), settings.contact_mail, lang),
            headers=NO_CACHE,
        )

    @app.get(sapin.PAGE, include_in_schema=False)
    def advent_tree(request: Request) -> Response:
        """The tree of the IA Factory (5th door) on a page of its own (Bruno, 07/12/2026), from the 5th of December; a
        tech admin tries it before with ?apercu=1 (trial baubles, seen by nobody else). The baubles in one query."""
        user: User = who(request)
        day = (advent_day or date.today)()
        preview = request.query_params.get("apercu") == "1" and user.may_switch
        if not sapin.shown(day, preview):
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        login = user.login
        with session() as db:
            baubles = sapin.live(db, trials=preview and user.is_tech_admin)
        own = sapin.mine(baubles, login, sapin.trying(day))
        first_name = own.first_name if own is not None else (sapin.first_name_of(user) if login else "")
        return advent_page(
            request,
            user,
            "Le sapin de l'IA Factory",
            "sapin.html",
            here=sapin.PAGE,
            apercu=preview,
            boules=sapin.placed(baubles, login),
            couleurs=sapin.COLOURS,
            ma_boule=own,
            prenom=first_name,
            tech=user.is_tech_admin,
            essais=any(found.trial for found in baubles),
            se_connecter=base + "/index.html",  # without the SSO, nobody picked yet: View as, in the account menu
            voeu_max=sapin.WISH_MAX,
            prenom_max=sapin.NAME_MAX,
            sapin_message=request.query_params.get("sapin", "") == "ok",
            sapin_erreur=request.query_params.get("sapin_erreur", "")[:300],
        )

    def back_to_tree(apercu: str, **told: str) -> RedirectResponse:
        query = dict(told, **({"apercu": "1"} if apercu == "1" else {}))
        return RedirectResponse("%s%s%s" % (base, sapin.PAGE, "?" + urlencode(query) if query else ""), status_code=303)

    @app.post("/adventcalendar/sapin", include_in_schema=False)
    def advent_tree_hang(
        request: Request,
        prenom: str = Form(""),
        couleur: str = Form(""),
        voeu: str = Form(""),
        apercu: str = Form(""),
        token: str = Form("", alias="csrf"),
    ) -> Response:
        """Hang a bauble on the tree of the IA Factory (5th door), or replace one's own: signed in only, from the 5th of
        December (a tech admin before, to try it). The wish is never written in the log."""
        try:
            user = checked(request, token)
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        today = (advent_day or date.today)()
        if not sapin.shown(today, user.may_switch):
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        with session() as db:
            try:
                found = sapin.hang(db, user, prenom, couleur, voeu, datetime.now(), sapin.trying(today))
                db.commit()
            except AdminError as exc:
                db.rollback()
                return back_to_tree(apercu, sapin_erreur=said(request, exc))
        LOG.info("Advent tree: bauble %d hung by %s", found.id, user.login)
        return back_to_tree(apercu, sapin="ok")

    @app.post("/adventcalendar/sapin/retirer", include_in_schema=False)
    def advent_tree_remove(request: Request, boule: int = Form(0), apercu: str = Form(""), token: str = Form("", alias="csrf")) -> Response:
        """A tech admin takes a bauble off the tree; the row stays, marked removed, with who and when."""
        try:
            checked(request, token)
            user = admin_only(request)
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        with session() as db:
            try:
                sapin.remove(db, boule, user, datetime.now())
                db.commit()
            except AdminError as exc:
                db.rollback()
                return back_to_tree(apercu, sapin_erreur=said(request, exc))
        LOG.info("Advent tree: bauble %d removed by %s", boule, user.login)
        return back_to_tree(apercu)

    @app.post("/adventcalendar/porte", include_in_schema=False)
    def advent_door_opened(request: Request, jour: int = Form(0), token: str = Form("", alias="csrf")) -> Response:
        """avent.js says a door was opened by the person signed in: it stays open for them on any browser."""
        try:
            user = checked(request, token)
        except access.AccessDenied:
            return Response(status_code=403)
        with session() as db:
            kept = visites.note(db, user.login, jour, (advent_day or date.today)(), datetime.now())
            db.commit()
        return Response(status_code=204 if kept else 200)

    @app.post("/adventcalendar/sapin/essais/retirer", include_in_schema=False)
    def advent_tree_remove_trials(request: Request, apercu: str = Form(""), token: str = Form("", alias="csrf")) -> Response:
        """A tech admin takes every trial bauble (hung before the 5th) off the tree at once; the rows stay."""
        try:
            checked(request, token)
            user = admin_only(request)
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        with session() as db:
            count = sapin.remove_trials(db, user, datetime.now())
            db.commit()
        LOG.info("Advent tree: %d trial baubles removed by %s", count, user.login)
        return back_to_tree(apercu)

    def advent_frame(request: Request, user: User, lang: str, title: str) -> Tuple[str, str]:
        """The head and the header of the hub, for a page of the advent calendar of its own (the delivery round)."""
        entries = hub_entries(lang, user, "/adventcalendar")
        text = Site.read(langue.folder(site, lang)).frame(base, title, "", menu(request, user), entries)
        head, bar = head_of_frame.search(text), appbar_of_frame.search(text)
        return head.group(0) if head else "<head></head>", bar.group(0) if bar else ""

    def advent_served(body: str, user: User, lang: str) -> Response:
        text = marked(seasoned(with_agent(body, user, lang), base), env_mark, lang)
        return HTMLResponse(contacted(text, settings.contact_mail, lang), headers=NO_CACHE)

    tournee_web.register(
        app,
        settings=settings,
        site=site,
        base=base,
        templates=TEMPLATES,
        session=session,
        who=who,
        checked=checked,
        csrf=csrf,
        language=language,
        said=said,
        refusal=refusal,
        frame=advent_frame,
        finish=advent_served,
        today=today,
        fingerprint=fingerprint,
    )

    @app.get("/{path:path}", include_in_schema=False)
    def page(request: Request, path: str) -> Response:
        lang = language(request)
        notice = langue.t(lang, "Enregistré.") if request.query_params.get("etat") == "ok" else ""
        if RELEASE_PAGE.search(path):  # the messages of the Release tab, said by the application itself
            notice = request.query_params.get("message", "")[:300]
            return rendered(request, path, notice, request.query_params.get("erreur", "")[:300])
        return rendered(request, path, notice)

    return app
