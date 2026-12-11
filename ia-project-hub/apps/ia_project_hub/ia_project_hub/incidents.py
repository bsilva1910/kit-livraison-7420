"""The incidents of the applications and the watchdog that sees them (23/11/2026).

Bruno: « on a encore eu des problèmes de monitoring ce weekend, des trucs sont tombés sans qu'on le sache ». A script
run by Jenkins from another server (deploy/veilleur/veilleur.py) checks the hub first, then every application the hub
monitors, restarts what fell when it can, and tells the team in Teams. The hub gives it what to check and receives what
it saw, both at the monitoring token of the server (MONITORING_TOKEN, nothing new to set):

    GET  /health/flotte     the applications (flotte.targets), the maintenance windows, the deliveries under way
                            (a-livrer.json and the last minutes of the audit): no false alarm while Jenkins delivers
    POST /health/incidents  its pass and its incidents, opened, followed and closed; kept here, never deleted

When the hub itself is down the watchdog keeps the last list it read and sends the incidents once the hub is back.

The Incidents screen of the Tech admin menu (/admin/incidents): what is down now, the last pass of the watchdog (late
after LATE_MINUTES: Jenkins itself may be down), the maintenance windows, declared and cancelled there, and the history
with the time to recover. Not online: nothing runs there.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, Iterable, List, Mapping, Optional, Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ia_project_hub import flotte, releases
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import Incident, Maintenance, Release, ReleaseEvent, Setting
from ia_project_hub.pages import Site

WATCHDOG_KEY = "veilleur"  # hub_settings: the last pass of the watchdog, JSON
LATE_MINUTES = 70  # every 5 minutes in working hours, every 30 at night and on weekends: late after that
DELIVERY_GRACE = timedelta(minutes=20)  # an application delivered that recently may still be starting
HISTORY_DAYS = 90
# What is down (French; the English in langue.EN_TEXTES)
KINDS = {"serveur": "Serveur", "hub": "IA Hub", "appli": "Application", "modele": "Modèle IA"}
CAUSES = {
    "injoignable": "Ne répond pas",
    "pas-demarre": "N'a pas démarré",
    "http": "Erreur HTTP",
    "degradee": "Dégradée",
    "environnement": "Mauvais ENVIRONMENT",
    "lente": "Lente",
}
ACTIONS = {
    "restart": "Redémarrage du conteneur",
    "start": "Démarrage du conteneur",
    "compose": "Conteneur recréé (docker compose up)",
    "abandon": "Plus de tentative automatique",
}
TOLD = {
    "ouverture": "Équipe prévenue",
    "relance": "Relance",
    "humain": "Intervention demandée",
    "retour": "Retour annoncé",
    "usagers-ouverture": "Indisponibilité annoncée",
    "usagers-retour": "Fin d'indisponibilité annoncée",
}
MAX_TEXT = 4000

# The follow-up (07/12/2026, Bruno: « avoir un suivi propre ; in fine ils devront aller dans ServiceNow »): its fields and
# states are those of ServiceNow. French here, the English in langue.EN_TEXTES.
ORIGINS = ("veilleur", "passerelle", "hub", "utilisateur", "tech_admin")
ORIGIN_LABELS = {
    "veilleur": "Veilleur",
    "passerelle": "Passerelle LLM",
    "hub": "IA Hub",
    "utilisateur": "Utilisateur",
    "tech_admin": "Tech admin",
}
STATES = {
    "propose": "Proposé",
    "nouveau": "Nouveau",
    "en_cours": "En cours",
    "en_attente": "En attente",
    "resolu": "Résolu",
    "clos": "Clos",
    "pas_un_incident": "Pas un incident",
}
CATEGORIES = {
    "disponibilite": "Disponibilité",
    "acces": "Accès",
    "erreur": "Erreur applicative",
    "performance": "Lenteur",
    "modele_ia": "Modèle IA",
    "donnees": "Données",
    "deploiement": "Livraison / déploiement",
    "autre": "Autre",
    "a_classer": "À classer",
}
TECHNICAL = frozenset({"disponibilite", "performance", "modele_ia", "erreur", "deploiement"})  # what the weather shows
RESOLVED_CODES = {"corrige": "Corrigé", "contourne": "Contourné", "revenu_seul": "Revenu seul", "doublon": "Doublon"}
NOT_INCIDENT_CODES = {
    "fausse_alerte": "Fausse alerte",
    "demande_acces": "Demande d'accès",
    "question": "Question",
    "evolution": "Évolution demandée",
    "doublon": "Doublon",
}
COUNTED = ("nouveau", "en_cours", "en_attente", "resolu", "clos")  # what is an incident: not a proposal, not « pas un incident »
OPEN = ("nouveau", "en_cours", "en_attente")
_CATEGORY_OF_CAUSE = {
    "injoignable": "disponibilite",
    "pas-demarre": "disponibilite",
    "http": "disponibilite",
    "lente": "performance",
    "environnement": "deploiement",
    "degradee": "erreur",
}


def priority(impact: int, urgency: int) -> int:
    """The matrix of ServiceNow: impact and urgency from 1 (high) to 3 (low) give P1 to P5."""
    total = impact + urgency
    return {2: 1, 3: 2, 4: 3, 5: 4, 6: 5}[total]


def category_of(kind: str, cause: str) -> str:
    """The category of what the watchdog or the gateway saw (the migration 0044 does the same for the stock)."""
    return "modele_ia" if kind == "modele" else _CATEGORY_OF_CAUSE.get(cause, "autre")


def key_of(target: flotte.Target) -> str:
    """tprm:prod; the name alone for one HUB_MONITORING names without an environment."""
    base = flotte.key_of(target)
    return "%s:%s" % (base, target.env) if target.env else base


def stamp(when: Optional[datetime]) -> Optional[str]:
    return when.isoformat(timespec="seconds") if when is not None else None


def maintenances(db: Session, since: datetime) -> List[Maintenance]:
    """The windows not cancelled that end after since: ongoing or to come at since=now (the screen shows a week more)."""
    query = select(Maintenance).where(Maintenance.cancelled_at.is_(None), Maintenance.ends_at > since)
    return list(db.scalars(query.order_by(Maintenance.starts_at)))


def lived_since(db: Session, since: datetime, technical_only: bool = False) -> List[Incident]:
    """The incidents (COUNTED: neither a proposal nor « pas un incident ») open now or ended since then, the oldest first;
    technical_only for the weather: the TECHNICAL categories, an access refused to one person is not a cloud for all."""
    query = select(Incident).where(or_(Incident.ended_at.is_(None), Incident.ended_at >= since), Incident.state.in_(COUNTED))
    if technical_only:
        query = query.where(Incident.category.in_(sorted(TECHNICAL)))
    return list(db.scalars(query.order_by(Incident.started_at)))


def under_way(db: Session, technical_only: bool = False) -> List[Incident]:
    """The incidents being dealt with (OPEN), the oldest first; technical_only for the weather: the TECHNICAL categories
    whose outage is not over."""
    query = select(Incident).where(Incident.state.in_(OPEN))
    if technical_only:
        query = query.where(Incident.category.in_(sorted(TECHNICAL)), Incident.ended_at.is_(None))
    return list(db.scalars(query.order_by(Incident.started_at)))


def proposals_count(db: Session) -> int:
    """The proposals waiting for the tech admin."""
    return int(db.scalar(select(func.count(Incident.id)).where(Incident.state == "propose")) or 0)


def deliveries(db: Session, now: datetime) -> List[Dict[str, Optional[str]]]:
    """What Jenkins is delivering (a-livrer.json: asked, not delivered yet) or delivered a few minutes ago."""
    out: List[Dict[str, Optional[str]]] = [
        {"depot": release.depot, "env": env, "demandee_le": stamp(releases.asked_at(release, env)), "livree_le": None}
        for env, release in releases.waiting(db)
    ]
    arrivals = {action: env for env, actions in releases.ARRIVALS.items() for action in actions}
    rows = db.execute(
        select(ReleaseEvent, Release)
        .join(Release, Release.id == ReleaseEvent.release_id)
        .where(ReleaseEvent.at >= now - DELIVERY_GRACE, ReleaseEvent.action.in_(list(arrivals)))
    )
    for event, release in rows:
        out.append({"depot": release.depot, "env": arrivals[event.action], "demandee_le": None, "livree_le": stamp(event.at)})
    return out


def fleet(db: Session, site: Site, addresses: Mapping[str, Mapping[str, str]], extra: Sequence, now: datetime, only: str = "") -> dict:
    """The body of /health/flotte: what the watchdog checks, and when it should keep quiet; only: the environment of the
    hub (one watchdog per hub, 07/12/2026)."""
    apps = []
    for target in flotte.targets(site, addresses, extra, only):
        depot = (site.depots.get(target.project) or {}).get("implementation") if target.project else ""
        apps.append(
            {
                "cle": key_of(target),
                "projet": target.project,
                "nom": target.name,
                "env": target.env,
                "url": target.url,
                "depot": depot or "",
            }
        )
    return {
        "genere_le": stamp(now),
        "applis": apps,
        "maintenances": [
            {"cle": m.key, "env": m.env, "debut": stamp(m.starts_at), "fin": stamp(m.ends_at), "raison": m.reason}
            for m in maintenances(db, now)
        ],
        "livraisons": deliveries(db, now),
    }


# What the watchdog sends ------------------------------------------------------------------------------------------


def _when(value: object, field: str) -> Optional[datetime]:
    if value in (None, ""):
        return None
    try:
        return datetime.fromisoformat(str(value)).replace(tzinfo=None)
    except ValueError:
        raise AdminError("Date illisible : %s", field) from None


def _text(value: object, size: int = MAX_TEXT) -> str:
    return str(value or "")[:size]


def _listed(value: object, known: Mapping[str, str]) -> str:
    """The actions or the messages of an incident, kept as JSON with their code only when it is known."""
    found = []
    for item in value if isinstance(value, list) else []:
        if isinstance(item, dict) and item.get("quoi") in known:
            found.append(
                {
                    "le": _text(item.get("le"), 25),
                    "quoi": item["quoi"],
                    "ok": bool(item.get("ok", True)),
                    "detail": _text(item.get("detail"), 300),
                }
            )
    return json.dumps(found[-50:], ensure_ascii=False)


FRANK_CAUSES = frozenset({"injoignable", "pas-demarre", "http"})  # in production the watchdog opens these itself
DONE = ("clos", "pas_un_incident")  # what nothing automatic touches any more


def project_of_key(key: str, projects: Iterable[str]) -> str:
    """The project an incident key names (flotte.key_of: tprm:prod, hub, serveur:dev), "" when none is known; the hub and
    the servers have none: their incidents are for the tech admin alone (spec of 07/12/2026)."""
    name = key.split(":", 1)[0]
    return name if name in set(projects) and name not in ("serveur", "hub") else ""  # the hub: the tech admin's own


def _resolved_alone(row: Incident, at: datetime, by: str) -> None:
    row.ended_at = row.ended_at or at
    if row.state == "propose":  # never validated: it was never an incident (it counts nowhere), its signal is gone
        row.state, row.resolution_code, row.resolved_at, row.resolved_by = "pas_un_incident", "revenu_seul", at, by
    elif row.state in OPEN:
        row.state, row.resolution_code, row.resolved_at, row.resolved_by = "resolu", "revenu_seul", at, by


def record(db: Session, body: object, now: datetime, projects: Iterable[str] = ()) -> int:
    """The pass of the watchdog: its incidents written (a new one, or the one it already sent, by key and start), and
    those it opened, still open here, that it no longer has closed as of its pass. Returns how many it sent.

    Since 07/12/2026 (Bruno: « il doit aussi être capable d'ouvrir un incident », « de la proposition de création
    d'incident et de la catégorisation »): a frank outage of production (FRANK_CAUSES; the hub or a server count as
    production) is opened, P1; anything else is proposed to the tech admin, P3. What a person did is never undone: on an
    incident it already sent, only what it saw changes (seen, actions, Teams, its end)."""
    if not isinstance(body, dict) or not isinstance(body.get("incidents", []), list):
        raise AdminError("Passage du veilleur illisible.")
    known = list(projects)
    given = body.get("passage")
    seen: dict = given if isinstance(given, dict) else {}
    at = _when(seen.get("le"), "passage") or now
    sent = body.get("incidents", [])
    keys_open = set()
    for item in sent:
        if not isinstance(item, dict):
            raise AdminError("Passage du veilleur illisible.")
        key, kind, cause = _text(item.get("cle"), 120), item.get("nature"), item.get("cause")
        started = _when(item.get("debut"), "debut")
        if not key or kind not in KINDS or cause not in CAUSES or started is None:
            raise AdminError("Incident illisible : %s", key or "?")
        ended = _when(item.get("fin"), "fin")
        row = db.scalars(select(Incident).where(Incident.key == key, Incident.started_at == started)).first()
        if row is None:
            env = _text(item.get("env"), 10)
            frank = cause in FRANK_CAUSES and (env == "prod" or (not env and kind in ("hub", "serveur")))
            impact, urgency = (1, 1) if frank else (2, 2)
            name = _text(item.get("nom"), 200) or key
            row = Incident(
                key=key,
                started_at=started,
                closed_by="",
                note="",
                name=name,
                env=env,
                kind=kind,
                cause=cause,
                origin="veilleur",
                category=category_of(str(kind), str(cause)),
                state="nouveau" if frank else "propose",
                impact=impact,
                urgency=urgency,
                priority=priority(impact, urgency),
                project=project_of_key(key, known),
                opened_by="veilleur",
                opened_by_name="Veilleur",
                title=name[:200],
            )
            db.add(row)
        row.detail = _text(item.get("detail"))
        row.seen_at = _when(item.get("vu_le"), "vu_le") or at
        row.actions, row.told = _listed(item.get("actions"), ACTIONS), _listed(item.get("teams"), TOLD)
        if ended is not None and row.ended_at is None:
            row.closed_by = "veilleur"
            _resolved_alone(row, ended, "veilleur")
        if ended is None and row.ended_at is None:
            keys_open.add(key)
    db.flush()
    # Only those it opened: the gateway's (passerelle.incidents_of), a user's or the tech admin's are not its own
    for row in db.scalars(select(Incident).where(Incident.ended_at.is_(None), Incident.origin == "veilleur")):
        if row.key not in keys_open:  # the watchdog no longer has it: back as of its pass
            row.closed_by = "veilleur"
            _resolved_alone(row, at, "veilleur")
    passage = {"le": stamp(at), "controles": int(seen.get("controles") or 0), "en_panne": len(keys_open), "recu_le": stamp(now)}
    kept = db.get(Setting, WATCHDOG_KEY)
    if kept is None:
        db.add(Setting(key=WATCHDOG_KEY, value=json.dumps(passage), changed_by="veilleur", changed_at=now))
    else:
        kept.value, kept.changed_at = json.dumps(passage), now
    return len(sent)


# The screen ---------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Pass:
    at: Optional[datetime]
    checks: int
    down: int
    late: bool


def last_pass(db: Session, now: datetime) -> Pass:
    row = db.get(Setting, WATCHDOG_KEY)
    if row is None:
        return Pass(None, 0, 0, True)
    try:
        found = json.loads(row.value)
        at = datetime.fromisoformat(found["le"])
    except ValueError, KeyError, TypeError:
        return Pass(None, 0, 0, True)
    return Pass(at, int(found.get("controles", 0)), int(found.get("en_panne", 0)), now - at > timedelta(minutes=LATE_MINUTES))


def duration(start: datetime, end: Optional[datetime], now: datetime) -> int:
    """In minutes, to now while it lasts."""
    return max(0, int(((end or now) - start).total_seconds() // 60))


def said_duration(minutes: int, english: bool) -> str:
    """« 1 h 05 », « 12 min », « 2 j 3 h »."""
    days, rest = divmod(minutes, 24 * 60)
    hours, mins = divmod(rest, 60)
    if days:
        return "%d %s %d h" % (days, "d" if english else "j", hours)
    if hours:
        return "%d h %02d" % (hours, mins)
    return "%d min" % mins


def history(db: Session, now: datetime) -> List[Incident]:
    """Open first, then the most recent, over HISTORY_DAYS."""
    rows = db.scalars(
        select(Incident)
        .where((Incident.ended_at.is_(None)) | (Incident.started_at >= now - timedelta(days=HISTORY_DAYS)))
        .order_by(Incident.started_at.desc())
    )
    found = list(rows)
    return [x for x in found if x.ended_at is None] + [x for x in found if x.ended_at is not None]


def tiles(rows: Sequence[Incident], now: datetime) -> Dict[str, Optional[int]]:
    """Open now, incidents over 30 days, their mean time to recover in minutes (None without one closed)."""
    counted = [x for x in rows if x.state in COUNTED]
    month = [x for x in counted if x.started_at >= now - timedelta(days=30)]
    closed = [duration(x.started_at, x.ended_at, now) for x in month if x.ended_at is not None]
    return {
        "ouverts": sum(1 for x in counted if x.state in OPEN),
        "mois": len(month),
        "retablissement": sum(closed) // len(closed) if closed else None,
    }


def entries(raw: str) -> List[dict]:
    try:
        found = json.loads(raw or "[]")
    except ValueError:
        return []
    return found if isinstance(found, list) else []


def declare(
    db: Session, key: str, env: str, starts: str, ends: str, reason: str, choices: Mapping[str, str], by: User, now: datetime
) -> Maintenance:
    """A maintenance window from the screen: an application (or * for all), an environment (or all), from, to."""
    if key != "*" and key not in choices:
        raise AdminError("Application inconnue : %s", key[:60])
    if env and env not in dict(flotte.ENVS):
        raise AdminError("Environnement inconnu : %s", env[:20])
    try:
        start, end = datetime.fromisoformat(starts), datetime.fromisoformat(ends)
    except ValueError:
        raise AdminError("Donnez le début et la fin de la maintenance.") from None
    if end <= start:
        raise AdminError("La fin de la maintenance doit venir après son début.")
    if end <= now:
        raise AdminError("Cette maintenance est déjà finie.")
    row = Maintenance(key=key, env=env, starts_at=start, ends_at=end, reason=reason.strip()[:500], by=by.name or by.login, at=now)
    db.add(row)
    return row


def cancel(db: Session, number: int, now: datetime) -> Maintenance:
    row = db.get(Maintenance, number)
    if row is None or row.cancelled_at is not None:
        raise AdminError("Maintenance inconnue.")
    row.cancelled_at = now
    return row


def close(db: Session, number: int, note: str, by: User, now: datetime) -> Incident:
    """Closed by the tech admin (a watchdog stopped for good would leave it open for ever)."""
    row = db.get(Incident, number)
    if row is None or row.ended_at is not None:
        raise AdminError("Incident inconnu ou déjà clos.")
    row.ended_at, row.closed_by, row.note = now, by.name or by.login, note.strip()[:1000]
    return row
