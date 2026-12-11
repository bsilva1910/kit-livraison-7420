"""Lot 4 de l'audit du 02/12/2026 : les trois écrans décidés par Bruno le 03/12/2026."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

import pytest
from tests.test_fiche_exigence import LIVREE, fiche, navigateur, settings  # noqa: F401 (the fixture)

from ia_project_hub import exigences
from ia_project_hub.settings import Settings

FILTRE = re.compile(r"data-filtre-defaut='([^']*)'")


@pytest.mark.exigence("EX-268")
@pytest.mark.parametrize("langue_choisie, annulee", [("fr", "Annulée"), ("en", "Cancelled")])
def test_les_annulees_sont_filtrees_d_office(settings: Settings, langue_choisie: str, annulee: str):  # noqa: F811
    page = navigateur(settings, langue_choisie=langue_choisie).get("/projets/tprm-exigences.html").text
    gardes = json.loads(html.unescape(FILTRE.search(page).group(1)))["6"]  # type: ignore[union-attr]
    assert annulee not in gardes and len(gardes) == len(exigences.ETATS) - 1
    # les mots du filtre sont ceux que la grille lit dans la colonne État
    lus = set(re.findall(r'<td class="nowrap" data-sort="([^"]*)"><span class="badge', page))
    assert annulee in lus and {html.unescape(x) for x in lus} - {annulee} <= set(gardes)
    assert "data-filtre-defaut" in (Path(__file__).resolve().parents[1] / "site" / "assets" / "hub.js").read_text(encoding="utf-8")


@pytest.mark.exigence("EX-268")
def test_sans_annulee_rien_n_est_filtre():
    ligne = {"numero": "EX-1", "persona": "PO", "fonction": "A", "role": "PO", "veux": "voir", "etat": "a-faire", "detail": ""}

    def rendu(etat: str) -> str:
        return exigences.rendre([dict(ligne, etat=etat)], "x", str, lambda s, n: s % n, False)  # type: ignore[list-item]

    assert "data-filtre-defaut" not in rendu("a-faire") and "data-filtre-defaut" in rendu("annulee")


@pytest.mark.exigence("EX-269")
def test_a_valider_est_une_grille_par_projet(settings: Settings):  # noqa: F811
    page = navigateur(settings).get("/exigences/a-valider").text
    table = page.split('id="mes-tprm"', 1)[1].split("</table>", 1)[0]
    assert 'data-datagrid="full' in table and 'data-groupe-defaut="1"' in table
    rang = next(r for r in table.split("<tr ")[1:] if 'value="%s"' % LIVREE["numero"] in r)
    assert '<td class="small">%s</td>' % html.escape(LIVREE["fonction"]).replace("&#x27;", "&#39;") in rang
    assert rang.count("<td") == table.split("</thead>")[0].count("<th>") + 1
    assert 'data-datagrid-group="mes-tprm"' in page and 'data-valider-tout="valider-tprm"' in page


@pytest.mark.exigence("EX-270")
def test_la_fiche_valide_d_abord_et_supprime_au_bout(settings: Settings):  # noqa: F811
    actions = fiche(navigateur(settings)).split("exig-vue-actions", 1)[1].split("</div>", 1)[0]
    ordre = [actions.index('data-dialog-open="%s"' % x) for x in ("exig-valider", "exig-revoir", "exig-supprimer")]
    assert ordre == sorted(ordre) and actions.index("/modifier") < ordre[2]
    assert re.findall(r'class="(btn[^"]*)"', actions)[0] == "btn"

    lecture = fiche(navigateur(settings, qui="READER")).split("exig-vue-actions", 1)[1].split("</div>", 1)[0]
    assert "btn-danger" not in lecture and "exig-valider" not in lecture
