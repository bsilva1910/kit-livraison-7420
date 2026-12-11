"""What's new: the journal of the CTO Office Portal, a door of the advent calendar (17 December 2026).

Each release of an application of the portal seen running in production, with what it brings to its users, and the
incidents that are over. Nothing is typed for it and nothing is invented: what a release brings are the functional
requirements it put in production (the « What's new » of the Deliveries tab, portail.prod_deliveries), said shortly;
the technical ones are left out. An incident says how long it lasted, never its cause.

    of_version   what a version of an application brings: the one function the « novelties at opening » window reads
    entries      the journal, the newest first: one entry per application and per day, incidents among them
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from ia_project_hub import avent, exigences, incidents, langue, modifications, releases, vitrine
from ia_project_hub.models import Incident, Release
from ia_project_hub.pages import Site

DAY = 17  # its door: Thursday 17 December 2026
PATH = "/portal/nouveautes"
SHORT = 25  # a sentence is cut at its first aside beyond that many characters
ASIDES = (" (", " ; ", "; ")
# What an incident is called (French; the English in langue.EN_TEXTES); the causes that say nothing to a user are not here
LIVED = {
    "injoignable": "Indisponible pendant %s, rétablie.",
    "pas-demarre": "Indisponible pendant %s, rétablie.",
    "http": "Indisponible pendant %s, rétablie.",
    "degradee": "Perturbée pendant %s, rétablie.",
    "lente": "Lente pendant %s, rétablie.",
}

Taken = Tuple[str, int, datetime]  # version, delivery, seen in production


def shown(today: date, preview: bool = False) -> bool:
    return preview or avent.revealed(DAY, today)


@dataclass
class Entry:
    key: str  # the project
    day: date
    kind: str  # "version" or "incident"
    versions: List[str] = field(default_factory=list)
    news: List[Dict[str, str]] = field(default_factory=list)  # {"titre", "pour"}
    first: bool = False  # the first release the hub saw in production: everything is in it
    lived: List[str] = field(default_factory=list)  # the incidents of that day, said


def _short(text: str) -> str:
    """The requirement without its asides: « donner mon avis d'un clic (SSO ou View as) ; ... » keeps its beginning."""
    cuts = [at for at in (text.find(mark, SHORT) for mark in ASIDES) if at > 0]
    return text[: min(cuts)].rstrip(" ,") if cuts else text


def said(x: Mapping[str, object], lang: str) -> Dict[str, str]:
    """A requirement as a novelty: what one can now do, and what for."""
    want = _short(exigences.texte_seul(x.get("veux")))
    why = _short(exigences.texte_seul(x.get("pour")))
    if lang == langue.EN and want.lower().startswith("to "):
        want = want[3:]
    return {"titre": want[:1].upper() + want[1:], "pour": why[:1].upper() + why[1:]}


def _brought(listed: Iterable[Mapping[str, object]], before: int, delivery: int) -> List[Mapping[str, object]]:
    """The functional requirements in production that the deliveries after before, up to delivery, brought."""
    out = []
    for x in listed:
        number = x.get("livraison")
        if not isinstance(number, int) or not before < number <= delivery or x["etat"] != "en-prod":
            continue
        if exigences.type_exigence(x) == "fonctionnelle":
            out.append(x)
    return out


def _taken(db: Session, found: Site, key: str) -> List[Taken]:
    """The releases of a project seen running in production, the oldest first."""
    depot = found.deployed(key)
    majors = found.majors.get(depot or "")
    return [(r.version, releases.delivery_of(r, majors), r.prod_fetched_at) for r in releases.in_prod(db, depot) if r.prod_fetched_at]


def _listed(db: Session, site: Path, keys: Sequence[str], lang: str, reached: Mapping[str, int]) -> Dict[str, list]:
    """The requirements of several projects in a language, with the changes of the portal, in two queries."""
    surveyed = modifications.surveyed(langue.folder(site, lang))
    known = modifications.read_together(db, keys)
    return {k: modifications.merged(surveyed.get(k, []), known[k][0], lang, known[k][1], reached.get(k, 0)) for k in keys}


def of_version(db: Session, site: Path, app: str, version: str, lang: str) -> Optional[Dict[str, object]]:
    """What a version of an application brings since the version before it in production. app: a project (tprm) or the
    repository it deploys (tprm-platform). None when the application or the version is unknown; no novelty when the
    version brings none to its users, or when it is the first the hub knows (premiere: everything would be new).

        {"projet", "nom", "version", "premiere", "nouveautes": [{"titre", "pour"}], "journal": "/portal/nouveautes?appli=tprm"}
    """
    found = Site.read(site)
    key = app if app in found.projects else found.project_of(app)
    if key is None or found.deployed(key) is None or (app != key and app != found.deployed(key)):
        return None
    if not releases.VERSION.fullmatch(version):
        return None
    delivery = releases.delivery_of(Release(version=version), found.majors.get(found.deployed(key) or ""))
    before = [number for _, number, _ in _taken(db, found, key) if 0 < number < delivery]
    news = []
    if before:
        listed = _listed(db, site, [key], lang, {key: delivery})[key]
        news = [said(x, lang) for x in _brought(listed, max(before), delivery)]
    return {
        "projet": key,
        "nom": found.projects[key],
        "version": version,
        "premiere": not before,
        "nouveautes": news,
        "journal": "%s?appli=%s" % (PATH, key),
    }


def _versions(db: Session, site: Path, keys: Sequence[str], lang: str) -> List[Entry]:
    found = Site.read(site)
    taken = {key: _taken(db, found, key) for key in keys}
    reached = {key: max((number for _, number, _ in rows), default=0) for key, rows in taken.items()}
    listed = _listed(db, site, [key for key in keys if taken[key]], lang, reached)
    out: Dict[Tuple[str, date], Entry] = {}
    for key, rows in taken.items():
        before = 0
        for i, (version, delivery, when) in enumerate(rows):
            entry = out.setdefault((key, when.date()), Entry(key, when.date(), "version"))
            entry.versions.append(version)
            if i == 0:
                entry.first = True
            else:
                entry.news += [said(x, lang) for x in _brought(listed[key], before, delivery)]
            before = max(before, delivery)
    return list(out.values())


def _incidents(db: Session, keys: Sequence[str], lang: str) -> List[Entry]:
    named = {name: key for key in keys for name in vitrine.incident_keys(key)}
    query = select(Incident).where(
        Incident.ended_at.is_not(None),
        Incident.key.in_(list(named)),
        Incident.cause.in_(list(LIVED)),
        Incident.state.in_(incidents.COUNTED),
    )
    out: Dict[Tuple[str, date], Entry] = {}
    for row in db.scalars(query.order_by(Incident.started_at)):
        when = row.started_at.date()
        entry = out.setdefault((named[row.key], when), Entry(named[row.key], when, "incident"))
        minutes = incidents.duration(row.started_at, row.ended_at, row.started_at)
        lasted = incidents.said_duration(minutes, lang == langue.EN) if minutes else langue.t(lang, "moins d'une minute")
        entry.lived.append(langue.t(lang, LIVED[row.cause]) % lasted)
    return list(out.values())


def entries(db: Session, site: Path, keys: Sequence[str], lang: str) -> List[Entry]:
    """The journal of these projects, the newest day first, each in the order of the portal, its versions before its
    incidents. A fixed number of queries, however many applications."""
    if not keys:
        return []
    order = {key: i for i, key in enumerate(keys)}
    found = _versions(db, site, keys, lang) + _incidents(db, keys, lang)
    return sorted(found, key=lambda x: (-x.day.toordinal(), order[x.key], x.kind != "version"))
