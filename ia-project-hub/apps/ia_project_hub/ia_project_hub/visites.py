"""The doors of the advent calendar each person signed in has opened (Bruno, 30/11/2026: « l'accès est libre mais pour
autant on passe par le SSO, donc on a le nom de qui vient ; ça permet aussi de se souvenir des cases déjà ouvertes »).

The calendar stays open to everybody. Somebody the SSO (or View as) names finds the doors they opened open again, on
any browser; nobody signed in, the browser keeps them (avent.js, localStorage). A door opened in the preview of a tech
admin is never kept.

    opened   the doors a person opened, in one query
    note     keep a door opened: only a door already open that day, once per person
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Set

from sqlalchemy import select
from sqlalchemy.orm import Session

from ia_project_hub import avent
from ia_project_hub.models import AdventDoor


def opened(db: Session, login: str) -> Set[int]:
    if not login:
        return set()
    return set(db.scalars(select(AdventDoor.day).where(AdventDoor.login == login)))


def note(db: Session, login: str, day: int, today: date, now: datetime) -> bool:
    """Keep the door; False for nobody, a door not open yet that day, or one already kept."""
    if not login or day not in avent.BY_DAY or day > avent.opened_until(today) or day in opened(db, login):
        return False
    db.add(AdventDoor(login=login, day=day, opened_at=now))
    return True
