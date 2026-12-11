"""The greeting card of the IA Factory, the 24th door of the advent calendar (Bruno, 03/12/2026: « un petit mot pour
souhaiter bonnes fêtes via une jolie carte de vœux, et sur 2027 avec l'IA »), at /adventcalendar/voeux.

From the 24th of December (a tech admin sees it before with ?apercu=1), never online. A card that unfolds like the double
door of the 24th: a winter night, the tree with the baubles really hung on it (sapin.py), the heads of those who took
part at its foot, and the lights of 2027 far away. Nothing is stored: no table, no setting. The saved image is drawn by
the browser (voeux.js); no first name and no wish is ever written in this page.

    MESSAGE   the words of the card, in French and in English
    shown     whether the card opens on that day
    heads     the heads of those who took the quiz (avatars.py)
    placed    where each head stands at the foot of the tree, all of them, whatever their number
    scene     what the drawing needs: stars, lights of 2027, baubles, heads
"""

from __future__ import annotations

import math
from datetime import date
from typing import Dict, List, Mapping, Sequence, Tuple, Union

from sqlalchemy.orm import Session

from ia_project_hub import avatars, avent, sapin
from ia_project_hub.site import SITE

DAY = 24
VIEW_W, VIEW_H = 800, 860  # the drawing of the middle of the card (voeux_paysage.html)
HORIZON = 452  # the frozen lake begins there

Words = Dict[str, Union[str, List[str]]]

MESSAGE: Dict[str, Words] = {
    "fr": {
        "gauche": "Joyeuses",
        "droite": "fêtes",
        "titre": "Joyeuses fêtes, et merci.",
        "merci": [
            "Cette année, vos idées sont devenues des applications.",
            "Vous avez dit un besoin, essayé un prototype, demandé mieux, et nous avons recommencé, plus vite à chaque fois.",
        ],
        "demain": [
            "En 2027, l'IA sera à vos côtés dans tout ce que nous construisons : pour comprendre plus vite, pour vous épargner "
            "les tâches qui se répètent, et pour vous laisser ce qui compte, votre jugement et vos idées.",
            "Les outils seront nouveaux. Ce qui ne changera pas, c'est la façon de faire : avec vous.",
            "Belles fêtes à toutes et à tous, et rendez-vous en janvier.",
        ],
        "signature": "L'équipe de l'IA Factory",
    },
    "en": {
        "gauche": "Happy",
        "droite": "holidays",
        "titre": "Happy holidays, and thank you.",
        "merci": [
            "This year, your ideas became applications.",
            "You voiced a need, tried a prototype, asked for better, and we started again, faster every time.",
        ],
        "demain": [
            "In 2027, AI will be by your side in everything we build: to understand faster, to spare you the tasks that keep "
            "coming back, and to leave you what matters, your judgement and your ideas.",
            "The tools will be new. What will not change is the way we work: with you.",
            "Happy holidays to you all, and see you in January.",
        ],
        "signature": "The IA Factory team",
    },
}

# The lights of 2027, one bulb a point, as on a fairground sign
DIGITS: Dict[str, Tuple[str, ...]] = {
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "00100", "01000", "01000"),
}
LIGHTS_X, LIGHTS_Y, LIGHTS_STEP = 36, 318, 12.4

# Where the heads stand: the snow at the foot of the tree
FOOT_LEFT, FOOT_RIGHT, FOOT_TOP, FOOT_BOTTOM = 30, 770, 690, 846
HEAD_MAX = 80
ROW_STEP = 0.72  # a row hides the bottom of the one behind it


def shown(today: date, preview: bool = False) -> bool:
    """The card opens on the 24th of December, never before (a tech admin previews it)."""
    return preview or avent.revealed(DAY, today)


def heads(db: Session) -> List[str]:
    """The heads of those who took the quiz of the 9th (avatars.py), each one the inside of an SVG drawn in a square of
    100 by 100, its colours in attributes (the saved image has no style sheet), without a name nor an id; one query. An
    empty list draws the presents and the snowman instead."""
    drawn = (avatars.drawing(SITE, found["head"]) for found in avatars.participants(db))
    return ['<g transform="scale(1.5625)">%s</g>' % body for body in drawn if body]


def words(lang: str) -> Words:
    return MESSAGE["en" if lang == "en" else "fr"]


def lights() -> List[Dict[str, float]]:
    """The bulbs of « 2027 », each with its rank (they light up from left to right)."""
    out: List[Dict[str, float]] = []
    for place, digit in enumerate("2027"):
        for row, line in enumerate(DIGITS[digit]):
            for column, on in enumerate(line):
                if on == "1":
                    across = place * 6 + column
                    out.append(
                        {"x": round(LIGHTS_X + across * LIGHTS_STEP, 1), "y": round(LIGHTS_Y + row * LIGHTS_STEP, 1), "rang": across}
                    )
    return out


def stars(count: int = 90) -> List[Dict[str, float]]:
    """The stars of the sky: always the same ones, spread evenly (the sequence of the baubles)."""
    out: List[Dict[str, float]] = []
    for number in range(1, count + 1):
        u, v = (0.5 + number / sapin.PLASTIC) % 1, (0.5 + number / sapin.PLASTIC**2) % 1
        out.append(
            {"x": round(u * VIEW_W, 1), "y": round(8 + v * v * 330, 1), "r": round(0.7 + (number * 37 % 17) / 10, 1), "rang": number % 7}
        )
    return out


def placed(found: Sequence[str]) -> List[Dict[str, object]]:
    """Every head at the foot of the tree, as big as they can be while all fit; the rows behind are drawn first."""
    count = len(found)
    if not count:
        return []
    width, height = FOOT_RIGHT - FOOT_LEFT, FOOT_BOTTOM - FOOT_TOP
    size, rows = max(
        (min(HEAD_MAX, width / math.ceil(count / rows), height / (1 + (rows - 1) * ROW_STEP)), -rows) for rows in range(1, count + 1)
    )
    rows = -rows
    out: List[Dict[str, object]] = []
    for row in range(rows):
        line = found[row * count // rows : (row + 1) * count // rows]
        step = min(size * 1.12, width / len(line))
        room = min(step / 4, (width - step * len(line)) / 2)  # one row out of two is shifted, so that no face hides another
        left = (FOOT_LEFT + FOOT_RIGHT - step * len(line)) / 2 + (room if row % 2 else -room) * (rows > 1)
        top = FOOT_BOTTOM - size - (rows - 1 - row) * size * ROW_STEP
        for rank, head in enumerate(line):
            x = left + rank * step + (step - size) / 2
            out.append({"dessin": head, "x": round(x, 1), "y": round(top, 1), "taille": round(size, 1), "rang": len(out) % 9})
    return out


def scene(db: Session, login: str, trials: bool = False) -> Mapping[str, object]:
    """What the drawing needs. Of a bauble, its place and its colour only: neither the first name nor the wish."""
    hung = sapin.placed(sapin.live(db, trials=trials), login)
    return {
        "etoiles": stars(),
        "lumieres": lights(),
        "boules": [
            {
                "x": round(float(str(one["gauche"])) * sapin.VIEW_W / 100, 1),
                "y": round(float(str(one["haut"])) * sapin.VIEW_H / 100, 1),
                "teinte": one["teinte"],
                "couleur": one["couleur"],
                "mienne": one["mienne"],
            }
            for one in hung
        ],
        "teintes": {key: colour["teinte"] for key, colour in sapin.COLOURS.items()},
        "tetes": placed(heads(db)),
        "horizon": HORIZON,
    }
