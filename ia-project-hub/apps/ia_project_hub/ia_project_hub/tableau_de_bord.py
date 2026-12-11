"""The data of the dashboard of the tech admin (Bruno, 07/12/2026: « un écran d'accueil tableau de bord pour un pilotage
global »): what calls for an action first, then the access, the refusals, the releases, the gap between dev and prod, the
production live today, the server. Only the database is read here, in grouped queries; what the monitoring and the weather
read (sync, live, models) comes from the route. Each block leads to the screen that already says it in detail."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from bnp_shared.droits import Holding
from ia_project_hub import access, droits_apps, incidents, machine, meteo_heures, refus, releases
from ia_project_hub.models import Incident, Release, ReleaseEvent

SHOWN_RELEASES = 8
EVENTS_READ = 500  # the latest steps of the audit read for the latest releases, never the whole audit
# The tone of the kit for the last thing that happened to a release
TONES = {"en-service": "success", "livree": "success", "manuelle": "success", "echec": "danger"}
# The priority of each line of « À traiter » (v2 of 07/12/2026, Bruno: « des priorités, et un bouton d'action ») and its tone
PRIORITIES = {"haute": "danger", "moyenne": "warning", "basse": "info"}
PRIORITY_LABELS = {"haute": "Haute", "moyenne": "Moyenne", "basse": "Basse"}
SHOWN_INCIDENTS = 5
SHOWN_WHY = 3  # the names said under a line of « À traiter », then « ... »


@dataclass(frozen=True)
class Todo:
    label: str  # in French; the page translates it
    count: int
    tone: str  # the tone of its priority (PRIORITIES)
    href: str
    priority: str = "basse"
    why: str = ""  # names and versions, said as they are
    action: str = "Voir"  # the label of its button, in French


@dataclass(frozen=True)
class AccessTile:
    authorised: int
    by_role: Dict[str, int]
    seen_today: Optional[int]  # None without the SSO: nobody's sign-in is followed


@dataclass(frozen=True)
class ReleaseLine:
    depot: str
    version: str
    env: str
    action: str  # of the audit: its label is releases.ACTIONS[action]
    tone: str
    at: datetime
    by: str


@dataclass
class Dashboard:
    read_at: datetime
    todo: List[Todo]
    access: AccessTile
    refusals: refus.Counts
    unknown_uids: int
    releases_week: Dict[str, int]
    waiting: int
    releases: List[ReleaseLine]
    sync: List[Dict[str, object]]
    live: List[Dict[str, object]]
    server: Optional[machine.Sky]
    models: Optional[Tuple[int, int]]  # (answering, used); None: the gateway is not read
    refused: List[refus.Line]
    unread: Dict[str, str]
    incidents: int = 0
    behind: List[Dict[str, object]] = field(default_factory=list)  # the repositories whose prod is behind dev
    names: Mapping[str, str] = field(default_factory=dict)  # the name of each project, by its key
    env_unread: List[str] = field(default_factory=list)  # the journals of the environment of the hub not read: never « 0 »
    opened: List[Incident] = field(default_factory=list)  # the open incidents, the highest priority first
    server_state: str = ""  # the worst gauge of the server: machine.CALM, BUSY, TENSE; "" not read
    access_requests: int = 0  # the requests of access to check (droits partagés, 07/12/2026)
    env: str = "prod"  # the environment of the hub: the tile counts its refusals only


def _events(db: Session, since: Optional[datetime] = None, limit: Optional[int] = None) -> List[Tuple[ReleaseEvent, Release]]:
    query = select(ReleaseEvent, Release).join(Release, Release.id == ReleaseEvent.release_id).order_by(ReleaseEvent.at.desc())
    if since is not None:
        query = query.where(ReleaseEvent.at >= since)
    if limit is not None:
        query = query.limit(limit)
    return [(event, release) for event, release in db.execute(query).all()]


def _env_of(action: str) -> str:
    return action.split("-", 1)[0] if action.split("-", 1)[0] in releases.REQUESTS else ""


def latest_releases(db: Session, shown: int = SHOWN_RELEASES) -> List[ReleaseLine]:
    """The releases that moved last, each once with its last step in an environment (asked, delivered, in service,
    failed), the most recent first."""
    out: List[ReleaseLine] = []
    seen = set()
    for event, release in _events(db, limit=EVENTS_READ):
        env = _env_of(event.action)
        if not env or release.id in seen:
            continue
        seen.add(release.id)
        what = event.action.split("-", 1)[1] if "-" in event.action else ""
        tone = TONES.get(what, "neutral" if what in ("", "forcee", "validee") else "warning")
        out.append(ReleaseLine(release.depot, release.version, env, event.action, tone, event.at, event.by))
        if len(out) == shown:
            break
    return out


def _arrived(db: Session, now: datetime) -> Dict[str, int]:
    """The releases that arrived in each environment over seven days (delivered or seen in service), each once."""
    found: Dict[str, set] = {env: set() for env in releases.REQUESTS}
    for event, release in _events(db, now - timedelta(days=7)):
        for env, actions in releases.ARRIVALS.items():
            if event.action in actions:
                found[env].add(release.id)
    return {env: len(ids) for env, ids in found.items()}


def _said(names: Sequence[str]) -> str:
    return ", ".join(names[:SHOWN_WHY]) + (", ..." if len(names) > SHOWN_WHY else "")


def _hours(now: datetime) -> List[str]:
    return [meteo_heures.NOT_READ if h < now.hour else meteo_heures.TO_COME for h in range(24)]


def build(
    db: Session,
    now: datetime,
    *,
    sso: bool,
    tech_admins: Sequence[str],
    sync: List[Dict[str, object]],
    live: List[Dict[str, object]],
    models: Optional[Tuple[int, int]],
    unread: Mapping[str, str],
    names: Mapping[str, str] = {},
    requests: int = 0,
    env: str = "prod",
    holders: Optional[Mapping[str, Sequence[Holding]]] = None,
) -> Dashboard:
    """env: the environment of the hub (the tile « Demandes d'accès à vérifier » and its refusals); holders: who holds a
    role in each application, last read in the background (a request closes once a role is held)."""
    people = access.people(db, tech_admins)
    roles = {role: sum(1 for p in people if p.role == role) for role in (access.TECH_ADMIN, access.PO, access.READER)}
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    seen = sum(1 for p in people if p.seen_at is not None and p.seen_at >= midnight) if sso else None
    env = env.strip().lower()
    counts = refus.counts(db, now, env)
    to_check = droits_apps.requests(db, None, env, now, holders)
    opened = incidents.under_way(db)
    waiting = releases.waiting(db)
    behind = [x for x in sync if x.get("retard") == "prod"]
    held = sum(int(str(x.get("bloquantes") or 0)) for x in behind)
    proposals = [x for x in db.scalars(select(Incident).where(Incident.state == "propose").order_by(Incident.started_at))]
    found = [
        ("haute", "%d incident(s) ouvert(s)", len(opened), _said([x.title or x.name for x in sorted(opened, key=lambda x: x.priority)]),
         "Voir", "/admin/incidents"),
        ("haute", "%d proposition(s) d'incident à valider", len(proposals), _said([x.title or x.name for x in proposals]),
         "Valider", "/admin/incidents#propositions"),
        ("moyenne", "%d application(s) dont la prod est en retard sur le dev", len(behind),
         _said(["%s : dev %s, prod %s" % (x.get("nom"), x.get("dev") or "?", x.get("prod") or "?") for x in behind]),
         "Mettre à niveau", "#releases"),
        ("moyenne", "%d exigence(s) bloquent une mise en prod", held, "", "Valider", "/exigences/a-valider"),
        ("moyenne", "%d demande(s) d'accès à vérifier", len(to_check), "", "Vérifier", "/admin/droits?vue=demandes"),
        ("basse", "%d release(s) demandée(s) en attente", len(waiting),
         _said(["%s %s (%s)" % (release.depot, release.version, env) for env, release in waiting]), "Release", "/admin/releases"),
        ("basse", "%d demande(s) de projet", requests, "", "Lire", "/admin/demandes"),
    ]  # fmt: skip
    env_unread = [key for key in unread if key.endswith("(%s)" % env)]
    found.append(("basse", "%d journal(aux) d'application non lu(s)", len(env_unread), _said(env_unread), "Voir", "/monitoring.html"))
    todo = [Todo(label, count, PRIORITIES[prio], href, prio, why, action) for prio, label, count, why, action, href in found if count]
    server = machine.sky(machine.recent(db, now), now)
    hours = meteo_heures.day(db, now)
    for one in live:
        one["heures"] = hours.get(str(one["cle"])) or _hours(now)
    return Dashboard(
        read_at=now,
        todo=todo,
        access=AccessTile(len(people), roles, seen),
        refusals=counts,
        unknown_uids=len(access.unknown_sign_ins(db)),
        releases_week=_arrived(db, now),
        waiting=len(waiting),
        releases=latest_releases(db),
        sync=sync,
        live=live,
        server=server,
        models=models,
        refused=refus.recent(db, now),
        unread=dict(unread),
        incidents=len(opened),
        behind=behind,
        names=dict(names),
        env_unread=env_unread,
        opened=sorted(opened, key=lambda x: (x.priority, x.started_at))[:SHOWN_INCIDENTS],
        server_state=_worst(server),
        access_requests=len(to_check),
        env=env,
    )


def _worst(server: Optional[machine.Sky]) -> str:
    states = {g.state for g in server.gauges} if server is not None else set()
    return next((x for x in (machine.TENSE, machine.BUSY, machine.CALM) if x in states), "")
