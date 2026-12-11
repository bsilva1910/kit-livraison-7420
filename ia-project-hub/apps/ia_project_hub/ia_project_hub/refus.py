"""The comings without rights to the applications, for the dashboard of the tech admin (Bruno, 07/12/2026: « personnes
non autorisées essayant d'accéder (on a l'info dans les logs déjà) »). Each application at bnp-shared 0.33.0 or later
writes an INFO « Came without rights: <name> (UID <uid>, user name <login>) - <why> » (logs.no_rights); the hub reads them
at /health/logs every five minutes and keeps them KEPT_DAYS days. The hub's own journal is not read: nobody is refused
there, its people not declared are hub_unknown_signins already."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Sequence, Tuple

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from bnp_shared import logs
from ia_project_hub.models import AccessRefusal

KEPT_DAYS = 30
CAME = re.compile(r"^Came without rights: (?P<name>.*) \(UID (?P<uid>\S+), user name (?P<login>\S+)\) - (?P<why>.*)$")
NONE = "none"  # what no_rights writes for a missing UID or user name


@dataclass(frozen=True)
class Refusal:
    project: str
    env: str
    at: datetime
    rank: int
    uid: str
    login: str
    name: str
    why: str


@dataclass(frozen=True)
class Line:
    """The attempts of one person on one application and environment."""

    project: str
    env: str
    uid: str
    login: str
    name: str
    why: str
    count: int
    last: datetime


@dataclass(frozen=True)
class Counts:
    today: int
    week: int
    people: int


def _value(text: str) -> str:
    return "" if text == NONE else text


def parsed(project: str, env: str, lines: Sequence[str]) -> List[Refusal]:
    """The refusals among the lines of a journal; rank: their place among those of the same second."""
    found: List[Refusal] = []
    ranks: Dict[Tuple[datetime, str], int] = {}
    for entry in logs.entries(lines):
        match = CAME.match(entry.message) if entry.level == "INFO" else None
        if match is None:
            continue
        try:
            at = datetime.strptime(entry.when, logs.WHEN)
        except ValueError:
            continue
        uid = _value(match["uid"])
        rank = ranks.get((at, uid), 0)
        ranks[(at, uid)] = rank + 1
        found.append(Refusal(project, env, at, rank, uid, _value(match["login"]), match["name"][:200], match["why"][:300]))
    return found


def record(db: Session, found: Sequence[Refusal]) -> int:
    """Adds those not in the database yet (one reading); returns how many were added."""
    if not found:
        return 0
    first = min(x.at for x in found)
    known = {(r.project, r.env, r.at, r.uid, r.rank) for r in db.scalars(select(AccessRefusal).where(AccessRefusal.at >= first))}
    added = 0
    for x in found:
        key = (x.project, x.env, x.at, x.uid, x.rank)
        if key in known:
            continue
        known.add(key)
        db.add(AccessRefusal(project=x.project, env=x.env, at=x.at, rank=x.rank, uid=x.uid, login=x.login, name=x.name, why=x.why))
        added += 1
    return added


def purge(db: Session, now: datetime) -> None:
    db.execute(delete(AccessRefusal).where(AccessRefusal.at < now - timedelta(days=KEPT_DAYS)))


def _since(db: Session, start: datetime) -> List[AccessRefusal]:
    return list(db.scalars(select(AccessRefusal).where(AccessRefusal.at >= start).order_by(AccessRefusal.at)))


def recent(db: Session, now: datetime, days: int = 7, shown: int = 20) -> List[Line]:
    """Grouped by application, environment and person, the most recent first."""
    grouped: Dict[Tuple[str, str, str], List[AccessRefusal]] = {}
    for r in _since(db, now - timedelta(days=days)):
        grouped.setdefault((r.project, r.env, r.uid or r.login), []).append(r)
    lines = [
        Line(rows[-1].project, rows[-1].env, rows[-1].uid, rows[-1].login, rows[-1].name, rows[-1].why, len(rows), rows[-1].at)
        for rows in grouped.values()
    ]
    return sorted(lines, key=lambda x: x.last, reverse=True)[:shown]


def counts(db: Session, now: datetime, env: str = "prod") -> Counts:
    """In one environment: today, over seven days, the people over seven days."""
    rows = [r for r in _since(db, now - timedelta(days=7)) if r.env == env]
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return Counts(sum(1 for r in rows if r.at >= midnight), len(rows), len({r.uid or r.login for r in rows}))
