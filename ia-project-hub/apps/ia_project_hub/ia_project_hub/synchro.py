"""The requirements changed on one hub carried to another (Tech admin > Synchronisation, 26/10/2026, Bruno: « mon chef a
saisi des requirements sur le hub de dev pour GovCo, j'ai besoin de les migrer sur l'instance de prod, de manière
sécurisée »). The two servers never talk to each other: a file goes from one to the other, in the hands of a tech admin.

    export    the changes of the projects ticked (hub_requirement_changes, with their history), in a JSON file signed
              with HUB_SYNC_KEY (HMAC-SHA256), the same key on both servers. Downloaded by a tech admin.
    plan      the file dropped on the other hub: refused if the signature does not match (changed on the way, or another
              key), if it comes from this very server, if it is older than MAX_DAYS, or if it is not what export wrote.
              Then, for each change, what an import would do:
                  new         an EXPO typed over there and absent from the list here; it keeps its number when it is
                              free here, otherwise it takes the next one (its links follow)
                  edit        a change of a requirement of the list here (text, cancelled, validated, à revoir) not made
                              here; typed over there and carried over since counts too: its validation follows it
                  update      brought by an earlier import and untouched here since: the newer version replaces it
                  conflict    changed here too: shown side by side, unticked; ticked, the version of the file wins
                  same        already here as it is: nothing to do
                  unknown     a project, or a surveyed requirement, this hub does not know: left out
    apply     the changes ticked on the preview, signature checked again: written as they were over there (who and
              when), their history carried over (a version already here is not copied twice), then a version
              « Importée » signed by the tech admin. The origin (« <source>#EX-091 ») and the fingerprint of what came
              are kept on the row: a second import of the same file changes nothing.

A requirement deleted outright over there (one added on the portal) is not deleted here: an import never deletes.
The file carries the justification and the screenshot of each sign-off too (03/11/2026, Bruno, GovCo validated on the dev
hub: « j'aimerais bien que ça soit nickel sur l'instance de prod »), and whether a reworded one was settled. Both hubs run
the same version, so both have renamed what was typed before the EXPO series (retype_once); an older file is refused.
An EXPO gone back to its EX (modifications.rejoin, 12/11/2026) travels as a mark: the preview says « Rattachement », the
import does it here too, and an EXPO the mark names is never brought back.
Every export and import is written in hub_requirement_syncs (who, when, from where, which file, what was applied).
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from ia_project_hub import modifications
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import RequirementChange, RequirementSync, RequirementVersion, Setting
from ia_project_hub.settings import Settings

FORMAT = "ia-project-hub/exigences"
VERSION = 2  # 2 (03/11/2026): numbers EX and EXPO, the justification and screenshot of each sign-off
MIN_KEY = 32
MAX_BYTES = 50 * 1024 * 1024  # the screenshots given as proof travel with the requirements
MAX_DAYS = 7  # an older file is exported again: it would bring back what has been changed since
NUMBER = modifications.NUMBER
PROOF_NAME = re.compile(r"[\w-]{1,60}\.(?:png|jpg|webp|gif)")
RETYPED = "exigences_expo"  # hub_settings: the requirements typed before the EXPO series are renamed, once
PROJECT = re.compile(r"[\w-]{1,40}")
# The columns of a change carried over, besides its number; their content makes its fingerprint
CONTENT = (
    "added",
    "persona",
    "function",
    "role",
    "want",
    "so_that",
    "screen",
    "cancelled_reason",
    "expected",
    "lang",
    "translation",
    "translated_at",
    "validated_by",
    "validated_at",
    "review_reason",
    "review_by",
    "review_at",
    "links",
)
SIGNED = ("changed_by", "changed_at")
# Carried too, outside the fingerprint: the fingerprints kept by earlier imports stay right
EXTRA = ("validation_note", "validation_capture", "arbitrated_by", "arbitrated_at", "rejoined_to")
DATES = {"translated_at", "validated_at", "review_at", "changed_at", "at", "arbitrated_at"}
HISTORY = ("action", "by", "at", "persona", "function", "role", "want", "so_that", "screen", "expected", "lang", "reason")
# What the preview says of each change, in French (the English is in langue.EN_TEXTES)
KINDS = {
    "new": "Nouvelle",
    "edit": "Modification",
    "update": "Mise à jour",
    "conflict": "Conflit",
    "same": "Déjà à jour",
    "unknown": "Inconnue ici",
    "rejoined": "Rattachement",
}
TONES = {
    "new": "success",
    "edit": "info",
    "update": "info",
    "conflict": "danger",
    "same": "neutral",
    "unknown": "neutral",
    "rejoined": "info",
}
DIRECTIONS = {"export": "Export", "import": "Import", "renommage": "Renommage", "rattachement": "Rattachement"}
TICKED = ("new", "edit", "update", "rejoined")  # ticked by default; a conflict waits for the tech admin
Row = Dict[str, object]


def ready(settings: Settings) -> bool:
    return len(settings.sync_key) >= MIN_KEY


def proofs_dir(settings: Settings, project: str) -> Path:
    """Where the screenshots given as proof of a validation are kept."""
    return Path(settings.data_dir) / "justificatifs" / project


def source_of(settings: Settings) -> str:
    """This server as another hub names it: « DEV https://hub-dev... »."""
    return "%s %s" % (settings.env.upper(), settings.app_base_url)


def _signature(settings: Settings, content: str) -> str:
    return hmac.new(settings.sync_key.encode(), content.encode("utf-8"), hashlib.sha256).hexdigest()


def _stamp(value: object) -> object:
    return value.isoformat(timespec="seconds") if isinstance(value, datetime) else value


def _row(row: RequirementChange) -> Row:
    out: Row = {"number": row.number, "origin": row.origin}
    out.update({c: _stamp(getattr(row, c)) for c in CONTENT + SIGNED + EXTRA})
    return out


def fingerprint(row: Mapping[str, object]) -> str:
    """What a change says, its number and who wrote it aside: the same in both hubs once carried over."""
    content = {c: _stamp(row.get(c)) for c in CONTENT if c != "links"}
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _here(row: RequirementChange) -> str:
    return fingerprint({c: getattr(row, c) for c in CONTENT})


def export(db: Session, settings: Settings, projects: Sequence[str], user: User, now: datetime) -> bytes:
    """The signed file of the changes of these projects; the export is kept in the audit."""
    if not ready(settings):
        raise AdminError("La clé HUB_SYNC_KEY n'est pas réglée sur ce serveur.")
    if not projects:
        raise AdminError("Aucun projet coché.")
    content: Dict[str, object] = {
        "format": FORMAT,
        "version": VERSION,
        "source": source_of(settings),
        "exported_at": _stamp(now),
        "exported_by": user.name,
        "proofs": {key: _proofs(db, settings, key) for key in projects},
        "projects": {
            key: {
                "changes": [_row(r) for r in modifications.changes(db, key).values()],
                "history": [
                    {c: _stamp(getattr(v, c)) for c in ("number",) + HISTORY}
                    for v in db.scalars(select(RequirementVersion).where(RequirementVersion.project == key).order_by(RequirementVersion.id))
                ],
            }
            for key in projects
        },
    }
    text = json.dumps(content, ensure_ascii=False, sort_keys=True)
    data = json.dumps({"content": text, "signature": _signature(settings, text)}, ensure_ascii=False).encode("utf-8")
    counts = ", ".join("%s=%d" % (k, len(v["changes"])) for k, v in content["projects"].items())  # type: ignore[attr-defined]
    _audit(db, "export", content, user, now, hashlib.sha256(data).hexdigest(), counts)
    return data


def _proofs(db: Session, settings: Settings, project: str) -> Dict[str, str]:
    """The screenshots of its sign-offs, in base64, by name; one no longer on the disk is left out."""
    out: Dict[str, str] = {}
    for row in modifications.changes(db, project).values():
        path = proofs_dir(settings, project) / (row.validation_capture or "")
        if row.validation_capture and PROOF_NAME.fullmatch(row.validation_capture) and path.is_file():
            out[row.validation_capture] = base64.b64encode(path.read_bytes()).decode("ascii")
    return out


@dataclass
class Bundle:
    """A file checked: who exported it, from where, when, and its changes by project."""

    source: str
    exported_at: datetime
    exported_by: str
    projects: Dict[str, Dict[str, List[Row]]]
    sha256: str
    raw: str
    proofs: Dict[str, Dict[str, str]] = field(default_factory=dict)


def read(settings: Settings, data: bytes, now: datetime) -> Bundle:
    """The file dropped, checked before anything is read in it."""
    if not ready(settings):
        raise AdminError("La clé HUB_SYNC_KEY n'est pas réglée sur ce serveur.")
    if len(data) > MAX_BYTES:
        raise AdminError("Fichier trop gros pour un export d'exigences.")
    try:
        outer = json.loads(data.decode("utf-8"))
        text, signature = outer["content"], outer["signature"]
        if not isinstance(text, str) or not isinstance(signature, str):
            raise ValueError
    except ValueError, KeyError, TypeError, UnicodeDecodeError:
        raise AdminError("Ce fichier n'est pas un export d'exigences du hub.") from None
    if not hmac.compare_digest(signature, _signature(settings, text)):
        raise AdminError("Signature refusée : fichier modifié, ou clé HUB_SYNC_KEY différente sur les deux serveurs.")
    try:
        content = json.loads(text)
        if content.get("format") != FORMAT:
            raise ValueError
        if content.get("version") != VERSION:
            raise AdminError("Export d'une autre version du hub : livrez la même version sur les deux serveurs, puis exportez de nouveau.")
        source = str(content["source"])[:300]
        exported_at = datetime.fromisoformat(str(content["exported_at"]))
        projects = {
            str(k): {
                "changes": [_checked(r, CONTENT + SIGNED + EXTRA, ("changed_by", "changed_at")) for r in v["changes"]],
                "history": [_checked(h, HISTORY, ("action", "by", "at")) for h in v["history"]],
            }
            for k, v in dict(content["projects"]).items()
            if PROJECT.fullmatch(str(k))
        }
        proofs = {
            str(k): {str(n): str(d) for n, d in dict(v).items() if PROOF_NAME.fullmatch(str(n))}
            for k, v in dict(content["proofs"]).items()
            if PROJECT.fullmatch(str(k))
        }
    except ValueError, KeyError, TypeError, AttributeError:
        raise AdminError("Ce fichier n'est pas un export d'exigences du hub.") from None
    if source == source_of(settings):
        raise AdminError("Ce fichier vient de ce serveur : importez-le sur l'autre.")
    if now - exported_at > timedelta(days=MAX_DAYS):
        raise AdminError("Export du %s, trop ancien : exportez de nouveau (%d jours au plus).", exported_at.date().isoformat(), MAX_DAYS)
    return Bundle(
        source,
        exported_at,
        str(content.get("exported_by", ""))[:200],
        projects,
        hashlib.sha256(data).hexdigest(),
        data.decode("utf-8"),
        proofs,
    )


def _checked(item: object, columns: Iterable[str], needed: Iterable[str]) -> Row:
    """A row of the file, as the table takes it: a number, text or nothing, dates read; needed: never empty."""
    if not isinstance(item, dict) or not NUMBER.fullmatch(str(item.get("number", ""))):
        raise ValueError
    out: Row = {"number": str(item["number"]), "origin": str(item["origin"])[:300] if isinstance(item.get("origin"), str) else None}
    for column in columns:
        value = item.get(column)
        if column == "added":
            out[column] = bool(value)
        elif value is None:
            out[column] = None
        elif column in DATES:
            out[column] = datetime.fromisoformat(str(value))
        elif isinstance(value, str):
            out[column] = value
        else:
            raise ValueError
    if any(not out[column] for column in needed):
        raise ValueError
    return out


@dataclass
class Item:
    """A change of the file and what an import would do with it."""

    project: str
    number: str  # its number in the file
    kind: str
    row: Row
    target: str = ""  # its number here (another one when the number is taken)
    here: Optional[RequirementChange] = None
    origin: str = ""

    @property
    def key(self) -> str:
        return "%s|%s" % (self.project, self.number)

    @property
    def ticked(self) -> bool:
        return self.kind in TICKED


@dataclass
class Plan:
    bundle: Bundle
    items: List[Item] = field(default_factory=list)
    unknown_projects: List[str] = field(default_factory=list)
    surveyed: Mapping[str, List[modifications.Requirement]] = field(default_factory=dict)

    def count(self, kind: str) -> int:
        return sum(1 for x in self.items if x.kind == kind)


def plan(db: Session, bundle: Bundle, surveyed: Mapping[str, List[modifications.Requirement]], projects: Mapping[str, str]) -> Plan:
    """What an import of the file would do here, change by change (surveyed: the list of each project here)."""
    out = Plan(bundle, surveyed=surveyed)
    for project, part in bundle.projects.items():
        if project not in projects:
            out.unknown_projects.append(project)
            continue
        rows = modifications.changes(db, project)
        by_origin = {r.origin: r for r in rows.values() if r.origin}
        base = surveyed.get(project, [])
        numbers = {str(x["numero"]) for x in base}
        taken: Set[str] = numbers | set(rows) | set(modifications.history(db, project))
        renumbered: Dict[str, str] = {}
        # an EXPO gone back to its EX (modifications.rejoin), over there or here: never brought back as an EXPO
        gone = {str(r["number"]): str(r["rejoined_to"]) for r in part["changes"] if r.get("rejoined_to")}
        gone.update({n: str(r.rejoined_to) for n, r in rows.items() if r.rejoined_to})
        for row in sorted(part["changes"], key=lambda r: (not r["added"], str(r["number"]))):
            number = str(row["number"])
            origin = str(row["origin"] or "%s#%s" % (bundle.source, number))
            mark = row.get("rejoined_to")
            if mark or number in gone:
                here, target = rows.get(number), str(mark or gone[number])
                kind = "unknown" if target not in numbers else "rejoined" if mark and (here is None or here.rejoined_to != mark) else "same"
                out.items.append(Item(project, number, kind, row, target, here, origin))
                continue
            if number in numbers:  # the list here holds it: the same requirement, its validation goes to it
                here, target = rows.get(number), number
            elif row["added"] and number.startswith("EXPO-"):
                here = by_origin.get(origin)
                target = here.number if here is not None else number
                if here is None and target in taken:
                    target = modifications.next_number([], taken)
                taken.add(target)
                renumbered[number] = target
            else:
                out.items.append(Item(project, number, "unknown", row, number, None, origin))
                continue
            kind = _kind(row, here, number not in numbers)
            out.items.append(Item(project, number, kind, row, target, here, origin))
        for x in out.items:
            if x.project == project and x.row.get("links"):
                x.row = dict(x.row, links=", ".join(renumbered.get(n, n) for n in modifications.split_labels(str(x.row["links"]))))
    return out


def _kind(row: Row, here: Optional[RequirementChange], new: bool) -> str:
    if here is None:
        return "new" if new else "edit"
    if _here(here) == fingerprint(row):
        # already imported without what the file now carries (a justification, a screenshot, a settled rewording)
        return "update" if any(row.get(c) and not getattr(here, c) for c in EXTRA) else "same"
    if here.synced_hash and here.synced_hash == _here(here):
        return "update"  # brought by an earlier import, untouched here since
    return "conflict"


def apply(db: Session, settings: Settings, found: Plan, chosen: Iterable[str], user: User, now: datetime) -> Dict[str, int]:
    """Writes the changes ticked (keys project|number), and the screenshots of their sign-offs; returns how many of each
    kind."""
    wanted = set(chosen)
    done: Dict[str, int] = {}
    told: Dict[str, Dict[str, str]] = {}
    for x in found.items:
        if x.key not in wanted or x.kind in ("same", "unknown"):
            continue
        if x.kind == "rejoined":  # the mark only; rejoin() below moves what this hub holds under the EXPO
            told.setdefault(x.project, {})[x.number] = x.target
            if x.here is None:
                db.add(
                    RequirementChange(
                        project=x.project,
                        number=x.number,
                        added=False,
                        rejoined_to=x.target,
                        changed_by=x.row["changed_by"],
                        changed_at=x.row["changed_at"],
                    )
                )
            done[x.kind] = done.get(x.kind, 0) + 1
            continue
        row = x.here
        if row is None:
            row = RequirementChange(project=x.project, number=x.target)
            db.add(row)
        for column in CONTENT + SIGNED + EXTRA:
            setattr(row, column, x.row.get(column))
        row.origin, row.synced_hash = x.origin, fingerprint(x.row)
        _keep_proof(settings, found.bundle, x)
        _history(db, found.bundle, x, user, now)
        done[x.kind] = done.get(x.kind, 0) + 1
    if not done:
        raise AdminError("Aucune exigence cochée.")
    db.flush()
    modifications.rejoin(db, {k: v for k, v in found.surveyed.items() if k in told}, now, told)
    detail = ", ".join("%s=%d" % (kind, n) for kind, n in sorted(done.items()))
    _audit(
        db,
        "import",
        {
            "source": found.bundle.source,
            "exported_at": found.bundle.exported_at,
            "exported_by": found.bundle.exported_by,
            "projects": found.bundle.projects,
        },
        user,
        now,
        found.bundle.sha256,
        detail,
    )
    return done


def _keep_proof(settings: Settings, bundle: Bundle, x: Item) -> None:
    name = str(x.row.get("validation_capture") or "")
    data = bundle.proofs.get(x.project, {}).get(name)
    if not data:
        return
    try:
        content = base64.b64decode(data, validate=True)
    except ValueError, binascii.Error:
        raise AdminError("Ce fichier n'est pas un export d'exigences du hub.") from None
    folder = proofs_dir(settings, x.project)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(content)


def rejoin(db: Session, settings: Settings, lists: Mapping[str, List[modifications.Requirement]], now: datetime) -> Dict[str, List[str]]:
    """The EXPO made out of a reworded requirement by the settling by hand, back to their EX on this hub (at every
    start, 12/11/2026); said in the journal when there were any."""
    done = modifications.rejoin(db, lists, now)
    if done:
        db.add(
            RequirementSync(
                direction="rattachement",
                source=source_of(settings),
                exported_at=now,
                exported_by=modifications.HUB_NAME,
                by=modifications.HUB_NAME,
                at=now,
                projects=", ".join(done)[:300],
                sha256="",
                detail=", ".join("%s=%d" % (k, len(v)) for k, v in sorted(done.items())),
            )
        )
    return done


def retype_once(db: Session, settings: Settings, lists: Mapping[str, List[modifications.Requirement]], now: datetime) -> Dict[str, int]:
    """What was typed on this hub before the EXPO series renamed, the first time a version with it starts; said in the
    journal. Once only: from then on what is typed is an EXPO. Nothing without the list of the repository."""
    if not lists or db.get(Setting, RETYPED) is not None:
        return {}
    done = modifications.retype(db, lists, now)
    db.add(Setting(key=RETYPED, value=now.date().isoformat(), changed_by=modifications.HUB_NAME, changed_at=now))
    if done:
        db.add(
            RequirementSync(
                direction="renommage",
                source=source_of(settings),
                exported_at=now,
                exported_by=modifications.HUB_NAME,
                by=modifications.HUB_NAME,
                at=now,
                projects=", ".join(done)[:300],
                sha256="",
                detail=", ".join("%s=%d" % (k, n) for k, n in sorted(done.items())),
            )
        )
    return done


def _history(db: Session, bundle: Bundle, x: Item, user: User, now: datetime) -> None:
    """The versions of the file not already here, under the number here, then « Importée » by the tech admin."""
    already: Set[Tuple[str, str, str]] = {
        (v.action, v.by, _stamp(v.at))  # type: ignore[misc]
        for v in db.scalars(
            select(RequirementVersion).where(RequirementVersion.project == x.project, RequirementVersion.number == x.target)
        )
    }
    for h in bundle.projects[x.project]["history"]:
        if (
            h["number"] == x.number
            and h["action"] != "renommee"  # each hub says its own renaming
            and (h["action"], h["by"], _stamp(h["at"])) not in already
        ):
            db.add(RequirementVersion(project=x.project, number=x.target, **{c: h.get(c) for c in HISTORY}))
    said = "Depuis %s, export du %s par %s" % (bundle.source, modifications.day(bundle.exported_at, "fr"), bundle.exported_by)
    if x.target != x.number:
        said += " (%s là-bas)" % x.number
    db.add(
        RequirementVersion(
            project=x.project,
            number=x.target,
            action="importee",
            by=user.name,
            at=now,
            reason=said,
            lang=x.row.get("lang"),
            **{c: x.row.get(c) for c in modifications.FIELDS.values()},
        )
    )


def _audit(db: Session, direction: str, content: Mapping[str, object], user: User, now: datetime, sha256: str, detail: str) -> None:
    exported_at = content["exported_at"]
    db.add(
        RequirementSync(
            direction=direction,
            source=str(content["source"]),
            exported_at=exported_at if isinstance(exported_at, datetime) else datetime.fromisoformat(str(exported_at)),
            exported_by=str(content["exported_by"]),
            by=user.name,
            at=now,
            projects=", ".join(content["projects"])[:300],  # type: ignore[arg-type]
            sha256=sha256,
            detail=detail,
        )
    )


def detail(text: str, said: Callable[[str], str]) -> str:
    """The detail of a line of the journal, « new=2, edit=1 » (an import) or « govco=3 » (an export: changes by project),
    said in words: « Nouvelle 2, Modification 1 »."""
    pairs = (part.split("=", 1) for part in text.split(", ") if "=" in part)
    return ", ".join("%s %s" % (said(KINDS[k]) if k in KINDS else k, n) for k, n in pairs)


def journal(db: Session, limit: int = 20) -> List[RequirementSync]:
    return list(db.scalars(select(RequirementSync).order_by(RequirementSync.id.desc()).limit(limit)))
