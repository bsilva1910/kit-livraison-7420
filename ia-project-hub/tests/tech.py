"""Le tech admin des tests (30/11/2026, Bruno : « tech admin ne peut se donner que via la variable d'environnement et pas
dans l'UI ») : nommé par le réglage TECH_ADMINS seulement, sous l'UID TECH ; déclaré lecteur au nom de Morgan Petit pour
que les écrans le nomment, et pour rien d'autre : depuis le 01/12/2026, un UID de TECH_ADMINS entre en tech admin sans
aucune ligne en base (EX-194). seed-demo ne déclare plus de tech admin."""

from __future__ import annotations

from datetime import datetime

from bnp_shared.db import make_engine, make_session_factory
from ia_project_hub import access

TECH = "TECH"


def nommer_tech(url: str) -> None:
    engine = make_engine(url)
    with make_session_factory(engine)() as db:
        access.declare(db, datetime(2026, 11, 30), TECH, "Morgan Petit", access.READER)
        db.commit()
    engine.dispose()
