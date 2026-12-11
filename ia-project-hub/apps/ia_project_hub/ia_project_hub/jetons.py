"""The personal tokens of the tech admins (24/11/2026).

Bruno: Cockpit, on the workstation, sends the zip of a delivery to the Release page and asks for dev on its own, as soon
as it installed the delivery, with the same audit and the same journal as a zip dropped by hand. The production hub
signs people in through the SSO of the bank, which a tool cannot go through: the tool presents a token instead
(Authorization: Bearer), created by the tech admin on the hub, personal so that the audit names them (the monitoring
token is the server's, it names nobody). The token is shown once; only its SHA-256 is kept (a random token of 256 bits
needs no slow hash). A revoked token stays in the table, with who revoked it and when.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime
from typing import List, Mapping, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from ia_project_hub.access import AdminError, User
from ia_project_hub.models import PersonalToken

PREFIX = "hub_"  # a token of the hub is recognised at a glance (in a configuration file, in a leak)
LABEL_MAX = 80
SCHEME = "bearer"


def digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create(db: Session, user: User, label: str, now: datetime) -> Tuple[PersonalToken, str]:
    """A new token for this person, and the token itself, never kept: to show once."""
    label = " ".join(label.split())[:LABEL_MAX]
    if not label:
        raise AdminError("Nommer le jeton (par exemple : Cockpit du Mac).")
    if not user.login:
        raise AdminError("Un jeton est celui d'une personne identifiée.")
    token = PREFIX + secrets.token_urlsafe(32)
    row = PersonalToken(login=user.login, name=user.name, label=label, digest=digest(token), hint=token[:10], created_at=now, revoked_by="")
    db.add(row)
    db.flush()
    return row, token


def presented(headers: Mapping[str, str]) -> str:
    """The token of Authorization: Bearer <token>, "" without one."""
    scheme, _, value = (headers.get("authorization") or "").strip().partition(" ")
    return value.strip() if scheme.lower() == SCHEME else ""


def find(db: Session, token: str, now: datetime) -> Optional[PersonalToken]:
    """The token presented, when it is one of the hub and not revoked; its last use noted (the caller commits)."""
    if not token.startswith(PREFIX):
        return None
    wanted = digest(token)
    row = db.scalar(select(PersonalToken).where(PersonalToken.digest == wanted))
    if row is None or row.revoked_at is not None or not hmac.compare_digest(row.digest, wanted):
        return None
    row.used_at = now
    return row


def revoke(db: Session, token_id: int, user: User, now: datetime) -> PersonalToken:
    """A tech admin revokes a token: theirs, or that of a person who no longer needs it."""
    row = db.get(PersonalToken, token_id)
    if row is None:
        raise AdminError("Jeton inconnu.")
    if row.revoked_at is not None:
        raise AdminError("Ce jeton est déjà révoqué.")
    row.revoked_at, row.revoked_by = now, user.name
    return row


def listed(db: Session) -> List[PersonalToken]:
    """Every token, the active ones first, the most recent first."""
    rows = db.scalars(select(PersonalToken).order_by(PersonalToken.created_at.desc(), PersonalToken.id.desc())).all()
    return sorted(rows, key=lambda row: row.revoked_at is not None)
