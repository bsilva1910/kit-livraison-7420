"""The hub on the shared rights contract (07/12/2026, spec 2026-12-07-droits-partages-design.md, task 10): it serves
/health/droits/* for itself, like any application, over hub_people and hub_po_projects, so that its own rights are
managed from the same screens as the others.

Two roles: PO (one dimension of its own, the projects of the hub, chosen from a list) and Lecteur. The tech admin is never
given here: TECH_ADMINS only (30/11 and 01/12/2026), and a UID of TECH_ADMINS is neither shown nor changed. PO is an admin
role of the catalogue: only a tech admin of the hub gives or takes it (a PO of the hub project would otherwise make others
PO of every project). One role per person, as on the Access rights screen: giving one replaces the other. A role taken away
keeps its row (ended_at, hub_role_history); given back, the row is opened again. Reasons in English, like the shared layer.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Callable, Dict, Iterable, List, Mapping, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from bnp_shared.access import AccessError, RoleCatalog
from bnp_shared.droits import By, Dimension, Holding
from ia_project_hub import access, langue
from ia_project_hub.models import Person, RoleHistory

APP = "ia-project-hub"
PROJECT = Dimension("project", "Projets", "own", "list", True)
CATALOG = RoleCatalog(
    labels={access.PO: "PO", access.READER: "Lecteur"},
    dimensions={access.PO: (PROJECT,)},
    admin_roles=(access.PO,),
)


class HubStore:
    """The Store of bnp_shared.droits for the hub. session: opens a Session; projects: the projects of the hub (key ->
    name); tech_admins: TECH_ADMINS; at: the moment written (naive, the clock of the hub)."""

    def __init__(
        self,
        session: Callable[[], Session],
        projects: Callable[[], Mapping[str, str]],
        tech_admins: Iterable[str],
        at: Callable[[], datetime],
    ) -> None:
        self.session, self.projects, self.at = session, projects, at
        self.tech_admins = {t for t in tech_admins if t}

    def values(self, dimension: str, q: str) -> List[Tuple[str, str]]:
        if dimension != PROJECT.code:
            raise AccessError("This application has no values for %s" % dimension)
        return sorted(self.projects().items(), key=lambda x: x[1].lower())

    def _holding(self, db: Session, row: Person, projects: Dict[str, set], history: Optional[RoleHistory]) -> Optional[Holding]:
        if row.login in self.tech_admins:
            return None
        if row.ended_at is None:
            user = access._user(db, row, projects)
            role, perimeter = user.role, ({PROJECT.code: sorted(user.po_projects)} if user.role == access.PO else {})
        elif history is not None:  # taken away: the role and perimeter it ended with
            role, perimeter = history.role, json.loads(history.perimeter or "{}")
        else:
            role, perimeter = access._role(row, projects.get(row.login, ())), {}
        return Holding(
            row.login,
            row.name,
            row.email or "",
            row.ended_at is None,
            role,
            perimeter,
            row.granted_by or "",
            row.granted_at or row.created_at,
            row.ended_at,
        )

    def _read(self, db: Session, uid: Optional[str]) -> List[Holding]:
        query = select(Person)
        if uid is not None:
            query = query.where(Person.login == uid)
        rows = list(db.scalars(query.order_by(Person.login)))
        logins = [r.login for r in rows]
        projects = access._projects_of(db, logins if uid is not None else None)
        ended = [r.login for r in rows if r.ended_at is not None]
        last: Dict[str, RoleHistory] = {}
        if ended:
            history = select(RoleHistory).where(RoleHistory.uid.in_(ended), RoleHistory.action == "retirer").order_by(RoleHistory.id)
            last = {h.uid: h for h in db.scalars(history)}
        found = (self._holding(db, r, projects, last.get(r.login)) for r in rows)
        return [h for h in found if h is not None]

    def holders(self) -> List[Holding]:
        with self.session() as db:
            return self._read(db, None)

    def holding(self, uid: str) -> List[Holding]:
        with self.session() as db:
            return self._read(db, access.uid_of(uid))

    def _checked(self, uid: str, by: By) -> str:
        login = access.uid_of(uid)
        if not access.is_uid(login):
            raise AccessError("%s is not a UID" % login)
        if login in self.tech_admins:
            raise AccessError("%s is tech admin by TECH_ADMINS" % login)
        if login == access.uid_of(by.uid):
            raise AccessError("Nobody changes their own rights")
        return login

    def grant(self, uid: str, name: str, email: str, role: str, perimeter: Dict[str, List[str]], by: By) -> Holding:
        login = self._checked(uid, by)
        wanted = perimeter.get(PROJECT.code, []) if role == access.PO else []
        known = self.projects()
        unknown = [p for p in wanted if p not in known]
        if unknown:
            raise AccessError("unknown project: %s" % ", ".join(unknown[:5]))
        who = access.person(by.uid, by.name)
        with self.session() as db:
            now = access.held(db, db.get(Person, login))
            if by.as_ != "tech_admin" and now is not None and now[0] == access.PO:
                # giving a role replaces the one held: a PO would otherwise make another PO a reader
                raise AccessError("a PO cannot change the role of another PO")
            try:
                access.declare(db, self.at(), login, name, role, wanted, known, by=who, email=email, by_as=by.as_)
            except access.AdminError as exc:  # an e-mail that is not one
                english = langue.t(langue.EN, exc.text)  # the contract speaks English; the text of the hub is French
                raise AccessError("refused: %s" % (english % exc.values if exc.values else english)) from None
            db.commit()
            return self._read(db, login)[0]

    def revoke(self, uid: str, role: str, by: By) -> None:
        login = self._checked(uid, by)
        with self.session() as db:
            row = db.get(Person, login)
            now = access.held(db, row)
            if row is None or now is None or now[0] != role:
                return  # already taken away, or another role: nothing to do (a retry from the hub)
            access.end(db, row, (by.name or by.uid)[:200], by.as_, self.at())
            db.commit()
