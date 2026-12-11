"""« Vrai ou faux : l'IA », the 23rd door of the advent calendar (03/12/2026): ten statements, one at a time, the
explanation after each answer, the score at the end, and the share of the colleagues who were wrong.

General and verifiable statements, nothing about the bank. The first answer of a person to a statement stays. The
answers of the others are only ever read together: a share, once at least FEW of them answered. A tech admin tries it
before the 23rd: trials, never counted, started again as often as they like.

    STATEMENTS   the ten statements: key, whether true, in French and in English the statement and its explanation
    answers      what a person answered, in one query
    answer       keep an answer (the first one)
    restart      a trial starts again
    wrong        for each statement, the share of the others who were wrong, in one query
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Dict, List, Tuple, cast

from sqlalchemy import Integer, func, select
from sqlalchemy import cast as sql_cast
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ia_project_hub import avent
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import AdventAnswer

DAY = 23
FEW = 5  # under five answers, a share would tell who answered what

# fmt: off
STATEMENTS: List[Dict[str, object]] = [
    {"cle": "reponses", "vrai": True,
     "fr": ("À la même question, une IA générative peut donner deux réponses différentes.",
            "Elle choisit chaque morceau de texte parmi plusieurs suites probables, souvent avec une part de hasard : la formulation, et parfois le fond, changent d'une fois à l'autre."),
     "en": ("Asked the same question twice, a generative AI can give two different answers.",
            "It picks each piece of text among several likely continuations, often with some randomness: the wording, and sometimes the substance, change from one time to the next.")},
    {"cle": "mots", "vrai": False,
     "fr": ("Un modèle de langage lit un texte mot entier par mot entier.",
            "Il le découpe en « tokens » : un mot court en fait souvent un seul, un mot long ou rare plusieurs, et la ponctuation compte aussi."),
     "en": ("A language model reads a text one whole word at a time.",
            "It cuts it into “tokens”: a short word is often a single one, a long or rare word several, and punctuation counts too.")},
    {"cle": "age", "vrai": True,
     "fr": ("L'expression « intelligence artificielle » date des années 1950.",
            "Elle apparaît en 1955 dans la proposition du séminaire d'été de Dartmouth, tenu en 1956."),
     "en": ("The phrase “artificial intelligence” dates back to the 1950s.",
            "It appears in 1955 in the proposal for the Dartmouth summer workshop, held in 1956.")},
    {"cle": "assurance", "vrai": False,
     "fr": ("Si une IA répond avec assurance, c'est que sa réponse est juste.",
            "Le ton ne prouve rien : un modèle écrit une phrase fausse aussi bien qu'une vraie. C'est la source qui se vérifie."),
     "en": ("If an AI answers with confidence, its answer is right.",
            "The tone proves nothing: a model writes a false sentence as well as a true one. Check the source.")},
    {"cle": "references", "vrai": True,
     "fr": ("Une IA générative peut citer un livre ou un article qui n'existe pas.",
            "On parle d'hallucination : elle produit un texte vraisemblable, pas forcément vrai. Un titre, un auteur ou une date peuvent être inventés."),
     "en": ("A generative AI can quote a book or an article that does not exist.",
            "This is called a hallucination: it produces a plausible text, not necessarily a true one. A title, an author or a date may be made up.")},
    {"cle": "internet", "vrai": False,
     "fr": ("Pour répondre, un modèle de langage consulte toujours Internet.",
            "Il peut répondre à partir de ce qu'il a appris à l'entraînement. Il ne cherche en ligne que si on lui a donné un outil pour le faire."),
     "en": ("To answer, a language model always looks things up on the Internet.",
            "It can answer from what it learned during training. It only searches online when it has been given a tool to do so.")},
    {"cle": "eliza", "vrai": True,
     "fr": ("Dans les années 1960, un programme conversait déjà par écrit en imitant un psychothérapeute.",
            "ELIZA, présenté en 1966 par Joseph Weizenbaum, au MIT : il reformulait les phrases de son interlocuteur à partir de règles simples."),
     "en": ("In the 1960s, a program could already hold a written conversation, imitating a psychotherapist.",
            "ELIZA, presented in 1966 by Joseph Weizenbaum at MIT: it rephrased what people typed, using simple rules.")},
    {"cle": "echecs", "vrai": False,
     "fr": ("Il a fallu attendre 2016 pour qu'un ordinateur batte en match un champion du monde d'échecs en titre.",
            "Deep Blue a battu Garry Kasparov en mai 1997. En 2016, c'est au jeu de go qu'AlphaGo a battu Lee Sedol."),
     "en": ("It took until 2016 for a computer to beat a reigning world chess champion in a match.",
            "Deep Blue beat Garry Kasparov in May 1997. In 2016, AlphaGo beat Lee Sedol, at the game of Go.")},
    {"cle": "biais", "vrai": True,
     "fr": ("Une IA entraînée sur des données biaisées peut reproduire ces biais.",
            "Elle apprend les régularités de ses données, les bonnes comme les mauvaises. D'où l'importance de savoir d'où elles viennent et de tester les résultats."),
     "en": ("An AI trained on biased data can reproduce those biases.",
            "It learns the patterns of its data, good and bad alike. Hence the need to know where the data comes from and to test the results.")},
    {"cle": "memoire", "vrai": False,
     "fr": ("En général, un modèle de langage modifie ses paramètres à chaque message que vous lui envoyez.",
            "Ses paramètres sont en général figés une fois l'entraînement fini. S'il se souvient du début de l'échange, c'est que ce texte lui est redonné avec votre message."),
     "en": ("A language model usually changes its parameters with every message you send it.",
            "Its parameters are usually frozen once training is over. If it remembers the start of the conversation, it is because that text is given to it again with your message.")},
]
# fmt: on
BY_KEY = {cast(str, found["cle"]): found for found in STATEMENTS}


def shown(today: date, preview: bool = False) -> bool:
    return preview or avent.revealed(DAY, today)


def trying(today: date) -> bool:
    """Before the 23rd, an answer is a trial of the tech admin."""
    return not avent.revealed(DAY, today)


def said(key: str, lang: str) -> Tuple[str, str]:
    """The statement and its explanation."""
    return cast(Tuple[str, str], BY_KEY[key]["en" if lang == "en" else "fr"])


def answers(db: Session, login: str, trial: bool) -> Dict[str, bool]:
    query = select(AdventAnswer.statement, AdventAnswer.said).where(AdventAnswer.login == login, AdventAnswer.trial.is_(trial))
    return {key: bool(value) for key, value in db.execute(query) if value is not None and key in BY_KEY} if login else {}


def answer(db: Session, user: User, key: str, value: str, today: date, now: datetime) -> None:
    if not user.login:
        raise AdminError("Connectez-vous pour répondre.")
    if key not in BY_KEY or value not in ("vrai", "faux"):
        raise AdminError("Répondez par vrai ou par faux.")
    trial = trying(today)
    query = select(AdventAnswer).where(AdventAnswer.login == user.login, AdventAnswer.statement == key, AdventAnswer.trial.is_(trial))
    found = db.scalars(query).first()
    if found is not None:
        if found.said is None:  # a trial started again
            found.said, found.answered_at = value == "vrai", now
            db.flush()
        return  # the first answer stays
    try:
        with db.begin_nested():
            db.add(AdventAnswer(login=user.login, statement=key, said=value == "vrai", trial=trial, answered_at=now))
    except IntegrityError:
        return  # two clicks at the same time: the first one stays


def restart(db: Session, user: User) -> None:
    for found in db.scalars(select(AdventAnswer).where(AdventAnswer.login == user.login, AdventAnswer.trial.is_(True))):
        found.said = None
    db.flush()


def score(given: Dict[str, bool]) -> int:
    return sum(1 for key, value in given.items() if value == BY_KEY[key]["vrai"])


def wrong(db: Session, login: str) -> Dict[str, int]:
    """{statement: percentage of the others who were wrong}, only where at least FEW of them answered."""
    query = (
        select(AdventAnswer.statement, func.count(AdventAnswer.id), func.sum(sql_cast(AdventAnswer.said, Integer)))
        .where(AdventAnswer.trial.is_(False), AdventAnswer.said.is_not(None), AdventAnswer.login != login)
        .group_by(AdventAnswer.statement)
    )
    out: Dict[str, int] = {}
    for key, count, true in db.execute(query):
        if key in BY_KEY and count >= FEW:
            out[key] = round(100 * ((count - int(true)) if BY_KEY[key]["vrai"] else int(true)) / count)
    return out
