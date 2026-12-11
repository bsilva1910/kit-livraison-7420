"""The true weather of each hour of the day, for the dashboard of the tech admin (Bruno, 07/12/2026: « le monitoring de la
prod live vue jour », then « vraie météo par heure »): the hub keeps the weather of each application in production every
five minutes (vitrine.judged, the same rules as the weather page); an hour takes the worst of its samples, an hour gone by
without a sample is « not read » (the hub was stopped), never green."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Dict, List, Mapping, Optional, Tuple

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ia_project_hub import vitrine
from ia_project_hub.models import WeatherSample

KEPT_DAYS = 7
NOT_READ, TO_COME = "non-lue", "a-venir"
WORST = (vitrine.DOWN, vitrine.DISTURBED, vitrine.UNKNOWN, vitrine.LIGHT, vitrine.AVAILABLE)  # from the worst to the best


def take(db: Session, states: Mapping[str, Tuple[str, Optional[int], Optional[int]]], now: datetime) -> None:
    """One sample of each application: project -> its state, its time to answer, its errors of the last 24 hours."""
    for project, (state, ms, errors) in states.items():
        db.add(WeatherSample(taken_at=now, project=project, state=state, ms=ms, errors=errors))


def purge(db: Session, now: datetime) -> None:
    db.execute(delete(WeatherSample).where(WeatherSample.taken_at < now - timedelta(days=KEPT_DAYS)))


def _worse(a: str, b: str) -> str:
    rank = {state: i for i, state in enumerate(WORST)}
    return a if rank.get(a, len(WORST)) <= rank.get(b, len(WORST)) else b


def day(db: Session, now: datetime) -> Dict[str, List[str]]:
    """Each application sampled today: 24 states, from 0 h to 23 h (one query for all)."""
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    worst: Dict[str, Dict[int, str]] = {}
    for sample in db.scalars(select(WeatherSample).where(WeatherSample.taken_at >= midnight, WeatherSample.taken_at <= now)):
        hours = worst.setdefault(sample.project, {})
        hour = sample.taken_at.hour
        hours[hour] = _worse(hours[hour], sample.state) if hour in hours else sample.state
    return {project: [hours.get(h, NOT_READ if h < now.hour else TO_COME) for h in range(24)] for project, hours in worst.items()}
