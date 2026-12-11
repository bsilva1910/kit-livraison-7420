"""The season of the Seasonal theme, chosen by the tech admin for everybody (kit 0.13.0, 30/10/2026).

Bruno: « plusieurs thèmes seraient disponibles et on pourrait assigner le thème dans les settings d'IA Hub pour définir
le thème associé à seasonal pour tout le monde ». The person picks Seasonal in the account menu (Clair / Sombre /
Saison) of the hub or of an application; which season it shows is set here, on the Thème de saison screen of the Tech
admin menu: Automatique (the calendar of the kit), a season, or Aucune (Seasonal then shows the light theme).

The hub answers it at /saison.json, open to anyone and to the pages of the other applications (their browser reads it:
Access-Control-Allow-Origin *; nothing in it but the name of a season). Each application names that address in its
pages (bnp_ui.season.source(HUB_URL)); the hub names its own (pages.seasoned).
"""

from __future__ import annotations

from datetime import datetime
from typing import Dict, Optional

from bnp_ui import season as kit_season
from sqlalchemy.orm import Session

from ia_project_hub.access import AdminError, User
from ia_project_hub.models import Setting

KEY = "saison"


def stored(db: Session) -> Optional[Setting]:
    """The row of the choice, to say who set it and when; None while nobody did."""
    return db.get(Setting, KEY)


def read(db: Session) -> str:
    """The choice of the tech admin: auto, none or a season; auto while nothing is stored, and for a season the kit no
    longer knows."""
    row = stored(db)
    return kit_season.answer(row.value if row is not None else kit_season.AUTO)["season"]


def answer(db: Session) -> Dict[str, str]:
    """The body of /saison.json."""
    return kit_season.answer(read(db))


def save(db: Session, choice: str, by: User, now: datetime) -> None:
    if not kit_season.known(choice):
        raise AdminError("Thème de saison inconnu : %s", choice[:40])
    row = stored(db)
    if row is None:
        db.add(Setting(key=KEY, value=choice, changed_by=by.name or by.login, changed_at=now))
    else:
        row.value, row.changed_by, row.changed_at = choice, by.name or by.login, now
