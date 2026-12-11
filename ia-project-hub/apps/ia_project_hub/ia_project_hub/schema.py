"""The Alembic schema: where the database stands, what this version knows, what the zip of a release carries.

Back to an older version (30/10/2026, the hub of the bank taken from the delivery 262 back to 257): the database was at
0017, which 257 did not know; « alembic upgrade head » stopped on « Can't locate revision », the application never
started, and the hub could not deliver anything any more, itself included. Since then:

    ahead     the revisions the database is at and this version does not know: a later version migrated it. init-db
              then starts without migrating and says so; nothing is dropped, the data of the later version stays, and
              going forward again finds it as it was. This holds because a migration only adds (a table, a nullable
              column or one with a default): an older version reads and writes the database without seeing what it
              added (tests/test_schema.py refuses a migration that drops, renames or alters).
    of_zip    the revisions a zip of zip-livraison.ps1 carries (migrations/versions/*.py): the Release tab warns before
              asking for a version that does not know every migration of the one in service.

Never a downgrade of the database to go back: it would drop the columns and tables the later version added, and their
data with them (Bruno: « tout en préservant l'intégrité des données »). The downgrade() of each migration stays, for a
database to rebuild by hand.
"""

from __future__ import annotations

import functools
import re
import zipfile
from pathlib import Path
from typing import TYPE_CHECKING, FrozenSet, List, Optional

from bnp_shared.db import make_engine

if TYPE_CHECKING:
    from alembic.config import Config

ROOT = Path(__file__).resolve().parents[3]
VERSION_TABLE = "alembic_version_ia_project_hub"
MIGRATION = re.compile(r"(^|/)migrations/versions/[^/]+\.py$")
REVISION = re.compile(r"""^revision\s*(?::\s*str\s*)?=\s*['"]([^'"]+)['"]""", re.MULTILINE)


def config(database_url: str) -> Config:
    from alembic.config import Config

    found = Config(str(ROOT / "alembic.ini"))
    found.set_main_option("script_location", str(ROOT / "migrations"))
    found.set_main_option("sqlalchemy.url", database_url)
    return found


def known() -> List[str]:
    """The revisions of this version, the head first."""
    from alembic.script import ScriptDirectory

    return [x.revision for x in ScriptDirectory.from_config(config("sqlite://")).walk_revisions()]


def current(database_url: str) -> List[str]:
    """The revisions the database is at; none for a new database."""
    from alembic.runtime.migration import MigrationContext

    engine = make_engine(database_url)
    try:
        with engine.connect() as connection:
            return list(MigrationContext.configure(connection, opts={"version_table": VERSION_TABLE}).get_current_heads())
    finally:
        engine.dispose()


def ahead(database_url: str) -> List[str]:
    """The revisions the database is at that this version does not know: a later version migrated it."""
    mine = set(known())
    return [x for x in current(database_url) if x not in mine]


def of_zip(path: Path) -> Optional[FrozenSet[str]]:
    """The revisions a zip carries; None without its file or without any migration."""
    try:
        stat = path.stat()
    except OSError:
        return None
    return _of_zip(str(path), stat.st_size, stat.st_mtime_ns)


@functools.lru_cache(maxsize=64)
def _of_zip(path: str, size: int, mtime: int) -> Optional[FrozenSet[str]]:  # size and mtime: the cache key
    try:
        with zipfile.ZipFile(path) as archive:
            found = {
                m.group(1)
                for name in archive.namelist()
                if MIGRATION.search(name)
                for m in [REVISION.search(archive.read(name).decode("utf-8", "replace"))]
                if m
            }
    except OSError, zipfile.BadZipFile:
        return None
    return frozenset(found) or None
