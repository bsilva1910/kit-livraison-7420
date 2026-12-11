"""The Monitoring page (01/10/2026), for the tech admin (Tech admin menu, workshop of 21/10/2026): the state of every
application on one page.

Filled by itself since 21/10/2026 (Bruno: « dans l'onglet monitoring je n'ai aucun projet alors que tu dois être capable
de remplir toutes les infos »): every deliverable of every project in each environment it has an address for (the links
of the project; Proto and Dev at http://localhost:<port> when nothing is set), then the applications HUB_MONITORING names
(an address already read is not read twice). Each one is read at its /health/details with the token shared by the
applications of the server (bnp-shared 0.6.0), all at the same time: an application that does not answer costs its few
seconds once.

The same reading gives the Summary and Architecture tabs of a project what its application declares: the version in
each environment, its connectors and sources, and the use of its production instance when it reports one.
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from bnp_shared import monitoring
from bnp_shared.monitoring import Remote, RemoteLogs
from ia_project_hub.pages import Site
from ia_project_hub.settings import Settings

NUMBERS = ("calls", "failures", "average_ms", "late_hours", "expected_hours")  # what a line of a report counts
VERSION = re.compile(r"[0-9A-Za-z][0-9A-Za-z.+_-]{0,39}", re.ASCII)
DAY = re.compile(r"20\d\d-(?:0[1-9]|1[0-2])-(?:0[1-9]|1\d|2[0-8])|20\d\d-(?!02)(?:0[1-9]|1[0-2])-(?:29|30)|20\d\d-(?:0[13578]|1[02])-31")
Reader = Callable[[str, str, str], Remote]
LogsReader = Callable[[str, str], RemoteLogs]  # the address of an application and the token: monitoring.read_logs
# The state of a report said in words (French, the English in langue.EN_TEXTES)
STATES = {monitoring.OK: "OK", "warning": "Attention", monitoring.ERROR: "Erreur", "unknown": "Pas de monitoring"}


def state(status: str, t: Callable[[str], str]) -> str:
    return t(STATES[status]) if status in STATES else status


def said(problem: str, t: Callable[[str], str]) -> str:
    """Why an application gave no report, said to the reader in the language of the page (21/10/2026): read_remote of
    bnp-shared says it in English with its technical cause (« not reachable: <urlopen error ...> »)."""
    answered = re.match(r"answered (\d+)(: the monitoring token)?", problem)
    if problem.startswith("no token given"):
        return t("pas de jeton de monitoring")
    if problem.startswith("not reachable"):
        return t("injoignable")
    if problem.startswith("no logs"):
        return t("pas de logs dans cette version de l'application")
    if problem.startswith("no monitoring"):
        return t("pas de monitoring dans cette version de l'application")
    if answered:
        return t("jeton de monitoring différent") if answered.group(2) else t("a répondu %s") % answered.group(1)
    if problem.startswith("the address must start"):
        return t("l'adresse doit commencer par http:// ou https://")
    if problem.startswith("the answer is not"):
        return t("réponse illisible")
    return problem


# The libraries of a card shown first on the Monitoring page; the others are listed under them
FIRST_LIBRARIES = ("bnp_shared", "bnp_ui", "python")
# The line of the details that says the language model of the bank (30/10/2026, Bruno: « il faudrait voir dans le
# monitoring si llm enabled »), and how an application says it is switched off: the hub and GovCo « LLM_ENABLED off »,
# the hub before « not used (LLM_ENABLED) »; TPRM Platform has no switch, its line says only whether it is ready
LANGUAGE_MODEL = "Language model"
SWITCHED_OFF = ("LLM_ENABLED off", "not used (LLM_ENABLED)")
OFF = "off"


def model_of(report: Mapping[str, object]) -> Tuple[str, str]:
    """The language model of an application, read in its details: OFF, or the state of its line (ok, warning, error),
    with what the line says; ("", "") when it does not say (no details, or no model in that application)."""
    checks = report.get("checks")
    for check in checks if isinstance(checks, list) else []:
        if isinstance(check, dict) and check.get("name") == LANGUAGE_MODEL:
            detail = str(check.get("detail", ""))
            return (OFF if detail.startswith(SWITCHED_OFF) else str(check.get("status", ""))), detail
    return "", ""


# The environments of a project, in the order of the page, with the name the page gives them
ENVS = (("proto", "Prototype"), ("dev", "Dev"), ("uat", "UAT"), ("prod", "Prod"))
# The ENVIRONMENT an application linked as dev, UAT or prod answers (settings.env of bnp-shared). 28/10/2026: the prod
# of the bank ran in DEV for days, ENVIRONMENT=PROD written in the .env of the compose and never in the container.
EXPECTED = {"dev": ("dev", "demo"), "uat": ("uat",), "prod": ("prod",)}


def misplaced(env: str, remote: Optional[Remote]) -> str:
    """The ENVIRONMENT an application answers (DEV...) when it is not the one of the environment it is linked as; ""
    when it is, when it gave no report, and for a prototype (any environment)."""
    found = str(((remote.report if remote else None) or {}).get("env", "")).strip().lower()
    return found.upper() if found and env in EXPECTED and found not in EXPECTED[env] else ""


@dataclass(frozen=True)
class Target:
    """An application to read: its project (empty for one only named by HUB_MONITORING) and environment."""

    project: str
    env: str
    name: str
    url: str


@dataclass(frozen=True)
class Line:
    """One application on the page."""

    remote: Remote
    version: str
    shared: str
    env: str
    at: Optional[str]
    connectors: int
    failing: int  # connectors not OK
    sources: int
    late: int  # sources not on time
    project: str = ""
    where: str = ""  # Prototype, Dev, UAT, Prod
    wrong: str = ""  # the ENVIRONMENT it answers when it is not the one of where (misplaced)
    sso: Optional[bool] = None  # from its card (bnp-shared 0.16.0): None when it does not say
    auth: str = ""
    started: Optional[str] = None
    libraries: Tuple[Tuple[str, str], ...] = ()  # the first three, then the others by name
    model: str = ""  # its language model: OFF, ok, warning, error; "" when it does not say (model_of)
    model_detail: str = ""

    @property
    def detailed(self) -> bool:
        return bool(self.remote.report) and self.remote.detailed


def line(remote: Remote, target: Optional[Target] = None) -> Line:
    report = remote.report or {}
    connectors = list(report.get("connectors") or [])
    sources = list(report.get("sources") or [])
    given = report.get("libraries")
    found: Dict[str, object] = given if isinstance(given, dict) else {}
    first = [k for k in FIRST_LIBRARIES if k in found]
    libraries = tuple((k, str(found[k])) for k in first + sorted(k for k in found if k not in first))
    sso = report.get("sso")
    return Line(
        remote,
        str(report.get("version", "")),
        str(report.get("shared", "")),
        str(report.get("env", "")),
        report.get("at"),
        len(connectors),
        sum(1 for c in connectors if c.get("status") != monitoring.OK),
        len(sources),
        sum(1 for s in sources if s.get("status") != monitoring.OK),
        target.project if target else "",
        dict(ENVS).get(target.env, "") if target else "",
        misplaced(target.env, remote) if target else "",
        sso if isinstance(sso, bool) else None,
        str(report.get("auth", "")),
        report.get("started_at"),
        libraries,
        *model_of(report),
    )


def address(site: Site, addresses: Mapping[str, Mapping[str, str]], depot: Optional[str], env: str, workstation: bool = True) -> str:
    """Where a deliverable answers in an environment: its link set by the tech admin, otherwise, for Proto and Dev,
    the address of the workstation (workstation=False: not for the Dev of a prototype, which is its Proto there); empty
    when it has none or is switched off (it reads "", adresses.read)."""
    if not depot:
        return ""
    known = addresses.get(depot) or {}
    found = known.get(env, "")
    if found or env in known or env not in ("proto", "dev") or depot not in site.ports or not workstation:
        return found
    return "http://localhost:%d" % site.ports[depot]


def targets(site: Site, addresses: Mapping[str, Mapping[str, str]], extra: Sequence[Tuple[str, str]] = (), only: str = "") -> List[Target]:
    """The implementation of every project in each environment it has an address for, then HUB_MONITORING. Never a
    prototype (28/10/2026, Bruno: « pas la peine de monitorer les proto »): only the releases read them (of_prototypes).
    only: that environment alone (Settings.own_env, 07/12/2026: a hub reads its own environment); HUB_MONITORING has none,
    read everywhere."""
    out: List[Target] = []
    seen = set()
    for project, name in site.projects.items():
        depot = (site.depots.get(project) or {}).get("implementation")
        for env, _ in ENVS[1:]:
            if only and env != only:
                continue
            url = address(site, addresses, depot, env)
            if url and url.rstrip("/") not in seen:
                seen.add(url.rstrip("/"))
                out.append(Target(project, env, name, url))
    for name, url in extra:
        if url.rstrip("/") not in seen:
            seen.add(url.rstrip("/"))
            out.append(Target("", "", name, url))
    return out


# Production as an application says it in its report (ENVIRONMENT, bnp-shared: DEV, DEMO, UAT, PROD...)
PRODUCTION = ("prod", "prd", "production", "preprod", "pprod")
# The line of a report that says View as (AUTH_MODE=choose): « Authentication » of bnp-shared, « Sign-in » of the hub
VIEW_AS = re.compile(r"View as|AUTH_MODE=choose")


def view_as_allowed(remote: Remote) -> Remote:
    """View as is normal outside production (Bruno, 01/12/2026: « warning AUTH_MODE choose en dev, c'est pas un warning,
    c'est normal ; à partir de la prod, c'est du SSO obligatoire »): its warning becomes OK in a report that does not
    come from production, and the state of the report is worked out again from its checks, connectors and sources.
    bnp-shared up to 0.30.0 says it a warning in every environment but production."""
    report = remote.report
    if not report or str(report.get("env", "")).lower() in PRODUCTION:
        return remote
    checks = report.get("checks")
    if not isinstance(checks, list) or not any(_view_as(c) for c in checks):
        return remote
    kept = [dict(c, status=monitoring.OK) if _view_as(c) else c for c in checks]
    every = [str(c.get("status")) for c in kept if isinstance(c, dict)] + [
        str(x.get("status")) for key in ("connectors", "sources") for x in report.get(key) or [] if isinstance(x, dict)
    ]
    status = monitoring.worst(every) if remote.status == monitoring.WARNING else remote.status
    return replace(remote, status=status, report=dict(report, checks=kept, status=status))


def _view_as(check: object) -> bool:
    return (
        isinstance(check, dict)
        and check.get("status") == monitoring.WARNING
        and check.get("name") in ("Authentication", "Sign-in")
        and bool(VIEW_AS.search(str(check.get("detail", ""))))
    )


def _number(value: object) -> Optional[int]:
    """A whole number an application says, or None: never a text, an infinity nor a number of a thousand digits."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not abs(value) < 1e12:
        return None
    return int(value)


def _local(value: object) -> Optional[str]:
    """A date as bnp_shared writes it, without its time zone; None when it is not one."""
    try:
        found = datetime.fromisoformat(str(value))
        return (found.astimezone().replace(tzinfo=None) if found.tzinfo else found).isoformat()
    except ValueError, OverflowError, OSError:
        return None


def _database(value: object) -> Optional[Dict[str, object]]:
    if not isinstance(value, dict) or _number(value.get("size")) is None:
        return None
    weights = value.get("schemas")
    kept = {str(k)[:80]: w for k, v in weights.items() if (w := _number(v)) is not None} if isinstance(weights, dict) else weights
    return dict(value, size=_number(value["size"]), schemas=kept if isinstance(kept, dict) else None)


def sane(remote: Remote) -> Remote:
    """The report of an application with only what has the form the pages read: whatever one answers, it spoils its own
    line and never the page of the others (audit of 02/12/2026)."""
    if not isinstance(remote.report, dict):
        return remote
    report = dict(remote.report)
    for key in ("connectors", "sources", "checks"):
        if key in report:
            given = report[key]
            kept = [dict(x) for x in given if isinstance(x, dict)] if isinstance(given, list) else []
            for x in kept:
                for name in [n for n in x if n in NUMBERS]:
                    x[name] = _number(x[name])
            report[key] = kept
    for key in ("version", "shared", "env"):
        if key in report:
            report[key] = str(report[key])[:60]
    if "version" in report and not VERSION.fullmatch(report["version"]):
        report["version"] = ""
    for key in ("at", "started_at"):
        if report.get(key) is not None:
            report[key] = _local(report[key])
    if "database" in report:
        report["database"] = _database(report["database"])
    if isinstance(report.get("usage"), dict):
        given_use = report["usage"]
        report["usage"] = {k: _number(v) for k, v in given_use.items() if k != "daily"}
        if isinstance(given_use.get("daily"), list):  # the people of each day (bnp-shared 0.37.0)
            days = [x for x in given_use["daily"][-31:] if isinstance(x, dict) and DAY.fullmatch(str(x.get("day")))]
            report["usage"]["daily"] = [{"day": str(x["day"]), "users": _number(x.get("users")) or 0} for x in days]
    return replace(remote, report=report)


def checked(reader: Reader) -> Reader:
    """A reader of applications whose reports went through sane."""
    return lambda name, url, token: sane(reader(name, url, token))


def read_all(settings: Settings, found: Sequence[Target], reader: Reader = monitoring.read_remote) -> List[Line]:
    if not found:
        return []
    with ThreadPoolExecutor(max_workers=min(16, len(found))) as pool:
        remotes = list(pool.map(lambda x: view_as_allowed(reader(x.name, x.url, settings.monitoring_token)), found))
    return [line(r, x) for r, x in zip(remotes, found, strict=True)]


def read(
    settings: Settings,
    reader: Reader = monitoring.read_remote,
    site: Optional[Site] = None,
    addresses: Optional[Mapping[str, Mapping[str, str]]] = None,
    env: str = "",
) -> List[Line]:
    """The applications of the projects, then those of HUB_MONITORING, each with its report or why it has none; env:
    those of one environment only (by_env), the others not read."""
    found = (
        targets(site, addresses or {}, settings.monitored, settings.own_env)
        if site is not None
        else [Target("", "", name, url) for name, url in settings.monitored]
    )
    return read_all(settings, by_env(found, env), reader)


def of_project(
    settings: Settings,
    site: Site,
    addresses: Mapping[str, Mapping[str, str]],
    project: str,
    envs: Sequence[str] = ("dev", "uat", "prod"),
    reader: Reader = monitoring.read_remote,
    set_only: bool = False,
) -> Dict[str, Remote]:
    """What the implementation of a project (else its prototype deployed) answers in each environment it has an address
    for (set_only: the links set by the tech admin only, never the address of the workstation)."""
    return of_projects(settings, site, addresses, [project], envs, reader, set_only).get(project, {})


def _of_projects(
    site: Site, addresses: Mapping[str, Mapping[str, str]], projects: Sequence[str], envs: Sequence[str], set_only: bool
) -> List[Target]:
    wanted = []
    for project in projects:
        depot, workstation = site.deployed(project), bool(site.implementation(project))
        for env in envs:
            url = (addresses.get(depot or "") or {}).get(env, "") if set_only else address(site, addresses, depot, env, workstation)
            if url:
                wanted.append(Target(project, env, site.projects.get(project, project), url))
    return wanted


def _of_prototypes(site: Site, addresses: Mapping[str, Mapping[str, str]], depots: Sequence[str]) -> List[Tuple[str, Target]]:
    wanted = []
    for project, name in site.projects.items():
        depot = (site.depots.get(project) or {}).get("prototype") or ""
        if depot in depots and not (addresses.get(depot) or {}).get("dev"):
            url = address(site, addresses, depot, "proto")
            if url:
                wanted.append((depot, Target(project, "proto", name, url)))
    return wanted


def of_projects(
    settings: Settings,
    site: Site,
    addresses: Mapping[str, Mapping[str, str]],
    projects: Sequence[str],
    envs: Sequence[str] = ("dev", "uat", "prod"),
    reader: Reader = monitoring.read_remote,
    set_only: bool = False,
) -> Dict[str, Dict[str, Remote]]:
    """of_project for several projects, all read at once (the Release page of the Tech admin menu)."""
    return with_prototypes(settings, site, addresses, projects, envs, (), reader, set_only)[0]


def with_prototypes(
    settings: Settings,
    site: Site,
    addresses: Mapping[str, Mapping[str, str]],
    projects: Sequence[str],
    envs: Sequence[str],
    prototypes: Sequence[str],
    reader: Reader = monitoring.read_remote,
    set_only: bool = False,
) -> Tuple[Dict[str, Dict[str, Remote]], Dict[str, Remote]]:
    """of_projects and of_prototypes in one batch: a Release page waits for the slowest application once, never for
    the projects then for the prototypes (audit of 26/11/2026)."""
    wanted = _of_projects(site, addresses, projects, envs, set_only)
    protos = _of_prototypes(site, addresses, prototypes)
    lines = read_all(settings, wanted + [x for _, x in protos], reader)
    out: Dict[str, Dict[str, Remote]] = {project: {} for project in projects}
    for x, y in zip(wanted, lines[: len(wanted)], strict=True):
        out[x.project][x.env] = y.remote
    return out, {depot: y.remote for (depot, _), y in zip(protos, lines[len(wanted) :], strict=True)}


def of_prototypes(
    settings: Settings,
    site: Site,
    addresses: Mapping[str, Mapping[str, str]],
    depots: Sequence[str],
    reader: Reader = monitoring.read_remote,
) -> Dict[str, Remote]:
    """For the releases: what these prototypes answer at their Proto link, the only address a prototype behind an
    implementation has (Bruno, 03/11/2026: « c'est des applications en tant que telles ») and the one of a prototype
    alone until its Dev link is set. Never on the Monitoring page (targets)."""
    return with_prototypes(settings, site, addresses, (), (), depots, reader)[1]


@dataclass(frozen=True)
class Trouble:
    """One thing that is not OK in an application, for the window its state badge opens (Bruno, 01/12/2026: « qd le
    statut n'est pas ok cliquer sur le badge pour avoir le détail du problème »)."""

    what: str
    status: str  # warning, error, unknown
    detail: str


def troubles(found: Line, t: Callable[[str], str]) -> List[Trouble]:
    """What is not OK in one line of the page, worst first said in the order of the report: why there is no report,
    the ENVIRONMENT it runs in, why the details were not read, the checks, connectors and sources not OK, its last
    error. Empty when everything is OK."""
    remote = found.remote
    out: List[Trouble] = []
    if found.wrong:
        out.append(
            Trouble(
                "ENVIRONMENT",
                monitoring.ERROR,
                t("Cette application répond ENVIRONMENT=%s : il ne lui arrive pas dans son conteneur.") % found.wrong,
            )
        )
    if not remote.report:
        out.append(Trouble("Monitoring", remote.status, "%s (%s)" % (said(remote.problem, t), remote.problem)))
        return out
    report = remote.report
    if not remote.detailed and remote.note:
        out.append(Trouble(t("Détails"), "warning", "%s (%s)" % (said(remote.note, t), remote.note)))
    for check in report.get("checks") or []:
        if isinstance(check, dict) and check.get("status") != monitoring.OK:
            out.append(Trouble(str(check.get("name", "")), str(check.get("status", "")), str(check.get("detail", ""))))
    for c in report.get("connectors") or []:
        if isinstance(c, dict) and c.get("status") != monitoring.OK:
            what = " → ".join(str(x) for x in (c.get("connector"), c.get("target")) if x) or t("Connecteur")
            text = " ".join(str(x) for x in (c.get("last_error") or "", c.get("message") or "", c.get("reference") or "") if x)
            out.append(
                Trouble(
                    what, str(c.get("status", "")), text or t("%d échec(s) sur %d appel(s)") % (c.get("failures") or 0, c.get("calls") or 0)
                )
            )
    for s in report.get("sources") or []:
        if isinstance(s, dict) and s.get("status") != monitoring.OK:
            late = s.get("late_hours")
            text = t("Jamais rafraîchie") if not s.get("last") else t("%s h de retard (dernière le %s)") % (late, s.get("last"))
            out.append(Trouble(str(s.get("name", "Source")), str(s.get("status", "")), text))
    last = report.get("last_error")
    if report.get("errors_24h") and isinstance(last, dict):
        out.append(
            Trouble(
                t("Dernière erreur"), monitoring.ERROR, "%s : %s" % (str(last.get("at", ""))[:16].replace("T", " "), last.get("text", ""))
            )
        )
    if not out and remote.status != monitoring.OK:
        out.append(Trouble("Monitoring", remote.status, t("Le rapport dit %s sans en donner la raison.") % state(remote.status, t)))
    return out


def by_env(found: Sequence[Target], env: str) -> List[Target]:
    """The applications of one environment for the filter of the page (Bruno, 01/12/2026); every one when env is not
    one of ENVS (those HUB_MONITORING names have none: only there)."""
    return [x for x in found if x.env == env] if env in dict(ENVS) else list(found)


def overall(lines: List[Line]) -> str:
    """The worst state of the page; unknown (no monitoring yet) counts as a warning, an application that does not run
    in the environment it is linked as as an error."""
    return monitoring.worst(
        [monitoring.ERROR if x.wrong else monitoring.WARNING if x.remote.status == "unknown" else x.remote.status for x in lines]
    )


# The Logs page (20/11/2026, Bruno: « j'aimerais qu'on ait les logs par environnement dans le IA hub car tprm ne démarre
# pas, et je n'ai aucun dev pour checker, donc je veux être autonome »): the same applications as the Monitoring page,
# one read at a time at its /health/logs (bnp-shared 0.22.0), which its rescue page answers when it did not start.


@dataclass(frozen=True)
class Group:
    """An application of the Logs page with the environments it has an address for."""

    key: str  # its project, or its name for one HUB_MONITORING names
    name: str
    envs: Tuple[Tuple[str, str], ...]  # (dev, Dev)...; ("", "") for one HUB_MONITORING names


def key_of(target: Target) -> str:
    return target.project or target.name


def groups(found: Sequence[Target]) -> List[Group]:
    out: Dict[str, Group] = {}
    for x in found:
        known = out.get(key_of(x))
        env = (x.env, dict(ENVS).get(x.env, ""))
        out[key_of(x)] = Group(key_of(x), x.name, (known.envs if known else ()) + (env,))
    return list(out.values())


def target_of(found: Sequence[Target], key: str, env: str) -> Optional[Target]:
    return next((x for x in found if key_of(x) == key and x.env == env), None)


def _indented(text: str) -> str:
    """The indentation of a trace kept on a page, where spaces collapse."""
    bare = text.lstrip(" ")
    return "\u00a0" * (len(text) - len(bare)) + bare


def tried_since(found: RemoteLogs) -> bool:
    """A start began after the one of the process answering (bnp-shared 0.29.0, Bruno, 01/12/2026: the hub of dev noted
    delivered by Jenkins, still in 0.454): another container tried to start on the same volume and is not the one
    answering; its output is the one shown. A minute of margin: the rescue runner dates the start before the process."""
    try:
        began, started = datetime.fromisoformat(found.startup_at), datetime.fromisoformat(found.started_at)
    except ValueError:
        return False
    return found.running is True and began > started + timedelta(minutes=1)


def startup_lines(found: RemoteLogs) -> List[str]:
    return [_indented(x) for x in found.startup]


# A call that went well to a health check (/health, /health/info, /health/details, /health/logs, /health/espace...),
# to /saison.json or to a static file, as uvicorn writes it: the monitoring, the watcher and each page read them every
# minute, and they buried the output of the start (Bruno, 07/12/2026). A sub-path (APP_ROOT_PATH) before them is allowed;
# a refusal or an error (4xx, 5xx) is never hidden.
NOISE = re.compile(
    r'"[A-Z]+ (?:/[^ "?]*)?/(?:health(?:/[^ "?]*)?|saison\.json|favicon[^ "?]*|assets/[^ "?]*)(?:\?[^ "]*)? HTTP/[0-9.]+" [23][0-9][0-9]\b'
)


def startup_view(found: RemoteLogs, everything: bool = False) -> Tuple[List[str], int]:
    """The output of the start as the Logs page shows it, and how many lines it hid (NOISE); all of them asked for."""
    lines = startup_lines(found)
    if everything:
        return lines, 0
    kept = [x for x in lines if not NOISE.search(x)]
    return kept, len(lines) - len(kept)


@dataclass(frozen=True)
class Setting:
    """One setting of an application side by side in its environments (Bruno, 01/12/2026): per environment, what its
    container has (set, secret, value), None where the logs were not read; differs: two environments read disagree
    (set or not, or the value, never compared for a secret beyond being set)."""

    name: str
    cells: Tuple[Optional[Mapping[str, object]], ...]
    differs: bool


def why_no_settings(found: RemoteLogs) -> str:
    """Why an environment read gives no setting (Bruno, 01/12/2026: « je récupère toujours pas les variables même
    après restart »), in French (the English in langue.EN_TEXTES); "" when it gives some or could not be read (its
    problem says why). started_at is in every answer since bnp-shared 0.29.0, which gives the settings."""
    if found.problem or found.variables:
        return ""
    if not found.started_at:
        return "le conteneur qui répond a un socle d'avant bnp-shared 0.29.0 : la nouvelle version n'y tourne pas encore"
    return "le conteneur qui répond a le socle 0.29.0 mais aucun .env.example dans son dossier (/app)"


def compared(reads: Sequence[RemoteLogs]) -> List[Setting]:
    """The settings of the same application read in several environments, in the order of its .env.example."""
    names: Dict[str, None] = {}
    by: List[Dict[str, Mapping[str, object]]] = []
    for found in reads:
        mine = {str(x.get("name")): x for x in found.variables}
        by.append(mine)
        names.update(dict.fromkeys(mine))
    out: List[Setting] = []
    for name in names:
        cells = tuple(mine.get(name) if read.variables else None for mine, read in zip(by, reads, strict=True))
        seen = {
            (bool(x.get("set")), "" if x.get("secret") else str(x.get("value") or "")) if x is not None else (False, "")
            for x, read in zip(cells, reads, strict=True)
            if read.variables
        }
        out.append(Setting(name, cells, len(seen) > 1))
    return out
