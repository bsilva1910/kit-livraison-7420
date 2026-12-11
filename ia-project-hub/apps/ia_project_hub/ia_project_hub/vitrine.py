"""CTO Office Portal: the door to the applications in production (Bruno, 30/11/2026: « un portail qui fasse la porte
d'entrée de nos applications de prod, où on puisse retrouver un lien vers l'app, les comms et à qui ça s'adresse »).

Open to everybody, signed in or not (« accès libre pour le portail »). An application shows there once the Prod link of
its project is set and active on the hub (Bruno: « celles pour qui on aura le lien IA Hub production actif »); nothing
is typed for it: build.py writes in site/portail.json what each project shows (its documents, the publics of its
guides, the guided tour made of the screens of its documents), and this module keeps the projects in production.

    shown    the projects of portail.json, in the order of the portal, with the Prod address of what they deploy
             (online, their demo instead); a project without its Prod link is not there
    publics  every public of the applications shown, in their order: the « I am... » filter
    Accesses whether the person signed in by the SSO has a role in each application, and which (bnp-shared 0.28.0,
             POST /health/acces with the monitoring token): read together, kept a few minutes, nothing on a failure
    States   the weather of each application (door 3 of the advent calendar): its /health/info, kept a minute
    weather  its state on each card, with its incident under way and its next maintenance (incidents.py)
"""

from __future__ import annotations

import json
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Callable, Dict, List, Mapping, Optional, Protocol, Sequence, Tuple

from bnp_shared import acces, outgoing
from ia_project_hub.portail import MONTHS, MONTHS_EN

App = Dict[str, object]

# The weather in production (01/12/2026, Bruno: « en prod je veux le cacher pour le moment », then « le 2 à 0 h »; 02/12/2026:
# « à partir du 3 à minuit »): before that day the tech admin alone sees it there, in preview; from that day, everybody.
# Outside production everybody sees it.
WEATHER_FROM = date(2026, 12, 3)


def weather_in_prod(day: date) -> bool:
    """Whether the weather shows to everybody in production on that day (from WEATHER_FROM at 0 h)."""
    return day >= WEATHER_FROM


# The switch of the tech admin (01/12/2026): this cookie at USERS_VIEW, the portal shows what the users see.
VIEW_COOKIE = "ia_project_hub_portail_vue"
USERS_VIEW = "utilisateurs"


def prod_link(
    key: str,
    deployed: Callable[[str], Optional[str]],
    addresses: Mapping[str, Mapping[str, str]],
    online: Optional[Mapping[str, str]] = None,
) -> str:
    """The Prod link of a project, set and active ("" otherwise); online, the demo of the project instead."""
    depot = deployed(key)
    if not depot:
        return ""
    return (online or {}).get(depot, "") if online is not None else (addresses.get(depot) or {}).get("prod", "")


def shown(
    listed: Mapping[str, Mapping[str, object]],
    order: Mapping[str, str],
    deployed: Callable[[str], Optional[str]],
    addresses: Mapping[str, Mapping[str, str]],
    online: Optional[Mapping[str, str]] = None,
) -> List[App]:
    """The applications of the portal: each project of portail.json whose Prod link is set and active (adresses.read
    gives "" for an environment switched off), with that address in "url". Online, the demo of the project instead."""
    out: List[App] = []
    for key in order:
        found = listed.get(key)
        url = prod_link(key, deployed, addresses, online) if found else ""
        if not found or not url:
            continue
        app = dict(found)
        app["cle"] = key
        app["url"] = url
        out.append(app)
    return out


def publics(apps: List[App]) -> List[str]:
    """The publics of the applications shown, each once, in their order."""
    out: List[str] = []
    for app in apps:
        found = app.get("publics")
        for public in found if isinstance(found, list) else []:
            if isinstance(public, str) and public not in out:
                out.append(public)
    return out


AccessReader = Callable[[str, str, acces.Who, float], Optional[acces.Access]]
TIMEOUT = 2.0  # seconds per application: the portal is open to everybody, an application down must not slow it
KEPT = 300.0  # an answer, kept five minutes: a role given shows within five minutes
KEPT_FAILED = 60.0  # no answer: asked again after a minute
MOST = 5000  # entries kept at most; beyond, the memory starts again


class Accesses:
    """The access of a person to each application, read in parallel and kept in memory (person, address)."""

    def __init__(self, reader: AccessReader = acces.read, clock: Callable[[], float] = time.monotonic) -> None:
        self._reader = reader
        self._clock = clock
        self._lock = threading.Lock()
        self._kept: Dict[Tuple[str, str], Tuple[float, Optional[acces.Access]]] = {}

    def of(self, urls: Mapping[str, str], who: acces.Who, token: str) -> Dict[str, Optional[acces.Access]]:
        """key -> the access the application said, None when it said nothing (down, slow, not yet on 0.28.0)."""
        person = who.uid or who.login
        if not token or not person or not urls:
            return {key: None for key in urls}
        now = self._clock()
        out: Dict[str, Optional[acces.Access]] = {}
        asked: List[Tuple[str, str]] = []
        with self._lock:
            for key, url in urls.items():
                found = self._kept.get((person, url))
                if found is not None and now - found[0] < (KEPT if found[1] is not None else KEPT_FAILED):
                    out[key] = found[1]
                else:
                    asked.append((key, url))
        if asked:
            with ThreadPoolExecutor(max_workers=len(asked)) as pool:
                answers = list(pool.map(lambda pair: self._reader(pair[1], token, who, TIMEOUT), asked))
            with self._lock:
                if len(self._kept) > MOST:
                    self._kept.clear()
                for (key, url), answer in zip(asked, answers, strict=True):
                    self._kept[(person, url)] = (now, answer)
                    out[key] = answer
        return out


def _plain(text: str) -> str:
    return "".join(c for c in text.lower() if c.isalnum())


TECH_ADMIN_NAMES = {"techadmin", "technicaladmin", "technicaladministrator", "administrateurtechnique"}


def access_label(said: acces.Access, tech_admin: str) -> str:
    """What the card says of the roles an application told: each application names its tech admin its own way
    (« Technical administrator », « Tech Admin »), the portal says it one way, the hub's (Bruno, 01/12/2026: « c'est censé
    être le même droit »), and alone: a tech admin holds every right, « Reader, Tech admin » says nothing more."""
    if any(_plain(x) in TECH_ADMIN_NAMES for x in said.roles + said.labels):
        return tech_admin
    shown: List[str] = []
    for label in said.labels:
        if label not in shown:
            shown.append(label)
    return ", ".join(shown)


# The weather of the applications (advent calendar, door 3, 3 December 2026) --------------------------------------------
# Bruno: on each card, in plain words, whether the application is available, disturbed or down « depuis 10 h 20 »; at
# the head of the portal, one line for all; a maintenance planned and an incident under way on the card concerned.
# Nothing technical (SSO, libraries, connectors stay on the Monitoring page of the tech admin). Read on /health/info,
# open without a token, kept a minute: the portal is open to everybody and must not slow down.

DOOR = 3  # its door of the advent calendar (in production, shown from WEATHER_FROM)
AVAILABLE, DISTURBED, DOWN, UNKNOWN = "disponible", "perturbee", "indisponible", "inconnu"
LIGHT = "eclaircies"  # a few errors: it serves, the sun with a small cloud (02/12/2026)
# The rules of the pictograms (Bruno, 02/12/2026: « quelques erreurs ponctuelles dans le code, léger nuage, grosse erreur
# gros nuage, appli indispo orage »), shown by the page itself (« Comment lire la météo »). The details of an application
# (/health/details, at the monitoring token) are read in the background every five minutes, never while a page waits.
MANY_ERRORS = 10  # errors written in the last 24 hours: big clouds from there
SLOW_MS = 1000  # a longer answer is a small cloud
HEALTH_KEPT = timedelta(minutes=15)  # details older than that say nothing any more
STATE_TIMEOUT = 1.5  # seconds per application; beyond, « État inconnu » and the page goes on
STATE_KEPT = 60.0  # one reading a minute per application, whoever opens the portal
StateReader = Callable[[str, float], str]


def read_state(url: str, timeout: float = STATE_TIMEOUT) -> str:
    """GET <url>/health/info: available (its card says ok, or it answers without a card), disturbed (its card says
    warning or error, or a server error), down (503 of the rescue page of bnp-shared, or nobody listens), unknown (no
    answer within the timeout)."""
    try:
        parts = urllib.parse.urlparse(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            return UNKNOWN
        parts.port  # noqa: B018 - a port that is not a number or out of range: never sent, not even to a proxy
    except ValueError:  # not an address
        return UNKNOWN
    try:
        request = urllib.request.Request(url.rstrip("/") + "/health/info", headers={"Accept": "application/json"})  # noqa: S310
        with outgoing.urlopen(request, timeout=timeout) as answer:
            found = json.loads(outgoing.body(answer, 100_000, timeout).decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return DOWN if exc.code == 503 else DISTURBED if exc.code >= 500 else AVAILABLE  # 404: a version without a card
    except urllib.error.URLError as exc:
        reason = exc.reason
        return UNKNOWN if isinstance(reason, (TimeoutError, socket.timeout)) else DOWN if isinstance(reason, ConnectionError) else UNKNOWN
    except TimeoutError:
        return UNKNOWN
    except ValueError:  # a page instead of JSON (a sign-in in front of it): it answers
        return AVAILABLE
    except Exception:  # noqa: BLE001 - whatever an application answers, the portal stays up
        return UNKNOWN
    status = str(found.get("status", "")) if isinstance(found, dict) else ""
    return AVAILABLE if status in ("", "ok") else DISTURBED


@dataclass(frozen=True)
class Health:
    """What the details of an application say, without any text of an error: the portal is open to everybody."""

    at: datetime
    errors: int = 0  # in the last 24 hours
    failing: int = 0  # connectors whose last call failed
    shaky: int = 0  # connectors that failed once in the last 24 hours, then worked again
    late: int = 0  # sources whose data is late
    models_down: Tuple[str, ...] = ()  # the language models it uses that the gateway confirms down (passerelle.down_by_app)


def health_of(report: Mapping[str, object], at: datetime) -> Health:
    """From a report of bnp_shared.monitoring; what it does not say counts for nothing."""

    def statuses(name: str) -> List[str]:
        found = report.get(name)
        return [str(x.get("status", "")) for x in found if isinstance(x, dict)] if isinstance(found, list) else []

    errors, connectors = report.get("errors_24h"), statuses("connectors")
    return Health(
        at,
        errors if isinstance(errors, int) else 0,
        connectors.count("error"),
        connectors.count("warning"),
        sum(1 for x in statuses("sources") if x in ("warning", "error")),
    )


def judged(reading: Reading, health: Optional[Health], now: datetime) -> Tuple[str, List[Tuple[str, int]]]:
    """The state of an application that answers, by the rules above, and why: the reasons, each with its number."""
    state, reasons = reading.state, []
    if state not in (AVAILABLE, DISTURBED):
        return state, []
    if state == DISTURBED:
        reasons.append(("reponse", 0))
    if health is not None and now - health.at <= HEALTH_KEPT:
        if health.failing:
            reasons.append(("connecteurs", health.failing))
        if health.errors:
            reasons.append(("erreurs", health.errors))
        if health.shaky:
            reasons.append(("echecs", health.shaky))
        if health.late:
            reasons.append(("donnees", health.late))
        if health.models_down:  # a model it uses no longer answers (07/12/2026): it serves, but not all of it
            reasons.append(("modele", len(health.models_down)))
        if health.failing or health.errors >= MANY_ERRORS or health.models_down:
            state = DISTURBED
    if reading.ms is not None and reading.ms > SLOW_MS:
        reasons.append(("lente", reading.ms))
    return LIGHT if state == AVAILABLE and reasons else state, reasons


@dataclass(frozen=True)
class Reading:
    state: str
    since: Optional[datetime] = None  # down: since when the portal sees it down (an open incident says better)
    ms: Optional[int] = field(
        default=None, compare=False
    )  # how long it took to answer (the « wind » of the weather page), None without an answer


class States:
    """The state of each application, read in parallel and kept STATE_KEPT seconds per address."""

    def __init__(
        self,
        reader: Optional[StateReader] = None,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._reader: StateReader = reader or (lambda url, timeout: read_state(url, timeout))  # looked up at each call
        self._clock = clock
        self._now = now
        self._lock = threading.Lock()
        self._reading = threading.Lock()
        self._kept: Dict[str, Tuple[float, Reading]] = {}

    def _timed(self, url: str) -> Tuple[str, int]:
        started = time.perf_counter()
        state = self._reader(url, STATE_TIMEOUT)
        return state, round(1000 * (time.perf_counter() - started))

    def of(self, urls: Mapping[str, str]) -> Dict[str, Reading]:
        """key -> its reading. Read by one visitor at a time: the others of the same minute wait for it instead of
        reading every application again (20 visitors, 60 readings; audit of 02/12/2026)."""
        with self._reading:
            return self._of(urls)

    def _of(self, urls: Mapping[str, str]) -> Dict[str, Reading]:
        now = self._clock()
        out: Dict[str, Reading] = {}
        asked: List[Tuple[str, str]] = []
        with self._lock:
            for key, url in urls.items():
                found = self._kept.get(url)
                if found is not None and now - found[0] < STATE_KEPT:
                    out[key] = found[1]
                else:
                    asked.append((key, url))
        if asked:
            with ThreadPoolExecutor(max_workers=len(asked)) as pool:
                answers = list(pool.map(lambda pair: self._timed(pair[1]), asked))
            seen = self._now()
            with self._lock:
                if len(self._kept) > MOST:
                    self._kept.clear()
                for (key, url), (state, ms) in zip(asked, answers, strict=True):
                    before = self._kept.get(url)
                    since = before[1].since if before is not None and before[1].state == DOWN and before[1].since else seen
                    reading = Reading(state, since if state == DOWN else None, ms if state in (AVAILABLE, DISTURBED) else None)
                    self._kept[url] = (now, reading)
                    out[key] = reading
        return out


class Window(Protocol):
    key: str
    env: str
    starts_at: datetime
    ends_at: datetime


class Opened(Protocol):
    key: str
    kind: str
    cause: str
    started_at: datetime


DOWN_CAUSES = ("injoignable", "pas-demarre", "http")  # an incident that says the application does not serve


def incident_keys(key: str) -> Tuple[str, ...]:
    """The keys of hub_incidents that name the production of a project (incidents.key_of): tprm:prod; the hub: hub."""
    return ("hub", "hub:prod") if key == "hub" else ("%s:prod" % key,)


def weather(
    apps: List[App],
    readings: Mapping[str, Reading],
    opened: Sequence[Opened],
    windows: Sequence[Window],
    now: datetime,
    healths: Optional[Mapping[str, Health]] = None,
) -> Dict[str, int]:
    """Writes in each application "meteo": its state, since when it is down, its incident under way, its next maintenance
    (under way or to come, production or every environment). Returns how many applications are in each state."""
    counts = {AVAILABLE: 0, LIGHT: 0, DISTURBED: 0, DOWN: 0, UNKNOWN: 0}
    for app in apps:
        key = str(app["cle"])
        reading = readings.get(key, Reading(UNKNOWN))
        if key == "hub" and reading.state in (DOWN, UNKNOWN):  # read like the others for its time to answer, but it answers: it
            reading = Reading(AVAILABLE)  # serves this very page (its own public address may not be reachable from itself)
        state, reasons = judged(reading, (healths or {}).get(key), now)
        since = reading.since
        incident = next((x for x in opened if x.key in incident_keys(key)), None)
        if incident is not None:
            if incident.cause in DOWN_CAUSES and reading.state != AVAILABLE:
                state, since = DOWN, incident.started_at
            elif state in (AVAILABLE, LIGHT, UNKNOWN):
                state = DISTURBED
        concerned = [w for w in windows if w.key in ("*", key) and w.env in ("", "prod") and w.ends_at > now]
        window = min(concerned, key=lambda w: w.starts_at) if concerned else None  # the nearest
        app["meteo"] = {
            "etat": state,
            "ms": reading.ms,
            "depuis": since if state == DOWN else None,
            "raisons": reasons if state != DOWN else [],
            "incident": incident is not None,
            "maintenance": window,
            "maintenance_en_cours": window is not None and window.starts_at <= now,
        }
        counts[state] += 1
    return counts


def hour(when: datetime, english: bool) -> str:
    """« 18 h », « 10 h 20 »; 18:00, 10:20."""
    if english:
        return "%d:%02d" % (when.hour, when.minute)
    return "%d h" % when.hour if not when.minute else "%d h %02d" % (when.hour, when.minute)


def day_month(when: datetime, english: bool) -> str:
    """« 12 décembre », « 1er décembre »; 12 December."""
    if english:
        return "%d %s" % (when.day, MONTHS_EN[when.month - 1])
    return "%s %s" % ("1er" if when.day == 1 else when.day, MONTHS[when.month - 1])


# The days before (01/12/2026, Bruno: « que ça ressemble plutôt à une météo »): the weather of each of the last days,
# from the incidents the watchdog sent (hub_incidents), like the days past of a forecast.
DAYS = 7


class Lived(Protocol):
    key: str
    cause: str
    started_at: datetime
    ended_at: Optional[datetime]


def days_before(
    apps: List[App],
    lived: Sequence[Lived],
    now: datetime,
    days: int = DAYS,
    keys_of: Callable[[str], Tuple[str, ...]] = incident_keys,
) -> None:
    """Writes in each application "jours": the last days, the oldest first, each {"jour", "etat"}: down when an incident
    that says it did not serve touched that day, disturbed for any other incident, available otherwise; today ends
    with the state of now. keys_of gives the keys of the incidents of each "cle" (the language models: passerelle.py)."""
    today = now.date()
    for app in apps:
        keys = keys_of(str(app["cle"]))
        mine = [x for x in lived if x.key in keys]
        out = []
        for back in range(days - 1, -1, -1):
            day = today - timedelta(days=back)
            start = datetime.combine(day, datetime.min.time())
            end = start + timedelta(days=1)
            touched = [x for x in mine if x.started_at < end and (x.ended_at is None or x.ended_at >= start)]
            state = DOWN if any(x.cause in DOWN_CAUSES for x in touched) else DISTURBED if touched else AVAILABLE
            if back == 0 and isinstance(app.get("meteo"), dict):
                now_state = str(app["meteo"]["etat"])  # type: ignore[index]
                state = state if ORDER[state] > ORDER.get(now_state, 0) else now_state
            out.append({"jour": day, "etat": state})
        app["jours"] = out


ORDER = {AVAILABLE: 0, LIGHT: 1, UNKNOWN: 2, DISTURBED: 3, DOWN: 4}


def sky_of(counts: Mapping[str, int]) -> str:
    """The weather over all the applications: the worst state seen (soleil, nuages, orage, brouillard)."""
    if counts.get(DOWN):
        return DOWN
    if counts.get(DISTURBED):
        return DISTURBED
    if counts.get(LIGHT):
        return LIGHT
    if counts.get(UNKNOWN) and not counts.get(AVAILABLE):
        return UNKNOWN
    return AVAILABLE
