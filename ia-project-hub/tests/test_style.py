"""Le style du portail suit le kit UI BNP : aucune couleur ni taille écrite à la main, aucune pièce du kit redessinée
(python -m bnp_ui.audit, 0 erreur, 0 avertissement, comme les applications). Le kit est celui recopié dans libs/ui.
Les pages sont écrites par tools/build.py, pas par des gabarits : le contrôle porte sur hub.css, la seule feuille du
portail, celle que nomme [tool.bnp-ui] audit du pyproject.toml."""

from __future__ import annotations

from pathlib import Path

from bnp_ui import audit, icon

RACINE = Path(__file__).resolve().parents[1]


def test_hub_css_suit_le_kit():
    feuilles = [RACINE / "site" / "assets" / nom for nom in ("hub.css", "idees.css")]
    assert [str(f) for f in audit.audit(feuilles, base=RACINE)] == []


def test_l_icone_d_onglet_est_celle_du_kit():
    lettres, genre = icon.read(RACINE)
    for nom, dessin in icon.icons(lettres, genre).items():  # la production, puis le dev et la recette (kit 0.12.0)
        assert (RACINE / "site" / "assets" / nom).read_text(encoding="utf-8") == dessin, nom
