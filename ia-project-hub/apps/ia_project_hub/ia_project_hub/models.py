"""Tables of the portal. The pages are written by tools/build.py and served as they are; the database holds the
requirements changed on the portal and the addresses of the deliverables (hub_addresses, 16/10/2026: before, each
browser kept them in its localStorage and lost them at the first cleaning, so every link went back to localhost). The
people and their roles (hub_people, hub_po_projects) are no longer read since 30/09/2026 (everybody sees everything);
their tables are kept, as they are, in case the roles come back."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy import BigInteger, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, false, true
from sqlalchemy.orm import Mapped, mapped_column

from bnp_shared.db import Base

__all__ = [
    "Address",
    "AdventDoor",
    "AiNote",
    "AiTool",
    "BankTransfer",
    "Base",
    "Bauble",
    "Idea",
    "IdeaSupport",
    "Incident",
    "IncidentNote",
    "LlmEvent",
    "LlmModel",
    "LlmSample",
    "MachineSample",
    "Maintenance",
    "NewProject",
    "NewProjectTranscript",
    "PersonalToken",
    "Person",
    "PoProject",
    "ProjectFollow",
    "ProjectNote",
    "Release",
    "ReleaseEvent",
    "RequirementChange",
    "RequirementSync",
    "RequirementVersion",
    "RightsRequestIgnored",
    "RoleHistory",
    "Setting",
    "UnknownSignIn",
]


class Person(Base):
    __tablename__ = "hub_people"

    login: Mapped[str] = mapped_column(String(128), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    # admin: sees and manages everything; reader: sees everything, changes nothing; "": only the projects it is PO of
    role: Mapped[str] = mapped_column(String(20), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime)
    # The Teams link of a PO on the Summary tab: typed on the Access rights screen or given by the SSO (migration 0007)
    email: Mapped[Optional[str]] = mapped_column(String(200))
    # The last sign-in through the SSO, and what it gave (UID, user name, e-mail): who never signed in (migration 0014)
    seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    seen_as: Mapped[Optional[str]] = mapped_column(String(200))
    # The first and last names as the SSO gives them at a sign-in (migration 0016): a-livrer.json names the PO with
    # them; empty, the name typed on the Access rights screen is split at its first space
    given_name: Mapped[Optional[str]] = mapped_column(String(100))
    family_name: Mapped[Optional[str]] = mapped_column(String(100))
    # The shared rights contract (migration 0045): a role taken away keeps its row (ended_at, read as nobody declared),
    # who gave it and when; given back, the row is opened again
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    granted_by: Mapped[Optional[str]] = mapped_column(String(200))
    granted_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class RoleHistory(Base):
    """Every change of the role of a person in the hub (migration 0045, droits partagés): given, changed (with the
    perimeter replaced) or taken away, by whom, as what (tech_admin, po, or screen), when. Never deleted."""

    __tablename__ = "hub_role_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    uid: Mapped[str] = mapped_column(String(128), index=True)
    role: Mapped[str] = mapped_column(String(20))
    perimeter: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")  # JSON {dimension: [codes]}
    replaced: Mapped[Optional[str]] = mapped_column(Text)  # JSON of the perimeter before a change
    action: Mapped[str] = mapped_column(String(20))  # donner | modifier | retirer
    by: Mapped[str] = mapped_column(String(200), default="", server_default="")
    by_as: Mapped[str] = mapped_column(String(20), default="", server_default="")
    at: Mapped[datetime] = mapped_column(DateTime)


class RightsRequestIgnored(Base):
    """A request to check (an access refused, a request of the portal) that the tech admin or the PO ignored, with a word
    (migration 0045): it covers what came before it, a new attempt opens the request again. Never deleted."""

    __tablename__ = "hub_rights_requests_ignored"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    uid: Mapped[str] = mapped_column(String(200))
    project: Mapped[str] = mapped_column(String(100), index=True)
    word: Mapped[str] = mapped_column(String(300))
    by: Mapped[str] = mapped_column(String(200), default="", server_default="")
    at: Mapped[datetime] = mapped_column(DateTime)


class UnknownSignIn(Base):
    """Somebody the SSO vouched for and nobody declared under the UID it gives (migration 0015, 26/10/2026: Damien, PO
    on the Access rights screen, still a reader): what it gave, shown on that screen next to the person declared who
    looks like them. One row per UID (or per user name when it gives none), gone once declared under that UID."""

    __tablename__ = "hub_unknown_signins"

    key: Mapped[str] = mapped_column(String(200), primary_key=True)  # the UID, or "-" + the user name without one
    uid: Mapped[str] = mapped_column(String(20), default="")
    received: Mapped[str] = mapped_column(String(200), default="")  # the user name exactly as the SSO gave it
    login: Mapped[str] = mapped_column(String(200), default="")  # the same, as people are stored (normalise_login)
    name: Mapped[str] = mapped_column(String(200), default="")
    email: Mapped[str] = mapped_column(String(200), default="")
    first_at: Mapped[datetime] = mapped_column(DateTime)
    last_at: Mapped[datetime] = mapped_column(DateTime)
    count: Mapped[int] = mapped_column(Integer, default=1)


class PoProject(Base):
    """A project a person is PO of: they see it and, later, validate and edit its requirements."""

    __tablename__ = "hub_po_projects"

    login: Mapped[str] = mapped_column(ForeignKey("hub_people.login", ondelete="CASCADE"), primary_key=True)
    project: Mapped[str] = mapped_column(String(40), primary_key=True)


class RequirementChange(Base):
    """A requirement changed on the portal by an administrator or the PO of its project, over the list surveyed in the
    repository: added (not in the list), edited (a field left empty keeps the surveyed text) or cancelled (it stays,
    struck through, out of the total; a number is never reused)."""

    __tablename__ = "hub_requirement_changes"

    project: Mapped[str] = mapped_column(String(40), primary_key=True)
    number: Mapped[str] = mapped_column(String(10), primary_key=True)
    added: Mapped[bool] = mapped_column(default=False)
    persona: Mapped[Optional[str]] = mapped_column(String(200))
    function: Mapped[Optional[str]] = mapped_column(String(200))
    role: Mapped[Optional[str]] = mapped_column(String(200))
    want: Mapped[Optional[str]] = mapped_column(Text)
    so_that: Mapped[Optional[str]] = mapped_column(Text)
    screen: Mapped[Optional[str]] = mapped_column(String(300))
    cancelled_reason: Mapped[Optional[str]] = mapped_column(Text)
    changed_by: Mapped[str] = mapped_column(String(200))
    changed_at: Mapped[datetime] = mapped_column(DateTime)
    # Migration 0008 (workshop of 21/10/2026): the expected result (a test case), the language the fields were typed in
    # (fr or en), their translation into the other one by the language model at the save ({field: text}; None = not
    # translated yet), and the validation by the PO (bulk, on the Requirements tab).
    expected: Mapped[Optional[str]] = mapped_column(Text)
    lang: Mapped[Optional[str]] = mapped_column(String(2))
    translation: Mapped[Optional[str]] = mapped_column(Text)  # JSON
    translated_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    validated_by: Mapped[Optional[str]] = mapped_column(String(200))
    validated_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    # Migration 0009 (workshop of 21/10/2026): sent back by the PO, « à revoir », with its reason; a rewrite or a
    # validation clears it.
    review_reason: Mapped[Optional[str]] = mapped_column(Text)
    review_by: Mapped[Optional[str]] = mapped_column(String(200))
    review_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    # Migration 0010 (workshop of 21/10/2026): the existing requirements the PO confirmed as related to an added one,
    # "EX-040, EX-041".
    links: Mapped[Optional[str]] = mapped_column(String(300))
    # Migration 0012 (26/10/2026): brought by a signed export of another hub (synchro.py), « <source>#EX-091 », and the
    # fingerprint of what it said then: a later import updates it, unless it was changed here since.
    origin: Mapped[Optional[str]] = mapped_column(String(300))
    synced_hash: Mapped[Optional[str]] = mapped_column(String(64))
    # Migration 0017 (Bruno, 30/10/2026): the sign-off of the PO, one requirement at a time, says why (its justification)
    # and may carry a screenshot of the delivery as proof (a file under DATA_DIR/justificatifs/, its name here).
    validation_note: Mapped[Optional[str]] = mapped_column(Text)
    validation_capture: Mapped[Optional[str]] = mapped_column(String(300))
    # Migration 0019 (Bruno, 03/11/2026): typed here with another text than the list of the repository under the same
    # number, and a person said it is the same requirement (modifications.settle): it no longer waits to be settled.
    arbitrated_by: Mapped[Optional[str]] = mapped_column(String(200))
    arbitrated_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    # Migration 0020 (Bruno, 12/11/2026): an EXPO made out of a reworded requirement by the settling by hand, gone back to
    # the requirement of the list (modifications.rejoin): its number, the row kept as a mark that the export carries.
    rejoined_to: Mapped[Optional[str]] = mapped_column(String(20))


class RequirementVersion(Base):
    """The history of a requirement on the portal (Bruno, 21/10/2026: « que les exigences puissent afficher leur
    historique quand elles sont réécrites »): each version saved, who (the name the SSO gives) and when, and what was
    done (added, edited, cancelled, restored, validated). Never deleted."""

    __tablename__ = "hub_requirement_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project: Mapped[str] = mapped_column(String(40))
    number: Mapped[str] = mapped_column(String(10))
    action: Mapped[str] = mapped_column(String(20))
    by: Mapped[str] = mapped_column(String(200))
    at: Mapped[datetime] = mapped_column(DateTime)
    persona: Mapped[Optional[str]] = mapped_column(String(200))
    function: Mapped[Optional[str]] = mapped_column(String(200))
    role: Mapped[Optional[str]] = mapped_column(String(200))
    want: Mapped[Optional[str]] = mapped_column(Text)
    so_that: Mapped[Optional[str]] = mapped_column(Text)
    screen: Mapped[Optional[str]] = mapped_column(String(300))
    expected: Mapped[Optional[str]] = mapped_column(Text)
    lang: Mapped[Optional[str]] = mapped_column(String(2))
    reason: Mapped[Optional[str]] = mapped_column(Text)


class RequirementSync(Base):
    """An export of the requirements to another hub, or an import from one (Tech admin > Synchronisation, 26/10/2026):
    who, when, from where, which file (its SHA-256) and what was applied. Never deleted."""

    __tablename__ = "hub_requirement_syncs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    direction: Mapped[str] = mapped_column(String(10))  # export | import | renommage
    source: Mapped[str] = mapped_column(String(300))
    exported_at: Mapped[datetime] = mapped_column(DateTime)
    exported_by: Mapped[str] = mapped_column(String(200))
    by: Mapped[str] = mapped_column(String(200))
    at: Mapped[datetime] = mapped_column(DateTime)
    projects: Mapped[str] = mapped_column(String(300))
    sha256: Mapped[str] = mapped_column(String(64))
    detail: Mapped[str] = mapped_column(Text, default="")


class Address(Base):
    """One of the four links of a project, Proto, Dev, UAT or Prod, set once with the pencil of its Summary and
    shared by everybody who opens the portal on this server: the address of a deliverable (a repository) in one
    environment. Nothing stored = the address written in the page (http://localhost:<port> for Proto and Dev, no
    UAT or Prod link), active."""

    __tablename__ = "hub_addresses"

    depot: Mapped[str] = mapped_column(String(60), primary_key=True)
    # proto | dev | uat | prod (migration 0006; proto | dev | int from 0005, dev | prod before)
    env: Mapped[str] = mapped_column(String(10), primary_key=True)
    url: Mapped[str] = mapped_column(String(500))  # "" = the address written in the page (Proto and Dev), switched off
    # Ticked in the pencil (migration 0011, 22/10/2026): only an active environment is shown and counts for the status
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    changed_by: Mapped[str] = mapped_column(String(200))
    changed_at: Mapped[datetime] = mapped_column(DateTime)


class Setting(Base):
    """A setting of the portal for everybody on this server, set by the tech admin (migration 0018, 30/10/2026): the
    season of the Seasonal theme first (key "saison", saison.py). Nothing stored = the default of the setting."""

    __tablename__ = "hub_settings"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str] = mapped_column(String(500))
    changed_by: Mapped[str] = mapped_column(String(200))
    changed_at: Mapped[datetime] = mapped_column(DateTime)


class Release(Base):
    """A zip of an application dropped on the Release page of the production hub (workshop of 21/10/2026): its project
    and version read in it, then asked for the development server, then for production. The Jenkins job of the
    integrator fetches what is asked (releases.py). Only the three latest zips of a project stay on the disk; the row
    stays, for the audit."""

    __tablename__ = "hub_releases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project: Mapped[str] = mapped_column(String(40))
    depot: Mapped[str] = mapped_column(String(60))
    version: Mapped[str] = mapped_column(String(40))
    filename: Mapped[str] = mapped_column(String(200))
    size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    uploaded_by: Mapped[str] = mapped_column(String(200))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime)
    dev_asked_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    dev_fetched_at: Mapped[Optional[datetime]] = mapped_column(DateTime)  # the Jenkins job took the zip
    prod_asked_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    prod_fetched_at: Mapped[Optional[datetime]] = mapped_column(DateTime)  # the Jenkins job took the zip for prod
    purged_at: Mapped[Optional[datetime]] = mapped_column(DateTime)  # the zip left the disk (three kept per project)


class ReleaseEvent(Base):
    """The audit of the releases: who did what, when (dropped, asked for dev, fetched by Jenkins, asked for prod,
    purged). Never deleted."""

    __tablename__ = "hub_release_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    release_id: Mapped[int] = mapped_column(ForeignKey("hub_releases.id"))
    action: Mapped[str] = mapped_column(String(30))
    by: Mapped[str] = mapped_column(String(200))
    at: Mapped[datetime] = mapped_column(DateTime)
    detail: Mapped[str] = mapped_column(Text, default="")


class ProjectFollow(Base):
    """Where a project stands for the tech admin who runs many at once (Tech admin > Planning, Bruno 26/10/2026: « j'ai
    beaucoup de sujets en parallèle et il devient difficile de ne pas en oublier »): its state, its next step, its due
    date and its next workshop, set by hand. One row per project; every change is also in the journal (ProjectNote)."""

    __tablename__ = "hub_project_follow"

    project: Mapped[str] = mapped_column(String(40), primary_key=True)
    state: Mapped[str] = mapped_column(String(20), default="")  # planning.STATES, "" = not set
    next_step: Mapped[str] = mapped_column(Text, default="")
    due_on: Mapped[Optional[date]] = mapped_column(Date)
    next_workshop: Mapped[Optional[date]] = mapped_column(Date)
    changed_by: Mapped[str] = mapped_column(String(200))
    changed_at: Mapped[datetime] = mapped_column(DateTime)


class ProjectNote(Base):
    """The journal of a project on the Planning: a note typed by the tech admin, or what was changed (its follow-up, a
    delivery handed over to the bank), who and when. Never deleted."""

    __tablename__ = "hub_project_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project: Mapped[str] = mapped_column(String(40))
    kind: Mapped[str] = mapped_column(String(20))  # note | suivi | transfert
    text: Mapped[str] = mapped_column(Text, default="")  # a note as typed; the other kinds keep their detail in JSON
    by: Mapped[str] = mapped_column(String(200))
    at: Mapped[datetime] = mapped_column(DateTime)


class BankTransfer(Base):
    """A delivery of a repository handed over to the bank (the public GitHub repository the workstation of the bank
    downloads from, caravelio/tools/depot-public.py), noted by the tech admin: the deliveries after it are still to
    hand over. Never deleted."""

    __tablename__ = "hub_bank_transfers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project: Mapped[str] = mapped_column(String(40))
    depot: Mapped[str] = mapped_column(String(60))
    delivery: Mapped[int] = mapped_column(Integer)
    day: Mapped[date] = mapped_column(Date)
    by: Mapped[str] = mapped_column(String(200))
    at: Mapped[datetime] = mapped_column(DateTime)


class NewProject(Base):
    """A new application proposed to the agent of the hub (Ctrl+Shift+B, Bruno 18/11/2026): the interview, then, once
    the agent found it valid and the person confirmed, a project in framing (« En cadrage ») with its need. Not in
    contenu/projets.py, which only the workstation writes: when its prototype has a repository, it goes there."""

    __tablename__ = "hub_new_projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[Optional[str]] = mapped_column(String(60))  # set when the project is created
    state: Mapped[str] = mapped_column(String(20))  # entretien | refuse | demande | cadrage (agent.py)
    name: Mapped[str] = mapped_column(String(120), default="")
    subject: Mapped[str] = mapped_column(String(300), default="")
    need: Mapped[str] = mapped_column(Text, default="")  # Markdown, one paragraph per line
    personas: Mapped[str] = mapped_column(Text, default="[]")  # JSON list
    reason: Mapped[str] = mapped_column(Text, default="")  # why the agent did not keep it
    conversation: Mapped[str] = mapped_column(Text, default="[]")  # JSON [{"qui": "agent"|"personne", "texte"}]
    lang: Mapped[str] = mapped_column(String(2), default="en")
    created_by: Mapped[str] = mapped_column(String(200))
    created_login: Mapped[str] = mapped_column(String(128), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime)
    changed_at: Mapped[datetime] = mapped_column(DateTime)


class NewProjectTranscript(Base):
    """A workshop transcript of a project in framing, pasted or dropped, in its language as it is."""

    __tablename__ = "hub_new_project_transcripts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("hub_new_projects.id"))
    name: Mapped[str] = mapped_column(String(200))
    text: Mapped[str] = mapped_column(Text)
    by: Mapped[str] = mapped_column(String(200))
    at: Mapped[datetime] = mapped_column(DateTime)


class PersonalToken(Base):
    """A personal token of a tech admin (24/11/2026, Bruno: Cockpit drops the zips and asks for dev on its own, under
    his name): what a tool presents as Authorization: Bearer to act as that person. Only its SHA-256 is kept, the token
    is shown once; a revoked token stays, for the record."""

    __tablename__ = "hub_personal_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    login: Mapped[str] = mapped_column(String(128))  # whom it acts as (their UID under the SSO)
    name: Mapped[str] = mapped_column(String(200))  # their name when it was created
    label: Mapped[str] = mapped_column(String(80))  # « Cockpit du Mac »
    digest: Mapped[str] = mapped_column(String(64), unique=True)  # SHA-256 of the token, never the token
    hint: Mapped[str] = mapped_column(String(12))  # its first characters, to tell two tokens apart
    created_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    revoked_by: Mapped[str] = mapped_column(String(200), default="")


_DOWN = {"injoignable": "disponibilite", "pas-demarre": "disponibilite", "http": "disponibilite", "lente": "performance"}
_CAUSE_CATEGORY = {**_DOWN, "environnement": "deploiement", "degradee": "erreur"}  # incidents.category_of, the same


def _category_default(context) -> str:  # type: ignore[no-untyped-def]
    """A row written without a category takes that of what was seen, like the stock in migration 0044."""
    given = context.get_current_parameters()
    return "modele_ia" if given.get("kind") == "modele" else _CAUSE_CATEGORY.get(given.get("cause") or "", "autre")


def _origin_default(context) -> str:  # type: ignore[no-untyped-def]
    return "passerelle" if context.get_current_parameters().get("kind") == "modele" else "veilleur"


def _state_default(context) -> str:  # type: ignore[no-untyped-def]
    return "nouveau" if context.get_current_parameters().get("ended_at") is None else "resolu"


class Incident(Base):
    """An application, the hub or a server that stopped answering, as the watchdog run by Jenkins saw it
    (deploy/veilleur, Bruno 23/11/2026: « des trucs sont tombés sans qu'on le sache »): when, why, what it tried
    (a restart...), who Teams told, and when it came back. Sent by the watchdog at /health/incidents (monitoring
    token), shown on the Incidents screen of the tech admin (migration 0024). Never deleted."""

    __tablename__ = "hub_incidents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(120))  # tprm:prod, hub, serveur:dev... the same from one pass to the next
    name: Mapped[str] = mapped_column(String(200))
    env: Mapped[str] = mapped_column(String(10), default="")
    kind: Mapped[str] = mapped_column(String(20))  # serveur | hub | appli | modele (incidents.KINDS)
    cause: Mapped[str] = mapped_column(String(40))  # injoignable | pas-demarre | http | degradee | environnement
    detail: Mapped[str] = mapped_column(Text, default="")
    started_at: Mapped[datetime] = mapped_column(DateTime)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    seen_at: Mapped[datetime] = mapped_column(DateTime)  # the last pass that saw it
    actions: Mapped[str] = mapped_column(Text, default="[]")  # JSON [{"le", "quoi", "ok"}]: restart, compose up...
    told: Mapped[str] = mapped_column(Text, default="[]")  # JSON [{"le", "quoi"}]: the Teams messages sent
    closed_by: Mapped[str] = mapped_column(String(200), default="")  # veilleur, or the tech admin who closed it
    note: Mapped[str] = mapped_column(Text, default="")
    # The follow-up (07/12/2026, migration 0044, incidents.py and incidents_suivi.py): the fields of ServiceNow, ready to go
    origin: Mapped[str] = mapped_column(String(20), default=_origin_default, server_default="veilleur")  # incidents.ORIGINS
    category: Mapped[str] = mapped_column(String(20), default=_category_default, server_default="autre")  # incidents.CATEGORIES
    state: Mapped[str] = mapped_column(String(20), default=_state_default, server_default="nouveau")  # incidents.STATES
    impact: Mapped[int] = mapped_column(Integer, default=3, server_default="3")  # 1 high, 2 medium, 3 low
    urgency: Mapped[int] = mapped_column(Integer, default=3, server_default="3")
    priority: Mapped[int] = mapped_column(Integer, default=5, server_default="5")  # incidents.priority: P1 to P5
    project: Mapped[str] = mapped_column(String(100), default="", server_default="")  # "" for the hub's server, unknown
    opened_by: Mapped[str] = mapped_column(String(200), default="", server_default="")  # a UID, or veilleur, passerelle, hub
    opened_by_name: Mapped[str] = mapped_column(String(200), default="", server_default="")
    assigned_to: Mapped[str] = mapped_column(String(200), default="", server_default="")  # a UID of TECH_ADMINS
    assigned_name: Mapped[str] = mapped_column(String(200), default="", server_default="")
    title: Mapped[str] = mapped_column(String(200), default="", server_default="")
    resolution_code: Mapped[str] = mapped_column(String(20), default="", server_default="")
    resolution_note: Mapped[str] = mapped_column(Text, default="", server_default="")
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    resolved_by: Mapped[str] = mapped_column(String(200), default="", server_default="")
    validated_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    validated_by: Mapped[str] = mapped_column(String(200), default="", server_default="")
    path: Mapped[str] = mapped_column(String(300), default="", server_default="")  # the screen, for an incident of a user
    version: Mapped[str] = mapped_column(String(40), default="", server_default="")


class IncidentNote(Base):
    """A work note on an incident, or one of its changes (state, category, assignment, priority), by whom and when
    (incidents_suivi.py, migration 0044). Never deleted: the work_notes of ServiceNow."""

    __tablename__ = "hub_incident_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    incident_id: Mapped[int] = mapped_column(Integer, index=True)
    at: Mapped[datetime] = mapped_column(DateTime)
    by: Mapped[str] = mapped_column(String(200), default="", server_default="")
    kind: Mapped[str] = mapped_column(String(20), default="note", server_default="note")  # note | etat | categorie | assigne | priorite
    text: Mapped[str] = mapped_column(Text, default="", server_default="")


class Maintenance(Base):
    """A window declared by the tech admin on the Incidents screen (migration 0024): the watchdog neither restarts
    nor alerts for it (an application, or every one of an environment)."""

    __tablename__ = "hub_maintenances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(120))  # a project, the hub, or * for all
    env: Mapped[str] = mapped_column(String(10), default="")  # "" = every environment
    starts_at: Mapped[datetime] = mapped_column(DateTime)
    ends_at: Mapped[datetime] = mapped_column(DateTime)
    reason: Mapped[str] = mapped_column(Text, default="")
    by: Mapped[str] = mapped_column(String(200))
    at: Mapped[datetime] = mapped_column(DateTime)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class Bauble(Base):
    """A bauble of the tree of the IA Factory, the 5th door of the advent calendar (Bruno, 30/11/2026: « le sapin c'est
    canon », then « c'est finalement une boîte à idées / vœux »): a colour, a first name and a wish of 80 characters at
    most, one per person signed in (changing it replaces theirs). Removed by a tech admin: the row stays, with who and
    when (migration 0025). Never deleted."""

    __tablename__ = "hub_advent_baubles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    login: Mapped[str] = mapped_column(String(200))  # the UID of the bank (the SSO), or the login picked with View as
    first_name: Mapped[str] = mapped_column(String(60))
    colour: Mapped[str] = mapped_column(String(20))  # sapin.COLOURS
    wish: Mapped[str] = mapped_column(String(200))  # 80 characters at most, checked by sapin.hang
    hung_at: Mapped[datetime] = mapped_column(DateTime)
    changed_at: Mapped[datetime] = mapped_column(DateTime)
    removed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    removed_by: Mapped[str] = mapped_column(String(200), default="")
    trial: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # hung by a tech admin before the 5th


class Feedback(Base):
    """The feedback of a person on an application of the CTO Office Portal, the 6th door of the advent calendar: thumbs up
    or down, and a word if they like; one per person signed in and per application (migration 0027). Taken back: the row
    stays, shown to nobody."""

    __tablename__ = "hub_feedback"
    __table_args__ = (UniqueConstraint("project", "login", "trial", name="uq_hub_feedback_person"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project: Mapped[str] = mapped_column(String(60))
    login: Mapped[str] = mapped_column(String(200))  # the UID of the bank (the SSO), or the login picked with View as
    name: Mapped[str] = mapped_column(String(200))  # as known when the feedback was given
    up: Mapped[bool] = mapped_column(Boolean)
    word: Mapped[str] = mapped_column(String(400), default="", server_default="")  # avis.WORD_MAX, checked by avis.give
    trial: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # given by a tech admin before the 6th
    given_at: Mapped[datetime] = mapped_column(DateTime)
    changed_at: Mapped[datetime] = mapped_column(DateTime)
    removed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class SurveyAnswer(Base):
    """The answer of a person to the survey of a month (Bruno, 03/12/2026): three questions from 1 to 5 stars and a word
    if they like; one per person and per month (migration 0027, sondage.py). Never deleted."""

    __tablename__ = "hub_survey_answers"
    __table_args__ = (UniqueConstraint("month", "login", "trial", name="uq_hub_survey_person"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    month: Mapped[str] = mapped_column(String(7))  # 2026-12
    login: Mapped[str] = mapped_column(String(200))  # the UID of the bank (the SSO), or the login picked with View as
    name: Mapped[str] = mapped_column(String(200))
    overall: Mapped[int] = mapped_column(Integer)
    easy: Mapped[int] = mapped_column(Integer)
    useful: Mapped[int] = mapped_column(Integer)
    word: Mapped[str] = mapped_column(String(600), default="", server_default="")  # sondage.WORD_MAX
    trial: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # a tech admin outside the survey
    answered_at: Mapped[datetime] = mapped_column(DateTime)
    source: Mapped[str] = mapped_column(
        String(60), default="", server_default=""
    )  # the application it was answered in (0028); "" = the hub


class SurveyChoice(Base):
    """What a person chose instead of answering the survey of a month (03/12/2026, migration 0028): "later" (offered again
    from the day after chosen_on) or "closed" (not again this month). One line per person and per month."""

    __tablename__ = "hub_survey_choices"
    __table_args__ = (UniqueConstraint("month", "login", name="uq_hub_survey_choice"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    month: Mapped[str] = mapped_column(String(7))
    login: Mapped[str] = mapped_column(String(200))
    choice: Mapped[str] = mapped_column(String(10))
    chosen_on: Mapped[date] = mapped_column(Date)


class AdventDoor(Base):
    """A door of the advent calendar opened by a person signed in (Bruno, 30/11/2026: « l'accès est libre mais on passe
    par le SSO, on a le nom de qui vient ; ça permet de se souvenir des cases déjà ouvertes »): the door stays open from
    one browser to another (migration 0025). Nobody signed in: the browser keeps them (localStorage)."""

    __tablename__ = "hub_advent_doors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    login: Mapped[str] = mapped_column(String(200))
    day: Mapped[int] = mapped_column(Integer)
    opened_at: Mapped[datetime] = mapped_column(DateTime)


class AdventCharacter(Base):
    """The Christmas character the quiz gave a person (door 9 of the advent calendar, migration 0031, avatars.py) and the
    head they wear in their badge instead of their initials (empty: the initials). One per person; never deleted."""

    __tablename__ = "hub_advent_characters"
    __table_args__ = (UniqueConstraint("login", "trial", name="uq_hub_advent_characters_person"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    login: Mapped[str] = mapped_column(String(200))  # the UID of the bank (the SSO), or the login picked with View as
    name: Mapped[str] = mapped_column(String(200))
    character: Mapped[str] = mapped_column(String(30))  # a key of avatars.HEADS
    head: Mapped[str] = mapped_column(String(30), default="", server_default="")
    trial: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # a tech admin before the 9th
    answered_at: Mapped[datetime] = mapped_column(DateTime)
    adopted_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class TourScore(Base):
    """The best game of a person at the delivery round, the game of the 12-13 door of the advent calendar (migration 0035,
    tournee.py): one per person, and one more for the trials of a tech admin before its day. Never deleted."""

    __tablename__ = "hub_tour_scores"
    __table_args__ = (UniqueConstraint("login", "trial", name="uq_hub_tour_person"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    login: Mapped[str] = mapped_column(String(200))
    name: Mapped[str] = mapped_column(String(200))
    score: Mapped[int] = mapped_column(Integer)
    deliveries: Mapped[int] = mapped_column(Integer)
    calm: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # the best game was a calm one
    trial: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    games: Mapped[int] = mapped_column(Integer, default=1, server_default="1")  # the games kept, whatever their score
    reached_at: Mapped[datetime] = mapped_column(DateTime)  # when the best score was reached: the first one wins a tie
    played_at: Mapped[datetime] = mapped_column(DateTime)


class MachineSample(Base):
    """What the server of the hub looked like at one moment (Bruno, 01/12/2026: « être capable de monitorer aussi la
    machine », « la taille de la base »): processor, memory and disk of the machine the hub runs on, size of its
    database, one row every machine.EVERY seconds, kept machine.KEPT_DAYS days (migration 0026). Shown on the weather
    page of the CTO Office Portal. A value the hub cannot read there stays empty."""

    __tablename__ = "hub_machine_samples"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    taken_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    cpu: Mapped[Optional[float]] = mapped_column(Float)  # % of the processors, averaged since the reading before
    load: Mapped[Optional[float]] = mapped_column(Float)  # load average over a minute
    cores: Mapped[Optional[int]] = mapped_column(Integer)
    memory_used: Mapped[Optional[int]] = mapped_column(BigInteger)  # bytes
    memory_total: Mapped[Optional[int]] = mapped_column(BigInteger)
    disk_used: Mapped[Optional[int]] = mapped_column(BigInteger)  # the disk of DATA_DIR
    disk_total: Mapped[Optional[int]] = mapped_column(BigInteger)
    uptime: Mapped[Optional[float]] = mapped_column(Float)  # seconds since the machine started
    base_bytes: Mapped[Optional[int]] = mapped_column(BigInteger)
    base_connections: Mapped[Optional[int]] = mapped_column(Integer)
    base_cache: Mapped[Optional[float]] = mapped_column(Float)  # % of the blocks read from memory (PostgreSQL)
    schemas: Mapped[str] = mapped_column(Text, default="{}")  # JSON {schema: bytes}: the weight of each application


class AccessRefusal(Base):
    """One coming without rights to an application, read in its technical journal by the hub (bnp_shared.logs.no_rights,
    the dashboard of the tech admin, Bruno 07/12/2026: « personnes non autorisées essayant d'accéder (on a l'info dans les
    logs déjà) »). rank: its place among the refusals written in the same second, so that two attempts count two and a
    second reading of the same lines adds nothing (migration 0041). Kept refus.KEPT_DAYS days."""

    __tablename__ = "hub_access_refusals"
    __table_args__ = (UniqueConstraint("project", "env", "at", "uid", "rank", name="uq_hub_access_refusal"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project: Mapped[str] = mapped_column(String(100))
    env: Mapped[str] = mapped_column(String(10))
    at: Mapped[datetime] = mapped_column(DateTime, index=True)
    rank: Mapped[int] = mapped_column(Integer, default=0)
    uid: Mapped[str] = mapped_column(String(200), default="")
    login: Mapped[str] = mapped_column(String(200), default="")
    name: Mapped[str] = mapped_column(String(200), default="")
    why: Mapped[str] = mapped_column(String(300), default="")


class WeatherSample(Base):
    """The weather of one application in production at one moment, as the weather page judges it (vitrine.judged), one
    row every five minutes (meteo_heures.py, Bruno 07/12/2026: « le monitoring de la prod live vue jour », the true
    weather of each hour). Kept meteo_heures.KEPT_DAYS days (migration 0042)."""

    __tablename__ = "hub_weather_samples"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    taken_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    project: Mapped[str] = mapped_column(String(100))
    state: Mapped[str] = mapped_column(String(20))
    ms: Mapped[Optional[int]] = mapped_column(Integer)
    errors: Mapped[Optional[int]] = mapped_column(Integer)


class LlmModel(Base):
    """A model the gateway of the language model of the bank offers, or offered (passerelle.py, Bruno 07/12/2026: « on
    ne sait pas quels modèles sont disponibles, ni s'ils répondent »): seen at /models for the first and the last time,
    withdrawn when it left the list (empty while it is there), and its card, filled by the tech admin (migration 0040).
    Never deleted: a model that comes back finds its card."""

    __tablename__ = "hub_llm_models"

    name: Mapped[str] = mapped_column(String(200), primary_key=True)
    first_seen: Mapped[datetime] = mapped_column(DateTime)
    last_seen: Mapped[datetime] = mapped_column(DateTime)
    gone_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    kind: Mapped[str] = mapped_column(String(20), default="", server_default="")  # passerelle.KINDS, "" = not said
    uses: Mapped[str] = mapped_column(Text, default="[]", server_default="[]")  # JSON of passerelle.USES keys
    context: Mapped[Optional[int]] = mapped_column(Integer)  # tokens
    score: Mapped[Optional[float]] = mapped_column(Float)
    note: Mapped[str] = mapped_column(Text, default="", server_default="")
    changed_by: Mapped[str] = mapped_column(String(200), default="", server_default="")
    changed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    # Migration 0043 (Baptiste Cuchet, 07/12/2026): the size in billions of parameters when the name does not say it, the
    # knowledge cut-off (YYYY-MM), the modalities (JSON of passerelle.MODALITIES)
    size: Mapped[Optional[float]] = mapped_column(Float)
    cutoff: Mapped[str] = mapped_column(String(7), default="", server_default="")
    modalities: Mapped[str] = mapped_column(Text, default="[]", server_default="[]")


class LlmSample(Base):
    """One reading of the gateway (passerelle.read, every machine.EVERY seconds): the list /models (model "") or the call
    of one token to a model the applications use; ok, milliseconds, and a short reason, never the text of the error
    (absent, lent, refus, erreur). Kept passerelle.KEPT_DAYS days (migration 0040)."""

    __tablename__ = "hub_llm_samples"
    __table_args__ = (Index("ix_hub_llm_samples_model_id", "model", "id"),)  # the last sample of each model (passerelle)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    taken_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    model: Mapped[str] = mapped_column(String(200), default="", server_default="")
    ok: Mapped[bool] = mapped_column(Boolean)
    ms: Mapped[Optional[int]] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(20), default="", server_default="")


class LlmEvent(Base):
    """A model that arrived in the gateway, was withdrawn from it or came back (migration 0040). Never deleted."""

    __tablename__ = "hub_llm_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model: Mapped[str] = mapped_column(String(200))
    what: Mapped[str] = mapped_column(String(10))  # arrive | retire | revient
    at: Mapped[datetime] = mapped_column(DateTime)


class AdventHeart(Base):
    """One of the three hearts of a person, on a door of the advent calendar (election.py, migration 0034). A heart moved
    changes door; a heart taken back stays, on no door (0)."""

    __tablename__ = "hub_advent_hearts"
    __table_args__ = (UniqueConstraint("login", "slot", "trial", name="uq_hub_advent_heart"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    login: Mapped[str] = mapped_column(String(200))  # the UID of the bank (the SSO), or the login picked with View as
    slot: Mapped[int] = mapped_column(Integer)  # 1 to election.HEARTS
    door: Mapped[int] = mapped_column(Integer)  # the day of the door, 0 when taken back
    trial: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # a tech admin before the 11th
    changed_at: Mapped[datetime] = mapped_column(DateTime)


class AdventAnswer(Base):
    """What a person answered to a statement of « Vrai ou faux : l'IA » (vrai_faux.py, migration 0034): the first answer
    stays."""

    __tablename__ = "hub_advent_answers"
    __table_args__ = (UniqueConstraint("login", "statement", "trial", name="uq_hub_advent_answer"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    login: Mapped[str] = mapped_column(String(200))
    statement: Mapped[str] = mapped_column(String(40))  # the key of vrai_faux.STATEMENTS
    said: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)  # None: a trial started again
    trial: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # a tech admin before the 23rd
    answered_at: Mapped[datetime] = mapped_column(DateTime)


class Question(Base):
    """A question to the PO of an application of the CTO Office Portal, the 10th door of the advent calendar (migration
    0032, questions.py). Read by its author, the PO and the tech admin; in the frequent questions of the application only
    once the PO published it, without its author. Never deleted."""

    __tablename__ = "hub_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project: Mapped[str] = mapped_column(String(60), index=True)
    login: Mapped[str] = mapped_column(String(200), index=True)  # the UID of the bank (the SSO), or the login of View as
    name: Mapped[str] = mapped_column(String(200))
    text: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(60), default="portail", server_default="portail")  # where it was asked from
    trial: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # by a tech admin before the 10th
    asked_at: Mapped[datetime] = mapped_column(DateTime)
    answer: Mapped[str] = mapped_column(Text, default="", server_default="")
    answered_by: Mapped[str] = mapped_column(String(200), default="", server_default="")
    answered_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime)  # when its author last read it answered
    public_text: Mapped[str] = mapped_column(Text, default="", server_default="")  # the question as the PO published it
    published_by: Mapped[str] = mapped_column(String(200), default="", server_default="")
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime)  # None: not in the frequent questions


class AccessRequest(Base):
    """The access to an application a person asks its PO for, from the CTO Office Portal, the 19th door of the advent
    calendar (migration 0033, acces_demandes.py). The hub opens nothing: the PO does it in the application. Never deleted."""

    __tablename__ = "hub_access_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project: Mapped[str] = mapped_column(String(60), index=True)
    login: Mapped[str] = mapped_column(String(200), index=True)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(200), default="", server_default="")
    reason: Mapped[str] = mapped_column(Text)
    trial: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # by a tech admin before the 19th
    asked_at: Mapped[datetime] = mapped_column(DateTime)
    state: Mapped[str] = mapped_column(String(20), default="attente", server_default="attente")  # acces_demandes.STATES
    word: Mapped[str] = mapped_column(Text, default="", server_default="")  # of the PO, with their decision
    decided_by: Mapped[str] = mapped_column(String(200), default="", server_default="")
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    opened_by: Mapped[str] = mapped_column(String(200), default="", server_default="")
    opened_at: Mapped[Optional[datetime]] = mapped_column(DateTime)  # the PO says they opened it in the application


class HelpRequest(Base):
    """A problem reported or a question asked to the PO, from a screen of an application (14th door of the advent
    calendar, espace.py, migration 0038). Read by the PO of the project and the tech admin; a trial: the tech admin before
    the day."""

    __tablename__ = "hub_help_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    app: Mapped[str] = mapped_column(String(60))
    project: Mapped[str] = mapped_column(String(60))
    kind: Mapped[str] = mapped_column(String(20))  # espace.KINDS
    word: Mapped[str] = mapped_column(Text)
    screen: Mapped[str] = mapped_column(String(120), default="", server_default="")  # its entry of the menu
    path: Mapped[str] = mapped_column(String(300), default="", server_default="")
    version: Mapped[str] = mapped_column(String(40), default="", server_default="")
    env: Mapped[str] = mapped_column(String(20), default="", server_default="")
    login: Mapped[str] = mapped_column(String(200))
    name: Mapped[str] = mapped_column(String(200))
    trial: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    sent_at: Mapped[datetime] = mapped_column(DateTime)
    done_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    done_by: Mapped[Optional[str]] = mapped_column(String(200))


class Preference(Base):
    """The theme and the language a person chose, in the hub or in any application (16th door, migration 0039); "" = none
    chosen."""

    __tablename__ = "hub_preferences"

    login: Mapped[str] = mapped_column(String(200), primary_key=True)
    theme: Mapped[str] = mapped_column(String(20), default="", server_default="")
    language: Mapped[str] = mapped_column(String(5), default="", server_default="")
    changed_at: Mapped[datetime] = mapped_column(DateTime)


class NewsSeen(Base):
    """The last version of an application whose news a person was shown (17th door, migration 0039)."""

    __tablename__ = "hub_news_seen"

    login: Mapped[str] = mapped_column(String(200), primary_key=True)
    app: Mapped[str] = mapped_column(String(60), primary_key=True)
    version: Mapped[str] = mapped_column(String(40))
    delivery: Mapped[int] = mapped_column(Integer)
    seen_at: Mapped[datetime] = mapped_column(DateTime)


class AiTool(Base):
    """A tool of the page « AI at the bank » of the CTO Office Portal (door of 18 December 2026, migration 0037), typed by
    the tech admin in both languages; removed: the row stays, shown to nobody."""

    __tablename__ = "hub_ai_tools"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120))
    needs: Mapped[str] = mapped_column(String(200), default="", server_default="")  # codes of outils_ia.NEEDS, « , » between
    purpose: Mapped[str] = mapped_column(Text, default="", server_default="")
    purpose_en: Mapped[str] = mapped_column(Text, default="", server_default="")
    audience: Mapped[str] = mapped_column(Text, default="", server_default="")
    audience_en: Mapped[str] = mapped_column(Text, default="", server_default="")
    example: Mapped[str] = mapped_column(Text, default="", server_default="")
    example_en: Mapped[str] = mapped_column(Text, default="", server_default="")
    access: Mapped[str] = mapped_column(Text, default="", server_default="")
    access_en: Mapped[str] = mapped_column(Text, default="", server_default="")
    allowed: Mapped[str] = mapped_column(Text, default="", server_default="")
    allowed_en: Mapped[str] = mapped_column(Text, default="", server_default="")
    forbidden: Mapped[str] = mapped_column(Text, default="", server_default="")
    forbidden_en: Mapped[str] = mapped_column(Text, default="", server_default="")
    link: Mapped[str] = mapped_column(String(500), default="", server_default="")
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    changed_by: Mapped[str] = mapped_column(String(200))
    changed_at: Mapped[datetime] = mapped_column(DateTime)
    removed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class AiNote(Base):
    """A golden rule of that page (kind regle), or what one of our applications does with AI (kind appli, project)."""

    __tablename__ = "hub_ai_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(10))
    project: Mapped[str] = mapped_column(String(60), default="", server_default="")
    text: Mapped[str] = mapped_column(Text)
    text_en: Mapped[str] = mapped_column(Text)
    link: Mapped[str] = mapped_column(String(500), default="", server_default="")
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    changed_by: Mapped[str] = mapped_column(String(200))
    changed_at: Mapped[datetime] = mapped_column(DateTime)
    removed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class Idea(Base):
    """An idea of the idea box of the CTO Office Portal, the 7th door of the advent calendar: a sentence, a word of
    explanation if one likes, for an application or for a new one (project ""), signed; the answer of the PO (migration
    0030). Taken back: the row stays, shown to nobody."""

    __tablename__ = "hub_ideas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project: Mapped[str] = mapped_column(String(60), default="", server_default="")  # "" = a new application
    login: Mapped[str] = mapped_column(String(200))  # the UID of the bank (the SSO), or the login picked with View as
    name: Mapped[str] = mapped_column(String(200))  # as known when the idea was dropped
    sentence: Mapped[str] = mapped_column(String(200))  # idees.SENTENCE_MAX, checked by idees
    why: Mapped[str] = mapped_column(String(800), default="", server_default="")
    trial: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # dropped by a tech admin before the 7th
    dropped_at: Mapped[datetime] = mapped_column(DateTime)
    changed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    state: Mapped[str] = mapped_column(String(20), default="", server_default="")  # idees.STATES, "" = no answer yet
    answer: Mapped[str] = mapped_column(String(600), default="", server_default="")
    answered_by: Mapped[str] = mapped_column(String(200), default="", server_default="")
    answered_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    removed_by: Mapped[str] = mapped_column(String(200), default="", server_default="")
    removed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class IdeaSupport(Base):
    """« Me too »: one person supports one idea (migration 0030). Taken back: the row stays, counted no more."""

    __tablename__ = "hub_idea_supports"
    __table_args__ = (UniqueConstraint("idea_id", "login", name="uq_hub_idea_supports_person"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    idea_id: Mapped[int] = mapped_column(ForeignKey("hub_ideas.id"))
    login: Mapped[str] = mapped_column(String(200))
    name: Mapped[str] = mapped_column(String(200))
    given_at: Mapped[datetime] = mapped_column(DateTime)
    removed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
