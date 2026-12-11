"""The rights of every application, managed from the hub (07/12/2026, spec 2026-12-07-droits-partages-design.md).

The hub reads the catalogue of roles and perimeters of each application of its own environment (a hub of dev never reads
the prod), at /health/droits/catalogue with MONITORING_TOKEN (bnp_shared.droits.call), in parallel, kept
CATALOGUE_SECONDS per address. An application on the shared layer of before (404) is « pas encore branchée »: shown
greyed, never in error. Nothing is read without the token.
"""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any, Callable, Dict, List, Literal, Mapping, Optional, Sequence, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from bnp_shared import droits
from bnp_shared.droits import By, Holding, Reply
from ia_project_hub import acces_demandes, access, langue, refus
from ia_project_hub.access import AdminError, User
from ia_project_hub.flotte import Target
from ia_project_hub.models import AccessRefusal, AccessRequest, RightsRequestIgnored

CATALOGUE_SECONDS = 300

# Why an application cannot be managed from the hub (French, their English in langue.EN_TEXTES)
NOT_YET = "pas encore branchée"
UNREACHABLE = "injoignable"
NO_TOKEN = "pas de jeton de monitoring"  # noqa: S105 - a reason, not a secret
REFUSED = "jeton de monitoring refusé"
ODD = "catalogue illisible"
# What became of a change (French, their English in langue.EN_TEXTES)
NOT_ALLOWED = "pas autorisé dans cette application"
UNEXPECTED = "réponse inattendue (%d)"
FORBIDDEN = "hors de vos droits"
REFUSED_BY_APP = "refusé par l'application"
# A catalogue not read for a passing reason: the change is « injoignable » (to try again), never « interdit »
RETRY = (UNREACHABLE, ODD)

Caller = Callable[..., Reply]


@dataclass(frozen=True)
class App:
    """An application of the environment of the hub: plugged when its catalogue was read, otherwise why not."""

    project: str
    name: str
    url: str
    plugged: bool
    catalogue: Optional[Dict[str, Any]]
    why: str


def _app(target: Target, reply: Reply) -> App:
    if not reply.reached:
        return App(target.project, target.name, target.url, False, None, UNREACHABLE)
    if reply.status == 404:
        return App(target.project, target.name, target.url, False, None, NOT_YET)
    if reply.status in (401, 403):
        return App(target.project, target.name, target.url, False, None, REFUSED)
    found = reply.content
    if reply.status != 200 or not isinstance(found, dict) or not isinstance(found.get("roles"), list):
        return App(target.project, target.name, target.url, False, None, ODD)
    return App(target.project, target.name, target.url, True, found, "")


class Catalogues:
    """What the applications answered, kept CATALOGUE_SECONDS per address and environment: only a catalogue read, or a 404
    (« pas encore branchée »); an unreachable application, a refused token, a 5xx or an unreadable answer is asked again
    at the next read."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._kept: Dict[Tuple[str, str], Tuple[float, App]] = {}

    def get(self, url: str, env: str, now: float) -> Optional[App]:
        with self._lock:
            found = self._kept.get((url, env))
        return found[1] if found is not None and 0 <= now - found[0] < CATALOGUE_SECONDS else None

    def put(self, url: str, env: str, now: float, app: App) -> None:
        if app.plugged or app.why == NOT_YET:
            with self._lock:
                self._kept[(url, env)] = (now, app)


def apps_of(
    targets: Sequence[Target],
    env: str,
    token: str,
    caller: Caller,
    now: float,
    kept: Catalogues,
) -> List[App]:
    """The applications of env (the environment of the hub) among the targets, in their order, each with its catalogue;
    the others are left out. caller: droits.call (the tests: a fake); now: seconds of a monotonic clock; kept: the
    catalogues kept by the caller (one Catalogues per application of the hub)."""
    wanted = env.strip().lower()
    mine = [t for t in targets if t.env.lower() == wanted]
    if not token:
        return [App(t.project, t.name, t.url, False, None, NO_TOKEN) for t in mine]
    found: Dict[str, App] = {}
    asked: List[Target] = []
    for target in mine:
        known = kept.get(target.url, wanted, now)
        if known is None:
            asked.append(target)
        else:
            found[target.url] = known
    if asked:
        with ThreadPoolExecutor(max_workers=min(16, len(asked))) as pool:
            read = list(pool.map(lambda t: caller(t.url, token, wanted, "GET", "catalogue"), asked))
        for target, reply in zip(asked, read, strict=True):
            app = _app(target, reply)
            kept.put(target.url, wanted, now, app)
            found[target.url] = app
    return [found[t.url] for t in mine]


def acting_as(user: User, project: str) -> Optional[By]:
    """As what the person changes the rights of the project's application: tech admin (not while acting with another
    role), PO of the project, or nothing (None). Signed with the UID of the SSO (access.key_of), never the name."""
    # tech admin first: a tech admin may_edit every project, and would otherwise sign as a PO (no admin roles)
    if user.is_tech_admin and not user.switched:
        return By(access.key_of(user), user.name, "tech_admin")
    if user.may_edit(project):
        return By(access.key_of(user), user.name, "po")
    return None


def roles_for(app: App, by: By) -> List[Dict[str, Any]]:
    """The roles of the catalogue the person may give: every one for a tech admin, those that manage nothing for a PO."""
    if not app.plugged or app.catalogue is None:
        return []
    roles = [r for r in app.catalogue.get("roles", []) if isinstance(r, dict)]
    return roles if by.as_ == "tech_admin" else [r for r in roles if not r.get("admin")]


@dataclass(frozen=True)
class Grant:
    """A role to give in the application of a project, with its perimeter (dimension -> codes)."""

    project: str
    role: str
    perimeter: Dict[str, List[str]]


@dataclass(frozen=True)
class Outcome:
    """What became of a change in one application: done, refused by it, unreachable, or forbidden by the hub before any
    call. reason: a text of the hub (French, its English in langue.EN_TEXTES) and its values apart; app_reason: the
    reason the application gave, shown as it is (never translated)."""

    project: str
    state: Literal["fait", "refuse", "injoignable", "interdit"]
    reason: str = ""
    values: Tuple[Any, ...] = ()
    app_reason: str = ""

    def said(self, lang: str) -> str:
        """What the screen says: the reason of the application as it is, otherwise the text of the hub in lang."""
        if self.app_reason:
            return self.app_reason
        text = langue.t(lang, self.reason)
        return text % self.values if self.values else text


def _may(app: Optional[App], role: str, user: User) -> Tuple[Optional[By], Optional[Outcome]]:
    """Who signs the change, or what becomes of it before any call."""
    if app is None:
        return None, Outcome("", "interdit", FORBIDDEN)
    by = acting_as(user, app.project)
    if by is None:
        return None, Outcome(app.project, "interdit", FORBIDDEN)
    if not app.plugged:
        state: Literal["injoignable", "interdit"] = "injoignable" if app.why in RETRY else "interdit"
        return None, Outcome(app.project, state, app.why or NOT_YET)
    if role not in {str(r.get("code")) for r in roles_for(app, by)}:
        return None, Outcome(app.project, "interdit", FORBIDDEN)
    return by, None


def _outcome(project: str, reply: Reply) -> Outcome:
    content = reply.content or {}
    given = content.get("reason")
    reason = given.strip() if isinstance(given, str) else ""
    if not reply.reached:
        return Outcome(project, "injoignable", UNREACHABLE)
    if reply.status == 200 and content.get("ok") is True:
        return Outcome(project, "fait")
    if reply.status == 409:
        return Outcome(project, "refuse", "" if reason else REFUSED_BY_APP, app_reason=reason)
    if reply.status == 403:
        return Outcome(project, "refuse", "" if reason else NOT_ALLOWED, app_reason=reason)
    if reply.status in (400, 401) and reason:  # a signature too old, a field refused: the application says why
        return Outcome(project, "refuse", app_reason=reason)
    return Outcome(project, "injoignable", UNEXPECTED, (reply.status,))


def grant_all(
    apps: Sequence[App],
    person: Tuple[str, str, str],
    grants: Sequence[Grant],
    user: User,
    caller: Caller,
    token: str,
    env: str,
) -> List[Outcome]:
    """Give each grant in the application of its project, in the order of the grants: what the hub forbids (acting_as,
    an application not plugged, a role the person may not give) is « interdit » without any call; the others are asked
    in parallel, signed (bnp_shared.droits.call, WRITE_TIMEOUT each)."""
    uid, name, email = person
    by_project = {a.project: a for a in apps}
    out: Dict[int, Outcome] = {}
    jobs: List[Tuple[int, App, Grant, By]] = []
    for index, grant in enumerate(grants):
        app = by_project.get(grant.project)
        by, before = _may(app, grant.role, user)
        if by is None or app is None:
            out[index] = replace(before or Outcome("", "interdit", FORBIDDEN), project=grant.project)
        else:
            jobs.append((index, app, grant, by))

    def ask(job: Tuple[int, App, Grant, By]) -> Reply:
        _, app, grant, by = job
        payload = {"uid": uid, "name": name, "email": email, "role": grant.role, "perimeter": grant.perimeter}
        return caller(app.url, token, env.strip().lower(), "POST", "attribuer", payload, by)

    if jobs:
        with ThreadPoolExecutor(max_workers=min(16, len(jobs))) as pool:
            replies = list(pool.map(ask, jobs))
        for job, reply in zip(jobs, replies, strict=True):
            out[job[0]] = _outcome(job[2].project, reply)
    return [out[i] for i in range(len(grants))]


def revoke_one(app: App, uid: str, role: str, user: User, caller: Caller, token: str, env: str) -> Outcome:
    """Take a role away from a person in one application, checked as grant_all (« interdit » without any call)."""
    by, before = _may(app, role, user)
    if by is None:
        return before or Outcome(app.project, "interdit", FORBIDDEN)
    return _outcome(app.project, caller(app.url, token, env.strip().lower(), "POST", "retirer", {"uid": uid, "role": role}, by))


def _moment(value: Any) -> Optional[datetime]:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _holding(raw: Mapping[str, Any]) -> Optional[Holding]:
    """A holding of the answer of an application (bnp_shared.droits._as_json), or None when it is not one."""
    perimeter = raw.get("perimeter")
    if not isinstance(raw.get("uid"), str) or not isinstance(raw.get("role"), str) or not isinstance(perimeter, dict):
        return None
    return Holding(
        raw["uid"],
        str(raw.get("name") or ""),
        str(raw.get("email") or ""),
        raw.get("active") is True,
        raw["role"],
        {str(k): [str(v) for v in values] for k, values in perimeter.items() if isinstance(values, list)},
        str(raw.get("granted_by") or ""),
        _moment(raw.get("granted_at")),
        _moment(raw.get("ended_at")),
    )


def person_rights(apps: Sequence[App], uid: str, caller: Caller, token: str) -> Dict[str, List[Holding]]:
    """{project: the roles of the person there} in the plugged applications that answered, read in parallel (the UID
    in the body, never in the address); nothing without the token."""
    plugged = [a for a in apps if a.plugged]
    if not token or not uid or not plugged:
        return {}
    with ThreadPoolExecutor(max_workers=min(16, len(plugged))) as pool:
        replies = list(pool.map(lambda a: caller(a.url, token, "", "POST", "personne", {"uid": uid}), plugged))
    out: Dict[str, List[Holding]] = {}
    for app, reply in zip(plugged, replies, strict=True):
        found = (reply.content or {}).get("holdings")
        if reply.reached and reply.status == 200 and isinstance(found, list):
            out[app.project] = [h for h in (_holding(x) for x in found if isinstance(x, dict)) if h is not None]
    return out


def holders_of(apps: Sequence[App], caller: Caller, token: str) -> Dict[str, List[Holding]]:
    """{project: who holds what there} in the plugged applications that answered (route personnes), read in parallel;
    nothing without the token. For the screens of the hub: the people of one application, a person found by a name."""
    plugged = [a for a in apps if a.plugged]
    if not token or not plugged:
        return {}
    with ThreadPoolExecutor(max_workers=min(16, len(plugged))) as pool:
        replies = list(pool.map(lambda a: caller(a.url, token, "", "GET", "personnes"), plugged))
    out: Dict[str, List[Holding]] = {}
    for app, reply in zip(plugged, replies, strict=True):
        found = (reply.content or {}).get("holdings")
        if reply.reached and reply.status == 200 and isinstance(found, list):
            out[app.project] = [h for h in (_holding(x) for x in found if isinstance(x, dict)) if h is not None]
    return out


def dimensions_of(app: App) -> List[Dict[str, Any]]:
    """Every dimension of the roles of the catalogue, once each (a code shared by two roles is the same dimension)."""
    seen: Dict[str, Dict[str, Any]] = {}
    for role in (app.catalogue or {}).get("roles", []):
        for dim in role.get("dimensions", []) if isinstance(role, dict) else []:
            if isinstance(dim, dict) and isinstance(dim.get("code"), str) and dim["code"] not in seen:
                seen[dim["code"]] = dim
    return list(seen.values())


def _pairs(reply: Reply) -> List[Tuple[str, str]]:
    found = (reply.content or {}).get("values")
    if not (reply.reached and reply.status == 200 and isinstance(found, list)):
        return []
    return [(str(v["code"]), str(v.get("label") or v["code"])) for v in found if isinstance(v, dict) and "code" in v]


def values_of(app: App, dimension: str, q: str, caller: Caller, token: str) -> List[Tuple[str, str]]:
    """The values of a dimension of the application ((code, label)): the referential of the shared layer for a common one,
    otherwise asked to the application (route valeurs; a search from 2 characters). Nothing for an unknown dimension."""
    dim = next((d for d in dimensions_of(app) if d.get("code") == dimension), None)
    if dim is None or not app.plugged:
        return []
    searched = dim.get("choose") == "search"
    wanted = q.strip()
    if searched and len(wanted) < droits.SEARCH_MIN:
        return []
    if dim.get("kind") == "common" and dimension in droits.COMMON:
        low = wanted.lower() if searched else ""
        pairs = [(c, label) for c, label in droits.COMMON[dimension].items() if low in c.lower() or low in label.lower()]
        return pairs[: droits.SEARCH_LIMIT if searched else droits.LIST_LIMIT]
    if not token:
        return []
    return _pairs(caller(app.url, token, "", "GET", "valeurs", {"dimension": dimension, "q": wanted if searched else ""}))


def options_of(apps: Sequence[App], caller: Caller, token: str) -> Dict[str, Dict[str, List[Tuple[str, str]]]]:
    """{project: {dimension: values}} of every dimension chosen from a list, for the form that gives rights; the own ones
    asked in parallel (one call per application and dimension), the common ones from the referential."""
    asked = [(a, d["code"]) for a in apps if a.plugged for d in dimensions_of(a) if d.get("choose") == "list"]
    out: Dict[str, Dict[str, List[Tuple[str, str]]]] = {a.project: {} for a in apps}
    if not asked:
        return out
    with ThreadPoolExecutor(max_workers=min(16, len(asked))) as pool:
        found = list(pool.map(lambda x: values_of(x[0], x[1], "", caller, token), asked))
    for (app, code), pairs in zip(asked, found, strict=True):
        out[app.project][code] = pairs
    return out


# --- the requests to check (task 10): the accesses refused read in the journals, the requests of the portal ---
WORD_MAX = 300
NO_WORD = "Dire en un mot pourquoi la demande est ignorée."  # French, its English in langue.EN_TEXTES


@dataclass(frozen=True)
class Request:
    """A person who wants in an application: refused there (source logs, times = their attempts) or asking from the
    portal (source portail, the 19th door). since: the first attempt or the request; last: the latest."""

    uid: str
    name: str
    project: str
    times: int
    since: datetime
    source: Literal["logs", "portail"]
    last: datetime


def requests(
    db: Session,
    apps: Optional[Sequence[App]],
    env: str,
    now: datetime,
    holders: Optional[Mapping[str, Sequence[Holding]]] = None,
) -> List[Request]:
    """The requests to check, the latest first: the accesses refused in env (the environment of the hub) over
    refus.KEPT_DAYS, grouped by application and person, and the requests of the portal still to do (never a trial). One is
    closed when the person holds an active role in the application (holders: what the applications answered, read
    together by the caller; an application not read closes nothing) or when it was ignored after it (a new attempt after
    the word opens it again). apps: the applications the person manages (None: every one). Three queries."""
    wanted = {a.project for a in apps} if apps is not None else None
    held = {(project, h.uid.upper()) for project, found in (holders or {}).items() for h in found if h.active}
    ignored: Dict[Tuple[str, str], datetime] = {}
    for word in db.scalars(select(RightsRequestIgnored).order_by(RightsRequestIgnored.at)):
        ignored[(word.project, word.uid.upper())] = word.at

    def open_(project: str, uid: str, at: datetime) -> bool:
        if wanted is not None and project not in wanted:
            return False
        key = (project, uid.upper())
        return key not in held and (key not in ignored or at > ignored[key])

    grouped: Dict[Tuple[str, str], List[AccessRefusal]] = {}
    refused = select(AccessRefusal).where(
        AccessRefusal.env == env.strip().lower(), AccessRefusal.at >= now - timedelta(days=refus.KEPT_DAYS), AccessRefusal.uid != ""
    )
    for row in db.scalars(refused.order_by(AccessRefusal.at)):
        if open_(row.project, row.uid, row.at):
            grouped.setdefault((row.project, row.uid.upper()), []).append(row)
    out = [Request(uid, rows[-1].name, project, len(rows), rows[0].at, "logs", rows[-1].at) for (project, uid), rows in grouped.items()]
    asked = select(AccessRequest).where(AccessRequest.trial.is_(False), AccessRequest.state.in_(acces_demandes.TO_DO))
    for one in db.scalars(asked.order_by(AccessRequest.asked_at)):
        if open_(one.project, one.login, one.asked_at):
            out.append(Request(one.login.upper(), one.name, one.project, 1, one.asked_at, "portail", one.asked_at))
    return sorted(out, key=lambda x: (x.last, x.project, x.uid), reverse=True)


def ignore(db: Session, uid: str, project: str, word: str, by: str, now: datetime) -> RightsRequestIgnored:
    """A request ignored, with a word (required): what came before it is closed; the row stays."""
    said = " ".join(word.split())
    if not said:
        raise AdminError(NO_WORD)
    found = RightsRequestIgnored(uid=uid.strip().upper()[:200], project=project[:100], word=said[:WORD_MAX], by=by[:200], at=now)
    db.add(found)
    db.flush()
    return found
