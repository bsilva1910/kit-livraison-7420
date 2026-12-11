"""The list of requirements of a project, drawn the same way by tools/build.py (the page as surveyed) and by the
application (the same page with the changes made on the portal: added, edited, cancelled requirements).

Python only: build.py imports it without the dependencies of the application. Every requirement comes already said in
the language of the page (numero, persona, fonction, role, veux, pour, ecran, note, detail), with its state (etat,
worked out from the French text of its Suivi column) and its number of tests; t and tn give the texts of the frame.

Since 21/10/2026 (Bruno) a requirement also carries its dates, ISO days (creee: added to the list, implementee: first
proved by a test, modifiee: last changed), and, in the application, its history (historique: each version written on
the portal, who and when).

Since 26/10/2026 (Damien, PO: « une image des écrans avant / après pour validation », which only the Deliveries tab
showed) a requirement also carries its screens before and after (captures: [{ecran, avant, apres, livraison}], paths
under site/captures/, from the last delivery that photographed them), shown under it in the Requirements tab and in
My requirements to validate (avant_apres), and no longer in the Deliveries tab.

Since 02/11/2026 (Bruno) a requirement also says who added it (createur, columns Added by and Added on of the grid) and
the search of the grid reads every person and text the row shows, not only its sentence (recherche): « damien » found a
row, his surname did not. The two gauges: implementation (covered by a test, cancelled ones out of the total), then
validation of the version (validated among those implemented: nothing not done yet can be validated).

Since 03/11/2026 (Bruno) a requirement of the list a PO rewrote says so by a badge next to its state (modifiee_ici); a
cancelled one already has its own: its number does not change (EX-nnn, EXPO-nnn: modifications.py).

Since 03/11/2026 (Bruno: « un mini text editor [...] et surtout que le formatage soit bien gardé à l'affichage ») « I
want », « so that » and the expected result carry a light Markdown: **bold**, *italic*, line breaks, lines starting with
« - » or « 1. » (mise_en_forme draws it, escaped first; texte_seul says it on one line). In a row of docs/exigences.md, a
line break is written <br>.
"""

from __future__ import annotations

import html
import json
import re
from typing import Callable, Dict, List, Mapping, Optional, Tuple

# Le cycle de vie d'une exigence (atelier du 21/10/2026) : à implémenter, livrée en dev et à valider par le PO, validée
# (candidate à la production), en production ; à revoir = livrée en dev, renvoyée par le PO (« ta spec est à revoir ») ;
# régression = validée mais plus aucun test ne la prouve.
ETATS = {
    "a-faire": "À faire",
    "a-valider": "À valider",
    "a-revoir": "À revoir",
    "validee": "Validée",
    "en-prod": "En production",
    "regression": "Régression",
    "annulee": "Annulée",
}
# L'état d'une exigence dit par un badge du kit UI (kit 0.8.0, 10/10/2026 : avant, les .etat-* du portail) : le ton
# porte le sens ; une exigence annulée garde son contour en pointillés (.etat-annulee de hub.css).
# The states whose detail is said under the requirement: who validated or cancelled it and why, the delivery in production
SUIVIS = frozenset({"validee", "annulee", "en-prod", "regression", "a-revoir"})
TONS = {
    "a-faire": "neutral",
    "a-valider": "warning",
    "a-revoir": "danger",
    "validee": "info",
    "en-prod": "success",
    "regression": "danger",
    "annulee": "neutral etat-annulee",
}
KPI = re.compile(r"<!--hub:kpi:([\w-]+)-->.*?<!--/hub:kpi-->", re.S)
Exigence = Mapping[str, object]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def e(texte: object) -> str:
    return html.escape(str(texte))


# The light Markdown of a requirement. A star opens an italic only after a space or a bracket and never before a space:
# « Def_* », « assets/*.css » and « 5 * 3 » stay as they are written in the lists of the repositories.
# A bold never goes past the next mark: « **x **x ... » stays linear (audit of 02/12/2026).
GRAS = re.compile(r"\*\*(?=\S)((?:(?!\*\*).|\*(?=\*\*(?!\*)))+)(?<=\S)\*\*(?!\*)")
ITALIQUE = re.compile(r"(?<![\w*/.])\*(?=[^\s*])([^*\n]+?)(?<=[^\s*])\*(?![\w*])")
PUCE = re.compile(r"\s*[-\u2022\u00b7]\s+(.*)")
NUMERO = re.compile(r"\s*(\d{1,3})[.)]\s+(.*)")
SAUT = re.compile(r"\r\n?|<br\s*/?>", re.I)


def _lignes(texte: object) -> List[str]:
    """The lines of a text, blank ones at both ends removed: a row of docs/exigences.md writes its line breaks <br>."""
    return SAUT.sub("\n", str(texte or "")).strip("\n").split("\n")


def _en_ligne(texte: str) -> str:
    return ITALIQUE.sub(r"<em>\1</em>", GRAS.sub(r"<strong>\1</strong>", e(texte)))


def mise_en_forme(texte: object) -> str:
    """A field of a requirement as HTML, every character escaped before the few tags it may get: without any mark, the
    same as e(). Lines of text are joined by <br> so that the field stays inside its sentence."""
    blocs: List[str] = []
    ligne: List[str] = []  # the lines of text being read
    items: List[str] = []  # the items of the list being read
    balise = debut = ""

    def fermer() -> None:
        nonlocal balise, debut
        if ligne:
            blocs.append("<br>".join(ligne))
            ligne.clear()
        if items:
            blocs.append('<%s class="exig-liste"%s>%s</%s>' % (balise, debut, "".join(items), balise))
            items.clear()
            balise = debut = ""

    for brute in _lignes(texte):
        puce, numero = PUCE.fullmatch(brute), NUMERO.fullmatch(brute)
        if not (puce or numero):
            if items:
                fermer()
            ligne.append(_en_ligne(brute))
            continue
        voulue = "ul" if puce else "ol"
        if ligne or voulue != balise:
            fermer()
        if not items:
            balise = voulue
            debut = ' start="%s"' % numero.group(1) if numero and int(numero.group(1)) != 1 else ""
        items.append("<li>%s</li>" % _en_ligne(puce.group(1) if puce else numero.group(2)))  # type: ignore[union-attr]
    fermer()
    return "".join(blocs)


def texte_seul(texte: object) -> str:
    """A field of a requirement on one line and without its marks: where it is sorted, searched or said in a tooltip."""
    morceaux = []
    for brute in _lignes(texte):
        puce = PUCE.fullmatch(brute)
        morceaux.append((puce.group(1) if puce else brute).strip())
    return ITALIQUE.sub(r"\1", GRAS.sub(r"\1", " ".join(m for m in morceaux if m)))


def jour(iso: object, anglais: bool) -> str:
    """2026-09-25 -> « 25/09/2026 », « 25 September 2026 » : le jour seul, jamais l'heure."""
    morceaux = str(iso or "")[:10].split("-")
    if len(morceaux) != 3 or not all(m.isdigit() for m in morceaux):
        return str(iso or "")
    a, m, j = (int(x) for x in morceaux)
    return "%d %s %d" % (j, MONTHS[m - 1], a) if anglais else "%02d/%02d/%d" % (j, m, a)


def dates(x: Exigence, t: Callable[[str], str], anglais: bool) -> str:
    """Création, implémentation initiale (le premier test qui la prouve) et dernière mise à jour, celle-ci quand elle
    diffère de la création."""
    creee, maj = str(x.get("creee") or ""), str(x.get("modifiee") or "")
    parts = [
        t(texte) % jour(valeur, anglais)
        for texte, valeur in (
            ("Créée le %s", creee),
            ("Implémentée le %s", x.get("implementee")),
            ("Mise à jour le %s", maj if maj != creee else ""),
        )
        if valeur
    ]
    return '<span class="exig-dates small muted">%s</span>' % " &middot; ".join(e(p) for p in parts) if parts else ""


def historique(x: Exigence, t: Callable[[str], str], anglais: bool) -> str:
    """Chaque version écrite sur le portail, la plus ancienne d'abord : le jour, ce qui a été fait et par qui (le nom que
    donne le SSO), puis la phrase telle qu'elle était."""
    versions = list(x.get("historique") or [])  # type: ignore[call-overload]
    if not versions:
        return ""
    lignes = "".join(
        '<li><span class="muted">%s</span>%s %s%s</li>'
        % (
            e(t("%s le %s par %s") % (v["action"], jour(v["quand"], anglais), v["par"])),
            # où est cette version du texte : en production, en dev, pas encore livrée (atelier du 21/10/2026)
            ' <span class="badge badge-%s">%s</span>' % (e(v.get("ton") or "neutral"), e(v["ou"])) if v.get("ou") else "",
            _phrase_html(v, anglais, gras=False) if v.get("role") else "",
            '<br><span class="muted">%s</span>' % e(v["raison"]) if v.get("raison") else "",
        )
        for v in versions
    )
    return '<details class="exig-historique small"><summary>%s</summary><ol>%s</ol></details>' % (
        e("%s (%d)" % (t("Historique"), len(versions))),
        lignes,
    )


def etat(suivi: str, tests: int) -> str:
    """Double coche : couverte quand un test la déclare, validée quand une personne l'a essayée. Validée sans test =
    régression (le test qui la prouvait a disparu)."""
    if suivi.startswith("annulée"):
        return "annulee"
    if suivi.startswith("à revoir"):  # renvoyée par le PO (atelier du 21/10/2026)
        return "a-revoir" if tests else "a-faire"
    if suivi.startswith("validée"):
        return "validee" if tests else "regression"
    return "a-valider" if tests else "a-faire"


def compter(exigences: List[Exigence]) -> Dict[str, int]:
    etats = [str(x["etat"]) for x in exigences]
    total = sum(1 for s in etats if s != "annulee")
    return {
        "total": total,
        "couvertes": sum(1 for s in etats if s in {"a-valider", "a-revoir", "validee", "en-prod"}),
        "validees": etats.count("validee") + etats.count("en-prod"),
        "regressions": etats.count("regression"),
        "annulees": etats.count("annulee"),
    }


def part(valeur: int, total: int) -> int:
    """Le pourcentage d'une jauge, arrondi vers le bas : 100 % seulement si tout y est."""
    return 100 * valeur // total if total else 0


def jauges(n: Mapping[str, int], t: Callable[[str], str]) -> str:
    """Implémentation : les exigences couvertes par un test, sur le total sans les annulées. Validation de la version :
    les validées, sur les implémentées (Bruno, 02/11/2026 : « on ne peut pas valider quelque chose qui n'est pas fait »)."""
    return "".join(
        '<div class="jauge-ligne" title="%s"><span class="jauge-nom">%s</span><span class="jauge"><span style="width: %d%%">'
        '</span></span><span class="jauge-chiffre"><strong>%d %%</strong> %d / %d</span></div>'
        % (e(t(aide)), e(t(nom)), part(v, sur), part(v, sur), v, sur)
        for nom, v, sur, aide in (
            ("Implémentation", n["couvertes"], n["total"], "Exigences couvertes par un test, sur le total sans les annulées"),
            ("Validation de la version", n["validees"], n["couvertes"], "Exigences validées, sur les exigences implémentées"),
        )
    )


def kpis(exigences: List[Exigence], cle: str, t: Callable[[str], str]) -> str:
    """Les chiffres des exigences d'un projet pour son Résumé (atelier du 21/10/2026 : « tant implémentées en dev mais
    pas en production, tant non validées »), entre leurs marques : l'application les recompte avec les modifications et
    les validations faites sur le portail, et la version en production."""
    etats = [str(x["etat"]) for x in exigences]
    n = compter(exigences)
    # « le nombre de requirements dont on parle, de requirements métier » (00:13:45) : les fonctionnelles
    metier = sum(1 for x in exigences if x["etat"] != "annulee" and type_exigence(x) == "fonctionnelle")
    cases = [
        (t("Exigences"), n["total"], ""),
        (t("Dont métier"), metier, ""),
        (t("À implémenter"), etats.count("a-faire"), ""),
        (t("En dev, à valider"), etats.count("a-valider"), "tile-warning"),
        (t("Validées"), etats.count("validee"), ""),
        (t("En production"), etats.count("en-prod"), ""),
    ]
    if etats.count("a-revoir"):
        cases.insert(3, (t("À revoir"), etats.count("a-revoir"), "tile-danger"))
    if n["regressions"]:
        cases.append((t("Régressions"), n["regressions"], "tile-danger"))
    return '<!--hub:kpi:%s--><div class="tiles kpi-exigences">%s</div><!--/hub:kpi-->' % (
        e(cle),
        "".join(
            '<a class="tile%s" href="%s-exigences.html"><span class="tile-label">%s</span><span class="tile-value">%d</span></a>'
            % (" " + classe if classe and nombre else "", e(cle), e(nom), nombre)
            for nom, nombre, classe in cases
        ),
    )


# Une exigence technique (atelier du 21/10/2026 : « technique vs fonctionnelle ») : celle d'un persona qui fait tourner
# l'application plutôt que de s'en servir ; toute autre est fonctionnelle.
TECHNIQUES = frozenset(
    {
        "intégrateur",
        "integrator",
        "tient le portail",
        "maintains the portal",
        "maintainer",
        "exploitation",
        "exploitant",
        "operator",
        "développeur",
        "developer",
        "technique",
        "technical",
        "tech admin",
        "serveur",
        "server",
        "administrateur technique",
    }
)
TYPES = {"fonctionnelle": "Fonctionnelle", "technique": "Technique"}


def type_de(texte: str) -> str:
    bas = texte.lower()
    return "technique" if any(mot in bas for mot in TECHNIQUES) else "fonctionnelle"


def type_exigence(x: Exigence) -> str:
    """Fonctionnelle ou technique : celui que dit la liste, sinon d'après son persona et son rôle."""
    return str(x.get("type") or type_de(str(x["persona"]) + " " + str(x["role"])))


def mots(role: str, anglais: bool) -> Tuple[str, str, str]:
    """Le début de la phrase, « je veux » et « pour » : « En tant qu'administrateur, je veux ..., pour ... »."""
    if anglais:
        debut = "As an " if role[:1].lower() in "aeio" else "As a "  # a user, an administrator
        return debut, "I want", ""  # la traduction du « pour » porte sa conjonction (in order to, so that)
    return ("En tant qu'" if role[:1].lower() in "aeiouéèh" else "En tant que "), "je veux", "pour"


def phrase(x: Exigence, anglais: bool) -> str:
    """La phrase d'une exigence, en texte seul (la liste, elle, met le rôle en gras) ; « pour » est facultatif depuis le
    21/10/2026."""
    debut, veux, pour = mots(str(x["role"]), anglais)
    fin = ", %s%s" % (pour + " " if pour else "", texte_seul(x["pour"])) if x.get("pour") else ""
    return "%s%s, %s %s%s." % (debut, x["role"], veux, texte_seul(x["veux"]), fin)


def createur_de(origine: str) -> str:
    """Qui a ajouté une exigence, d'après la colonne Origine de la liste : la personne de « ajoutée le ... par Bruno
    (retour ...), mise à jour ... », sinon sa source sans sa date (« Prototype, mise à jour du ... », « Atelier du ... »)."""
    par = re.search(r"\bpar\s+([^,;(]+)", origine)
    source = par.group(1) if par and origine.lower().startswith("ajout") else re.split(r",|\s+du\s+\d", origine)[0]
    source = source.strip()
    return source[:1].upper() + source[1:]


def recherche(x: Exigence) -> str:
    """Ce que la recherche libre de la grille lit en plus de ses colonnes : tout ce que la ligne montre sans être une
    colonne, et donc chaque personne qu'elle nomme (ajoutée, modifiée, validée, annulée, renvoyée par...)."""
    parts = [x.get("note"), texte_seul(x.get("attendu")), x["detail"] if x["etat"] in SUIVIS and x.get("detail") else ""]
    parts += [v.get("par") for v in x.get("historique") or []]  # type: ignore[attr-defined]
    return " ".join(str(p) for p in parts if p)


def avant_apres(
    paires: List[Mapping[str, object]], t: Callable[[str], str], tn: Callable[[str, int], str], prefixe: str = "../captures/"
) -> str:
    """The screens before then after, folded, under a requirement (workshop of 21/10/2026: « l'écran était celui-là
    avant, voilà le requirement, l'écran après »), each with the delivery that photographed it (livraison); not in the
    Deliveries tab (Bruno, 26/10/2026: « sur les exigences et pas dans deliveries »). prefixe: the address of
    site/captures/ from the page. Nothing without a pair."""

    def vignette(chemin: object, legende: str) -> str:
        if not chemin:
            return '<span class="capture-vide small muted">%s</span>' % e(t("Pas d'image avant"))
        src = prefixe + e(chemin)
        return '<a href="%s" target="_blank" rel="noopener"><img src="%s" alt="%s" loading="lazy" width="720" height="450"></a>' % (
            src,
            src,
            e(legende),
        )

    figures = [
        '<figure class="capture"><figcaption class="small">%s%s</figcaption>'
        '<div class="capture-paire">%s<span class="capture-fleche" aria-hidden="true">&rarr;</span>%s</div></figure>'
        % (
            e(p.get("ecran", "")),
            ' <span class="muted">%s</span>' % e(t("Livraison %d") % int(p["livraison"])) if p.get("livraison") else "",  # type: ignore[call-overload]
            vignette(p.get("avant"), t("Avant : %s") % p.get("ecran", "")),
            vignette(p.get("apres"), t("Après : %s") % p.get("ecran", "")),
        )
        for p in paires
        if p.get("apres")
    ]
    if not figures:
        return ""
    return '<details class="captures"><summary class="small">%s</summary>%s</details>' % (
        e(tn("Avant / après : %d écran(s)", len(figures))),
        "".join(figures),
    )


def _phrase_html(x: Exigence, anglais: bool, gras: bool = True) -> str:
    """The sentence with its formatting; no final stop under a list, it would stand alone on its line."""
    role = str(x["role"])
    debut, veux, pour = mots(role, anglais)
    fin = ", %s%s" % (pour + " " if pour else "", mise_en_forme(x["pour"])) if x.get("pour") else ""
    corps = "%s%s, %s %s%s" % (debut, "<strong>%s</strong>" % e(role) if gras else e(role), veux, mise_en_forme(x["veux"]), fin)
    return corps if corps.endswith(("</ul>", "</ol>")) else corps + "."


def rendre(
    exigences: List[Exigence],
    cle: str,
    t: Callable[[str], str],
    tn: Callable[[str, int], str],
    anglais: bool,
    actions: Optional[Callable[[Exigence], str]] = None,
    outils: str = "",
) -> str:
    """Deux jauges (implémentation, validation de la version), puis la grille du kit (atelier du 21/10/2026) : tri sur
    chaque colonne, recherche libre, filtres, regroupement par persona (d'emblée), écran, type ou état, tout déplier ou
    replier, les plus récentes d'abord (hub.js, data-recentes).
    `actions` donne les boutons d'une ligne à qui peut la modifier, `outils` ceux de la liste (ajouter, valider,
    exporter), posés au-dessus de la grille. Chaque ligne porte id="EX-nnn" (ou EXPO-nnn) : un lien #EX-nnn l'ouvre (hub.js)."""
    n = compter(exigences)
    notes = []
    if n["regressions"]:
        notes.append(tn("%d régression(s) : validée(s), mais plus aucun test ne les prouve.", n["regressions"]))
    if n["annulees"]:
        notes.append(tn("%d exigence(s) annulée(s), hors du total.", n["annulees"]))
    ajoutees = sum(1 for x in exigences if x.get("ajoutee"))
    if ajoutees:
        notes.append(tn("%d exigence(s) ajoutée(s) à la main, en plus du prototype.", ajoutees))
    grille = "exig-%s" % e(cle)
    barre = (
        '<div class="datagrid-bar exig-barre" data-datagrid-bar="%(g)s">'
        '<input class="input input-search exig-recherche" type="search" data-datagrid-filter="%(g)s" data-col="*" '
        'placeholder="%(cherche)s" aria-label="%(cherche)s">'
        '<select class="input" data-datagrid-filter="%(g)s" data-col="6" aria-label="%(etat)s"><option value="">%(tous)s</option>'
        "</select>"
        '<select class="input" data-datagrid-filter="%(g)s" data-col="7" aria-label="%(par)s"><option value="">%(createurs)s'
        "</option></select>"
        '<select class="input" data-datagrid-group="%(g)s" aria-label="%(grouper)s"><option value="">%(sans)s</option>'
        '<option value="1">%(persona)s</option><option value="2">%(ecran)s</option><option value="5">%(type)s</option>'
        '<option value="6">%(parEtat)s</option></select>'
        '<button type="button" class="btn btn-secondary" data-recentes="%(g)s" data-col="8">%(recentes)s</button>'
        '<button type="button" class="btn btn-secondary" data-datagrid-clear="%(g)s" disabled>%(effacer)s</button>'
        '<span class="btn-group exig-replier"><button type="button" class="btn btn-ghost btn-sm" data-replier="%(g)s" '
        'value="0">%(deplier)s</button><button type="button" class="btn btn-ghost btn-sm" data-replier="%(g)s" value="1">'
        "%(replier)s</button></span></div>"
        % {
            "g": grille,
            "cherche": e(t("Rechercher : n°, texte, personne")),
            "etat": e(t("État")),
            "tous": e(t("Tous les états")),
            "par": e(t("Ajoutée par")),
            "createurs": e(t("Tous les créateurs")),
            "recentes": e(t("Les plus récentes d'abord")),
            "grouper": e(t("Grouper par")),
            "sans": e(t("Sans regroupement")),
            "persona": e(t("Par persona")),
            "ecran": e(t("Par écran")),
            "type": e(t("Par type")),
            "parEtat": e(t("Par état")),
            "effacer": e(t("Effacer les filtres")),
            "deplier": e(t("Tout déplier")),
            "replier": e(t("Tout replier")),
        }
    )
    colonnes = [
        ("text", "N°", ' data-type="code"'),
        ("list", "Persona", ""),
        ("list", "Écran", ""),
        ("text", "Exigence", ""),
        ("text", "Sous-écran", ""),
        ("list", "Type", ""),
        ("list", "État", ""),
        ("list", "Ajoutée par", ""),
        ("text", "Ajoutée le", ' data-type="date"'),
    ]
    tete = "".join(
        '<th><button type="button" class="datagrid-col" data-col="%d" data-kind="%s"%s>%s</button></th>' % (i, kind, extra, e(t(nom)))
        for i, (kind, nom, extra) in enumerate(colonnes)
    )
    if actions:
        tete += '<th data-type="actions"></th>'
    rangs = []
    for x in exigences:
        plusieurs = "," in str(x["persona"]) and bool(x.get("ajoutee_ici"))
        attendu = (
            '<br><span class="small exig-attendu"><strong>%s</strong> %s</span>' % (e(t("Résultat attendu :")), mise_en_forme(x["attendu"]))
            if x.get("attendu")
            else ""
        )
        sous = str(x.get("ecran") or "")
        rangs.append(
            '<tr data-search="%s" data-datagrid-row class="%s" id="%s"><td class="nowrap muted small">%s</td><td class="small"%s>%s</td>'
            '<td class="small">%s</td><td data-sort="%s">%s%s%s%s%s%s%s</td><td class="small muted">%s</td>'
            '<td class="small">%s</td><td class="nowrap" data-sort="%s"><span class="badge badge-%s" title="%s">%s</span>%s</td>'
            '<td class="small">%s</td><td class="nowrap small muted" data-sort="%s">%s</td>%s</tr>'
            % (
                e(recherche(x)),
                e(x["etat"]),
                e(x["numero"]),
                e(x["numero"]),
                " data-many" if plusieurs else "",
                e(x["persona"]),
                e(x["fonction"]),
                e(phrase(x, anglais)),
                _phrase_html(x, anglais),
                attendu,
                '<br><span class="small muted">%s</span>' % e(x["note"]) if x.get("note") else "",
                # who validated or cancelled it, and why: said in the row, not only in the badge's tooltip (21/10/2026)
                '<br><span class="small muted">%s</span>' % e(x["detail"]) if x.get("detail") and x["etat"] in SUIVIS else "",
                "<br>" + dates(x, t, anglais) if dates(x, t, anglais) else "",
                historique(x, t, anglais),
                avant_apres(x.get("captures") or [], t, tn),  # type: ignore[arg-type]
                e(sous),
                e(t(TYPES[type_exigence(x)])),
                e(t(ETATS[str(x["etat"])])),
                TONS[str(x["etat"])],
                e(x["detail"]),
                e(t(ETATS[str(x["etat"])])),
                ' <span class="badge badge-info">%s</span>' % e(t("Modifiée")) if x.get("modifiee_ici") else "",
                e(x.get("createur") or ""),
                e(x.get("creee") or ""),
                e(jour(x.get("creee"), anglais)),
                '<td class="nowrap exig-actions">%s</td>' % actions(x) if actions else "",
            )
        )
    # 03/12/2026: the cancelled ones are filtered out at first, a filter of the grid like any other (hub.js, first opening
    # of the tab): its chip says so, removing it shows them
    sans_annulees = ""
    if n["annulees"]:
        gardes = [t(nom) for code, nom in ETATS.items() if code != "annulee"]
        sans_annulees = " data-filtre-defaut='%s'" % e(json.dumps({"6": gardes}, ensure_ascii=False))
    table = (
        '<section class="card exig-grille"><table class="table datagrid exigences" id="%s" '
        'data-datagrid="full -move -pin -columns -density" data-groupe-defaut="1"%s><thead><tr>%s</tr></thead>'
        "<tbody>%s</tbody></table></section>" % (grille, sans_annulees, tete, "".join(rangs))
    )
    return '<div class="card">%s%s</div>%s%s%s' % (
        jauges(n, t),
        "".join('<p class="small muted">%s</p>' % e(note) for note in notes),
        outils,
        barre,
        table,
    )
