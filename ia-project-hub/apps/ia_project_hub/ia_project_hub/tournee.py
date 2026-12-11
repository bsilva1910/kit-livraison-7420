"""The delivery round, the game of the 12-13 door of the advent calendar, and its ranking (/adventcalendar/tournee).

A night in the village, DURATION seconds: a sledge leaves the workshop with four parcels, each house that lights its
candle wants one of a kind, and the candles burn down. Drawn and played in the browser (site/assets/tournee.js), from
the RULES given here; a game sends back its journal (when it loaded, when it delivered where, how much candle was left)
and the score is counted here, never taken from the browser. A journal that could not have been played is refused: too
short a game, too fast a sledge, more parcels than it carries, more deliveries than candles lit.

Calm version (prefers-reduced-motion, or chosen): the same round, one move at a time, on a clock that only moves with
the sledge. Best score per person, the first to reach it ahead; before the day, the tech admin alone, as trials nobody
else sees, before or after it. Never online.

    shown    whether the game opens that day
    ticket   a game starts: who, when, which version, signed
    ranking  the ten first, the place of a person, how many players: three queries at most
    keep     check a game and keep it if it is the best of its player
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass
from datetime import date, datetime
from math import hypot
from typing import Dict, List, Optional, Tuple

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from ia_project_hub import avent
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import TourScore

DAY = 12
PATH = "/adventcalendar/tournee"
FIRST = 10  # the length of the ranking

DURATION = 75  # seconds of a night
CAPACITY = 4
DELIVERED, CANDLE, SERIES = 10, 5, 5  # points: a delivery, its candle at most, each delivery more in the same load
WORKSHOP = (600, 372)
HOUSES: Tuple[Tuple[str, int, int], ...] = (  # the names, in French (English in langue.EN_TEXTES), and their place
    ("Le moulin", 165, 226),
    ("L'école", 392, 196),
    ("La mairie", 800, 196),
    ("Le chalet", 1040, 236),
    ("La gare", 100, 405),
    ("La poste", 1105, 420),
    ("La forge", 190, 580),
    ("La boulangerie", 430, 592),
    ("La bergerie", 765, 592),
    ("Le phare", 1020, 580),
)
NEAR_HOUSE, NEAR_WORKSHOP = 66, 96  # how close the sledge must come
TOP_SPEED, CALM_SPEED = 380, 170  # pixels a second of the board
FIRST_WISHES = 3
WISH_EVERY = (2.9, 1.35)  # seconds between two candles, at the start and at the end of the night
CANDLE_LASTS = (17.0, 9.5)  # seconds a candle burns, likewise
WORKSHOP_AT = -1

TICKET_HOURS = 2  # a game left open longer is not kept
SLACK = 1500  # milliseconds the network may take
MAX_JOURNAL = 12000  # characters

NOT_PLAYED = "Cette partie ne peut pas être enregistrée."


def shown(today: date, preview: bool = False) -> bool:
    return preview or avent.revealed(DAY, today)


def trying(today: date) -> bool:
    """Before the day, a game is a trial of the tech admin."""
    return not avent.revealed(DAY, today)


def rules() -> Dict[str, object]:
    """What the browser plays with: the one place where the board and the points are written."""
    return {
        "duree": DURATION,
        "places": CAPACITY,
        "points": {"livraison": DELIVERED, "bougie": CANDLE, "serie": SERIES},
        "atelier": WORKSHOP,
        "maisons": [[x, y] for _name, x, y in HOUSES],
        "rayons": {"maison": NEAR_HOUSE, "atelier": NEAR_WORKSHOP},
        "vitesse": {"max": TOP_SPEED, "calme": CALM_SPEED},
        "voeux": {"premiers": FIRST_WISHES, "tous": WISH_EVERY, "bougie": CANDLE_LASTS},
    }


# --------------------------------------------------------------------------- a game, from its start to its score


def _signature(secret: str, body: str) -> str:
    return hmac.new(secret.encode(), ("tournee:" + body).encode(), hashlib.sha256).hexdigest()


def ticket(secret: str, login: str, calm: bool, now: float) -> str:
    """now: the time of the server, in seconds. The login is not written in it, only bound to it."""
    body = "%d.%d.%s" % (int(now * 1000), int(calm), secrets.token_hex(6))
    return body + "." + _signature(secret, body + ":" + login)


def opened(secret: str, login: str, told: str) -> Optional[Tuple[int, bool]]:
    """When the game of a ticket started (milliseconds) and whether it is a calm one; None for a ticket of somebody
    else, or not written here."""
    body, _, signature = told.rpartition(".")
    expected = _signature(secret, body + ":" + login)
    if not body or not hmac.compare_digest(expected.encode(), signature.encode()):
        return None
    started, calm, _nonce = body.split(".")
    return int(started), calm == "1"


def wishes_by(at: int) -> int:
    """How many candles can have been lit by that moment of the night, at most (milliseconds)."""
    lit, when = FIRST_WISHES, 0.0
    while True:
        start, end = WISH_EVERY
        when += start + (end - start) * when / DURATION
        if when * 1000 > at:
            return lit
        lit += 1


def _place(spot: int) -> Tuple[int, int, int]:
    if spot == WORKSHOP_AT:
        return WORKSHOP[0], WORKSHOP[1], NEAR_WORKSHOP
    return HOUSES[spot][1], HOUSES[spot][2], NEAR_HOUSE


def count(journal: str, calm: bool) -> Tuple[int, int]:
    """The score and the deliveries of a journal: [[milliseconds of the night, -1 the workshop or the house, candle left
    from 0 to CANDLE], ...], from the workshop at 0. AdminError when it cannot have been played."""
    refused = AdminError(NOT_PLAYED)
    if len(journal) > MAX_JOURNAL:
        raise refused
    try:
        steps = json.loads(journal)
    except ValueError, RecursionError:
        raise refused from None
    if not isinstance(steps, list) or not steps:
        raise refused
    speed = CALM_SPEED if calm else TOP_SPEED
    score = deliveries = in_load = 0
    before: Optional[Tuple[int, int]] = None
    last_at_house: Dict[int, int] = {}
    for step in steps:
        if not isinstance(step, list) or len(step) != 3 or any(type(value) is not int for value in step):
            raise refused
        at, spot, candle = step
        if not (0 <= at <= DURATION * 1000 and WORKSHOP_AT <= spot < len(HOUSES) and 0 <= candle <= CANDLE):
            raise refused
        if before is None:
            if at or spot != WORKSHOP_AT:
                raise refused
        else:
            x, y, near = _place(spot)
            from_x, from_y, from_near = _place(before[1])
            reach = max(0.0, hypot(x - from_x, y - from_y) - near - from_near)
            if at < before[0] or at - before[0] + 60 < reach / speed * 1000:
                raise refused
        before = (at, spot)
        if spot == WORKSHOP_AT:
            in_load = 0
            continue
        in_load += 1
        deliveries += 1
        again = at - last_at_house.get(spot, -60000)
        if in_load > CAPACITY or deliveries > wishes_by(at) or again < 800:
            raise refused
        last_at_house[spot] = at
        score += DELIVERED + candle + SERIES * (in_load - 1)
    return score, deliveries


def keep(db: Session, user: User, secret: str, told: str, journal: str, today: date, now: datetime) -> Kept:
    """now: the time of the server. The game is checked, then kept if it beats the best one of its player."""
    if not user.login:
        raise AdminError("Connectez-vous pour garder votre score.")
    found = opened(secret, user.login, told)
    if found is None:
        raise AdminError(NOT_PLAYED)
    started, calm = found
    lasted = now.timestamp() * 1000 - started
    score, deliveries = count(journal, calm)
    # a live game lasts the whole night; a calm one, the time to click each of its moves
    least = deliveries * 250 if calm else DURATION * 1000 - SLACK
    if not least <= lasted <= TICKET_HOURS * 3600 * 1000:
        raise AdminError(NOT_PLAYED)
    trial = trying(today)
    best = _mine(db, user.login, trial)
    if best is None:
        best = TourScore(login=user.login, trial=trial, score=-1, deliveries=0, games=0, reached_at=now)
        db.add(best)
    record = score > best.score
    if record:
        best.score, best.deliveries, best.calm, best.reached_at = score, deliveries, calm, now
    best.name, best.games, best.played_at = user.name or user.login, best.games + 1, now
    db.flush()
    return Kept(score, deliveries, record, best.score)


# --------------------------------------------------------------------------------------------------- the ranking


@dataclass(frozen=True)
class Kept:
    score: int
    deliveries: int
    record: bool
    best: int


@dataclass(frozen=True)
class Line:
    place: int
    name: str
    score: int
    calm: bool
    mine: bool


@dataclass(frozen=True)
class Ranking:
    first: List[Line]
    mine: Optional[Line]  # the place of the person, among the ten first or not
    players: int


def _mine(db: Session, login: str, trial: bool) -> Optional[TourScore]:
    if not login:
        return None
    return db.scalars(select(TourScore).where(TourScore.login == login, TourScore.trial.is_(trial))).first()


def ranking(db: Session, login: str, trial: bool) -> Ranking:
    kept = TourScore.trial.is_(trial)
    order = (TourScore.score.desc(), TourScore.reached_at, TourScore.id)
    rows = list(db.scalars(select(TourScore).where(kept).order_by(*order).limit(FIRST)))
    first = [Line(n, row.name, row.score, row.calm, bool(login) and row.login == login) for n, row in enumerate(rows, 1)]
    if len(rows) < FIRST:  # everybody is there
        return Ranking(first, next((line for line in first if line.mine), None), len(rows))
    players = db.scalar(select(func.count(TourScore.id)).where(kept)) or 0
    mine = next((line for line in first if line.mine), None)
    if mine is None:
        own = _mine(db, login, trial)
        if own is not None:
            ahead = or_(
                TourScore.score > own.score,
                and_(TourScore.score == own.score, TourScore.reached_at < own.reached_at),
                and_(TourScore.score == own.score, TourScore.reached_at == own.reached_at, TourScore.id < own.id),
            )
            better = db.scalar(select(func.count(TourScore.id)).where(kept, ahead)) or 0
            mine = Line(better + 1, own.name, own.score, own.calm, True)
    return Ranking(first, mine, players)
