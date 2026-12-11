"""Command line used by the installer, the server image and the workstation launcher.

ia-project-hub init-db      create or upgrade the database (Alembic); a database a later version migrated is left
                            as it is, and the application starts on it (30/10/2026, schema.py)
ia-project-hub seed-demo    the same, then the fictive people of the demonstration (two PO, a reader; never a tech
                            admin, TECH_ADMINS only since 30/11/2026) when nobody is declared; refused in production
ia-project-hub new-secret   print a new SECRET_KEY
ia-project-hub check        diagnostic: settings, pages, database, language model (changes nothing)
ia-project-hub translate-requirements
                            the requirements changed on the portal and not translated yet (saved without the
                            language model, or before 21/10/2026: their language is guessed), translated now
"""

from __future__ import annotations

import argparse
import json
import logging
import secrets
import sys
from datetime import datetime
from typing import List, Optional

from bnp_shared import logs
from bnp_shared.db import make_engine, make_session_factory
from ia_project_hub import access, diagnostics, llm, modifications, schema, synchro
from ia_project_hub.settings import Settings, load_settings

ROOT = schema.ROOT
LOG = logging.getLogger("ia_project_hub.jobs")


def init_db(settings: Settings) -> List[str]:
    """The database up to date; returns the revisions it is at that this version does not know (a later version
    migrated it: back to an older version, 30/10/2026). Then nothing is migrated, nothing dropped: the application
    starts on it, and the later version finds it as it was."""
    from alembic import command

    make_engine(settings.database_url).dispose()  # creates the folder of a SQLite file (fresh workstation)
    later = schema.ahead(settings.database_url)
    if later:
        LOG.warning(
            "Database at %s, unknown to this version (it knows up to %s): a later version migrated it. "
            "Started without migrating; nothing is dropped.",
            ", ".join(later),
            schema.known()[0],
        )
        return later
    command.upgrade(schema.config(settings.database_url), "head")
    _retype(settings)
    _demote(settings)
    _access_proposals(settings)
    return []


def _demote(settings: Settings) -> None:
    """The people still written tech admin in hub_people made PO or reader, at every init-db (nothing to do once done):
    the role is given by TECH_ADMINS only (30/11/2026)."""
    with make_session_factory(make_engine(settings.database_url))() as db:
        done = access.demote_tech_admins(db, datetime.now())
        db.commit()
    if done:
        LOG.info("Tech admins of hub_people made PO or reader (TECH_ADMINS only): %s", ", ".join(done))


def _access_proposals(settings: Settings) -> None:
    """The access proposals of the hub still waiting made « pas un incident » (07/12/2026, Bruno: an access refused is not
    an incident, it is followed with the access rights): at every init-db, nothing to do once done."""
    from ia_project_hub import incidents_suivi

    with make_session_factory(make_engine(settings.database_url))() as db:
        done = incidents_suivi.dismiss_access(db, datetime.now())
        db.commit()
    if done:
        LOG.info("Access proposals made « pas un incident » (followed with the access rights): %s", ", ".join(map(str, done)))


def _retype(settings: Settings) -> None:
    """The requirements typed on the portal before the EXPO series (03/11/2026): renamed once, on this hub. Then, at every
    start, the EXPO made by the settling by hand back to their EX (12/11/2026)."""
    from ia_project_hub.site import SITE

    with make_session_factory(make_engine(settings.database_url))() as db:
        lists = modifications.surveyed(SITE)
        done = synchro.retype_once(db, settings, lists, datetime.now())
        back = synchro.rejoin(db, settings, lists, datetime.now())
        db.commit()
    if done:
        LOG.info("Requirements typed on the portal renamed EXPO: %s", done)
    if back:
        LOG.info("Requirements made EXPO by the settling by hand, back to their EX: %s", back)


def translate_pending(settings: Settings, call: Optional[llm.Caller] = None) -> int:
    """Each requirement changed on the portal and not translated yet, translated into the other language; returns how
    many were. Without the language model, none: they stay « not translated yet »."""
    import asyncio

    from sqlalchemy import select

    from ia_project_hub.models import RequirementChange

    done = 0
    with make_session_factory(make_engine(settings.database_url))() as db:
        for row in db.scalars(select(RequirementChange).where(RequirementChange.translated_at.is_(None))).all():
            fields = {f: getattr(row, c) for f, c in modifications.FIELDS.items() if getattr(row, c)}
            if not fields:
                continue
            lang = row.lang or modifications.guess_language(" ".join(fields.values()))
            other = asyncio.run(llm.translate(settings, fields, lang, actor="translate-requirements", about=row.project, call=call))
            if other:
                row.lang, row.translation, row.translated_at = lang, json.dumps(other, ensure_ascii=False), datetime.now()
                done += 1
        db.commit()
    return done


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="ia-project-hub", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init-db")
    seed = sub.add_parser("seed-demo")
    seed.add_argument("--if-empty", action="store_true", help="kept for the launcher and the entrypoint")
    sub.add_parser("new-secret")
    check = sub.add_parser("check")
    check.add_argument("--json", action="store_true")
    sub.add_parser("translate-requirements")
    args = parser.parse_args(argv)
    if args.command == "new-secret":
        print(secrets.token_hex(32))
        return 0
    settings = load_settings()
    logs.setup(settings)
    if args.command == "check":
        checks = diagnostics.run_checks(settings)
        print(diagnostics.render(checks, as_json=args.json))
        return diagnostics.exit_code(checks)
    if args.command == "seed-demo" and settings.is_production:
        print("Error: the fictive data is refused in production.")
        return 1
    later = init_db(settings)
    print("Database at %s, migrated by a later version: left as it is." % ", ".join(later) if later else "Database up to date.")
    if args.command == "translate-requirements":
        print("Requirements translated: %d." % translate_pending(settings))
    if args.command == "seed-demo":
        from ia_project_hub.pages import Site
        from ia_project_hub.site import SITE

        with make_session_factory(make_engine(settings.database_url))() as db:
            if access.seed_demo(db, datetime.now(), Site.read(SITE).projects):
                db.commit()
                print("Fictive people declared: %s." % ", ".join(login for login, *_ in access.DEMO))
    return 0


if __name__ == "__main__":
    sys.exit(main())
