"""Who is looking at the portal, and what they may change (roles back on 20/10/2026, Bruno: « deux rôles : reader, aucune
modif possible, lecture seule, et ensuite PO qui peut gérer les exigences », with a technical administrator who manages
the access rights, as in the applications of the kit).

    tech admin   reads everything, manages the people and their rights (Tech admin menu) and the links of the projects
                 (pencil of the Summary tab), the Monitoring and the releases; named by TECH_ADMINS (UIDs of the SSO)
                 and nothing else (30/11/2026, Bruno: « tech admin ne peut se donner que via la variable
                 d'environnement et pas dans l'UI »): the role is never declared on the portal, and a row of
                 hub_people still written tech_admin is read as a reader (a PO with their projects). Nothing in the
                 database either (instruction of 01/12/2026 for every application of the kit): a UID of TECH_ADMINS
                 opens the portal as tech admin without any row (load_user, with_rights), the SSO recognises it before
                 any lookup, and nothing is written for them at their sign-in. PO of every project
                 too (workshop of 21/10/2026): they change the requirements of any project without switching role.
    PO           reads everything, changes the requirements of their projects (hub_po_projects)
    reader       reads everything, changes nothing; somebody the SSO vouches for and nobody declared is a reader

Everybody sees every project, the AI usage included (30/09/2026). The person is the one the SSO of the bank vouched for
(AUTH_MODE=sso, bnp_shared.sso), or the one picked with View as among the people declared (AUTH_MODE=choose, the
workstation and the development server of the bank), by default the first UID of TECH_ADMINS, otherwise anybody, a
reader (30/11/2026: no more fictive tech admin).

People are declared and matched by the UID of the bank (Bruno, 21/10/2026: « on doit bien matcher les gens par UID via
le SSO »): User.login is the UID the SSO gives, its login (PRENOM.NOM) only when it gives none.

The UID only, always (26/10/2026). Damien was PO on the Access rights screen and a reader once signed in: declared under
an identifier that was not his UID, found by nothing, and nothing said so. Bruno: « ce genre d'erreur ne peut pas
arriver », « le matching doit se faire via l'uid systématiquement ». So the SSO person is found under the UID it gives
and nothing else (no more login of the SSO, nor TECH_ADMINS by login); a new person is declared under a UID only
(sso.UID); each sign-in through the SSO is written on the row of the person found (migration 0014), and the screen says
who is declared under something that is not a UID, and who never signed in.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Dict, FrozenSet, Iterable, List, Optional, Set, Tuple

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from bnp_shared import sso
from bnp_shared.auth import normalise_login
from ia_project_hub.models import Person, PoProject, RoleHistory, Setting, UnknownSignIn

LOG = logging.getLogger("ia_project_hub.access")
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
# What a UID copied from a mail or a chat may carry without showing it: spaces of every kind, zero-width characters
INVISIBLE = re.compile(r"[\s\u200b-\u200f\u2060\ufeff]")
EVERYBODY = "Utilisateur"  # the name of somebody nobody names; in English through langue.EN_TEXTES
TECH_ADMIN, PO, READER = "tech_admin", "po", "reader"
# In French, the English in langue.EN_TEXTES; the order of the role switch and of the form
ROLE_LABELS = {TECH_ADMIN: "Tech admin", PO: "PO", READER: "Lecteur"}
# What the Access rights screen declares: the tech admin is given by TECH_ADMINS only (30/11/2026)
DECLARED = {PO: ROLE_LABELS[PO], READER: ROLE_LABELS[READER]}
# The roles of the people declared from 26 to 29/09/2026, still in the database of a server: an administrator is a tech
# admin, nothing written is a PO when they have projects, a reader otherwise.
OLD_ROLES = {"admin": TECH_ADMIN, "reader": READER}


class AccessDenied(Exception):
    pass


class SignInNeeded(Exception):
    """AUTH_MODE=sso and nobody signed in on this browser, or the sign-in expired: app.py sends the browser to the SSO."""


class AdminError(Exception):
    """A refused change, told in French; the screen gives it in the language of the page (text % values)."""

    def __init__(self, text: str, *values: object) -> None:
        super().__init__(text % values if values else text)
        self.text, self.values = text, values


@dataclass(frozen=True)
class User:
    login: str
    name: str
    identity: Optional[sso.Identity] = None  # what the SSO gave, shown in the account menu
    role: str = READER
    po_projects: FrozenSet[str] = field(default_factory=frozenset)
    switched: bool = False  # a tech admin acting with another role (account menu): they may come back to theirs
    from_settings: bool = False  # named by TECH_ADMINS: not changed nor removed on the Access rights screen
    email: str = ""  # given on the Access rights screen or by the SSO: the Teams link of a PO on the Summary tab
    seen_at: Optional[datetime] = None  # their last sign-in through the SSO (migration 0014); None: never signed in
    seen_as: str = ""  # what the SSO gave then (UID, user name, e-mail): what to compare with a declaration
    given_name: str = ""  # the first and last names as the SSO gave them (migration 0016); "" until a sign-in
    family_name: str = ""

    @property
    def first_last(self) -> Tuple[str, str]:
        """The first name and the last name: those the SSO gave, otherwise the name typed on the Access rights screen
        split at its first space (« Camille Durand » : Camille, Durand), the whole of it as the last name when it has
        none. What a-livrer.json says of a PO (Bruno, 28/10/2026)."""
        if self.given_name or self.family_name:
            return self.given_name, self.family_name
        first, _, last = self.name.strip().partition(" ")
        return (first, last.strip()) if last else ("", first)

    @property
    def is_uid(self) -> bool:
        """Declared under a UID of the bank: the SSO can find them (a demonstration login is only picked with View as)."""
        return is_uid(self.login)

    @property
    def is_tech_admin(self) -> bool:
        return self.role == TECH_ADMIN

    @property
    def may_switch(self) -> bool:
        return self.is_tech_admin or self.switched

    def may_edit(self, project: str) -> bool:
        """Whether this person changes the requirements of the project: its PO, or a tech admin (PO of every project
        since 21/10/2026)."""
        return self.role == TECH_ADMIN or (self.role == PO and project in self.po_projects)


def is_uid(login: str) -> bool:
    return bool(sso.UID.match(login))


def uid_of(typed: str) -> str:
    """A UID as typed on the Access rights screen, without what it may carry unseen (26/10/2026), as the SSO gives it."""
    return normalise_login(INVISIBLE.sub("", typed))


def person(login: str = "", name: str = "") -> User:
    """The person behind a login, under their name when it is known, or anybody (a reader)."""
    login = normalise_login(login) if login else ""
    return User(login=login, name=name.strip() or login or EVERYBODY)


def signed_in(identity: sso.Identity) -> User:
    """The person the SSO vouched for, known by the UID of the bank (by their login when the SSO gives no UID), named by
    the first and last names of its ID token, otherwise by the name it displays, otherwise by that UID: the author of a
    change of a requirement or of an address."""
    full = ("%s %s" % (identity.given_name, identity.family_name)).strip()
    found = person(identity.uid or identity.login, full or identity.name)
    return User(found.login, found.name, identity)


def _role(person_row: Person, projects: Iterable[str]) -> str:
    """The role declared on the portal: PO or reader. A row written tech_admin (declared before 30/11/2026, or an old
    admin) is not a tech admin any more: only TECH_ADMINS makes one (with_rights); it is left as it is in the database."""
    role = OLD_ROLES.get(person_row.role, person_row.role)
    if role == READER:
        return READER
    return PO if role == PO or list(projects) else READER


def _projects_of(session: Session, logins: Optional[Iterable[str]] = None) -> Dict[str, Set[str]]:
    """The projects of each PO, read once for every person (never one read per person: 26/11/2026)."""
    query = select(PoProject.login, PoProject.project)
    if logins is not None:
        query = query.where(PoProject.login.in_(list(logins)))
    found: Dict[str, Set[str]] = {}
    for login, project in session.execute(query):
        found.setdefault(login, set()).add(project)
    return found


def _user(session: Session, row: Person, projects_of: Optional[Dict[str, Set[str]]] = None) -> User:
    if projects_of is None:
        projects_of = _projects_of(session, [row.login])
    projects = frozenset(projects_of.get(row.login, ()))
    role = _role(row, projects)
    return User(
        login=row.login,
        name=row.name,
        role=role,
        po_projects=projects if role == PO else frozenset(),
        email=row.email or "",
        seen_at=row.seen_at,
        seen_as=row.seen_as or "",
        given_name=row.given_name or "",
        family_name=row.family_name or "",
    )


def _tech_admin(login: str, row: Optional[Person] = None) -> User:
    """A UID of TECH_ADMINS: tech admin with or without a row of hub_people (01/12/2026), under the name declared there
    if any, otherwise under that UID; the role written in the row is never read."""
    return User(
        login=login,
        name=row.name if row is not None else login,
        role=TECH_ADMIN,
        from_settings=True,
        email=(row.email or "") if row is not None else "",
        seen_at=row.seen_at if row is not None else None,
        seen_as=(row.seen_as or "") if row is not None else "",
        given_name=(row.given_name or "") if row is not None else "",
        family_name=(row.family_name or "") if row is not None else "",
    )


def load_user(session: Session, login: str, tech_admins: Iterable[str] = ()) -> Optional[User]:
    """The person declared under that login, with their rights; a login of TECH_ADMINS is a tech admin even when nobody
    is declared under it (01/12/2026). None: nobody declared, and not in the setting."""
    login = normalise_login(login) if login else ""
    if not login:
        return None
    row = session.get(Person, login)
    if login in set(tech_admins):
        return _tech_admin(login, row)
    return _user(session, row) if row is not None and row.ended_at is None else None


def key_of(user: User) -> str:
    """Under what the person is looked for: the UID the SSO gives, never anything else (a person of the SSO without a
    UID is found by nobody: a reader); the login picked with View as without the SSO."""
    return user.identity.uid if user.identity is not None else user.login


def with_rights(session: Session, user: User, tech_admins: Iterable[str]) -> User:
    """The person with their rights: tech admin when TECH_ADMINS names their UID (and only then), with or without a row
    of hub_people; otherwise those declared on the portal under their UID (their name too, unless the SSO gives one), a
    reader when nobody is. The person of the SSO in TECH_ADMINS is recognised before any lookup in the database
    (01/12/2026): the SSO gives their name and e-mail."""
    key = key_of(user)
    if key and key in set(tech_admins):
        if user.identity is not None:
            email = user.identity.email or user.email
        else:  # View as, a personal token: the name declared, if any, otherwise the one already known
            row = session.get(Person, key)
            if row is not None:
                user = replace(user, name=row.name)
            email = (row.email or "") if row is not None else user.email
        return replace(user, role=TECH_ADMIN, po_projects=frozenset(), from_settings=True, email=email)
    declared = load_user(session, key) if key else None
    if declared is not None:
        user = replace(
            user,
            name=user.name if user.identity else declared.name,
            role=declared.role,
            po_projects=declared.po_projects,
            email=declared.email,
        )
    if user.identity and user.identity.email:
        user = replace(user, email=user.identity.email)
    return user


def acting(user: User, role: str, projects: Iterable[str]) -> User:
    """A tech admin acting with another role (Bruno, 20/10/2026: the switch acts, it is not a mere view): as PO of every
    project, or as a reader. Their name still signs what they change."""
    if not user.is_tech_admin or role not in (PO, READER):
        return user
    return replace(user, role=role, po_projects=frozenset(projects) if role == PO else frozenset(), switched=True)


def people(session: Session, tech_admins: Iterable[str] = ()) -> List[User]:
    """The UIDs of TECH_ADMINS first, declared or not, in the order of the setting (01/12/2026: View as lists them at
    the top), then the people declared, by name."""
    projects_of = _projects_of(session)
    rows = {row.login: row for row in session.scalars(select(Person))}
    admins = list(dict.fromkeys(tech_admins))
    rows = {k: r for k, r in rows.items() if r.ended_at is None or k in set(admins)}  # a role taken away: nobody declared
    first = [_tech_admin(login, rows.get(login)) for login in admins]
    others = [_user(session, row, projects_of) for login, row in rows.items() if login not in set(admins)]
    return first + sorted(others, key=lambda u: (u.name.lower(), u.login))


ORIGIN_SCREEN = "Droits d'accès"  # who gave a role when nobody is named (seed-demo, a declaration without its author)

# hub_settings: the people whose row said tech admin, made PO or reader at init-db (30/11/2026), and when
DEMOTED = "tech_admins_base"
ORIGIN = "TECH_ADMINS"


def demote_tech_admins(session: Session, now: datetime) -> List[str]:
    """The rows of hub_people still written tech admin (or admin, 26-29/09/2026) made PO when they have projects,
    reader otherwise (Bruno, 30/11/2026: « le droit ne doit plus exister aussi en base »). Nothing is deleted, the person
    stays; nothing to do the second time. Each one in the technical log and in hub_settings (key DEMOTED, by
    TECH_ADMINS): their right, if they keep one, comes from that setting only. Returns their logins."""
    rows = list(session.scalars(select(Person).where(Person.role.in_([TECH_ADMIN, "admin"]))))
    if not rows:
        return []
    projects_of = _projects_of(session, [row.login for row in rows])
    done = []
    for row in rows:
        row.role = PO if projects_of.get(row.login) else READER
        LOG.info("Role tech admin of %s in hub_people made %s (origin: %s)", row.login, row.role, ORIGIN)
        done.append(row.login)
    kept = session.get(Setting, DEMOTED)
    before = [x for x in (kept.value.split(",") if kept is not None else []) if x]
    value = ",".join(dict.fromkeys(before + done))[:500]
    if kept is None:
        session.add(Setting(key=DEMOTED, value=value, changed_by=ORIGIN, changed_at=now))
    else:
        kept.value, kept.changed_by, kept.changed_at = value, ORIGIN, now
    session.flush()
    return done


def first_tech_admin(session: Session, tech_admins: Iterable[str] = ()) -> Optional[User]:
    """Whom View as opens as when nobody was picked: the first UID of TECH_ADMINS (in the order of the setting); None
    without it, and the portal opens as anybody, a reader. No fictive tech admin any more (30/11/2026)."""
    first = next(iter(tech_admins), None)
    return load_user(session, first, [first]) if first else None


def declare(
    session: Session,
    now: datetime,
    login: str,
    name: str,
    role: str,
    projects: Iterable[str] = (),
    known: Iterable[str] = (),
    by: Optional[User] = None,
    tech_admins: Iterable[str] = (),
    email: str = "",
    uid_only: bool = False,
    by_as: str = "screen",
) -> User:
    """Add a person, or change their name, role, projects and e-mail address (the Teams link of a PO; left empty, the
    one the SSO gave stays). `known` = the projects of the portal (never a typo). uid_only (the Access rights screen): a
    new person is declared under a UID only (over an ended row too); one declared before under something else can still
    be changed, or removed. A sign-in not recognised under that UID is recognised from now on: it leaves the list."""
    login = uid_of(login)
    email = email.strip()
    if email and not EMAIL.fullmatch(email):
        raise AdminError("Adresse e-mail illisible : %s", email)
    if not login:
        raise AdminError("Un UID est nécessaire.")
    before_row = session.get(Person, login)
    if uid_only and not is_uid(login) and (before_row is None or before_row.ended_at is not None):  # an ended row: new
        raise AdminError("%s n'est pas un UID (A12345) : le SSO ne le reconnaîtrait jamais.", login)
    if role == TECH_ADMIN:
        raise AdminError("Le rôle tech admin ne se donne que par le réglage TECH_ADMINS du serveur.")
    if role not in DECLARED:
        raise AdminError("Rôle inconnu : %s.", role)
    if login in set(tech_admins):
        raise AdminError("%s est tech admin par le réglage TECH_ADMINS du serveur.", login)
    wanted = set(projects) if role == PO else set()
    if role == PO and not wanted:
        raise AdminError("Un PO a au moins un projet.")
    unknown = sorted(wanted - set(known)) if known else []
    if unknown:
        raise AdminError("Projet inconnu : %s.", ", ".join(unknown))
    row = session.get(Person, login)
    before = held(session, row)
    if row is None:
        row = Person(login=login, name=name.strip() or login, role=role, created_at=now, email=email or None)
        session.add(row)
    else:
        row.name = name.strip() or row.name
        row.role = role
        row.email = email or row.email
    row.ended_at = None  # a role given back opens the row again (droits partagés, 07/12/2026)
    row.granted_by, row.granted_at = ((by.name or by.login) if by is not None else ORIGIN_SCREEN)[:200], now
    session.flush()
    session.execute(delete(PoProject).where(PoProject.login == login))
    for project in sorted(wanted):
        session.add(PoProject(login=login, project=project))
    session.execute(delete(UnknownSignIn).where(UnknownSignIn.uid == login))
    session.flush()
    found = _user(session, row)
    after = (found.role, {"project": sorted(wanted)} if found.role == PO else {})
    noted(session, login, before, after, row.granted_by, by_as, now)
    return found


def remove(session: Session, login: str, by: User, tech_admins: Iterable[str] = (), now: Optional[datetime] = None) -> None:
    """A person removed is a reader again (anybody the SSO vouches for reads the portal); their row stays, ended."""
    login = normalise_login(login)
    row = session.get(Person, login)
    if row is None or row.ended_at is not None:
        raise AdminError("Personne n'est déclaré sous %s.", login)
    if login == by.login:
        raise AdminError("Un tech admin ne se retire pas lui-même.")
    if login in set(tech_admins):
        raise AdminError("%s est tech admin par le réglage TECH_ADMINS du serveur.", login)
    end(session, row, (by.name or by.login)[:200], "screen", now or datetime.now())


def held(session: Session, row: Optional[Person]) -> Optional[Tuple[str, Dict[str, List[str]]]]:
    """The role a row gives now and its perimeter, or None (no row, or its role taken away)."""
    if row is None or row.ended_at is not None:
        return None
    found = _user(session, row)
    return found.role, ({"project": sorted(found.po_projects)} if found.role == PO else {})


def noted(
    session: Session,
    uid: str,
    before: Optional[Tuple[str, Dict[str, List[str]]]],
    after: Tuple[str, Dict[str, List[str]]],
    by: str,
    by_as: str,
    now: datetime,
) -> None:
    """hub_role_history of a role given or changed (one role per person: another role given ends the one before)."""
    if before is not None and before[0] != after[0]:
        session.add(RoleHistory(uid=uid, role=before[0], perimeter=json.dumps(before[1]), action="retirer", by=by, by_as=by_as, at=now))
        before = None
    action = "donner" if before is None else "modifier"
    replaced = json.dumps(before[1]) if before is not None else None
    session.add(
        RoleHistory(uid=uid, role=after[0], perimeter=json.dumps(after[1]), replaced=replaced, action=action, by=by, by_as=by_as, at=now)
    )


def end(session: Session, row: Person, by: str, by_as: str, now: datetime) -> None:
    """The role of a person taken away: the row stays (ended_at, its projects kept for the history), read as nobody
    declared, a reader; nothing is deleted (droits partagés, 07/12/2026)."""
    before = held(session, row)
    row.ended_at = now
    if before is not None:
        session.add(
            RoleHistory(uid=row.login, role=before[0], perimeter=json.dumps(before[1]), action="retirer", by=by, by_as=by_as, at=now)
        )
    session.flush()


def remember(session: Session, user: User, now: datetime) -> bool:
    """At a sign-in through the SSO, for the person declared under the UID it gives: when, under what (the Access rights
    screen says who never signed in), the e-mail address it gives (the Teams link of a PO) and the first and last names
    apart (a-livrer.json). Somebody nobody declared is not written down: False, and app.py says so in the technical
    log."""
    identity = user.identity
    row = session.get(Person, identity.uid) if identity is not None and identity.uid else None
    if identity is None or row is None or row.ended_at is not None:
        return False
    row.seen_at = now
    row.seen_as = seen_as(identity)
    row.email = identity.email or row.email
    if identity.given_name or identity.family_name:
        row.given_name, row.family_name = identity.given_name[:100], identity.family_name[:100]
    session.execute(delete(UnknownSignIn).where(UnknownSignIn.uid == identity.uid))
    return True


def note_unknown(session: Session, user: User, now: datetime) -> None:
    """A sign-in through the SSO that nobody declared under the UID it gives: kept, with what the SSO gave, for the
    Access rights screen (Damien, 26/10/2026)."""
    identity = user.identity
    if identity is None:
        return
    key = identity.uid or ("-" + identity.login)[:200]
    row = session.get(UnknownSignIn, key)
    if row is None:
        row = UnknownSignIn(key=key, first_at=now, count=0)
        session.add(row)
    row.uid, row.received, row.login = identity.uid, identity.received[:200], identity.login[:200]
    row.name, row.email = user.name[:200], identity.email[:200]
    row.last_at, row.count = now, (row.count or 0) + 1


def unknown_sign_ins(session: Session) -> List[Tuple[UnknownSignIn, Optional[User]]]:
    """The sign-ins nobody declared, the latest first, each with the person declared who looks like them: the same
    e-mail address, user name or name (an ended row never). Damien declared under a UID the SSO does not give is found here."""
    people_rows = list(session.scalars(select(Person).where(Person.ended_at.is_(None))))  # an ended row is nobody
    found = []
    for row in session.scalars(select(UnknownSignIn).order_by(UnknownSignIn.last_at.desc())):
        like = next(
            (
                p
                for p in people_rows
                if (row.email and (p.email or "").strip().lower() == row.email.strip().lower())
                or (row.login and p.login == row.login)
                or (row.name and p.name.strip().lower() == row.name.strip().lower())
            ),
            None,
        )
        found.append((row, _user(session, like) if like is not None else None))
    return found


def seen_as(identity: sso.Identity) -> str:
    """What the SSO gave, in a few words: what to compare with a declaration."""
    parts = ["UID " + identity.uid if identity.uid else "UID ?", identity.received, identity.email]
    return " - ".join(dict.fromkeys(part for part in parts if part))[:200]


def pos_of(session: Session, project: str) -> List[User]:
    """The PO of a project and their co-POs, by name (the tech admins, PO of every project, are not named)."""
    logins = list(session.scalars(select(PoProject.login).where(PoProject.project == project)))
    projects_of = _projects_of(session, logins)
    rows: List[Person] = list(session.scalars(select(Person).where(Person.login.in_(logins), Person.ended_at.is_(None)))) if logins else []
    found = [_user(session, row, projects_of) for row in rows]
    return sorted((u for u in found if u is not None and u.role == PO), key=lambda u: (u.name.lower(), u.login))


# Fictive people of the demonstration (workstation, development server, screen checks): a PO of each kind and a reader;
# never a tech admin (30/11/2026: TECH_ADMINS only).
DEMO: List[Tuple[str, str, str, Tuple[str, ...]]] = [
    ("PO-TPRM", "Camille Durand", PO, ("tprm",)),
    ("PO-OPS", "Julien Moreau", PO, ("govco", "e2e", "snow")),
    ("READER", "Sophie Bernard", READER, ()),
]


def seed_demo(session: Session, now: datetime, known: Iterable[str] = ()) -> bool:
    """The people of the demonstration, on an empty table only: people declared by hand are never touched."""
    if session.scalar(select(Person.login).limit(1)) is not None:
        return False
    names = set(known)
    for login, name, role, projects in DEMO:
        kept = [p for p in projects if not names or p in names]
        if role != PO or kept:
            declare(session, now, login, name, role, kept, names)
    return True
