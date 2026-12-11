#!/usr/bin/env python3
"""Livraison sur le poste par copier-coller seulement (rien ne peut y etre telecharge).

Builds PowerShell scripts (Windows PowerShell 5.1 compatible) that contain the repository compressed in a ZIP kept in
memory and converted to base64 text, and the caravelio page that serves them with "Copy" buttons.

    python tools/delivery/build_delivery.py            # build (no new delivery number if nothing changed)
    python tools/delivery/build_delivery.py --record   # build and record the delivery in tools/delivery/history/

What the script does on the workstation: see tools/delivery/installer.ps1 (inserted in the last block).
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import html
import io
import json
import os
import re
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
HISTORY = HERE / "history"
OUT = HERE / "out"
DEFAULT_PAGE = Path.home() / "IADev/Perso/caravelio/kit-apps/ia-project-hub/index.html"
# the bank logo lives next to the caravelio page (never in this repository): the page gives a block that drops it in config/branding/
LOGO_FILE = DEFAULT_PAGE.parent / "logo-header.png"

INCLUDE_ROOTS = ["libs", "apps", "tests", "migrations", "deploy", "tools", "docs", "config", "site"]
INCLUDE_FILES = [
    "pyproject.toml",
    "alembic.ini",
    "README.md",
    "CLAUDE.md",
    ".env.example",
    ".gitignore",
    "Makefile",
    "valeurs-bnp.example.psd1",
    "uv.lock",
    "uv.example.toml",
    "Dockerfile",
    ".dockerignore",
    "docker-compose.yaml",
]  # uv.lock : le poste installe les versions qu'il fige
# Partial update from the previous delivery shown first (local test working at the bank since 22/09/2026).
WITH_UPDATES = True
CATCH_UP = 5  # a missed delivery: updates also offered from the deliveries before the previous one (collapsed on the page)
# The Dockerfile of the server (root, deploy/docker/) is delivered; docker/ only serves the NAS demonstration.
EXCLUDED_PARTS = {
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".venv",
    ".venv39",
    "history",
    "out",
    "node_modules",
    ".claude",
    ".llm-backup",
}
EXCLUDED_SUFFIXES = {".pyc", ".db", ".db-wal", ".db-shm", ".eml", ".log"}
# Local to the bank workstation, never delivered (the installer never writes there either): column mappings produced by
# the bank's language model, and the bank's logo. Only their README travels.
BRAND_DIR = "config/branding"
LOCAL_ONLY = (BRAND_DIR + "/",)
EXCLUDED_NAMES = {"uv.toml", ".env", ".DS_Store", ".coverage", "valeurs-bnp.psd1", "types.json"}
# Le portail se fabrique sur le poste de developpement (releve des depots, puis pages) : le generateur, ses sources (contenu/, jamais livre)
# et ses tests n'ont rien a faire sur le poste ni sur le serveur, qui servent les pages deja ecrites dans site/.
GENERATOR_ONLY = {
    "tools/build.py",
    "tools/mesurer.py",
    "tools/markdown.py",
    "tools/traductions.py",
    # la releve de l'usage de l'IA lit les journaux des sessions Claude Code du Mac (~/.claude/projects) pour mesurer.py
    "tools/usage_ia.py",
    # leurs tests importent le generateur (tools.build, mesurer, markdown, traductions, usage_ia) ou contenu/ : sans lui
    # dans le zip, la CI de la banque s'arrete a la collecte ; ils ne couvrent rien de l'appli (couverture : ia_project_hub)
    "tests/test_pages.py",
    "tests/test_niveaux.py",
    "tests/test_documentation.py",
    "tests/test_sante.py",
    "tests/test_langues.py",
    "tests/test_releve_exigences.py",
    "tests/test_ateliers.py",
    "tests/test_captures.py",
    "tests/test_courbe_exigences.py",
    "tests/test_donnees.py",
    "tests/test_prototypes_builds.py",
    "tests/test_usage_ia.py",
}
TEXT_SUFFIXES = {
    ".py",
    ".toml",
    ".ini",
    ".md",
    ".txt",
    ".html",
    ".css",
    ".js",
    ".json",
    ".svg",
    ".mako",
    ".example",
    ".psd1",
    ".ps1",
    ".sh",
    ".service",
    ".timer",
    ".conf",
    ".yml",
    ".yaml",
    ".cfg",
    ".j2",
    ".sql",
    ".lock",
    "",
}
PLACEHOLDER = re.compile(r"__([A-Z][A-Z0-9_]+)__")
LINE = 100
DEFAULT_CHUNK_CHARS = 240_000


def ignored_videos(root: Path) -> set:
    """Videos delivered once (Bruno, 02/12/2026): named in .gitignore once they have left, they stay on the disk of this
    machine and out of the next deliveries, until the line is removed to deliver a new version."""
    path = root / ".gitignore"
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    return {line.strip().lstrip("/") for line in lines if line.strip().endswith(".mp4")}


def collect(root: Optional[Path] = None) -> Dict[str, bytes]:
    """Files of the delivery (repo-relative path with '/', text normalised to LF)."""
    root = root or ROOT
    files: Dict[str, bytes] = {}
    ignored = ignored_videos(root)
    candidates: List[Path] = [root / name for name in INCLUDE_FILES if (root / name).is_file()]
    for top in INCLUDE_ROOTS:
        base = root / top
        if base.is_dir():
            candidates.extend(p for p in base.rglob("*") if p.is_file())
    for path in sorted(candidates):
        rel = path.relative_to(root)
        if set(rel.parts) & EXCLUDED_PARTS or path.name in EXCLUDED_NAMES or path.suffix in EXCLUDED_SUFFIXES:
            continue
        if rel.as_posix() in GENERATOR_ONLY or rel.as_posix() in ignored:
            continue
        if rel.as_posix().startswith(LOCAL_ONLY) and path.name != "README.md":
            continue
        if rel.parts[0] == "tools" and rel.parts[1:2] == ("delivery",) and path.suffix == ".ps1" and path.name != "installer.ps1":
            continue
        data = path.read_bytes()
        if path.suffix in TEXT_SUFFIXES and b"\0" not in data:
            data = data.replace(b"\r\n", b"\n")
        files[rel.as_posix()] = data
    return files


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


WORKSTATION_ONLY = {"PYPI_MIRROR", "PIP_PROXY"}


def placeholders(files: Dict[str, bytes]) -> List[str]:
    found = set()
    for path, data in files.items():
        if Path(path).suffix in TEXT_SUFFIXES:
            keys = set(PLACEHOLDER.findall(data.decode("utf-8", errors="ignore")))
            # The mirror and proxy of valeurs-bnp.psd1 belong to Bruno's workstation (the mirror address carries his
            # token): the installer must never write them into a delivered file, which would then leave in the zip.
            if keys & WORKSTATION_ONLY:
                raise SystemExit(
                    "%s: placeholder %s would receive the workstation token, remove it" % (path, ", ".join(sorted(keys & WORKSTATION_ONLY)))
                )
            found.update(keys)
    return sorted(found)


def is_text(path: str) -> bool:
    return Path(path).suffix in TEXT_SUFFIXES or Path(path).name in ("Jenkinsfile")


def build_zip(files: Dict[str, bytes], manifest: dict) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        stamp = (2026, 1, 1, 0, 0, 0)  # fixed date: same content, same payload
        for path in sorted(files):
            info = zipfile.ZipInfo(path, stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, files[path])
        info = zipfile.ZipInfo(".iaprojecthub/manifest.json", stamp)
        info.compress_type = zipfile.ZIP_DEFLATED
        archive.writestr(info, json.dumps(manifest, indent=1, sort_keys=True))
    return buffer.getvalue()


def history() -> List[dict]:
    if not HISTORY.is_dir():
        return []
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(HISTORY.glob("*.json"))]


def notes_of(delivery: int) -> Tuple[str, List[str], List[str]]:
    """Business notes of a delivery (tools/delivery/notes/CHANGELOG_v_NNNN.txt): title, then "- " what changes, "> " what to test."""
    path = ROOT / "tools" / "delivery" / "notes" / ("CHANGELOG_v_%04d.txt" % delivery)
    if not path.is_file():
        return "", [], []
    lines = [line.rstrip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    title = lines[0] if lines and not lines[0].startswith(("- ", "> ")) else ""
    return (title, [line[2:] for line in lines if line.startswith("- ")], [line[2:] for line in lines if line.startswith("> ")])


def notes_html(delivery: int, label: str, past: List[dict]) -> Tuple[str, str]:
    """(what changes in this delivery and what to test, journal of all the deliveries newest first)."""
    title, changes, checks = notes_of(delivery)
    current = ""
    if title or changes:
        current = (
            '<details class="step"><summary>Ce qui change dans la livraison %d</summary>'
            "<p><strong>%s</strong></p><ul>%s</ul>%s</details>"
            % (
                delivery,
                html.escape(title),
                "".join("<li>%s</li>" % html.escape(c) for c in changes),
                ("<p><strong>À tester</strong></p><ul>%s</ul>" % "".join("<li>%s</li>" % html.escape(c) for c in checks)) if checks else "",
            )
        )
    dates = {entry["delivery"]: entry["date"] for entry in past}
    dates.setdefault(delivery, label)
    items = []
    for number in sorted(dates, reverse=True):
        t, ch, _ = notes_of(number)
        items.append(
            '<li><strong>Livraison %d</strong> <span class="muted">(%s)</span> %s<ul>%s</ul></li>'
            % (number, html.escape(dates[number]), html.escape(t), "".join("<li>%s</li>" % html.escape(c) for c in ch))
        )
    return current, '<ul class="journal">%s</ul>' % "".join(items)


def set_paths(root: Optional[Path], history_dir: Optional[Path], out_dir: Optional[Path]) -> None:
    """Test hooks: build from another copy of the repository, keep history and scripts elsewhere."""
    global ROOT, HISTORY, OUT
    ROOT = root or ROOT
    HISTORY = history_dir or HISTORY
    OUT = out_dir or OUT


def ps_here_string(name: str, text: str) -> str:
    return "$%s = @'\n%s\n'@" % (name, text)


def split_lines(text: str) -> List[str]:
    return [text[i : i + LINE] for i in range(0, len(text), LINE)]


def scripts_for(payload_b64: str, delivery: int, base: Optional[int], label: str, chunk_chars: int) -> List[str]:
    """One or several blocks to paste in order; the last one checks, unpacks and installs."""
    installer = (HERE / "installer.ps1").read_text(encoding="utf-8")
    lines = split_lines(payload_b64)
    per_chunk = max(1, chunk_chars // (LINE + 1))
    chunks = ["\n".join(lines[i : i + per_chunk]) for i in range(0, len(lines), per_chunk)] or [""]
    total = len(chunks)
    kind = "update" if base is not None else "full"
    tag = "ia-project-hub-%d-%s" % (delivery, kind)
    header = (
        "# ia-project-hub - livraison %d (%s) - %s\n"
        "# Coller dans Windows PowerShell (pas en administrateur) puis Entree. Destination par defaut : C:\\Users\\<toi>\\ia-project-hub\n"
        "# (pour une autre destination, taper d'abord : $Target = 'C:\\chemin\\ia-project-hub')\n" % (delivery, label, kind)
    )
    blocks = []
    for index, chunk in enumerate(chunks, start=1):
        common = (
            "$ErrorActionPreference = 'Stop'\n"
            "$SnowTmp = Join-Path ([IO.Path]::GetTempPath()) '%s'\n"
            "New-Item -ItemType Directory -Force -Path $SnowTmp | Out-Null\n"
            "%s\n"
            "[IO.File]::WriteAllText((Join-Path $SnowTmp 'part%d.txt'), $SnowChunk)\n" % (tag, ps_here_string("SnowChunk", chunk), index)
        )
        if index < total:
            blocks.append(
                "%s# Bloc %d sur %d\n%sWrite-Host 'Bloc %d sur %d enregistre. Colle maintenant le bloc %d.' -ForegroundColor Green\n"
                % (header, index, total, common, index, total, index + 1)
            )
        else:
            settings = "$SnowDelivery = %d\n$SnowBase = %s\n$SnowParts = %d\n$SnowPayloadSha = '%s'\n" % (
                delivery,
                "$null" if base is None else str(base),
                total,
                sha256(payload_b64.encode("ascii")),
            )
            blocks.append("%s# Bloc %d sur %d (installation)\n%s%s%s" % (header, index, total, common, settings, installer))
    return blocks


VERSION_LINE = re.compile(rb'^version = "[^"]*"', re.M)


MAJORS = HERE / "majeures.json"


def version_of(delivery: int, majors: Optional[Dict[str, int]] = None) -> str:
    """The version of the application carries its delivery number (the integrator's request, 12/10/2026): 0.<n>.0. From
    a major version on (Bruno, 30/11/2026: « repartir de 1.0 quand c'est une majeure, sans casser l'existant »),
    <major>.<n>.0, n counted from the delivery that opened it, written in majeures.json next to this script ({"1": 451}:
    delivery 451 is 1.0.0, 452 is 1.1.0). The hub reads the same file to find the delivery of a release."""
    if majors is None:
        majors = json.loads(MAJORS.read_text(encoding="utf-8")) if MAJORS.is_file() else {}
    opened = [(int(major), int(start)) for major, start in majors.items() if int(start) <= delivery]
    if not opened:
        return "0.%d.0" % delivery
    major, start = max(opened)
    return "%d.%d.0" % (major, delivery - start)


def with_version(files: Dict[str, bytes], delivery: int) -> Dict[str, bytes]:
    """pyproject.toml, and the entry of the application in uv.lock, carry the version of this delivery."""
    version = version_of(delivery).encode("ascii")
    out = dict(files)
    project = files.get("pyproject.toml")
    if project is None:
        return out
    out["pyproject.toml"] = VERSION_LINE.sub(b'version = "' + version + b'"', project, count=1)
    name = re.search(rb'^name = "([^"]+)"', project, re.M)
    if name and "uv.lock" in files:
        entry = re.compile(rb'(\[\[package\]\]\nname = "' + re.escape(name.group(1)) + rb'"\nversion = ")[^"]*(")')
        out["uv.lock"] = entry.sub(lambda m: m.group(1) + version + m.group(2), files["uv.lock"], count=1)
    return out


def record_version(delivery: int) -> None:
    """The repository takes the version of the recorded delivery, so that the next build finds it unchanged. Only
    when the delivery goes to the repository's own history: a test that records elsewhere never touches it."""
    if HISTORY.resolve() != (ROOT / "tools" / "delivery" / "history").resolve():
        return
    for name in ("pyproject.toml", "uv.lock"):
        path = ROOT / name
        if path.is_file():
            data = path.read_bytes()
            changed = with_version({"pyproject.toml": (ROOT / "pyproject.toml").read_bytes(), name: data}, delivery)[name]
            if changed != data:
                path.write_bytes(changed)


def build(record: bool, page: Path, chunk_chars: int) -> dict:
    files = collect()
    file_hashes = {path: sha256(data) for path, data in files.items()}
    past = history()
    last = past[-1] if past else None
    changed = last is None or last["files"] != file_hashes
    delivery = (last["delivery"] + 1 if changed else last["delivery"]) if last else 1
    label = dt.date.today().strftime("%d/%m/%Y") if changed or last is None else last["date"]
    files = with_version(files, delivery)
    file_hashes = {path: sha256(data) for path, data in files.items()}
    text_files = sorted(p for p in files if is_text(p))
    manifest = {
        "delivery": delivery,
        "date": label,
        "files": file_hashes,
        "text_files": text_files,
        "placeholders": placeholders(files),
        "base": None,
    }

    full_b64 = __import__("base64").b64encode(build_zip(files, manifest)).decode("ascii")
    full_blocks = scripts_for(full_b64, delivery, None, label, chunk_chars)

    def update_from(base_entry: dict) -> dict:
        diff = {p: d for p, d in files.items() if base_entry["files"].get(p) != file_hashes[p]}
        upd_manifest = dict(manifest, base=base_entry["delivery"])
        update_b64 = __import__("base64").b64encode(build_zip(diff, upd_manifest)).decode("ascii")
        removed = sorted(set(base_entry["files"]) - set(files))
        return {
            "base": base_entry["delivery"],
            "changed": sorted(diff),
            "removed": removed,
            "blocks": scripts_for(update_b64, delivery, base_entry["delivery"], label, chunk_chars),
            "size": len(update_b64),
        }

    # the deliveries a workstation may still have, newest first: the previous one, then the ones it may have missed
    bases = [e for e in reversed(past) if e["delivery"] < delivery][: 1 + CATCH_UP] if WITH_UPDATES else []
    update = update_from(bases[0]) if bases else None
    catch_up = [update_from(e) for e in bases[1:]]

    if record and changed:
        record_version(delivery)
        HISTORY.mkdir(exist_ok=True)
        (HISTORY / ("%04d.json" % delivery)).write_text(
            json.dumps({"delivery": delivery, "date": label, "files": file_hashes}, indent=1, sort_keys=True), encoding="utf-8"
        )
    out = OUT
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.ps1"):
        old.unlink()
    for index, block in enumerate(full_blocks, start=1):
        (out / ("livraison-%d-complete-bloc%d.ps1" % (delivery, index))).write_bytes(block.encode("utf-8"))
    for upd in ([update] if update else []) + catch_up:
        for index, block in enumerate(upd["blocks"], start=1):
            (out / ("livraison-%d-depuis-%d-bloc%d.ps1" % (delivery, upd["base"], index))).write_bytes(block.encode("utf-8"))
    write_page(
        page,
        delivery,
        label,
        files,
        full_blocks,
        len(full_b64),
        update,
        manifest["placeholders"],
        preview=changed and not record,
        past=past,
        catch_up=catch_up,
    )
    return {
        "delivery": delivery,
        "changed": changed,
        "files": len(files),
        "full_chars": len(full_b64),
        "full_blocks": len(full_blocks),
        "update": None if not update else {k: v for k, v in update.items() if k != "blocks"},
        "catch_up": [u["base"] for u in catch_up],
    }


def catch_up_html(delivery: int, catch_up: List[dict]) -> str:
    """Collapsed updates for a workstation that missed one or more deliveries, with the titles of what it missed."""
    if not catch_up:
        return ""
    parts = []
    for upd in catch_up:
        missed = "".join(
            "<li>Livraison %d : %s</li>" % (n, html.escape(notes_of(n)[0] or "-")) for n in range(upd["base"] + 1, delivery + 1)
        )
        blocks = "".join(
            _codebox(
                "catch%d-%d" % (upd["base"], i),
                b,
                "Mise a jour depuis la livraison %d - bloc %d sur %d" % (upd["base"], i, len(upd["blocks"])),
            )
            for i, b in enumerate(upd["blocks"], start=1)
        )
        parts.append(
            '<details class="step"><summary>Mon poste est à la livraison %d</summary><p>Rattrape en une fois :</p>'
            '<ul>%s</ul><p class="muted">%d fichier(s) modifié(s), %d retiré(s).</p>%s</details>'
            % (upd["base"], missed, len(upd["changed"]), len(upd["removed"]), blocks)
        )
    return (
        '<details class="step"><summary>Poste à une livraison plus ancienne</summary>'
        '<p class="muted">Le numéro installé est en bas de l\'application.</p>%s</details>' % "".join(parts)
    )


def _codebox(block_id: str, text: str, label: str) -> str:
    return (
        '<div class="codebox"><div class="codehead"><span>%s</span><span class="size">%s Ko</span>'
        '<button class="copy" data-target="%s">Copier</button></div><pre id="%s">%s</pre></div>'
        % (html.escape(label), max(1, round(len(text) / 1024)), block_id, block_id, html.escape(text))
    )


def logo_html(logo: Optional[Path] = None) -> str:
    """Etape pliee : un bloc PowerShell qui range le logo de la maison dans le dossier brand du poste.

    Le fichier vit dans le depot du site, a cote de la page ; il n'entre jamais dans le depot de
    l'application ni dans la livraison, et aucune mise a jour ne le touche.
    """
    logo = logo or next((p for p in (LOGO_FILE, LOGO_FILE.with_suffix(".svg")) if p.is_file()), LOGO_FILE)
    if not logo.is_file():
        return ""
    data = base64.b64encode(logo.read_bytes()).decode("ascii")
    lines = "\n".join(data[i : i + LINE] for i in range(0, len(data), LINE))
    script = (
        "& {\n"
        "$dir = Join-Path $env:USERPROFILE 'ia-project-hub\\%s'  # adapter si l'installation est ailleurs\n"
        "$data = @'\n%s\n'@\n"
        "[IO.Directory]::CreateDirectory($dir) | Out-Null\n"
        "[IO.File]::WriteAllBytes((Join-Path $dir 'logo%s'), [Convert]::FromBase64String(($data -replace '\\s', '')))\n"
        'Write-Host "Logo range dans $dir : actualiser la page de l\'application." -ForegroundColor Green\n'
        "}\n" % (BRAND_DIR.replace("/", "\\"), lines, logo.suffix)
    )
    return (
        '<details class="step"><summary>Logo de la maison dans le bandeau et dans l\'onglet (une seule fois)</summary>'
        "<p>Coller ce bloc dans Windows PowerShell : il range le logo dans "
        "<code class=\"inline\">%s</code>, qu'aucune livraison ne touche. Recharger la page de l'application suffit.</p>%s</details>"
        % (html.escape(BRAND_DIR.replace("/", "\\") + "\\logo" + logo.suffix), _codebox("logo", script, "Logo - bloc unique"))
    )


STYLE = """
  :root {{ color-scheme: dark; }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; background:#0d1117; color:#e6edf3; font:15px/1.55 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif; }}
  .wrap {{ max-width: 940px; margin: 0 auto; padding: 32px 20px 80px; }}
  h1 {{ font-size: 22px; margin: 0 0 4px; color:#7fd2a8; }}
  h2 {{ font-size: 17px; margin: 34px 0 8px; }}
  p, li {{ color:#c2ccd6; }}
  ol, ul {{ margin: 6px 0 0; padding-left: 20px; }} li {{ margin: 4px 0; }}
  code.inline {{ background:#21262d; padding:1px 6px; border-radius:5px; color:#e6edf3; font:12px/1.4 SFMono-Regular,Consolas,monospace; }}
  .codebox {{ margin-top: 12px; border:1px solid #21262d; border-radius:10px; overflow:hidden; }}
  .codehead {{ display:flex; align-items:center; gap:10px; background:#161b22; padding:8px 10px 8px 14px; font-size:13px; color:#c2ccd6; }}
  .codehead span:first-child {{ flex:1; }}
  .size {{ color:#8b949e; }}
  pre {{ margin:0; background:#010409; padding:14px; overflow:auto; max-height: 180px; font:12px/1.5 SFMono-Regular,Consolas,monospace; color:#c9d1d9; }}
  .copy {{ background:#238636; color:#fff; border:0; border-radius:7px; padding:7px 14px; font-size:13px; font-weight:600; cursor:pointer; }}
  .copy:hover {{ background:#2ea043; }} .copy.done {{ background:#1f6feb; }}
  .tag {{ display:inline-block; font-size:12px; font-weight:700; padding:2px 9px; border-radius:20px; background:#1f6feb22; color:#8ab4f8; border:1px solid #1f6feb55; vertical-align:middle; margin-left:8px; }}
  .muted {{ color:#8b949e; font-size:13px; }}
  a {{ color:#7fd2a8; }}
  details {{ margin-top:8px; }} summary {{ cursor:pointer; color:#8b949e; font-size:14px; }}
  details.step {{ margin-top:18px; border:1px solid #21262d; border-radius:10px; padding:10px 14px; background:#0f141a; }}
  details.step > summary {{ color:#e6edf3; font-size:15px; font-weight:600; }}
  details.step[open] > summary {{ margin-bottom:8px; }}
  .notes {{ border-left:3px solid #7fd2a8; padding:4px 0 4px 14px; margin:10px 0 14px; }}
  .notes p {{ margin:4px 0; }} ul.journal > li {{ margin:10px 0; }}
  .fil {{ font-size:13px; color:#8b949e; margin:0 0 10px; }}
  .fil a {{ color:#8b949e; text-decoration:none; }} .fil a:hover {{ color:#e6edf3; }}
  .fil span {{ margin:0 7px; color:#30363d; }}
  .lead {{ color:#8b949e; margin:2px 0 0; }}
  nav.sub {{ display:flex; gap:6px; margin: 14px 0 22px; border-bottom:1px solid #21262d; flex-wrap: wrap; }}
  nav.sub a {{ padding:8px 14px; text-decoration:none; color:#8b949e; border-bottom:2px solid transparent; font-size:14px; }}
  nav.sub a:hover {{ color:#e6edf3; }}
  nav.sub a.on {{ color:#e6edf3; border-bottom-color:#7fd2a8; font-weight:600; }}
  .demo {{ display:grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap:12px; margin-top:12px; }}
  .demo a.open {{ display:block; background:#161b22; border:1px solid #2f6f50; border-radius:10px; padding:12px 16px; text-decoration:none; }}
  .demo a.open:hover {{ background:#1b2a22; }}
  .demo strong {{ display:block; color:#e6edf3; font-size:15px; }}
  .demo span {{ color:#8b949e; font-size:13px; }}
  table {{ border-collapse: collapse; margin-top: 10px; width: 100%; }}
  th, td {{ text-align: left; padding: 7px 10px; border-bottom: 1px solid #21262d; font-size: 14px; color:#c2ccd6; }}
  th {{ color:#8b949e; font-weight:600; font-size:13px; }}
"""


def write_page(
    page: Path,
    delivery: int,
    label: str,
    files: Dict[str, bytes],
    full_blocks: List[str],
    full_chars: int,
    update: Optional[dict],
    keys: List[str],
    preview: bool,
    past: Optional[List[dict]] = None,
    catch_up: Optional[List[dict]] = None,
) -> None:
    page.parent.mkdir(parents=True, exist_ok=True)
    full = "".join(
        _codebox("full%d" % i, b, "Livraison complete - bloc %d sur %d" % (i, len(full_blocks))) for i, b in enumerate(full_blocks, start=1)
    )
    update_html = '<p class="muted">Pas de mise à jour partielle pour cette livraison : prendre l\'installation complète.</p>'
    if update:
        changed = "".join('<li><code class="inline">%s</code></li>' % html.escape(p) for p in update["changed"][:60])
        more = "<li>... et %d autre(s)</li>" % (len(update["changed"]) - 60) if len(update["changed"]) > 60 else ""
        removed = "".join('<li><code class="inline">%s</code> (retiré)</li>' % html.escape(p) for p in update["removed"])
        update_html = (
            "<p>Poste à la livraison <strong>%d</strong> : coller le(s) bloc(s) dans l'ordre, puis relancer.</p>"
            "<details><summary>%d fichier(s) modifié(s), %d retiré(s)</summary><ul>%s%s%s</ul></details>%s"
            % (
                update["base"],
                len(update["changed"]),
                len(update["removed"]),
                changed,
                more,
                removed,
                "".join(
                    _codebox(
                        "upd%d" % i, b, "Mise a jour depuis la livraison %d - bloc %d sur %d" % (update["base"], i, len(update["blocks"]))
                    )
                    for i, b in enumerate(update["blocks"], start=1)
                ),
            )
        )
    values = ""
    if keys:
        values = (
            '<h2>Valeurs du poste</h2><p>Ecrire ces valeurs dans <code class="inline">valeurs-bnp.psd1</code>'
            " a la racine du depot ; ce fichier n'est jamais livre ni ecrase.</p><ul>%s</ul>"
            % "".join('<li><code class="inline">%s</code></li>' % html.escape(k) for k in keys)
        )
    current_notes, journal = notes_html(delivery, label, past or [])
    page.write_text(
        PAGE_TEMPLATE.format(
            delivery=delivery,
            label=html.escape(label),
            nfiles=len(files),
            full_kb=round(full_chars / 1024),
            nblocks=len(full_blocks),
            full=full,
            update=update_html,
            values=values,
            logo=logo_html(),
            style=STYLE.format(),
            notes=current_notes,
            journal=journal,
            catch_up=catch_up_html(delivery, catch_up or []),
            status='<p class="muted">Aperçu non enregistré comme livraison.</p>' if preview else "",
        ),
        encoding="utf-8",
    )


PAGE_TEMPLATE = """<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>IA Project Hub - Installer</title>
<style>{style}</style>
</head>
<body>
<div class="wrap">
  <p class="fil"><a href="/kit/">Kit BNP</a><span>/</span>IA Project Hub</p>
  <h1>IA Project Hub <span class="tag">livraison {delivery}</span></h1>
  <p class="lead">Le portail des projets : projets, méthodologie, showcase et design system.</p>
  <nav class="sub"><a class="on" href="/kit-apps/ia-project-hub/">Installer</a></nav>
  {status}

  <h2>1. Mettre à jour</h2>
  {update}
  {catch_up}

  <h2>2. Lancer</h2>
  <p>Dans le dossier du dépôt :</p>
  <div class="codebox"><div class="codehead"><span>Lancer</span><button class="copy" data-target="run">Copier</button></div><pre id="run">powershell -ExecutionPolicy Bypass -File tools\\local\\lancer-local.ps1</pre></div>
  <p class="muted">S'ouvre sur <code class="inline">http://localhost:8801</code>. Ctrl+C arrête.</p>
  <details class="step"><summary>Options du lanceur</summary>
  <table>
    <tr><td><code class="inline">-Reset</code></td><td>Remet la démonstration à son état de départ</td></tr>
    <tr><td><code class="inline">-Port 8810</code></td><td>Le port 8801 est déjà pris</td></tr>
    <tr><td><code class="inline">-IndexUrl &lt;adresse&gt;</code></td><td>Miroir interne des paquets Python</td></tr>
    <tr><td><code class="inline">-Proxy &lt;adresse&gt;</code></td><td>Proxy pour atteindre ce miroir</td></tr>
    <tr><td><code class="inline">-Diagnostic</code></td><td>Vérifie l'accès au miroir, sans rien installer</td></tr>
  </table>
  </details>
  <details class="step"><summary>Poste sans internet : le miroir interne (une seule fois)</summary>
  <div class="codebox"><div class="codehead"><span>Miroir interne</span><button class="copy" data-target="mirror">Copier</button></div><pre id="mirror">Copy-Item .\\valeurs-bnp.example.psd1 .\\valeurs-bnp.psd1
notepad .\\valeurs-bnp.psd1
powershell -ExecutionPolicy Bypass -File tools\\local\\lancer-local.ps1 -Diagnostic</pre></div>
  <p class="muted">Clés <code class="inline">PYPI_MIRROR</code> (se termine par <code class="inline">/simple</code>) et
  <code class="inline">PIP_PROXY</code>. <code class="inline">valeurs-bnp.psd1</code> n'est jamais livré ni écrasé.</p>
  </details>

  {logo}
  {values}

  <details class="step"><summary>Installation complète (première fois ou réinstallation) <span class="tag">{nblocks} bloc(s)</span></summary>
  <ol>
    <li>Ouvrir <strong>Windows PowerShell</strong> (pas en administrateur).</li>
    <li>Coller les blocs dans l'ordre, Entrée après chacun : le dernier vérifie l'ensemble puis écrit le dépôt.</li>
    <li>Destination : <code class="inline">C:\\Users\\&lt;toi&gt;\\ia-project-hub</code> (dossier local ; une installation trouvée dans Documents ou sur le réseau y est recopiée). Ailleurs : taper d'abord
    <code class="inline">$Target = 'C:\\chemin\\ia-project-hub'</code>.</li>
  </ol>
  <p class="muted">{nfiles} fichiers, {full_kb} Ko. Jamais touchés : <code class="inline">.env</code>,
  <code class="inline">data\\</code>, <code class="inline">.venv</code>, le logo du poste.</p>
  {full}
  </details>

  <h2>À propos</h2>
  {notes}
  <details class="step"><summary>Ce que couvre l'application</summary>
  <table>
    <tr><td>Projets</td><td>Infos, besoin, specs, exigences et livraisons de chaque projet, relevés sur les dépôts</td></tr>
    <tr><td>Architecture</td><td>La pile technique, pourquoi ce choix, et sa place dans les standards de la banque</td></tr>
    <tr><td>Méthodologie</td><td>La méthode de développement conduit par l'IA, en vue d'ensemble et en version complète</td></tr>
    <tr><td>Showcase</td><td>Les carrousels Méthodologie et Onboarding PO</td></tr>
    <tr><td>Design system</td><td>Le kit UI commun à toutes les applications</td></tr>
  </table>
  </details>
  <details class="step"><summary>Pas encore branché</summary>
  <ul>
    <li>Les droits : administrateur, PO de chaque projet, lecteur. Ils arrivent à la livraison suivante.</li>
  </ul>
  </details>
  <details class="step"><summary>Ce que le script garantit</summary>
  <ul>
    <li>Un fichier modifié sur le poste n'est jamais écrasé : la nouvelle version arrive à côté (<code class="inline">.iaprojecthub-new</code>).</li>
    <li>Un fichier retiré n'est supprimé que s'il n'a pas été modifié.</li>
    <li><code class="inline">.env</code>, <code class="inline">data\\</code>, <code class="inline">.venv</code>,
    <code class="inline">valeurs-bnp.psd1</code> et <code class="inline">config\\branding\\</code> ne sont jamais touchés.</li>
    <li>Bilan final : créés, mis à jour, identiques, en conflit, supprimés.</li>
  </ul>
  </details>
  <details class="step"><summary>Journal des livraisons</summary>
  {journal}
  </details>
</div>
<script>
  document.querySelectorAll('.copy').forEach(function(btn){{
    btn.addEventListener('click', function(){{
      var el = document.getElementById(btn.dataset.target);
      navigator.clipboard.writeText(el.textContent).then(function(){{
        btn.textContent='Copié'; btn.classList.add('done');
        setTimeout(function(){{ btn.textContent='Copier'; btn.classList.remove('done'); }}, 1800);
      }});
    }});
  }});
</script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--record", action="store_true", help="record this state as a new delivery number")
    parser.add_argument("--page", default=str(DEFAULT_PAGE), help="where to write the caravelio page")
    parser.add_argument("--chunk-kb", type=int, default=DEFAULT_CHUNK_CHARS // 1000, help="maximum size of one block")
    parser.add_argument("--root", help=argparse.SUPPRESS)
    parser.add_argument("--history", help=argparse.SUPPRESS)
    parser.add_argument("--out", help=argparse.SUPPRESS)
    args = parser.parse_args()
    set_paths(Path(args.root) if args.root else None, Path(args.history) if args.history else None, Path(args.out) if args.out else None)
    result = build(args.record, Path(os.path.expanduser(args.page)), args.chunk_kb * 1000)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
