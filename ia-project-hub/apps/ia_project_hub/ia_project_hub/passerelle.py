"""The gateway of the language model of the bank, watched by the hub (07/12/2026).

Bruno: « on ne sait pas quels modèles sont disponibles, ni s'ils répondent ». The gateway is OpenAI-compatible: /models
gives what it offers. Every machine.EVERY seconds (the task `watching` of the application, after the details of the
applications are read), the hub reads it:

    /models, timed                    one sample (model ""), and the catalogue: a model arrived, withdrawn or come back
    one call of one token to each     each model an application says it uses in its /health/details (bnp-shared 0.38.0,
    model the applications use        « models »), and the model of the hub itself; at the same time, PROBE_SECONDS at
                                      most each. An embedding model or a reranker gets no call (cto-office only knows a
                                      conversation): its presence in /models alone counts.

A used model is down after two readings in a row that failed (absent from /models, or a call that failed), and back at
the first reading that succeeds: one bad reading is not an alarm. The gateway itself is down after /models failed twice
in a row (key "*"). incidents_of opens an incident `modele` for each, closed by « IA Hub » when it comes back.

Nothing of an error is kept but a short reason (absent, lent, refus, erreur): neither its text nor an address. The
readings are kept KEPT_DAYS days, the catalogue and its journal for ever.
"""

from __future__ import annotations

import asyncio
import functools
import json
import logging
import re
import statistics
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.orm import Session

from ia_project_hub import incidents, llm, machine, vitrine
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import Incident, LlmEvent, LlmModel, LlmSample

LOG = logging.getLogger("ia_project_hub.passerelle")

# The card of a model, filled by the tech admin: its kind, and what it is good for (French; the English in langue.EN_TEXTES)
KINDS = ("conversation", "embedding", "rerank", "ocr")
USES = ("conversation", "resume", "extraction", "classification", "raisonnement", "code", "ocr", "embedding", "rerank", "traduction")
USE_LABELS = {
    "conversation": "Conversation",
    "resume": "Résumé",
    "extraction": "Extraction",
    "classification": "Classification",
    "raisonnement": "Raisonnement",
    "code": "Code",
    "ocr": "OCR",
    "embedding": "Embedding",
    "rerank": "Reranking",
    "traduction": "Traduction",
}
MODALITIES = ("texte", "vision", "audio", "ocr", "embedding")
MODALITY_LABELS = {"texte": "Texte", "vision": "Vision", "audio": "Audio", "ocr": "OCR", "embedding": "Embedding"}
SILENT_KINDS = ("embedding", "rerank")
SILENT_NAMES = ("bge-", "e5-", "embedding", "reranker")  # recognised by their name while their card says nothing
NAME_MAX = 200
KEY_MAX = 120  # hub_incidents.key
LIST = ""  # the model of the samples of /models
ALL = "*"  # Reading.down and the key of the incident: the whole gateway
PROBE_SECONDS: float = llm.PROBE_TIMEOUT
# A model is slow above this: the time measured is a token asked for, then a call of one token through the gateway, far
# longer than the /health/info of an application (vitrine.SLOW_MS)
MODEL_SLOW_MS = 5000
# A probe failing with these is a programming error on the side of the hub (a cto-office without ModelManager.set_model,
# say), not the model: never counted, else every used model would be down on the public page
OURS = (AttributeError, TypeError, ImportError)
KEPT_DAYS = 30
ABSENT, SLOW, REFUSED, ERROR = "absent", "lent", "refus", "erreur"
OUR_ERROR = "ours"  # never written: the sample of a probe that failed on our side is not kept
REFUSAL = re.compile(r"\b(?:401|403)\b|forbidden|unauthori[sz]ed", re.IGNORECASE)
SIZE = re.compile(r"(?:^|[-_])(\d+(?:\.\d+)?)b(?=$|[-_])", re.IGNORECASE)
CLOSED_BY = "IA Hub"
GATEWAY_NAME = "Passerelle IA"

# (the list /models, the call of one model): the gateway of the bank through cto-office, or the one a test imitates
Gateway = Tuple[Callable[[], Awaitable[List[str]]], Callable[[str], Awaitable[None]]]
DEFAULT: Gateway = (llm.available_models, llm.probe)


@dataclass
class Reading:
    """What one reading saw: whether /models answered and what it listed, and the used models confirmed down (two
    readings in a row) with their reason; ALL when /models itself failed twice in a row. unjudged: the models (and ALL)
    this reading could not judge, the call having failed on the side of the hub: their incidents stay as they are."""

    at: datetime
    listed_ok: bool
    models: List[str] = field(default_factory=list)
    down: Dict[str, str] = field(default_factory=dict)
    unjudged: Set[str] = field(default_factory=set)


def _name(value: object) -> str:
    return str(value or "").strip()[:NAME_MAX]


def size_of(name: str) -> Optional[float]:
    """The size of a model in billions of parameters, read in its name (gemma-4-31b-ITG: 31.0); None when it does not say."""
    found = SIZE.findall(name)
    return float(found[-1]) if found else None


# The reference of the models (07/12/2026, Baptiste Cuchet: « pré-remplir les fiches depuis les données publiques »): what
# their vendors and Artificial Analysis say of each model the gateway offers, read on the web on the date it gives
# (modeles_reference.json, next to this module). A card the tech admin has not filled shows it, marked « proposé »; what he
# saves always wins. A model is found by its name, or its name without the suffix of the gateway (-ITG).
REFERENCE_FILE = Path(__file__).with_name("modeles_reference.json")
SUFFIX = "-itg"


@functools.lru_cache(maxsize=1)
def _references() -> Tuple[str, Dict[str, Dict[str, Any]]]:
    """(the date it was checked, each name in lower case -> its entry), read once; an unreadable file is an empty one."""
    try:
        found = json.loads(REFERENCE_FILE.read_text(encoding="utf-8"))
    except OSError, ValueError:
        LOG.warning("Reference of the models unreadable: %s", REFERENCE_FILE.name)
        return "", {}
    by_name: Dict[str, Dict[str, Any]] = {}
    for entry in found.get("models", []) if isinstance(found, dict) else []:
        if isinstance(entry, dict) and entry.get("identified"):
            for name in entry.get("names", []):
                by_name[str(name).lower()] = entry
    return str(found.get("checked") or ""), by_name


def reference(name: str) -> Optional[Dict[str, Any]]:
    """What the reference says of this model, or None: by its name, then by its name without -ITG."""
    low = name.lower()
    entries = _references()[1]
    found = entries.get(low)
    if found is None and low.endswith(SUFFIX):
        found = entries.get(low[: -len(SUFFIX)])
    return found


def checked() -> str:
    """The day the reference was read on the web (YYYY-MM-DD), "" without reference."""
    return _references()[0]


def silent(name: str, kind: str) -> bool:
    """Whether a model gets no call: an embedding model or a reranker, by its card, otherwise by its name."""
    kind = kind or str((reference(name) or {}).get("kind") or "")
    if kind:
        return kind in SILENT_KINDS
    low = name.lower()
    return any(part in low for part in SILENT_NAMES)


def used(reports: Mapping[str, Mapping[str, object]]) -> Dict[str, List[str]]:
    """Each model the applications use -> the keys of the applications that use it, from the « models » of their details
    (names stripped and cut at NAME_MAX; a report without models says nothing)."""
    found: Dict[str, set] = {}
    for key, report in list(reports.items()):  # a copy: the details are read in another thread
        models = report.get("models")
        for item in models if isinstance(models, list) else []:
            name = _name(item.get("name")) if isinstance(item, dict) else ""
            if name:
                found.setdefault(name, set()).add(key)
    return {name: sorted(keys) for name, keys in sorted(found.items())}


def _reason(exc: BaseException) -> str:
    """refus for a refused access (401, 403), erreur otherwise. The text of the error is read, never kept."""
    if isinstance(exc, asyncio.TimeoutError):
        return ERROR
    if isinstance(exc, OURS):
        return OUR_ERROR + ":" + type(exc).__name__
    return REFUSED if REFUSAL.search(type(exc).__name__) or REFUSAL.search(str(exc)) else ERROR


async def _timed(call: Awaitable[object]) -> Tuple[bool, int, str]:
    """(ok, milliseconds, reason) of one call to the gateway, PROBE_SECONDS at most."""
    start = time.monotonic()
    try:
        await asyncio.wait_for(call, PROBE_SECONDS)
    except Exception as exc:  # noqa: BLE001 - whatever the gateway does, the reading goes on
        return False, int((time.monotonic() - start) * 1000), _reason(exc)
    ms = int((time.monotonic() - start) * 1000)
    return True, ms, SLOW if ms > MODEL_SLOW_MS else ""


@dataclass(frozen=True)
class Known:
    """A model of hub_llm_models as read before the calls: its card's kind, and whether it was withdrawn."""

    kind: str
    gone: bool


def _catalogue(db: Session, known: Mapping[str, Known], listed: Sequence[str], now: datetime) -> None:
    """The models of /models against hub_llm_models: arrived, withdrawn, come back, journalled; a fixed number of statements."""
    present = set(listed)
    new = [name for name in listed if name not in known]
    back = [name for name in listed if name in known and known[name].gone]
    gone = sorted(name for name, row in known.items() if not row.gone and name not in present)
    if new:
        db.execute(insert(LlmModel), [{"name": n, "first_seen": now, "last_seen": now, "uses": "[]"} for n in new])
    if back:
        db.execute(update(LlmModel).where(LlmModel.name.in_(back)).values(gone_at=None))
    if gone:
        db.execute(update(LlmModel).where(LlmModel.name.in_(gone)).values(gone_at=now))
    seen = [name for name in listed if name in known]
    if seen:
        db.execute(update(LlmModel).where(LlmModel.name.in_(seen)).values(last_seen=now))
    events = [(n, "arrive") for n in new] + [(n, "retire") for n in gone] + [(n, "revient") for n in back]
    if events:
        db.execute(insert(LlmEvent), [{"model": n, "what": what, "at": now} for n, what in events])


def _last_samples(db: Session) -> Dict[str, LlmSample]:
    """The last sample of each model (and of /models), in one statement."""
    last = select(func.max(LlmSample.id).label("id")).group_by(LlmSample.model).subquery()
    return {s.model: s for s in db.scalars(select(LlmSample).join(last, LlmSample.id == last.c.id))}


def _before(db: Session) -> Tuple[Dict[str, bool], Dict[str, Known]]:
    """What the reading needs from the base before calling the gateway, as plain data: whether the last sample of each
    model succeeded, and the models known. The transaction is ended: nothing is held while the gateway is called."""
    try:
        last = {model: sample.ok for model, sample in _last_samples(db).items()}
        known = {row.name: Known(row.kind, row.gone_at is not None) for row in db.scalars(select(LlmModel))}
    finally:
        db.commit()
    return last, known


def _write(
    db: Session, known: Mapping[str, Known], listed: Optional[Sequence[str]], samples: List[Dict[str, object]], now: datetime
) -> None:
    """The reading written in one short transaction: the catalogue (when /models answered), the samples, old ones removed."""
    try:
        if listed is not None:
            _catalogue(db, known, listed, now)
        db.execute(insert(LlmSample), samples)
        db.execute(delete(LlmSample).where(LlmSample.taken_at < now - timedelta(days=KEPT_DAYS)))
        db.commit()
    except BaseException:
        db.rollback()
        raise


async def read(db: Session, used: Mapping[str, List[str]], now: datetime, gateway: Gateway, previous: Optional[Reading] = None) -> Reading:
    """One reading of the gateway, written: samples, catalogue and its journal, old samples removed. The used models are
    called at the same time; a model absent from /models is not called and fails as « absent ». When /models fails,
    neither the catalogue nor the models are touched: only the gateway is judged, and the models down in the previous
    reading stay down (nothing new is known of them). The calls are made with no transaction open (the base is read
    before, written after, each time in a thread): a card saved meanwhile never waits on them."""
    listing, probing = gateway
    now = now.replace(microsecond=0)
    before, known = await asyncio.to_thread(_before, db)
    found: List[object] = []

    async def listed() -> None:
        found.extend(await listing())

    ok, ms, reason = await _timed(listed())
    if reason.startswith(OUR_ERROR):  # the hub failed, not the gateway: nothing written, nothing judged
        LOG.warning("Gateway not read: the list failed on the side of the hub (%s)", reason.partition(":")[2])
        reading = Reading(now, False, unjudged={ALL, *used})
        if previous is not None:
            reading.down.update(previous.down)
        return reading
    names = list(dict.fromkeys(n for n in (_name(llm.model_name(m)) for m in found) if n))
    if ok and not names:  # an empty list serves nothing: as if /models had failed (nothing withdrawn on its word)
        ok, reason = False, ERROR
    samples: List[Dict[str, object]] = [{"taken_at": now, "model": LIST, "ok": ok, "ms": ms if ok else None, "reason": reason}]
    reading = Reading(now, ok)
    if not ok:
        if before.get(LIST) is False:
            reading.down[ALL] = reason
        elif previous is not None:
            reading.down.update((name, why) for name, why in previous.down.items() if name != ALL)
    else:
        reading.models = names
        present = set(names)
        results: Dict[str, Tuple[bool, Optional[int], str]] = {}
        to_call = []
        for name in used:
            if name not in present:
                results[name] = (False, None, ABSENT)
            elif silent(name, known[name].kind if name in known else ""):
                results[name] = (True, None, "")
            else:
                to_call.append(name)
        ours = ""
        for name, result in zip(to_call, await asyncio.gather(*(_timed(probing(n)) for n in to_call)), strict=True):
            if result[2].startswith(OUR_ERROR):
                ours = ours or result[2].partition(":")[2]
                reading.unjudged.add(name)
                if previous is not None and name in previous.down:
                    reading.down[name] = previous.down[name]  # nothing new is known of it
                continue  # not the model: no sample, no judgement
            results[name] = (result[0], result[1] if result[0] else None, result[2])
        if ours:
            LOG.warning("Models of the gateway not judged: the probe failed on the side of the hub (%s)", ours)
        for name, (fine, took, why) in results.items():
            samples.append({"taken_at": now, "model": name, "ok": fine, "ms": took, "reason": why})
            if not fine and before.get(name) is False:
                reading.down[name] = why
    await asyncio.to_thread(_write, db, known, reading.models if ok else None, samples, now)
    return reading


def key_of(name: str) -> str:
    """The key of the incident of a model (or of the whole gateway, ALL) in hub_incidents."""
    return ("modele:" + name)[:KEY_MAX]


def incidents_of(db: Session, reading: Reading, used: Mapping[str, List[str]], now: datetime) -> None:
    """An incident « modele » opened for each model confirmed down (and for the whole gateway), closed by IA Hub for each
    that is back. While /models does not answer, the incidents of the models stay as they are: nothing is known of them."""
    now = now.replace(microsecond=0)
    wanted: Dict[str, Tuple[str, str]] = {}  # key -> (name, applications)
    for name in reading.down:
        apps: Iterable[str] = sorted({k for keys in used.values() for k in keys}) if name == ALL else used.get(name, [])
        wanted[key_of(name)] = (GATEWAY_NAME if name == ALL else name, ", ".join(apps))
    unjudged = {key_of(name) for name in reading.unjudged}

    def judged(key: str) -> bool:
        if key in unjudged:
            return False
        return key.startswith("modele:") if reading.listed_ok else key == key_of(ALL)

    opened = {i.key: i for i in db.scalars(select(Incident).where(Incident.kind == "modele", Incident.ended_at.is_(None)))}
    for key, incident in opened.items():
        if key in wanted:
            incident.seen_at = now
        elif judged(key):
            incident.ended_at, incident.seen_at, incident.closed_by = now, now, CLOSED_BY
            if incident.state in ("propose",) + incidents.OPEN:  # what the tech admin decided stays (07/12/2026)
                incident.state, incident.resolution_code = "resolu", "revenu_seul"
                incident.resolved_at, incident.resolved_by = now, CLOSED_BY
    for key, (name, apps) in wanted.items():
        if key not in opened:
            db.add(
                Incident(
                    key=key,
                    name=name,
                    env="prod",
                    kind="modele",
                    cause="injoignable",
                    detail=apps,
                    started_at=now,
                    seen_at=now,
                    actions="[]",
                    told="[]",
                    note="",
                    origin="passerelle",
                    category="modele_ia",
                    state="nouveau",
                    impact=2,
                    urgency=1,
                    priority=incidents.priority(2, 1),
                    opened_by="passerelle",
                    opened_by_name=GATEWAY_NAME,
                    title=name[:200],
                )
            )
    db.commit()


# The weather of the models (07/12/2026, Bruno: « la dispo actuelle du modèle doit intégrer la page météo ») ----------------


def down_by_app(reading: Optional[Reading], using: Mapping[str, List[str]]) -> Dict[str, Tuple[str, ...]]:
    """Application key -> the models it uses that the reading confirms down; every model it uses when the whole gateway is
    down. Nothing when the gateway is not read (None): nothing is known, it is not a breakdown."""
    if reading is None or not reading.down:
        return {}
    out: Dict[str, List[str]] = {}
    for name, keys in using.items():
        if name in reading.down or ALL in reading.down:
            for key in keys:
                out.setdefault(key, []).append(name)
    return {key: tuple(sorted(names)) for key, names in out.items()}


def _state(sample: Optional[LlmSample], down: bool) -> str:
    """The weather of one model in the last reading: down when confirmed, a small cloud when slow or failed once (one bad
    reading is not an alarm), unknown when the reading did not reach it."""
    if down:
        return vitrine.DOWN
    if sample is None:
        return vitrine.UNKNOWN
    if not sample.ok or (sample.ms is not None and sample.ms > MODEL_SLOW_MS):
        return vitrine.LIGHT
    return vitrine.AVAILABLE


def weather_of(
    db: Session,
    reading: Optional[Reading],
    using: Mapping[str, List[str]],
    now: datetime,
    lived: Optional[Sequence[vitrine.Lived]] = None,
    names: Optional[Mapping[str, str]] = None,
) -> Dict[str, object]:
    """The section « Modèles IA » of the weather page: the gateway itself, each model the applications use (its state, the
    time it took, since when it is down, the names of the applications), and how many other models the gateway offers:
    one line each (Bruno, 07/12/2026: « la partie IA prend beaucoup de place sur la météo pour peu d'info »); an incident
    of a model shows in the last days of the applications that use it. Never a reason nor the text of an error: the page
    is open to everybody. Two statements at most whatever the number of models (the samples of the last reading; the
    incidents unless given)."""
    if lived is None:
        lived = incidents.lived_since(db, now - timedelta(days=vitrine.DAYS), technical_only=True)
    samples: Dict[str, LlmSample] = {}
    if reading is not None:
        for row in db.scalars(select(LlmSample).where(LlmSample.taken_at == reading.at).order_by(LlmSample.id)):
            samples[row.model] = row  # the last of the same second wins
    down = dict(reading.down) if reading is not None else {}
    opened = {x.key: x.started_at for x in lived if x.ended_at is None}

    def since(name: str) -> Optional[datetime]:
        return opened.get(key_of(name)) or opened.get(key_of(ALL)) or (reading.at if reading is not None else None)

    listing = samples.get(LIST)
    gateway: Dict[str, object]
    if reading is None:
        gateway = {"etat": vitrine.UNKNOWN, "ms": None, "depuis": None}
    else:
        state = _state(listing, ALL in down)
        gateway = {
            "etat": state,
            "ms": listing.ms if listing is not None and listing.ok else None,
            "depuis": since(ALL) if state == vitrine.DOWN else None,
        }
    models: List[vitrine.App] = []
    for name, keys in sorted(using.items()):
        sample = samples.get(name)  # none when the gateway is not read
        state = vitrine.UNKNOWN if reading is None else _state(sample, name in down or ALL in down)
        models.append(
            {
                "cle": name,
                "nom": name,
                "meteo": {
                    "etat": state,
                    "ms": sample.ms if sample is not None and sample.ok else None,
                    "depuis": since(name) if state == vitrine.DOWN else None,
                },
                "applis": [(names or {}).get(key, key) for key in keys],
            }
        )
    others = len(set(reading.models) - set(using)) if reading is not None else 0
    return {"passerelle": gateway, "modeles": models, "autres": others}


def counts_of(weather: Mapping[str, object]) -> Dict[str, int]:
    """How many used models are in each state, for the sky of the weather page (vitrine.sky_of)."""
    out = {vitrine.AVAILABLE: 0, vitrine.LIGHT: 0, vitrine.DISTURBED: 0, vitrine.DOWN: 0, vitrine.UNKNOWN: 0}
    found = weather.get("modeles")
    for model in found if isinstance(found, list) else []:
        out[str(model["meteo"]["etat"])] += 1
    return out


# The page « Modèles IA » (07/12/2026, Bruno: « la page sert à voir ce qui est disponible et à choisir un modèle selon le
# cas d'usage ») ---------------------------------------------------------------------------------------------------------

PATH = "/passerelle"
CONTEXT_MAX = 100_000_000  # tokens: more is a typo
SIZE_MAX = 100_000  # billions of parameters: more is a typo
CUTOFF = re.compile(r"(?:19|20)\d\d-(?:0[1-9]|1[0-2])")
NOTE_MAX = 1000
JOURNAL = 30  # the last events shown
CURVE_DAYS = 7


def _listed(said: Optional[str], allowed: Sequence[str]) -> List[str]:
    """The keys of a JSON list that are allowed, in their order; a broken JSON says nothing."""
    try:
        found = json.loads(said or "[]")
    except ValueError:
        return []
    return [key for key in allowed if isinstance(found, list) and key in found]


def uses_of(row: LlmModel) -> List[str]:
    """The uses of the card of a model, in the order of USES."""
    return _listed(row.uses, USES)


def modalities_of(row: LlmModel) -> List[str]:
    """The modalities of the card of a model, in the order of MODALITIES."""
    return _listed(row.modalities, MODALITIES)


def card_of(row: LlmModel, lang: str = "fr") -> Dict[str, Any]:
    """The card of a model as the page shows it: what the tech admin saved, otherwise what the reference proposes
    (proposes: the keys that come from it, source: its first address), otherwise the size read in the name. The
    reference is never written in the base: a card saved empty shows it again."""
    ref = reference(row.name) or {}
    card: Dict[str, Any] = {
        "type": row.kind,
        "usages": uses_of(row),
        "contexte": row.context,
        "taille": row.size,
        "note": row.score,
        "cutoff": row.cutoff or "",
        "modalites": modalities_of(row),
        "commentaire": row.note or "",
    }
    context, size, score, cutoff = ref.get("context"), ref.get("size"), ref.get("score"), ref.get("cutoff")
    proposed: Dict[str, Any] = {
        "type": ref.get("kind") if ref.get("kind") in KINDS else "",
        "usages": [use for use in USES if use in (ref.get("uses") or [])],
        "contexte": context if isinstance(context, int) and context > 0 else None,
        # the size read in the name is a fact, before the reference (Baptiste: « quand elle n'est pas dans le nom »)
        "taille": size_of(row.name) or (size if isinstance(size, (int, float)) and size > 0 else None),
        "note": score if isinstance(score, (int, float)) else None,
        "cutoff": cutoff if isinstance(cutoff, str) and CUTOFF.fullmatch(cutoff) else "",
        "modalites": [m for m in MODALITIES if m in (ref.get("modalities") or [])],
        "commentaire": str(ref.get("note_en" if lang == "en" else "note_fr") or ""),
    }
    out: Dict[str, Any] = {"fiche": dict(card), "propose": proposed, "proposes": set()}
    for key, value in card.items():
        if value in ("", None, []) and proposed[key] not in ("", None, []):
            value = proposed[key]
            if not (key == "taille" and size_of(row.name) is not None):
                out["proposes"].add(key)
        out[key] = value
    sources = ref.get("sources") or []
    out["source"] = str(sources[0]) if out["proposes"] and sources and isinstance(sources[0], str) else ""
    out["actifs"] = ref.get("active") if "taille" in out["proposes"] and isinstance(ref.get("active"), (int, float)) else None
    return out


def _median(values: Sequence[int]) -> Optional[int]:
    return int(statistics.median(values)) if values else None


def catalogue(
    db: Session,
    used: Mapping[str, List[str]],
    now: datetime,
    names: Optional[Mapping[str, str]] = None,
    read: bool = True,
    lang: str = "fr",
) -> Dict[str, object]:
    """The page « Modèles IA »: tiles, a line per model the gateway offers (its card, its size read in its name, the median
    of its successful calls of the last 24 hours, the names of the applications that use it), the models withdrawn, the
    curves of the used models over 24 hours and 7 days, the last JOURNAL events. read false: the hub does not read the
    gateway, no latency is said. Never a reason nor the text of an error. Three statements whatever the number of models:
    the models, the samples of the last CURVE_DAYS days, the last events."""
    names = names or {}
    rows = list(db.scalars(select(LlmModel).order_by(LlmModel.name)))
    week = now - timedelta(days=CURVE_DAYS)
    day = now - timedelta(days=1)
    columns = (LlmSample.taken_at, LlmSample.model, LlmSample.ok, LlmSample.ms)  # rows, not objects: days of readings
    samples = list(db.execute(select(*columns).where(LlmSample.taken_at >= week).order_by(LlmSample.taken_at, LlmSample.id)))
    # the last events, each with the number of those of the week in the same statement (counted before the limit)
    recent = func.count().filter(LlmEvent.at >= week).over().label("recent")
    events = list(
        db.execute(
            select(LlmEvent.model, LlmEvent.what, LlmEvent.at, recent).order_by(LlmEvent.at.desc(), LlmEvent.id.desc()).limit(JOURNAL)
        )
    )
    by_model: Dict[str, List[Any]] = {}
    for sample in samples:
        by_model.setdefault(sample.model, []).append(sample)

    def latency_of(name: str) -> Optional[int]:
        return _median([s.ms for s in by_model.get(name, []) if s.ok and s.ms is not None and s.taken_at >= day])

    lines: List[Dict[str, object]] = []
    gone: List[Dict[str, object]] = []
    for row in rows:
        if row.gone_at is not None:
            gone.append({"nom": row.name, "le": row.gone_at})
            continue
        card = card_of(row, lang)
        called = row.name in used and not silent(row.name, row.kind)
        took = latency_of(row.name) if read else None
        if not read:
            said = "non-lu"
        elif took is not None:
            said = "ms"
        elif not called:
            said = "non-appele"
        elif any(s.taken_at >= day for s in by_model.get(row.name, [])):
            said = "muet"  # it was called and never answered: « ne répond plus », never why
        else:
            said = "non-lu"
        lines.append(
            {
                **card,
                "nom": row.name,
                "latence": took,
                "latence_dite": said,
                "applis": sorted((names.get(key, key) for key in used.get(row.name, [])), key=str.lower),
                "depuis": row.first_seen,
                "modifiee_par": row.changed_by,
                "modifiee_le": row.changed_at,
            }
        )
    curves: List[Dict[str, object]] = []
    for line in lines:
        if line["nom"] not in used or not read:
            continue
        points = [(s.taken_at, float(s.ms)) for s in by_model.get(str(line["nom"]), []) if s.ok and s.ms is not None]
        if not points:
            continue
        curves.append(
            {
                "nom": line["nom"],
                "jour": machine.curve([p for p in points if p[0] >= day], day, now, None),
                "semaine": machine.curve(points, week, now, None),
                "plus_haut": int(max(v for _, v in points)),
            }
        )
    return {
        "tuiles": {
            "disponibles": len(lines),
            "utilises": sum(1 for line in lines if line["nom"] in used),
            "liste": _median([s.ms for s in by_model.get(LIST, []) if s.ok and s.ms is not None and s.taken_at >= day]) if read else None,
            "changements": int(events[0].recent) if events else 0,
        },
        "lignes": lines,
        "retires": gone,
        "courbes": curves,
        "journal": [{"nom": e.model, "quoi": e.what, "le": e.at} for e in events],
        "lue": read,
        "reference_le": checked(),
    }


def save_card(db: Session, name: str, form: Mapping[str, object], user: User, now: datetime) -> LlmModel:
    """The card of a model, filled by the tech admin: its kind (KINDS or empty), its uses (USES), its context in tokens
    (a positive whole number or empty), its note (0 to 100 or empty), a comment. Refused: an unknown model, kind or use, a
    context or a note that is none."""
    row = db.get(LlmModel, name)
    if row is None:
        raise AdminError("Modèle inconnu : %s", name[:60])
    kind = str(form.get("kind") or "").strip()
    if kind and kind not in KINDS:
        raise AdminError("Type inconnu : %s", kind[:60])
    given = form.get("uses") or []
    uses = [str(x) for x in (given if isinstance(given, (list, tuple)) else [given])]
    for use in uses:
        if use not in USES:
            raise AdminError("Cas d'usage inconnu : %s", use[:60])
    context_said = str(form.get("context") or "").strip().replace(" ", "")
    context: Optional[int] = None
    if context_said:
        if not context_said.isdecimal() or not 0 < int(context_said) <= CONTEXT_MAX:
            raise AdminError("Le contexte se dit en tokens, un nombre entier positif.")
        context = int(context_said)
    score_said = str(form.get("score") or "").strip().replace(",", ".")
    score: Optional[float] = None
    if score_said:
        try:
            score = float(score_said)
        except ValueError:
            score = -1.0
        if not 0 <= score <= 100:
            raise AdminError("La note va de 0 à 100.")
    size_said = str(form.get("size") or "").strip().replace(",", ".").replace(" ", "")
    size: Optional[float] = None
    if size_said:
        try:
            size = float(size_said)
        except ValueError:
            size = -1.0
        if not 0 < size <= SIZE_MAX:
            raise AdminError("La taille se dit en milliards de paramètres, un nombre positif.")
    cutoff = str(form.get("cutoff") or "").strip()
    if cutoff and not CUTOFF.fullmatch(cutoff):
        raise AdminError("La date de cut-off s'écrit AAAA-MM.")
    given_modalities = form.get("modalities") or []
    modalities = [str(x) for x in (given_modalities if isinstance(given_modalities, (list, tuple)) else [given_modalities])]
    for modality in modalities:
        if modality not in MODALITIES:
            raise AdminError("Modalité inconnue : %s", modality[:60])
    row.kind = kind
    row.uses = json.dumps([use for use in USES if use in uses])
    row.modalities = json.dumps([m for m in MODALITIES if m in modalities])
    row.context, row.score, row.size, row.cutoff = context, score, size, cutoff
    row.note = str(form.get("note") or "").strip()[:NOTE_MAX]
    row.changed_by, row.changed_at = user.name or user.login, now.replace(microsecond=0)
    db.flush()
    return row
