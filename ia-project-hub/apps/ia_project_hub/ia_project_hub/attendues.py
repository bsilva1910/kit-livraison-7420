"""The settings a release is meant to run with, against those its container really has (Bruno, 01/12/2026: « comparer les
variables de chaque appli théorique, ce qu'on est censé embarquer, et ce qu'on a vraiment, pour dire il manque telle
variable ou cette variable-là n'est pas utile »).

What is meant: the .env.example of the zip of the release, every variable with its note (« (si AUTH_MODE=sso) »,
« (machine, facultatif) ») and the comment above it, which says what it is for; and VARIABLES-A-REPORTER.txt, the ones
new in this version. What is there: the settings the container gives at its /health/logs (bnp-shared 0.29.0), a secret
only set or not. Python only, nothing read on the network here.
"""

from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Mapping, Optional, Sequence, Tuple

EXAMPLES = (".env.example", "env.example")  # where an application declares its settings (bnp_shared.rescue)
LINE = re.compile(r"^\s*(#\s*)?([A-Z][A-Z0-9_]*)=(.*)$")
# « (si AUTH_MODE=sso) », « (machine, si LLM_ENABLED=true ; fichier monté...) »: needed only when the other one says so
CONDITION = re.compile(r"\bsi ([A-Z][A-Z0-9_]*)=([^\s;)]+)")
OPTIONAL = re.compile(r"facultati|optional", re.I)
# A name that says secret: never given by the container, only set or not (bnp_shared.rescue.secret_name)
SECRET = re.compile(r"SECRET|PASSWORD|PWD|TOKEN|KEY|PRIVATE")


@dataclass(frozen=True)
class Declared:
    """One variable of a .env.example: written active (NAME=value) or commented (# NAME=), its note, what it is for."""

    name: str
    active: bool
    note: str = ""
    help: str = ""

    @property
    def condition(self) -> Optional[Tuple[str, str]]:
        found = CONDITION.search(self.note)
        return (found.group(1), found.group(2)) if found else None

    @property
    def optional(self) -> bool:
        return bool(OPTIONAL.search(self.note))


def declared(text: str) -> List[Declared]:
    """The variables of a .env.example in their order, the first of a name kept. The comment block above a group of
    variables says what each of them is for; a blank line or an active line ends it."""
    out: List[Declared] = []
    seen = set()
    helping: List[str] = []
    after_variable = False
    for raw in text.lstrip("﻿").splitlines():
        found = LINE.match(raw)
        if found:
            name, rest = found.group(2), found.group(3)
            _, _, note = rest.partition("   (")
            if name not in seen:
                seen.add(name)
                out.append(Declared(name, not found.group(1), ("(" + note.strip()) if note else "", " ".join(helping)))
            after_variable = True
            if not found.group(1):
                helping = []
        elif raw.lstrip().startswith("#"):
            if after_variable:
                helping, after_variable = [], False
            helping.append(raw.lstrip()[1:].strip())
        else:
            helping, after_variable = [], False
    return out


def example_of(path: Path) -> str:
    """The .env.example of a zip (at its root or in its only folder), "" when it has none or cannot be read."""
    try:
        with zipfile.ZipFile(path) as archive:
            names = sorted(
                (n for n in archive.namelist() if n.split("/")[-1] in EXAMPLES and n.count("/") <= 1), key=lambda n: n.count("/")
            )
            if not names or archive.getinfo(names[0]).file_size > 256 * 1024:
                return ""
            return archive.read(names[0]).decode("utf-8", errors="replace")
    except OSError, zipfile.BadZipFile:
        return ""


@dataclass(frozen=True)
class Finding:
    """A variable that is not as meant: missing (needed and not set) or useless (set and not needed); why, in French
    with its values (the English in langue.EN_TEXTES), and what it is for."""

    name: str
    missing: bool
    why: str
    values: Tuple[str, ...] = ()
    help: str = ""


@dataclass(frozen=True)
class Verdict:
    """The settings of a release in service, compared; read false: the container gave none (unread says why)."""

    read: bool
    findings: Tuple[Finding, ...] = field(default=())
    unread: str = ""
    count: int = 0  # the variables the release declares

    @property
    def missing(self) -> List[Finding]:
        return [x for x in self.findings if x.missing]

    @property
    def useless(self) -> List[Finding]:
        return [x for x in self.findings if not x.missing]


def _described(x: Declared) -> str:
    return " ".join(p for p in (x.help, x.note) if p)


def compare(meant: Sequence[Declared], there: Sequence[Mapping[str, object]], new: Sequence[str] = ()) -> Verdict:
    """What is missing and what is useless in a container, against what its release declares.

    Missing: needed and not set. Needed = its condition holds (« (si AUTH_MODE=sso) » and the container has
    AUTH_MODE=sso), unless it is optional; or written active with a name that says secret (SECRET_KEY: no default is
    fit for a server); or new in this version (VARIABLES-A-REPORTER.txt) and written active.
    Useless: set while its condition does not hold (OIDC_* with AUTH_MODE=choose, LLM_CIB_* with LLM_ENABLED=false).
    A condition on a secret, or a variable the container does not declare (another version), is not judged."""
    given = {str(x.get("name")): x for x in there if x.get("name")}

    def value(name: str) -> Optional[str]:
        found = given.get(name)
        if found is None or found.get("secret") or SECRET.search(name):
            return None
        return str(found.get("value") or "") if found.get("set") else ""

    def is_set(name: str) -> bool:
        return bool((given.get(name) or {}).get("set"))

    findings: List[Finding] = []
    for x in meant:
        if x.name not in given:  # the container declares every variable of its own .env.example: another version
            continue
        condition = x.condition
        holds: Optional[bool] = None
        if condition is not None:
            other = value(condition[0])
            holds = None if other is None else other.strip().lower() == condition[1].strip().lower()
        if is_set(x.name):
            if holds is False and condition is not None:
                findings.append(Finding(x.name, False, "réglée alors que %s ne vaut pas %s", condition, _described(x)))
            continue
        if holds and not x.optional and condition is not None:
            findings.append(Finding(x.name, True, "demandée par %s=%s, pas réglée", condition, _described(x)))
        elif condition is None and x.active and x.name in new:
            findings.append(Finding(x.name, True, "nouvelle dans cette version, pas réglée", (), _described(x)))
        elif condition is None and x.active and SECRET.search(x.name):
            findings.append(Finding(x.name, True, "secret pas réglé", (), _described(x)))
    findings.sort(key=lambda f: not f.missing)
    return Verdict(True, tuple(findings), "", len(meant))


def unread(why: str) -> Verdict:
    return Verdict(False, (), why)
