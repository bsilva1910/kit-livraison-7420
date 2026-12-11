"""The requirements of a project as the portal shows them: the list surveyed in the repository (site/exigences.json,
written by tools/build.py in the language of its folder) with the changes made here by its PO or a tech admin
(hub_requirement_changes).

    add        a new requirement, under the next number; it can be deleted outright
    edit       a field changed; the others keep the surveyed text (in both languages)
    cancel     a surveyed requirement is never deleted: it stays, struck through, out of the total, with its reason
    restore    back to the surveyed requirement
    validate   the PO validates, in one go, requirements delivered in dev (workshop of 21/10/2026)
    review     the PO sends some back instead, with a reason: « à revoir » until rewritten or validated

Since 21/10/2026 (Bruno, then the workshop of the same day): a requirement is written for a persona or several, a screen
(the function of the lists written before) and sub-screens (their screen column), « I want », « so that » (optional) and
its expected result, a test case: complete enough to be implemented without asking anything. It is translated at once
into the other language by the language model (llm.translate): the page in the other language shows the translation,
said « translated from ... on ... »; without the model, « not translated yet ». Every version saved is kept
(hub_requirement_history), signed by the name the SSO gives. A requirement delivered in a release that went to
production is « in production »: a functional one once the PO validated it, a technical one on its tests (workshop of
21/10/2026); blocking() names the functional ones that keep a release from being asked for production.

export() gives the changes as rows of docs/exigences.md, in French, to carry them over into the repository. A
requirement added here and carried over under the same number (or a number the repository then took) has one line, the
surveyed one, its validation and its history kept (Bruno, 02/11/2026: two lines, and validating it answered « not to be
validated »); edited or deleted from then on, it is a surveyed requirement like the others.

Two series of numbers since 03/11/2026 (Bruno: « comment tu gères les exigences si tu en recrées ici sur mon Mac et que
mon boss a déjà pris ce numéro en dev ? »). EX-nnn: written in the repository. EXPO-nnn: typed on a hub by a PO, kept for
life, even once carried over and proved by tests: the two can no longer take the same number. Edited or cancelled by a
PO, an EX keeps its number and says so by a badge (it is a state: the number is in the tests, the links, the history).
retype() moves what was typed before, once; a number the repository holds stays EX, with its tests and its validation.
Typed under a number the list holds, with another text: the same requirement reworded, always (Bruno, 12/11/2026: no
more settling by hand, « que tout se fasse tout seul »); the text typed stays in its history and in export(). rejoin()
brings back to its EX what the settling by hand had made an EXPO.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from ia_project_hub import exigences, langue
from ia_project_hub import site as site_files
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import RequirementChange, RequirementVersion

# field of the page (exigences.json) -> column of the table
FIELDS = {
    "persona": "persona",
    "fonction": "function",
    "role": "role",
    "veux": "want",
    "pour": "so_that",
    "ecran": "screen",
    "attendu": "expected",
}
REQUIRED = ("persona", "fonction", "veux")
TEXTS = frozenset({"veux", "pour", "attendu"})  # written in the small editor: line breaks and marks kept (03/11/2026)
LONGEST = {"persona": 200, "fonction": 200, "role": 200, "ecran": 300, "veux": 20_000, "pour": 20_000, "attendu": 20_000}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
# What the history says of each version, in French (the English is in langue.EN_TEXTES)
ACTIONS = {
    "ajoutee": "Ajoutée",
    "modifiee": "Modifiée",
    "annulee": "Annulée",
    "retablie": "Rétablie",
    "validee": "Validée",
    "a-revoir": "Renvoyée à revoir",
    "importee": "Importée",
    "renommee": "Renommée",
    "arbitree": "Arbitrée",
    "rattachee": "Rattachée",
}
Requirement = Dict[str, object]
NUMBER = re.compile(r"EX-\d{1,6}|EXPO-\d{1,5}")  # EX: written in the repository; EXPO: typed on a hub
HUB_NAME = "IA Project Hub"  # who signs what the hub does by itself


# A few words that only one of the two languages uses: the language of a requirement written before 21/10/2026
FRENCH_WORDS = frozenset(
    {
        "je",
        "le",
        "la",
        "les",
        "des",
        "une",
        "pour",
        "veux",
        "dans",
        "est",
        "sur",
        "avec",
        "que",
        "qui",
        "du",
        "au",
        "ses",
        "son",
        "sa",
        "mes",
        "et",
        "en",
    }
)
ENGLISH_WORDS = frozenset(
    {"i", "the", "a", "an", "to", "want", "of", "in", "is", "on", "with", "that", "who", "and", "so", "my", "their", "for", "be", "it"}
)


def guess_language(text: str, default: str = langue.FR) -> str:
    """The language a text is written in, by the little words only one of the two uses; default when they tie."""
    words = re.findall(r"[a-zàâçéèêëîïôûùüÿœ']+", text.lower())
    french = sum(1 for w in words if w in FRENCH_WORDS)
    english = sum(1 for w in words if w in ENGLISH_WORDS)
    return langue.EN if english > french else langue.FR if french > english else default


def split_labels(text: str, known: Iterable[str] = ()) -> List[str]:
    """The labels of a field that holds several (personas, sub-screens), joined by « , »: a known label is taken whole
    even when it holds a comma itself (« Tous les utilisateurs métier (GOC, ROC, LOC, Manager) »)."""
    ordered = sorted((k for k in known if k), key=len, reverse=True)
    text, out, at = text.strip(), [], 0
    while at < len(text):
        if text[at] == "," or text[at].isspace():
            at += 1
            continue
        found = next((k for k in ordered if text.startswith(k, at) and text[at + len(k) : at + len(k) + 1] in ("", ",")), "")
        end = at + len(found) if found else text.find(",", at)  # an index, never the rest copied (audit of 02/12/2026)
        end = end if end >= 0 else len(text)
        out.append(text[at:end].strip())
        at = end
    return out


def surveyed(folder: Path) -> Dict[str, List[Requirement]]:
    data = site_files.decoded(folder / "exigences.json", {})
    return {key: [dict(x) for x in value] for key, value in data.items()}  # copies: a reader may set a key of one


def day(when: datetime, lang: str) -> str:
    """The day only, never the hour: « 28/09/2026 », « 28 September 2026 »."""
    if lang == langue.EN:
        return "%d %s %d" % (when.day, MONTHS[when.month - 1], when.year)
    return when.strftime("%d/%m/%Y")


def changes(db: Session, project: str) -> Dict[str, RequirementChange]:
    rows = db.scalars(select(RequirementChange).where(RequirementChange.project == project)).all()
    return {row.number: row for row in rows}


def history(db: Session, project: str) -> Dict[str, List[RequirementVersion]]:
    out: Dict[str, List[RequirementVersion]] = {}
    for row in db.scalars(select(RequirementVersion).where(RequirementVersion.project == project).order_by(RequirementVersion.id)):
        out.setdefault(row.number, []).append(row)
    return out


def read_together(
    db: Session, projects: Sequence[str]
) -> Dict[str, Tuple[Dict[str, RequirementChange], Dict[str, List[RequirementVersion]]]]:
    """The changes and the history of several projects, one statement each (audit of 02/12/2026: My requirements to
    validate asked two per project)."""
    out: Dict[str, Tuple[Dict[str, RequirementChange], Dict[str, List[RequirementVersion]]]] = {key: ({}, {}) for key in projects}
    for row in db.scalars(select(RequirementChange).where(RequirementChange.project.in_(projects))):
        out[row.project][0][row.number] = row
    for version in db.scalars(select(RequirementVersion).where(RequirementVersion.project.in_(projects)).order_by(RequirementVersion.id)):
        out[version.project][1].setdefault(version.number, []).append(version)
    return out


def translation_of(row: RequirementChange) -> Dict[str, str]:
    try:
        found = json.loads(row.translation or "{}")
    except ValueError:
        return {}
    return {str(k): str(v) for k, v in found.items()} if isinstance(found, dict) else {}


def _shown(row: RequirementChange, lang: str) -> Dict[str, Optional[str]]:
    """The fields of a row in the language of the page: as typed, or their translation."""
    typed = {field: getattr(row, column) for field, column in FIELDS.items()}
    if not row.lang or row.lang == lang:
        return typed
    other = translation_of(row)
    return {field: (other.get(field) or value) if value is not None else None for field, value in typed.items()}


def _translation_note(row: RequirementChange, lang: str) -> str:
    if not row.lang or row.lang == lang:
        return ""
    if row.translation and row.translated_at:
        source = "Traduite de l'anglais le %s" if row.lang == langue.EN else "Traduite du français le %s"
        return langue.t(lang, source) % day(row.translated_at, lang)
    return langue.t(lang, "Pas encore traduite")


def _added_here(row: RequirementChange, base: Iterable[Requirement]) -> bool:
    """Added on the portal and not (yet) in the list of the repository."""
    return row.added and all(str(x["numero"]) != row.number for x in base)


def merged(
    base: List[Requirement],
    rows: Mapping[str, RequirementChange],
    lang: str,
    versions: Optional[Mapping[str, List[RequirementVersion]]] = None,
    in_prod: int = 0,
) -> List[Requirement]:
    """The surveyed list with the changes of the portal; an added requirement goes after the last one of its persona
    (and of its screen when there is one). in_prod: the latest delivery of the implementation that went to production
    (a requirement it brought, or an earlier one did, is « in production »)."""
    versions = versions or {}
    out: List[Requirement] = []
    for x in base:
        x = dict(x)
        row = rows.get(str(x["numero"]))
        if row is not None:
            notes = [str(x["note"])] if x.get("note") else []
            if row.added:  # carried over: the surveyed text stands, what was typed here stays in its history
                if (not row.lang or row.lang == lang) and row.want and row.want != x["veux"] and not row.arbitrated_at:
                    notes.append(langue.t(lang, "Saisie sur le portail avec un autre texte : voir l'historique"))
            else:
                edited = False
                for field, value in _shown(row, lang).items():
                    if value is not None:
                        x[field], edited = value, True
                if edited:
                    notes.append(langue.t(lang, "Modifiée le %s par %s") % (day(row.changed_at, lang), langue.t(lang, row.changed_by)))
                    x["modifiee"] = row.changed_at.date().isoformat()
                    x["modifiee_ici"] = True
                    said = _translation_note(row, lang)
                    if said:
                        notes.append(said)
            x["note"] = " ; ".join(notes)
            if row.validated_at and x["etat"] == "a-valider":
                x["etat"] = "validee"
                x["detail"] = langue.t(lang, "validée le %s par %s") % (day(row.validated_at, lang), row.validated_by)
                # the sign-off as the card of the requirement says it (Bruno, 30/10/2026): who, when, why, the proof
                x["validation"] = {
                    "par": row.validated_by or "",
                    "le": row.validated_at,
                    "justification": row.validation_note or "",
                    "justificatif": bool(row.validation_capture),
                }
            elif row.review_reason and x["etat"] == "a-valider":
                x["etat"] = "a-revoir"
                x["detail"] = langue.t(lang, "à revoir depuis le %s, renvoyée par %s : %s") % (
                    day(row.review_at or row.changed_at, lang),
                    row.review_by,
                    row.review_reason,
                )
                x["renvoi"] = {"par": row.review_by or "", "le": row.review_at or row.changed_at, "raison": row.review_reason}
            if row.cancelled_reason:
                x["etat"] = "annulee"
                x["detail"] = langue.t(lang, "annulée le %s par %s : %s") % (
                    day(row.changed_at, lang),
                    langue.t(lang, row.changed_by),
                    row.cancelled_reason,
                )
                x["annulee_ici"] = True
                x["annulation"] = {"par": langue.t(lang, row.changed_by), "le": row.changed_at, "raison": row.cancelled_reason}
        _prod(x, in_prod, lang)
        x["historique"] = _versions(versions.get(str(x["numero"]), []), lang, x.get("livraisons"), in_prod)  # type: ignore[arg-type]
        out.append(x)
    for row in sorted((r for r in rows.values() if _added_here(r, base)), key=lambda r: r.number):
        x = {field: value or "" for field, value in _shown(row, lang).items()}
        mine = versions.get(row.number, [])
        notes = [
            langue.t(lang, "Ajoutée le %s par %s")
            % (day(mine[0].at if mine else row.changed_at, lang), langue.t(lang, mine[0].by if mine else row.changed_by))
        ]
        said = _translation_note(row, lang)
        if said:
            notes.append(said)
        if row.links:
            notes.append(langue.t(lang, "Liée à %s") % row.links)
        # saisie par le PO, elle est fonctionnelle par construction (atelier du 21/10/2026, 00:40:35 : « les éléments
        # techniques ne sont pas rajoutés par le PO ») : elle attend donc sa validation avant la production
        x.update(
            numero=row.number,
            etat="a-faire",
            tests=0,
            ajoutee=True,
            ajoutee_ici=True,
            type="fonctionnelle",
            detail=langue.t(lang, "Aucun test ne la prouve encore"),
            note=" ; ".join(notes),
            createur=langue.t(lang, mine[0].by if mine else row.changed_by),
            creee=(mine[0].at if mine else row.changed_at).date().isoformat(),
            modifiee=row.changed_at.date().isoformat(),
            historique=_versions(mine, lang),
        )
        place = [i for i, y in enumerate(out) if y["persona"] == x["persona"]]
        same = [i for i in place if out[i]["fonction"] == x["fonction"]]
        at = (same or place or [len(out) - 1])[-1] + 1
        out.insert(at, x)
    return out


def _prod(x: Requirement, in_prod: int, lang: str) -> None:
    """In production when a release of the delivery that brought it, or of a later one, went there: a functional
    requirement once its PO validated it, a technical one on its tests (workshop of 21/10/2026)."""
    delivered = x.get("livraison")
    ready = ("validee",) if exigences.type_exigence(x) == "fonctionnelle" else ("a-valider", "validee")
    if in_prod and isinstance(delivered, int) and delivered <= in_prod and x["etat"] in ready:
        x["etat"] = "en-prod"
        x["detail"] = langue.t(lang, "Livrée en production (livraison %d)") % delivered


def blocking(listed: Iterable[Requirement], delivery: int) -> List[str]:
    """The functional requirements a delivery (or an earlier one) brought that the PO has not validated: a release of
    it is not asked for production while there is one (workshop of 21/10/2026). Technical ones pass on their tests."""
    return [
        str(x["numero"])
        for x in listed
        if isinstance(x.get("livraison"), int)
        and int(x["livraison"]) <= delivery  # type: ignore[call-overload]
        and x["etat"] in ("a-valider", "a-revoir")
        and exigences.type_exigence(x) == "fonctionnelle"
    ]


TEXT_ACTIONS = ("ajoutee", "modifiee")  # the versions that change the text; the others (validated...) do not


def _versions(
    rows: Iterable[RequirementVersion], lang: str, deliveries: Optional[List[List[object]]] = None, in_prod: int = 0
) -> List[Dict[str, object]]:
    """The history of a requirement as exigences.historique draws it, the oldest first. Each version of its text says
    where it is (workshop of 21/10/2026: « la version initiale est en prod, la nouvelle en dev »): a delivery carries
    the latest version written before it (deliveries: [number, YYYY-MM-DD] of those that brought the requirement), in
    production once a release of that delivery or a later one went there; the latest version, never delivered, is
    « not delivered yet »."""
    rows = list(rows)
    texts = [i for i, v in enumerate(rows) if v.action in TEXT_ACTIONS]
    carried: Dict[int, List[int]] = {}
    for number, when in deliveries or []:
        before = [i for i in texts if rows[i].at.date().isoformat() <= str(when)]
        if before:
            carried.setdefault(before[-1], []).append(int(number))  # type: ignore[call-overload]
    out: List[Dict[str, object]] = []
    for i, v in enumerate(rows):
        where = ""
        if i in carried:
            where = "En production" if in_prod and min(carried[i]) <= in_prod else "En dev"
        elif texts and i == texts[-1]:
            where = "Pas encore livrée"
        out.append(
            {
                "action": langue.t(lang, ACTIONS.get(v.action, v.action)),
                "quand": v.at.date().isoformat(),
                "par": langue.t(lang, v.by),
                "role": v.role or v.persona or "",
                "veux": v.want or "",
                "pour": v.so_that or "",
                "raison": v.reason or "",
                "ou": langue.t(lang, where) if where else "",
                "ton": {"En production": "success", "En dev": "warning"}.get(where, "neutral"),
            }
        )
    return out


def find(requirements: List[Requirement], number: str) -> Requirement:
    for x in requirements:
        if x["numero"] == number:
            return x
    raise AdminError("Exigence inconnue : %s.", number)


def next_number(base: List[Requirement], rows: Iterable[str], used: Iterable[str] = ()) -> str:
    """The next EXPO number of a project; used: numbers that may no longer be taken (a deleted one keeps its history)."""
    numbers = [int(n[5:]) for n in [str(x["numero"]) for x in base] + list(rows) + list(used) if re.fullmatch(r"EXPO-\d+", n)]
    return "EXPO-%03d" % (max(numbers, default=0) + 1)


def _tidied(text: object) -> str:
    """A formatted field: spaces tidied line by line, at most one blank line in a row, none at both ends. A browser
    sends its line breaks as CRLF."""
    lines = [" ".join(line.split()) for line in re.split(r"\r\n?|\n", str(text or ""))]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip("\n")


def _one_line(text: object) -> str:
    """A field in a row of docs/exigences.md: one line, its line breaks written <br>, read back by exigences._lignes."""
    return re.sub(r"\r\n?|\n", "<br>", str(text or ""))


def cleaned(values: Mapping[str, str]) -> Dict[str, str]:
    """The fields of the form, spaces tidied, the line breaks of the formatted ones kept (TEXTS); the role of the
    sentence is the persona when none is given (the form of 21/10/2026 no longer asks for it)."""
    clean = {field: _tidied(values.get(field, "")) if field in TEXTS else " ".join(str(values.get(field, "")).split()) for field in FIELDS}
    for field, longest in LONGEST.items():
        if len(clean[field]) > longest:
            raise AdminError("Un champ dépasse %d caractères.", longest)
    missing = [field for field in REQUIRED if not clean[field]]
    if missing:
        raise AdminError("Persona, écran et « je veux » sont nécessaires.")
    clean["role"] = clean["role"] or role_of(clean["persona"])
    return clean


def role_of(persona: str) -> str:
    """The role of the sentence when only the persona is given: « En tant qu'administrateur technique », not
    « En tant qu'Administrateur technique » (a sigle keeps its capitals: « GOC et ROC »)."""
    return persona[:1].lower() + persona[1:] if persona[1:2].islower() else persona


OR = {langue.FR: " ou ", langue.EN: " or "}


def roles_of(personas: str, base: List[Requirement], lang: str) -> str:
    """The role of the sentence of a new requirement, from its personas (the form no longer asks for it): for each, the
    role its requirements say most often (« Tous les utilisateurs » -> « utilisateur », never « En tant que tous les
    utilisateurs », recette du 22/10/2026), joined by « ou »; a persona without requirement, by role_of."""
    personas_known = {str(x["persona"]) for x in base}
    out: List[str] = []
    for persona in split_labels(personas, personas_known):
        said = [str(x["role"]) for x in base if x["persona"] == persona and x.get("role") and not x.get("ajoutee_ici")]
        role = max(sorted(set(said)), key=said.count) if said else role_of(persona)
        if role not in out:
            out.append(role)
    return OR.get(lang, OR[langue.FR]).join(out)


def _record(
    db: Session,
    project: str,
    number: str,
    action: str,
    user: User,
    now: datetime,
    fields: Mapping[str, Optional[str]],
    lang: Optional[str],
    reason: str = "",
) -> None:
    db.add(
        RequirementVersion(
            project=project,
            number=number,
            action=action,
            by=user.name,
            at=now,
            lang=lang,
            reason=reason or None,
            **{FIELDS[f]: fields.get(f) for f in FIELDS},
        )
    )


def _translate(row: RequirementChange, translated: Optional[Mapping[str, str]], now: datetime, complete: bool) -> None:
    """translated: the fields in the other language (the labels of the lists at least); complete: the model gave the
    rest, the requirement is « translated on ... » (otherwise « not translated yet »)."""
    row.translation = json.dumps(dict(translated), ensure_ascii=False) if translated else None
    row.translated_at = now if translated and complete else None


def add(
    db: Session,
    project: str,
    base: List[Requirement],
    user: User,
    now: datetime,
    values: Mapping[str, str],
    lang: Optional[str] = None,
    translated: Optional[Mapping[str, str]] = None,
    complete: bool = False,
    links: Sequence[str] = (),
) -> str:
    """links: the existing requirements the PO confirmed as related to it (workshop of 21/10/2026)."""
    clean = cleaned(values)
    number = next_number(base, changes(db, project), history(db, project))
    row = RequirementChange(
        project=project,
        number=number,
        added=True,
        changed_by=user.name,
        changed_at=now,
        lang=lang,
        links=", ".join(links) or None,
        **{FIELDS[f]: v or None for f, v in clean.items()},
    )
    _translate(row, translated, now, complete)
    db.add(row)
    _record(db, project, number, "ajoutee", user, now, clean, lang)
    return number


def changed_fields(
    base: List[Requirement], rows: Mapping[str, RequirementChange], number: str, values: Mapping[str, str]
) -> Dict[str, str]:
    """What a save would change of a requirement (the fields to translate)."""
    clean = cleaned(values)
    row = rows.get(number)
    if row is not None and _added_here(row, base):
        return clean
    surveyed_one = find(base, number)
    return {f: v for f, v in clean.items() if v != str(surveyed_one.get(f) or "")}


def edit(
    db: Session,
    project: str,
    base: List[Requirement],
    number: str,
    user: User,
    now: datetime,
    values: Mapping[str, str],
    lang: Optional[str] = None,
    translated: Optional[Mapping[str, str]] = None,
    complete: bool = False,
) -> None:
    """Only what differs from the surveyed text is kept (base = the list in the language of the form)."""
    clean = cleaned(values)
    rows = changes(db, project)
    row = rows.get(number)
    if row is not None and _added_here(row, base):
        for field, value in clean.items():
            setattr(row, FIELDS[field], value or None)
        row.changed_by, row.changed_at, row.lang = user.name, now, lang
        _translate(row, translated, now, complete)
        _record(db, project, number, "modifiee", user, now, clean, lang)
        return
    surveyed_one = find(base, number)
    if row is None:
        row = RequirementChange(project=project, number=number, added=False, changed_by=user.name, changed_at=now)
        db.add(row)
    row.added = False
    for field, value in clean.items():
        setattr(row, FIELDS[field], value if value != str(surveyed_one.get(field) or "") else None)
    row.changed_by, row.changed_at, row.lang = user.name, now, lang
    row.review_reason = row.review_by = row.review_at = None  # rewritten: no longer « à revoir »
    _translate(row, translated, now, complete)
    _record(db, project, number, "modifiee", user, now, clean, lang)
    _drop_if_empty(db, row)


def remove(db: Session, project: str, base: List[Requirement], number: str, user: User, now: datetime, reason: str) -> bool:
    """An added requirement is deleted (True); a surveyed one is cancelled with its reason (False)."""
    rows = changes(db, project)
    row = rows.get(number)
    if row is not None and _added_here(row, base):
        db.delete(row)
        return True
    surveyed_one = find(base, number)
    if surveyed_one["etat"] == "annulee":
        raise AdminError("%s est déjà annulée.", number)
    reason = " ".join(reason.split())
    if not reason:
        raise AdminError("Une raison est nécessaire pour annuler une exigence.")
    if row is None:
        row = RequirementChange(project=project, number=number, added=False, changed_by=user.name, changed_at=now)
        db.add(row)
    if row.added:  # carried over: what was typed here stays in its history, the surveyed text stands
        row.added = False
        for column in FIELDS.values():
            setattr(row, column, None)
    row.cancelled_reason, row.changed_by, row.changed_at = reason, user.name, now
    _record(db, project, number, "annulee", user, now, surveyed_one, None, reason)  # type: ignore[arg-type]
    return False


def restore(db: Session, project: str, number: str, user: Optional[User] = None, now: Optional[datetime] = None) -> None:
    row = changes(db, project).get(number)
    if row is None or not row.cancelled_reason:
        raise AdminError("%s n'est pas annulée sur le portail.", number)
    row.cancelled_reason = None
    if user is not None:
        _record(db, project, number, "retablie", user, now or datetime.now(), {f: getattr(row, c) for f, c in FIELDS.items()}, row.lang)
    _drop_if_empty(db, row)


def validate(
    db: Session,
    project: str,
    listed: List[Requirement],
    numbers: Iterable[str],
    user: User,
    now: datetime,
    note: str = "",
    capture: str = "",
) -> int:
    """The PO validates the requirements delivered in dev (À valider) they tried (workshop of 21/10/2026: in bulk);
    returns how many. One that is not to be validated is refused. note: why (the justification of the sign-off, Bruno,
    30/10/2026), kept in the history too; capture: the name of the screenshot given as proof (one requirement)."""
    by_number = {str(x["numero"]): x for x in listed}
    wanted = list(dict.fromkeys(n for n in numbers if n))
    if not wanted:
        raise AdminError("Aucune exigence cochée.")
    for number in wanted:
        x = by_number.get(number)
        if x is None:
            raise AdminError("Exigence inconnue : %s.", number)
        if x["etat"] not in ("a-valider", "a-revoir"):
            raise AdminError("%s n'est pas à valider.", number)
    rows = changes(db, project)
    for number in wanted:
        row = _row(db, rows, project, number, user, now)
        row.validated_by, row.validated_at = user.name, now
        row.validation_note = " ".join(note.split()) or None
        row.validation_capture = capture or None
        row.review_reason = row.review_by = row.review_at = None
        _record(
            db,
            project,
            number,
            "validee",
            user,
            now,
            by_number[number],  # type: ignore[arg-type]
            None,
            " ".join(note.split()),
        )
    return len(wanted)


def review(db: Session, project: str, listed: List[Requirement], numbers: Iterable[str], user: User, now: datetime, reason: str) -> int:
    """The PO sends back requirements delivered in dev that do not do what they asked (workshop of 21/10/2026: « retour
    à l'envoyeur, ta spec est à revoir »), with the reason; returns how many. They stay « à revoir », out of
    production, until rewritten or validated."""
    by_number = {str(x["numero"]): x for x in listed}
    wanted = list(dict.fromkeys(n for n in numbers if n))
    reason = " ".join(reason.split())
    if not wanted:
        raise AdminError("Aucune exigence cochée.")
    if not reason:
        raise AdminError("Une raison est nécessaire pour renvoyer une exigence à revoir.")
    for number in wanted:
        x = by_number.get(number)
        if x is None:
            raise AdminError("Exigence inconnue : %s.", number)
        if x["etat"] != "a-valider":
            raise AdminError("%s n'est pas à valider.", number)
    rows = changes(db, project)
    for number in wanted:
        row = _row(db, rows, project, number, user, now)
        row.review_reason, row.review_by, row.review_at = reason, user.name, now
        _record(db, project, number, "a-revoir", user, now, by_number[number], None, reason)  # type: ignore[arg-type]
    return len(wanted)


def _row(db: Session, rows: Dict[str, RequirementChange], project: str, number: str, user: User, now: datetime) -> RequirementChange:
    row = rows.get(number)
    if row is None:
        row = RequirementChange(project=project, number=number, added=False, changed_by=user.name, changed_at=now)
        db.add(row)
        rows[number] = row
    return row


def _drop_if_empty(db: Session, row: RequirementChange) -> None:
    if (
        not row.added
        and not row.cancelled_reason
        and not row.validated_at
        and not row.review_reason
        and all(getattr(row, c) is None for c in FIELDS.values())
    ):
        if row in db.new:
            db.expunge(row)
        else:
            db.delete(row)


def _as_expo(number: str, taken: Iterable[str], base: List[Requirement]) -> str:
    """Its EXPO number: the same digits (EX-270 becomes EXPO-270, on both hubs and easy to find), the next one if taken."""
    taken = set(taken)
    wanted = "EXPO-" + number[3:]
    return wanted if wanted not in taken else next_number(base, taken)


def _origin_as_expo(origin: Optional[str]) -> Optional[str]:
    """Where it came from names it as the other hub does: renamed there too, or a later import would double it."""
    return re.sub(r"#EX-(\d+)$", r"#EXPO-\1", origin) if origin else origin


def retype(db: Session, lists: Mapping[str, List[Requirement]], now: datetime) -> Dict[str, int]:
    """The requirements typed on this hub before the two series, once: absent from the list of the repository, they
    become EXPO with their history, what links to them and where they came from; nothing is deleted. Those the list
    holds stay EX, whatever their text. Returns how many by project."""
    done: Dict[str, int] = {}
    for row in db.scalars(select(RequirementChange).where(RequirementChange.added.is_(True))).all():
        base = lists.get(row.project, [])
        if not re.fullmatch(r"EX-\d+", row.number) or any(str(x["numero"]) == row.number for x in base):
            continue
        rows, versions = changes(db, row.project), history(db, row.project)
        old, new = row.number, _as_expo(row.number, list(rows) + list(versions) + [str(x["numero"]) for x in base], base)
        row.number, row.origin = new, _origin_as_expo(row.origin)
        for version in versions.get(old, []):
            version.number = new
        for other in rows.values():
            if other.links:
                other.links = ", ".join(new if n == old else n for n in split_labels(other.links))
        db.add(
            RequirementVersion(
                project=row.project,
                number=new,
                action="renommee",
                by=HUB_NAME,
                at=now,
                lang=row.lang,
                reason="%s -> %s" % (old, new),
                **{c: getattr(row, c) for c in FIELDS.values()},
            )
        )
        db.flush()
        done[row.project] = done.get(row.project, 0) + 1
    return done


def _spaces(text: object) -> str:
    """The words of a text: its formatting alone does not make it another text."""
    return " ".join(exigences.texte_seul(text).split()).casefold()


def _reworded(row: RequirementChange, lists: Mapping[str, List[Requirement]]) -> bool:
    """Its text differs from the list under its number, in every language it is said in (a text typed in English is
    compared with the English of the list, and its translation with the French)."""
    for lang, base in lists.items():
        x = next((y for y in base if str(y["numero"]) == row.number), None)
        shown = _shown(row, lang)
        if (
            x is not None
            and _spaces(shown["veux"]) == _spaces(x["veux"])
            and (not shown["pour"] or _spaces(shown["pour"]) == _spaces(x["pour"]))
        ):
            return False
    return True


REJOINED = re.compile(r"Autre exigence : devenue (EXPO-\d+)$")  # what settle() wrote, until 12/11/2026


def rejoin(
    db: Session, lists: Mapping[str, List[Requirement]], now: datetime, told: Optional[Mapping[str, Mapping[str, str]]] = None
) -> Dict[str, List[str]]:
    """The EXPO made out of a reworded requirement by « Autre exigence » (Tech admin > Synchronisation, until 12/11/2026)
    go back to the requirement of the list they came from (Bruno, 12/11/2026: GovCo EX-258 to EX-267, implemented and
    proved by their tests, waited as EXPO « à faire » on the bank's hub). What was typed comes back under the EX number,
    same requirement, with its history and what links to it; the state is again the one of the list (its tests, its
    validation). The EXPO row stays as a mark (rejoined_to), carried by the export: the other hub rejoins it too, and a
    later import of an older file does not bring it back. told: {project: {EXPO: EX}} said by another hub (an import).
    Run at every start and after an import; returns the « EXPO -> EX » rejoined, by project."""
    done: Dict[str, List[str]] = {}
    for project, base in lists.items():
        listed = {str(x["numero"]) for x in base}
        rows, versions = changes(db, project), history(db, project)
        pairs: Dict[str, str] = dict((told or {}).get(project, {}))
        for number, mine in versions.items():
            for version in mine:
                found = REJOINED.search(version.reason or "") if version.action == "arbitree" else None
                if found:
                    pairs.setdefault(found.group(1), number)
        for old, new in sorted(pairs.items()):
            row = rows.get(old)
            if new not in listed or row is None or not row.added or row.rejoined_to:
                continue
            target = rows.get(new)
            if target is None:
                target = RequirementChange(project=project, number=new, added=False, changed_by=row.changed_by, changed_at=row.changed_at)
                db.add(target)
                rows[new] = target
            target.added = True
            for column in tuple(FIELDS.values()) + ("lang", "translation", "translated_at"):
                setattr(target, column, getattr(row, column))
            target.links = target.links or row.links
            target.origin = target.origin or (re.sub(r"#EXPO-(\d+)$", "#" + new, row.origin) if row.origin else None)
            target.synced_hash = None
            target.arbitrated_by, target.arbitrated_at = target.arbitrated_by or HUB_NAME, target.arbitrated_at or now
            for version in versions.get(old, []):
                version.number = new
            for other in rows.values():
                if other.links and old in split_labels(other.links):
                    other.links = ", ".join(new if n == old else n for n in split_labels(other.links))
            db.add(
                RequirementVersion(
                    project=project, number=new, action="rattachee", by=HUB_NAME, at=now, lang=target.lang, reason="%s -> %s" % (old, new)
                )
            )
            row.added, row.rejoined_to, row.synced_hash = False, new, None
            for column in tuple(FIELDS.values()) + ("lang", "translation", "translated_at", "links"):
                setattr(row, column, None)
            db.flush()
            done.setdefault(project, []).append("%s -> %s" % (old, new))
    return done


def _in_french(row: RequirementChange) -> Dict[str, Optional[str]]:
    """The fields of a row in French: as typed, or their French translation (export, 21/10/2026)."""
    return _shown(row, langue.FR)


def export(name: str, base: List[Requirement], rows: Mapping[str, RequirementChange], today: datetime) -> str:
    """The changes of the portal as rows of docs/exigences.md (| N° | Rôle | Je veux | Pour | Écran | Origine | Suivi |),
    in French (base = the French list; a requirement typed in English goes with its French translation), to carry over
    into the repository."""
    by_number = {str(x["numero"]): x for x in base}

    def cells(x: Mapping[str, object], origin: str, follow: str) -> str:
        return "| %s |" % " | ".join(
            _one_line(v).replace("|", "/") for v in (x["numero"], x["role"], x["veux"], x["pour"], x["ecran"] or "-", origin, follow)
        )

    def expected(x: Mapping[str, object]) -> str:
        return "\nRésultat attendu : %s" % _one_line(x["attendu"]) if x.get("attendu") else ""

    added, edited, cancelled, validated, sent_back, typed = [], [], [], [], [], []
    for number in sorted(rows):
        row = rows[number]
        when = day(row.changed_at, langue.FR)
        in_list = by_number.get(number)
        if row.added and in_list is not None and row.want and _reworded(row, {langue.FR: base}):
            # what the business wrote, as typed: to check that the code does what it asked
            typed.append(
                "| %s | %s | %s | saisie le %s par %s%s |"
                % (
                    number,
                    _one_line(row.want).replace("|", "/"),
                    _one_line(row.so_that).replace("|", "/"),
                    when,
                    row.changed_by,
                    " ; même exigence selon %s" % row.arbitrated_by if row.arbitrated_by else "",
                )
            )
        if _added_here(row, base):
            x: Dict[str, object] = {field: value or "" for field, value in _in_french(row).items()}
            x["numero"] = number
            origin = "ajoutée le %s par %s" % (when, row.changed_by) + (" ; liée à %s" % row.links if row.links else "")
            added.append("%s / %s\n%s%s" % (x["persona"], x["fonction"], cells(x, origin, ""), expected(x)))
            continue
        surveyed_one = by_number.get(number)
        if surveyed_one is None:
            continue  # no longer in the list of the repository
        x = dict(surveyed_one)
        for field, value in _in_french(row).items():
            if value is not None and not row.added:
                x[field] = value
        if not row.added and any(getattr(row, c) is not None for c in FIELDS.values()):
            edited.append(
                "%s / %s\n%s%s" % (x["persona"], x["fonction"], cells(x, "modifiée le %s par %s" % (when, row.changed_by), ""), expected(x))
            )
        if row.cancelled_reason:
            cancelled.append(cells(x, "", "annulée le %s par %s : %s" % (when, row.changed_by, row.cancelled_reason)))
        elif row.validated_at:
            validated.append(cells(x, "", "validée le %s par %s" % (day(row.validated_at, langue.FR), row.validated_by)))
        elif row.review_reason:
            sent_back.append(
                cells(
                    x,
                    "",
                    "à revoir depuis le %s, renvoyée par %s : %s"
                    % (day(row.review_at or row.changed_at, langue.FR), row.review_by, row.review_reason),
                )
            )
    parts = [
        "# Exigences de %s : modifications faites sur IA Project Hub" % name,
        "",
        "Relevé le %s. Chaque ligne se reporte dans docs/exigences.md du dépôt, sous son persona et sa fonction "
        "(Origine et Suivi à compléter avec ce que la ligne porte déjà)." % day(today, langue.FR),
    ]
    for title, lines in (
        ("Ajoutées", added),
        ("Modifiées", edited),
        ("Annulées", cancelled),
        ("Validées", validated),
        ("À revoir", sent_back),
    ):
        if lines:
            parts += ["", "## %s" % title, ""] + lines
    if typed:
        parts += [
            "",
            "## Saisies sur le portail avec un autre texte que la liste",
            "",
            "À comparer avec la liste et le code, pas à reporter.",
            "",
            "| N° | je veux | pour | Saisie |",
            "|---|---|---|---|",
        ] + typed
    if not (added or edited or cancelled or validated or sent_back or typed):
        parts += ["", "Aucune modification."]
    return "\n".join(parts) + "\n"
