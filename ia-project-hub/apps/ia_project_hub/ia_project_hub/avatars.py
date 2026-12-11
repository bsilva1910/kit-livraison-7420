"""The Christmas character, the 9th door of the advent calendar (Bruno, 03/12/2026: « le quiz personnage, et ça crée une
tête d'avatar qui remplace les initiales du badge »).

Six questions on the way one works, one of eight characters. « Adopter cette tête »: its head takes the place of the
initials in the account badge of the hub, of the CTO Office Portal and of the calendar (its accessible name does not
change). Back to the initials, or the quiz again, from the account menu. At the end, how the team is spread over the
eight, without a name. One row per person, never deleted; the answers themselves are not kept.

From the 9th for everybody; before, the tech admin alone tries it (?apercu=1): a trial row, seen by nobody else and not
counted on the 9th. Never online.

    HEADS         the eight characters, their names and what they say, in French and in English
    QUESTIONS     the six questions; each answer gives 2 points to one character and 1 to another
    character_of  the character six answers lead to
    answer, adopt, initials   take the quiz, wear its head, take it off
    mine          the row of a person, in one query
    spread        how many people by character, without a name, in one query
    participants  the heads of the people who took the quiz (the greeting card of the 24th)
    svg_de        the drawing of the head a person wears, for the other applications (the channel of the hub)
    svg           the drawing of a head, from site/assets/tetes.svg, the one file that holds the eight of them
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ia_project_hub import avent, langue
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import AdventCharacter
from ia_project_hub.site import SITE

DAY = 9  # its door: Wednesday 9 December 2026
SHEET = "assets/tetes.svg"  # under site/

Said = Tuple[str, str]  # in French, in English

# key: its name in the result (« Vous êtes ... »), its short name, its tagline
HEADS: Dict[str, Tuple[Said, Said, Said]] = {
    "lutin": (
        ("le lutin", "the elf"),
        ("Lutin", "Elf"),
        (
            "Trois idées avant le café, cinq prototypes avant midi. Personne ne sait comment ça tient, mais ça tient.",
            "Three ideas before coffee, five prototypes before noon. Nobody knows how it holds together, but it does.",
        ),
    ),
    "renne": (
        ("le renne", "the reindeer"),
        ("Renne", "Reindeer"),
        (
            "Vous tirez le traîneau, par tous les temps, et vous arrivez avant le rendez-vous. Pensez à souffler.",
            "You pull the sleigh, whatever the weather, and get there before the meeting. Remember to breathe.",
        ),
    ),
    "grincheux": (
        ("le grincheux", "the grump"),
        ("Grincheux", "Grump"),
        (
            "Vous l'aviez dit. Le pire, c'est que vous aviez raison. L'équipe râle, mais vous relit toujours en premier.",
            "You said so. The worst part is that you were right. The team moans, yet always asks you first.",
        ),
    ),
    "bonhomme": (
        ("le bonhomme de neige", "the snowman"),
        ("Bonhomme de neige", "Snowman"),
        (
            "Tout brûle, vous restez frais. Votre calme est contagieux ; votre bureau, lui, est un peu loin du radiateur.",
            "Everything is on fire, you stay cool. Your calm is contagious; your desk is rather far from the heater.",
        ),
    ),
    "mere-noel": (
        ("la Mère Noël", "Mrs Claus"),
        ("Mère Noël", "Mrs Claus"),
        (
            "Sans vous, pas de tournée : vous avez la liste, le plan B et les gants de rechange de tout le monde.",
            "Without you there is no round: you have the list, the plan B and everybody's spare gloves.",
        ),
    ),
    "pain-epices": (
        ("le pain d'épices", "the gingerbread"),
        ("Pain d'épices", "Gingerbread"),
        (
            "Vous mettez du sucre dans les réunions et des gens autour de la table. On vous croquerait.",
            "You bring sugar to meetings and people to the table. Good enough to eat.",
        ),
    ),
    "casse-noisette": (
        ("le casse-noisette", "the nutcracker"),
        ("Casse-noisette", "Nutcracker"),
        (
            "Droit, précis, mâchoire serrée : plus le problème est dur, plus vous aimez l'entendre craquer.",
            "Upright, precise, jaw set: the harder the problem, the more you like to hear it crack.",
        ),
    ),
    "pingouin": (
        ("le pingouin", "the penguin"),
        ("Pingouin", "Penguin"),
        (
            "Toujours en bande, toujours en glissade. Vous faites avancer le groupe sans jamais avoir l'air de courir.",
            "Always in a group, always sliding. You move everybody forward without ever seeming to run.",
        ),
    ),
}

# the question, then its answers: what is said, the character that takes 2 points, the one that takes 1
QUESTIONS: List[Tuple[Said, List[Tuple[Said, str, str]]]] = [
    (
        ("Lundi, 9 heures. Votre premier geste ?", "Monday, 9 am. What do you do first?"),
        [
            (
                ("Rouvrir mes 43 onglets de vendredi. Ils m'attendaient.", "Reopen my 43 tabs from Friday. They were waiting for me."),
                "lutin",
                "pingouin",
            ),
            (("Faire le tour des bureaux avec des croissants.", "Go round the desks with croissants."), "pain-epices", "mere-noel"),
            (
                ("Relire le planning de la semaine. Il est déjà en couleurs.", "Read the plan of the week. It is already colour-coded."),
                "mere-noel",
                "casse-noisette",
            ),
            (("Soupirer. Longuement.", "Sigh. At length."), "grincheux", "bonhomme"),
        ],
    ),
    (
        (
            "Une réunion d'une heure « juste pour se synchroniser » apparaît dans votre agenda.",
            "A one-hour meeting “just to sync” appears in your calendar.",
        ),
        [
            (
                ("Je demande l'ordre du jour. Et le compte rendu, d'avance.", "I ask for the agenda. And the minutes, in advance."),
                "casse-noisette",
                "grincheux",
            ),
            (("Je refuse. Motif : « non ».", "I decline. Reason: “no”."), "grincheux", "renne"),
            (("J'y vais au galop : en dix minutes, c'est plié.", "I gallop in: ten minutes and it is done."), "renne", "lutin"),
            (("J'y vais si les copains y vont.", "I go if my friends go."), "pingouin", "pain-epices"),
        ],
    ),
    (
        ("La production tombe un vendredi à 17 h 58.", "Production goes down on a Friday at 5:58 pm."),
        [
            (("Je respire. Il fait frais, tout va bien.", "I breathe. It is nice and cool, all is well."), "bonhomme", "pingouin"),
            (
                (
                    "Je prends les rênes : qui lit les logs, qui prévient, qui commande les pizzas.",
                    "I take the reins: who reads the logs, who tells people, who orders pizza.",
                ),
                "renne",
                "mere-noel",
            ),
            (("Je l'avais dit. J'ai même gardé le mail.", "I said so. I even kept the email."), "grincheux", "casse-noisette"),
            (("J'ai déjà trois correctifs, dont un qui marche.", "I already have three fixes, one of which works."), "lutin", "renne"),
        ],
    ),
    (
        ("Où est rangé le document dont tout le monde a besoin ?", "Where is the document everybody needs?"),
        [
            (
                (
                    "Dossier, sous-dossier, sous-sous-dossier. La nomenclature est affichée.",
                    "Folder, subfolder, sub-subfolder. The naming rules are on the wall.",
                ),
                "casse-noisette",
                "mere-noel",
            ),
            (("C'est « final_v3_vraiment_final_2 ».", "It is “final_v3_really_final_2”."), "lutin", "pain-epices"),
            (
                ("Quelque part dans la conversation. On va le retrouver ensemble !", "Somewhere in the chat. We will find it together!"),
                "pingouin",
                "pain-epices",
            ),
            (("Je l'ai laissé fondre. Personne ne l'a réclamé.", "I let it melt. Nobody asked for it."), "bonhomme", "grincheux"),
        ],
    ),
    (
        ("L'IA vous répond, très sûre d'elle.", "The AI answers you, very sure of itself."),
        [
            (("Je vérifie chaque mot, avec une règle.", "I check every word, with a ruler."), "casse-noisette", "grincheux"),
            (("Je lui dis merci. On ne sait jamais.", "I say thank you. You never know."), "pain-epices", "bonhomme"),
            (
                ("Je la fais recommencer trois fois, pour son bien.", "I make it start again three times, for its own good."),
                "mere-noel",
                "casse-noisette",
            ),
            (("Je fonce. On corrigera dans la descente.", "Full speed. We will fix it on the way down."), "renne", "pingouin"),
        ],
    ),
    (
        ("Le pot de fin d'année.", "The end-of-year drinks."),
        [
            (
                ("J'ai fait la liste, les courses et le plan de table.", "I made the list, did the shopping and drew the seating plan."),
                "mere-noel",
                "lutin",
            ),
            (("Je glisse jusqu'au buffet et je n'en bouge plus.", "I slide over to the buffet and stay there."), "pingouin", "bonhomme"),
            (
                (
                    "J'arrive en premier, je pars en dernier, je connais tous les prénoms.",
                    "First in, last out, and I know everybody's first name.",
                ),
                "pain-epices",
                "renne",
            ),
            (("Je reste près de la fenêtre. Ouverte.", "I stay by the window. The open one."), "bonhomme", "lutin"),
        ],
    ),
]


def said_in(lang: str, text: Said) -> str:
    return text[1] if lang == langue.EN else text[0]


def shown(today: date, preview: bool = False) -> bool:
    return preview or avent.revealed(DAY, today)


def trying(today: date) -> bool:
    """Before the 9th, a quiz is a trial of the tech admin."""
    return not avent.revealed(DAY, today)


def character_of(answers: Sequence[int]) -> str:
    """The character with the most points; equal, the one the earliest answer leads to: the same answers always give
    the same character."""
    if len(answers) != len(QUESTIONS) or any(not 0 <= a < len(q[1]) for a, q in zip(answers, QUESTIONS, strict=False)):
        raise AdminError("Répondez aux six questions.")
    points: Counter[str] = Counter()
    for chosen, (_, choices) in zip(answers, QUESTIONS, strict=True):
        _, first, second = choices[chosen]
        points[first] += 2
        points[second] += 1
    return max(points, key=lambda key: points[key])  # the first one met among equals


def mine(db: Session, login: str, trial: bool) -> Optional[AdventCharacter]:
    if not login:
        return None
    return db.scalars(select(AdventCharacter).where(AdventCharacter.login == login, AdventCharacter.trial.is_(trial))).first()


def answer(db: Session, user: User, answers: Sequence[int], now: datetime, trial: bool) -> AdventCharacter:
    """The quiz, taken or taken again; the head worn stays until another one is adopted."""
    if not user.login:
        raise AdminError("Connectez-vous pour faire le quiz.")
    character = character_of(answers)
    found = mine(db, user.login, trial)
    if found is None:
        found = AdventCharacter(login=user.login, trial=trial, head="", answered_at=now)
        db.add(found)
    found.name, found.character, found.answered_at = user.name or user.login, character, now
    db.flush()
    return found


def adopt(db: Session, user: User, now: datetime, trial: bool) -> AdventCharacter:
    found = mine(db, user.login, trial)
    if found is None:
        raise AdminError("Répondez d'abord au quiz.")
    found.head, found.adopted_at = found.character, now
    return found


def initials(db: Session, user: User, trial: bool) -> None:
    found = mine(db, user.login, trial)
    if found is not None:
        found.head = ""


def spread(db: Session, trial: bool) -> Dict[str, int]:
    """character -> people, without a name, the eight of them even at 0, the most numerous first."""
    query = select(AdventCharacter.character, func.count()).where(AdventCharacter.trial.is_(trial))
    found = {key: int(count) for key, count in db.execute(query.group_by(AdventCharacter.character))}
    return dict(sorted(((key, found.get(key, 0)) for key in HEADS), key=lambda item: -item[1]))


def participants(db: Session, trial: bool = False) -> List[Dict[str, str]]:
    """The people who took the quiz, the oldest first, in one query: login, name, head (the one they wear, else the
    character the quiz gave), worn ("1" when it is in their badge). The drawing: site address /avatars/<head>.svg."""
    query = select(AdventCharacter).where(AdventCharacter.trial.is_(trial)).order_by(AdventCharacter.id)
    return [
        {"login": found.login, "name": found.name, "head": found.head or found.character, "worn": "1" if found.head else ""}
        for found in db.scalars(query)
        if (found.head or found.character) in HEADS
    ]


@lru_cache(maxsize=4)
def _drawings(sheet: Path) -> Dict[str, str]:
    text = sheet.read_text(encoding="utf-8")
    return {key: body for key, body in re.findall(r'<symbol id="([a-z-]+)" viewBox="0 0 64 64">(.*?)</symbol>', text, re.S)}


def drawing(site: Path, key: str) -> str:
    """The inside of a head (64 by 64), without its <svg>; empty for a head that is not one of the eight."""
    return _drawings(site / SHEET).get(key, "") if key in HEADS else ""


def svg(site: Path, key: str) -> str:
    """A head as a file of its own; empty for a head that is not one of the eight."""
    body = drawing(site, key)
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">%s</svg>' % body if body else ""


def svg_de(db: Session, login: str, site: Path = SITE) -> str:
    """The head a person wears, the whole SVG; empty while they keep their initials (a trial is never given)."""
    found = mine(db, login, False)
    return svg(site, found.head) if found is not None else ""
