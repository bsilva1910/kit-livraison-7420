"""The server of the hub, as the weather page of the CTO Office Portal shows it (Bruno, 01/12/2026: « récupérer des
indicateurs de la charge machine, de la machine de prod [...] le CPU, la RAM, l'espace disque, rafraîchi toutes les 5
minutes avec la petite date de refresh », « pareil sur la partie Postgre, la taille de la base »).

Read by the hub itself, from inside its container, without any setting: /proc of a container gives the processors and
the memory of the machine (not of the container), the disk is the one of DATA_DIR (the volume, on the disk of the
machine). The databases are the one of the hub and the one of each application in production, PostgreSQL or SQLite, as
its details say it (Bruno, 03/12/2026: « toutes les db », database of bnp_shared.monitoring.report). A value that cannot be read
there (the Mac of the developer has no /proc) stays empty and the page says so.

    take     one reading, now (the processor averaged since the reading before)
    keep     a reading written, the readings older than KEPT_DAYS removed
    recent   the readings of the last hours, the oldest first
    Sky      what the page draws: the last values, their curves, their state in words
"""

from __future__ import annotations

import json
import os
import shutil
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ia_project_hub.models import MachineSample

EVERY = 300  # seconds between two readings: five minutes
FIRST = 5  # seconds after the start before the first one
KEPT_DAYS = 7
SHOWN_HOURS = 24
CALM, BUSY, TENSE = "calme", "charge", "tendu"
LIMITS = (70.0, 90.0)  # % : calm below the first, busy up to the second, tense beyond


def _proc(name: str, root: Path = Path("/proc")) -> Optional[str]:
    try:
        return (root / name).read_text(encoding="utf-8")
    except OSError:
        return None


class Processor:
    """The share of time the processors of the machine worked, from /proc/stat, between two readings (the first one:
    over a second). Elsewhere (the Mac of the developer): the load average over the processors, as an estimate."""

    def __init__(self, root: Path = Path("/proc"), wait: Callable[[float], None] = time.sleep) -> None:
        self._root = root
        self._wait = wait
        self._before: Optional[Tuple[int, int]] = None
        self._lock = threading.Lock()

    def _counters(self) -> Optional[Tuple[int, int]]:
        found = _proc("stat", self._root)
        if not found or not found.startswith("cpu "):
            return None
        values = [int(x) for x in found.splitlines()[0].split()[1:]]
        idle = values[3] + (values[4] if len(values) > 4 else 0)  # idle + iowait
        return sum(values), idle

    def percent(self) -> Optional[float]:
        with self._lock:
            now = self._counters()
            if now is None:
                return _estimate()
            before = self._before
            if before is None:
                self._wait(1.0)
                before, now = now, self._counters() or now
            self._before = now
            total, idle = now[0] - before[0], now[1] - before[1]
            return round(100.0 * (total - idle) / total, 1) if total > 0 else None


def _estimate() -> Optional[float]:
    try:
        load, cores = os.getloadavg()[0], os.cpu_count() or 1
    except OSError:
        return None
    return round(min(100.0, 100.0 * load / cores), 1)


def memory(root: Path = Path("/proc")) -> Tuple[Optional[int], Optional[int]]:
    """(used, total) in bytes, from /proc/meminfo (used = total - available); (None, None) without it."""
    found = _proc("meminfo", root)
    if not found:
        return None, None
    values: Dict[str, int] = {}
    for line in found.splitlines():
        name, _, rest = line.partition(":")
        parts = rest.split()
        if parts and parts[0].isdigit():
            values[name] = int(parts[0]) * 1024
    total, available = values.get("MemTotal"), values.get("MemAvailable")
    if not total or available is None:
        return None, total
    return total - available, total


def uptime(root: Path = Path("/proc")) -> Optional[float]:
    found = _proc("uptime", root)
    try:
        return float(found.split()[0]) if found else None
    except ValueError:
        return None


def disk(folder: str) -> Tuple[Optional[int], Optional[int]]:
    """(used, total) in bytes of the disk that holds folder (DATA_DIR)."""
    try:
        usage = shutil.disk_usage(folder if os.path.isdir(folder) else ".")
    except OSError:
        return None, None
    return usage.total - usage.free, usage.total


@dataclass
class Database:
    size: Optional[int] = None
    connections: Optional[int] = None
    cache: Optional[float] = None
    schemas: Dict[str, int] = field(default_factory=dict)


def base_of(found: object, owner: str) -> Optional[Dict[str, Any]]:
    """What the details of an application say of its database, when it is one; a SQLite file takes its name."""
    if not isinstance(found, dict) or not isinstance(found.get("size"), int) or found.get("kind") not in ("postgresql", "sqlite"):
        return None
    return {**found, "owner": owner}


def merged(bases: Iterable[Mapping[str, Any]]) -> Database:
    """Every database as one: a PostgreSQL base several applications share counts once (the last one read), a SQLite
    file for each application; the weights say the schemas of each base and each file."""
    postgres: Dict[str, Mapping[str, Any]] = {}
    out, total = Database(), 0
    for base in bases:
        if base["kind"] == "sqlite":
            out.schemas["%s (SQLite)" % base["owner"]] = int(base["size"])
            total += int(base["size"])
        else:
            postgres[str(base.get("name") or "")] = base
    for name, base in postgres.items():
        total += int(base["size"])
        schemas = base.get("schemas")
        if not schemas:  # too long to weigh there: the base as a whole
            out.schemas["PostgreSQL %s" % name] = int(base["size"])
        for schema, weight in (schemas if isinstance(schemas, dict) else {}).items():
            out.schemas["%s (PostgreSQL %s)" % (schema, name)] = int(weight)
    counts = [int(b["connections"]) for b in postgres.values() if isinstance(b.get("connections"), int)]
    hits = [float(b["cache"]) for b in postgres.values() if isinstance(b.get("cache"), (int, float))]
    out.size = total if out.schemas or postgres else None
    out.connections = sum(counts) if counts else None
    out.cache = round(min(hits), 1) if hits else None
    return out


def take(found: Database, data_dir: str, processor: Processor, now: datetime, root: Path = Path("/proc")) -> MachineSample:
    """One reading of the machine and of the databases, not yet written."""
    used, total = memory(root)
    disk_used, disk_total = disk(data_dir)
    try:
        load: Optional[float] = round(os.getloadavg()[0], 2)
    except OSError:
        load = None
    return MachineSample(
        taken_at=now.replace(microsecond=0),
        cpu=processor.percent(),
        load=load,
        cores=os.cpu_count(),
        memory_used=used,
        memory_total=total,
        disk_used=disk_used,
        disk_total=disk_total,
        uptime=uptime(root),
        base_bytes=found.size,
        base_connections=found.connections,
        base_cache=found.cache,
        schemas=json.dumps(found.schemas, sort_keys=True),
    )


def keep(db: Session, sample: MachineSample) -> None:
    db.add(sample)
    db.execute(delete(MachineSample).where(MachineSample.taken_at < sample.taken_at - timedelta(days=KEPT_DAYS)))
    db.commit()


def recent(db: Session, now: datetime, hours: int = SHOWN_HOURS) -> List[MachineSample]:
    query = select(MachineSample).where(MachineSample.taken_at >= now - timedelta(hours=hours))
    return list(db.scalars(query.order_by(MachineSample.taken_at)))


# What the page draws ---------------------------------------------------------------------------------------------------


def state_of(percent: Optional[float]) -> str:
    if percent is None:
        return ""
    return CALM if percent < LIMITS[0] else BUSY if percent < LIMITS[1] else TENSE


def share(used: Optional[int], total: Optional[int]) -> Optional[float]:
    return round(100.0 * used / total, 1) if used is not None and total else None


WIDTH, HEIGHT = 240, 48


def curve(
    points: Sequence[Tuple[datetime, Optional[float]]], start: datetime, end: datetime, top: Optional[float] = 100.0
) -> Dict[str, str]:
    """The line and the area of a small curve (SVG paths in a WIDTH x HEIGHT box), the time from start to end; a gap of
    more than three readings cuts the line. top None: the highest value is the top (the size of the database)."""
    known = [(when, value) for when, value in points if value is not None]
    if not known or end <= start:
        return {"ligne": "", "aire": ""}
    high = top if top is not None else max(v for _, v in known) * 1.15 or 1.0
    low = 0.0 if top is not None else min(v for _, v in known) * 0.85
    span = (end - start).total_seconds()

    def xy(when: datetime, value: float) -> Tuple[float, float]:
        x = WIDTH * max(0.0, min(1.0, (when - start).total_seconds() / span))
        y = HEIGHT - 2 - (HEIGHT - 4) * max(0.0, min(1.0, (value - low) / ((high - low) or 1.0)))
        return round(x, 1), round(y, 1)

    pieces: List[List[Tuple[float, float]]] = []
    before: Optional[datetime] = None
    for when, value in known:
        if before is None or (when - before).total_seconds() > 3 * EVERY + 60:
            pieces.append([])
        pieces[-1].append(xy(when, value))
        before = when
    line, area = [], []
    for piece in pieces:
        if len(piece) == 1:
            piece = [(max(0.0, piece[0][0] - 1), piece[0][1]), piece[0]]
        line.append("M" + " L".join("%s %s" % p for p in piece))
        area.append("M%s %s L" % (piece[0][0], HEIGHT) + " L".join("%s %s" % p for p in piece) + " L%s %s Z" % (piece[-1][0], HEIGHT))
    return {"ligne": " ".join(line), "aire": " ".join(area)}


@dataclass
class Gauge:
    name: str  # processeur, memoire, disque
    percent: Optional[float]
    state: str
    used: Optional[int] = None
    total: Optional[int] = None
    high: Optional[float] = None  # the highest of the last hours
    path: Dict[str, str] = field(default_factory=dict)


@dataclass
class Sky:
    """What the weather page shows of the server: None when nothing was read yet."""

    at: datetime
    gauges: List[Gauge]
    load: Optional[float]
    cores: Optional[int]
    uptime: Optional[float]
    base_size: Optional[int]
    base_change: Optional[int]  # since the first reading of the last hours
    base_connections: Optional[int]
    base_cache: Optional[float]
    base_path: Dict[str, str]
    schemas: List[Tuple[str, int, float]]  # name, bytes, % of the biggest
    hours: int
    start: datetime


def _weights(sample: MachineSample) -> Dict[str, int]:
    try:
        return {str(k): int(v) for k, v in json.loads(sample.schemas or "{}").items()}
    except ValueError, AttributeError, TypeError:
        return {}


def sky(samples: Sequence[MachineSample], now: datetime, hours: int = SHOWN_HOURS) -> Optional[Sky]:
    if not samples:
        return None
    last = samples[-1]
    start = now - timedelta(hours=hours)

    def gauge(name: str, values: List[Tuple[datetime, Optional[float]]], used: Optional[int] = None, total: Optional[int] = None) -> Gauge:
        percent = values[-1][1]
        known = [v for _, v in values if v is not None]
        return Gauge(name, percent, state_of(percent), used, total, max(known) if known else None, curve(values, start, now))

    gauges = [
        gauge("processeur", [(s.taken_at, s.cpu) for s in samples]),
        gauge("memoire", [(s.taken_at, share(s.memory_used, s.memory_total)) for s in samples], last.memory_used, last.memory_total),
        gauge("disque", [(s.taken_at, share(s.disk_used, s.disk_total)) for s in samples], last.disk_used, last.disk_total),
    ]
    weights = _weights(last)
    # only the readings of the same databases: one not read yet, or a new one, is not a growth
    alike = [s for s in samples if s.base_bytes is not None and _weights(s).keys() == weights.keys()]
    sizes = [(s.taken_at, float(s.base_bytes or 0)) for s in alike]
    first_size = alike[0].base_bytes if alike else None
    biggest = max(weights.values(), default=0) or 1
    schemas = [(name, size, round(100.0 * size / biggest, 1)) for name, size in sorted(weights.items(), key=lambda x: -x[1]) if size > 0]
    return Sky(
        at=last.taken_at,
        gauges=gauges,
        load=last.load,
        cores=last.cores,
        uptime=last.uptime,
        base_size=last.base_bytes,
        base_change=last.base_bytes - first_size if last.base_bytes is not None and first_size is not None else None,
        base_connections=last.base_connections,
        base_cache=last.base_cache,
        base_path=curve(sizes, start, now, top=None),
        schemas=schemas,
        hours=hours,
        start=start,
    )


def size(value: Optional[float], english: bool = False) -> str:
    """« 1,4 Go », « 820 Mo »; 1.4 GB."""
    if value is None:
        return ""
    units = ("B", "KB", "MB", "GB", "TB") if english else ("o", "Ko", "Mo", "Go", "To")
    amount, unit = float(abs(value)), 0
    while amount >= 1024 and unit < len(units) - 1:
        amount, unit = amount / 1024, unit + 1
    shown = ("%d" % amount) if amount >= 100 or unit == 0 else ("%.1f" % amount)
    return "%s%s %s" % ("-" if value < 0 else "", shown if english else shown.replace(".", ","), units[unit])


def lasted(seconds: Optional[float], english: bool = False) -> str:
    """« 12 j 4 h », « 3 h 20 min »; 12 d 4 h."""
    if seconds is None:
        return ""
    minutes = int(seconds // 60)
    days, hours, minutes = minutes // 1440, minutes // 60 % 24, minutes % 60
    d = "d" if english else "j"
    if days:
        return "%d %s %d h" % (days, d, hours)
    return "%d h %02d min" % (hours, minutes) if hours else "%d min" % minutes
