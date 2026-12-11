"""The election, the 11th door of the advent calendar (03/12/2026): three hearts per person, to give to the doors
already open, moved as one likes from the 11th to Friday the 18th in the evening; one heart per door at most. The doors
after the 18th do not compete. The podium of the first three stands at the head of the calendar from Monday the 21st.

Nobody sees the hearts of somebody else, nor any total before the 21st: not even a tech admin, whose preview only counts
their own trial hearts (given before the 11th, never counted).

    shown        whether the election is in the page that day
    competing    the doors a heart may be given to
    mine         the doors that hold the hearts of a person, in one query
    give         give a heart to a door
    take_back    take it back: the row stays, on no door
    podium       the first three, the ties together, in one query
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Dict, List, Set

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ia_project_hub import avent
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import AdventHeart

DAY = 11  # the door of the election
LAST = 18  # the last day to vote, and the last door that competes
PODIUM = 21
HEARTS = 3
STEPS = 3

CLOSED = "Le vote est clos."


def shown(today: date, preview: bool = False) -> bool:
    """The hearts are in the page from the 11th until the podium takes over."""
    return preview or (avent.revealed(DAY, today) and not podium_shown(today))


def trying(today: date) -> bool:
    """Before the 11th, a heart is a trial of the tech admin."""
    return not avent.revealed(DAY, today)


def opened(today: date) -> bool:
    return avent.revealed(DAY, today) and not avent.revealed(LAST + 1, today)


def podium_shown(today: date) -> bool:
    return avent.revealed(PODIUM, today)


def competing(today: date) -> List[int]:
    """The doors already open, up to the 18th; all of those up to the 18th for a trial."""
    until = LAST if trying(today) else min(LAST, avent.opened_until(today))
    return [day for day in sorted(avent.BY_DAY) if day <= until]


def _hearts(db: Session, login: str, trial: bool) -> List[AdventHeart]:
    query = select(AdventHeart).where(AdventHeart.login == login, AdventHeart.trial.is_(trial))
    return list(db.scalars(query.order_by(AdventHeart.slot)))


def mine(db: Session, login: str, trial: bool = False) -> Set[int]:
    return {heart.door for heart in _hearts(db, login, trial) if heart.door} if login else set()


def _allowed(user: User, today: date) -> None:
    if not user.login:
        raise AdminError("Connectez-vous pour voter.")
    if not (opened(today) or (trying(today) and user.may_switch)):
        raise AdminError(CLOSED)


def give(db: Session, user: User, door: int, today: date, now: datetime) -> None:
    _allowed(user, today)
    if door not in competing(today):
        raise AdminError("Cette porte ne reçoit pas de coeur.")
    trial = trying(today)
    hearts = _hearts(db, user.login, trial)
    if any(heart.door == door for heart in hearts):
        return
    free = next((heart for heart in hearts if not heart.door), None)
    if free is not None:
        free.door, free.changed_at = door, now
        db.flush()
        return
    if len(hearts) >= HEARTS:
        raise AdminError("Vos trois coeurs sont donnés : reprenez-en un d'abord.")
    try:
        with db.begin_nested():
            db.add(AdventHeart(login=user.login, slot=len(hearts) + 1, door=door, trial=trial, changed_at=now))
    except IntegrityError as exc:  # two clicks at the same time
        raise AdminError("Votre coeur n'est pas enregistré : recommencez.") from exc


def take_back(db: Session, user: User, door: int, today: date, now: datetime) -> None:
    _allowed(user, today)
    for heart in _hearts(db, user.login, trying(today)):
        if door and heart.door == door:
            heart.door, heart.changed_at = 0, now
    db.flush()


def podium(db: Session, today: date, login: str = "") -> List[Dict[str, object]]:
    """[{"rang", "coeurs", "portes"}], the first first: the doors with as many hearts share their step, and as many steps
    are skipped after them (two firsts, then a third). From the 21st, every heart; before it, only the trial hearts of
    that tech admin (login)."""
    final = podium_shown(today)
    if not final and not login:
        return []
    count = func.count(func.distinct(AdventHeart.login))
    query = select(AdventHeart.door, count).where(AdventHeart.door > 0, AdventHeart.door <= LAST)
    query = query.where(AdventHeart.trial.is_(False)) if final else query.where(AdventHeart.trial.is_(True), AdventHeart.login == login)
    totals: Dict[int, List[int]] = {}
    for door, hearts in db.execute(query.group_by(AdventHeart.door)):
        if door in avent.BY_DAY:
            totals.setdefault(int(hearts), []).append(door)
    out: List[Dict[str, object]] = []
    rank = 1
    for hearts in sorted(totals, reverse=True):
        if rank > STEPS:
            break
        out.append({"rang": rank, "coeurs": hearts, "portes": sorted(totals[hearts])})
        rank += len(totals[hearts])
    return out
