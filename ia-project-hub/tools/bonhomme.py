#!/usr/bin/env python3
"""Le bonhomme du hub (Ctrl+Shift+B) à partir du portrait de Bruno : détouré, puis découpé en marionnette.

    uv run --no-project --with pillow python tools/bonhomme.py <portrait.png|.webp>

Écrit dans contenu/agent/ : bonhomme.png (le dessin entier, détouré : le fond blanc touché depuis les bords devient
transparent, l'intérieur du dessin garde son blanc) et les pièces que hub.js anime, chacune sur un calque de la taille du
personnage pour qu'il suffise de les empiler : tête, buste, avant-bras droit, jambe gauche, jambe droite. Les jointures se
recouvrent en fondu (le buste s'efface sur le haut des cuisses et sur le coude, la tête sur le col) : une pièce qui tourne
se mêle à sa voisine au lieu de laisser une coupure droite. Les pivots de hub.css (transform-origin) sont ceux d'ici : un
autre dessin demande de les revoir. Pillow seulement pour cet outil : le générateur, lui, reste en Python seul.
"""

from __future__ import annotations

import sys
from collections import deque
from pathlib import Path
from typing import Callable, Set, Tuple

from PIL import Image, ImageFilter

RACINE = Path(__file__).resolve().parents[1]
SORTIE = RACINE / "contenu" / "agent"
HAUTEUR = 800  # pixels : deux fois la taille affichée au plus


def detourer(source: Path) -> Image.Image:
    im = Image.open(source).convert("RGBA")
    w, h = im.size
    px = im.load()

    def blanc(p: tuple) -> bool:
        return p[0] > 232 and p[1] > 232 and p[2] > 232

    fond = bytearray(w * h)
    file = deque([(x, y) for x in range(w) for y in (0, h - 1)] + [(x, y) for y in range(h) for x in (0, w - 1)])
    while file:
        x, y = file.popleft()
        i = y * w + x
        if fond[i] or not blanc(px[x, y]):
            continue
        fond[i] = 1
        for v in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= v[0] < w and 0 <= v[1] < h and not fond[v[1] * w + v[0]]:
                file.append(v)
    masque = Image.frombytes("L", (w, h), bytes(0 if f else 255 for f in fond)).filter(ImageFilter.GaussianBlur(0.8))
    im.putalpha(masque)
    im = im.crop(im.getbbox())
    im.thumbnail((10000, HAUTEUR))
    return im


def decouper(src: Image.Image, out: Path) -> None:
    w, h = src.size

    def rampe(v: float, debut: float, fin: float) -> float:
        """1 avant debut, 0 après fin, linéaire entre les deux."""
        if v <= debut:
            return 1.0
        if v >= fin:
            return 0.0
        return 1 - (v - debut) / (fin - debut)

    def piece(nom: str, opacite: Callable[[float, float], float]) -> None:
        im = Image.new("RGBA", (w, h))
        s, d = src.load(), im.load()
        for y in range(h):
            fy = y / h
            for x in range(w):
                o = opacite(x / w, fy)
                if o > 0:
                    r, g, b, a = s[x, y]
                    d[x, y] = (r, g, b, int(a * o))
        im.save(out / ("bonhomme-%s.png" % nom), optimize=True)

    # L'avant-bras droit : les pixels reliés à la main, sous le coude, et rien d'autre (pas le bord du jean voisin)
    alpha = src.getchannel("A").load()
    coude = 0.40
    bras: Set[Tuple[int, int]] = set()
    depart = next((x, int(0.55 * h)) for x in range(w - 1, 0, -1) if alpha[x, int(0.55 * h)] > 128)
    file = deque([depart])
    while file:
        x, y = file.popleft()
        if (x, y) in bras or alpha[x, y] <= 128 or y < coude * h or y >= 0.645 * h or x < 0.805 * w:
            continue
        bras.add((x, y))
        for v in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= v[0] < w and 0 <= v[1] < h:
                file.append(v)
    # le bord adouci de l'avant-bras (pixels à demi transparents qui le touchent) part avec lui
    bord = {
        (x + dx, y + dy)
        for x, y in bras
        for dx in (-1, 0, 1)
        for dy in (-1, 0, 1)
        if 0 <= x + dx < w and 0 <= y + dy < h and 0 < alpha[x + dx, y + dy] <= 128 and y + dy < 0.645 * h
    }
    bras |= bord

    def est_bras(fx: float, fy: float) -> bool:
        return (round(fx * w), round(fy * h)) in bras

    def buste(fx: float, fy: float) -> float:
        if fy < 0.19:
            return 0.0
        o = rampe(fy, 0.605, 0.65)  # s'efface sur le haut des cuisses
        if est_bras(fx, fy):
            o = min(o, rampe(fy, 0.415, 0.445))  # et sur le coude
        return o

    piece("tete", lambda fx, fy: rampe(fy, 0.20, 0.225))
    piece("buste", buste)
    piece("bras", lambda fx, fy: 1.0 if est_bras(fx, fy) else 0.0)
    piece("jambe-g", lambda fx, fy: 1.0 if fy >= 0.59 and fx < 0.49 else 0.0)
    piece("jambe-d", lambda fx, fy: 1.0 if fy >= 0.59 and fx >= 0.49 and not est_bras(fx, fy) else 0.0)


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    SORTIE.mkdir(parents=True, exist_ok=True)
    entier = detourer(Path(sys.argv[1]))
    entier.save(SORTIE / "bonhomme.png", optimize=True)
    decouper(entier, SORTIE)
    print("Écrit dans %s : bonhomme.png et ses pièces ; relancer tools/build.py" % SORTIE.relative_to(RACINE))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
