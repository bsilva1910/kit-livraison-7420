"""The pages of the portal: written by tools/build.py into site/ (from the survey of the repositories), served here
as they are. A page is found by its path under site/, never outside it."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

SITE = Path(__file__).resolve().parents[3] / "site"


def page_file(path: str, site: Path = SITE) -> Optional[Path]:
    """The file of site/ asked for by a path of the address ("" and folders give their index.html), or None."""
    parts = path.lstrip("/").split("/")
    if "\\" in path or "\0" in path or any(x in ("", ".", "..") for x in parts[:-1]) or parts[-1] in (".", ".."):
        return None  # one address per file: the rules on who may read it look at the address (audit of 02/12/2026)
    root = site.resolve()
    candidate = (root / path.lstrip("/")).resolve()
    if candidate != root and root not in candidate.parents:
        return None  # ../ out of site/
    if candidate.is_dir():
        candidate = candidate / "index.html"
    elif parts[-1] == "" and parts != [""]:
        return None  # page.html/
    return candidate if candidate.is_file() else None


_DECODED: Dict[Path, Tuple[Tuple[int, int], Any]] = {}


def decoded(path: Path, default: Any = None) -> Any:
    """A JSON file of site/ decoded once and kept while it does not change (its date and size), default when it is
    missing (audit of 26/11/2026: exigences.json, 1.6 MB, was decoded at each reading of the requirements, fourteen
    times for « My requirements to validate »). build.py rewrites these files: the next page reads the new version. The
    value is shared by every request: never changed in place by its readers."""
    try:
        found = path.stat()
    except OSError:
        return default
    stamp = (found.st_mtime_ns, found.st_size)
    kept = _DECODED.get(path)
    if kept is None or kept[0] != stamp:
        kept = (stamp, json.loads(path.read_text(encoding="utf-8")))
        _DECODED[path] = kept
    return kept[1]
