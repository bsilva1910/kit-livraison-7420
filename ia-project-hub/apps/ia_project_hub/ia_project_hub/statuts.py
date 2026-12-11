"""Where a project stands, drawn the same way by tools/build.py (the page as surveyed) and by the application (the same
page with what only the server knows: the links set by the tech admin, the releases sent to production).

Python only: build.py imports it without the dependencies of the application. t gives the texts of the frame.

Four states (workshop of 21/10/2026, Bruno: « in prototyping, in development, in production »; UAT since 22/10/2026,
Bruno: « on met l'environnement le plus élevé dans le badge du projet »), the highest environment that is active:

    prototypage     only a prototype (or a page of a workshop), nothing implemented yet, or its Dev link switched off
    developpement   an implementation exists; it is built and iterated on the development server
    recette         its UAT link is set and active
    production      the implementation runs in production: its Prod link is set and active, or a release went there
                    (unless its Prod link is switched off)

The home page counts them in its tiles, which also filter the cards (radios and CSS only: the page stays readable
opened from a folder).
"""

from __future__ import annotations

import html
import re
from typing import Callable, Dict, Iterable, Mapping, Optional

PROTOTYPAGE, DEVELOPPEMENT, RECETTE, PRODUCTION = "prototypage", "developpement", "recette", "production"
STATUTS = (PROTOTYPAGE, DEVELOPPEMENT, RECETTE, PRODUCTION)
LIBELLES = {PROTOTYPAGE: "En prototypage", DEVELOPPEMENT: "En développement", RECETTE: "En recette", PRODUCTION: "En production"}
TONS = {PROTOTYPAGE: "neutral", DEVELOPPEMENT: "info", RECETTE: "warning", PRODUCTION: "success"}
# Un projet que le bonhomme a créé (Ctrl+Shift+B, 18/11/2026) et qui n'a pas encore de dépôt : seule l'application le
# connaît (agent.py), sa tuile ne paraît que s'il y en a un.
CADRAGE = "cadrage"
LIBELLES[CADRAGE] = "En cadrage"
TONS[CADRAGE] = "neutral"
# Marks build.py writes around what the application redraws
BADGE = re.compile(r"<!--statut:([\w-]+)-->.*?<!--/statut-->", re.S)
CARTE = re.compile(r'<article class="projet" data-statut="(\w+)" data-projet="([\w-]+)">')
TUILES = re.compile(r"<!--hub:tuiles-->.*?<!--/hub:tuiles-->", re.S)


def e(texte: object) -> str:
    return html.escape(str(texte))


def statut(implementation: bool, en_production: bool) -> str:
    if en_production:
        return PRODUCTION
    return DEVELOPPEMENT if implementation else PROTOTYPAGE


def badge(cle: str, valeur: str, t: Callable[[str], str]) -> str:
    """Le badge du statut, entre ses marques : l'application le redessine quand la production est connue."""
    return '<!--statut:%s--><span class="badge badge-%s statut">%s</span><!--/statut-->' % (e(cle), TONS[valeur], e(t(LIBELLES[valeur])))


def tuiles(nombres: Mapping[str, int], t: Callable[[str], str]) -> str:
    """Portefeuille, puis un compte par statut ; chaque tuile filtre les fiches (#filtre-statut-* de hub.css)."""
    affiches = ((CADRAGE,) if nombres.get(CADRAGE) else ()) + STATUTS
    total = sum(nombres.get(s, 0) for s in affiches)
    cases = [("tout", t("Portefeuille"), total)] + [(s, t(LIBELLES[s]), nombres.get(s, 0)) for s in affiches]
    radios = "".join(
        '<input type="radio" name="filtre-statut" id="filtre-statut-%s" class="filtre-statut"%s>'
        % (code, " checked" if code == "tout" else "")
        for code, _, _ in cases
    )
    labels = "".join(
        '<label class="tile tuile-filtre" for="filtre-statut-%s"><span class="tile-label">%s</span>'
        '<span class="tile-value">%d</span></label>' % (code, e(nom), n)
        for code, nom, n in cases
    )
    grille = "tiles tiles-%d" % len(cases) if len(cases) <= 5 else "tiles"  # le kit a tiles-4 et tiles-5
    return '<!--hub:tuiles-->%s<div class="%s">%s</div><!--/hub:tuiles-->' % (radios, grille, labels)


def compter(statuts: Iterable[str]) -> Dict[str, int]:
    out = dict.fromkeys(STATUTS, 0)
    for s in statuts:
        out[s] = out.get(s, 0) + 1
    return out


def redessiner(texte: str, statuts: Mapping[str, str], t: Callable[[str], str], accueil: bool = False) -> str:
    """La page avec le statut de chaque projet tel que le serveur le connaît : badges, fiches et, sur l'accueil, tuiles."""

    def un_badge(m: re.Match[str]) -> str:
        valeur = statuts.get(m.group(1))
        return badge(m.group(1), valeur, t) if valeur else m.group(0)

    def une_carte(m: re.Match[str]) -> str:
        return '<article class="projet" data-statut="%s" data-projet="%s">' % (statuts.get(m.group(2), m.group(1)), m.group(2))

    texte = CARTE.sub(une_carte, BADGE.sub(un_badge, texte))
    if accueil:
        nombres = compter(CARTE_STATUT.group(1) for CARTE_STATUT in CARTE.finditer(texte))
        texte = TUILES.sub(lambda _m: tuiles(nombres, t), texte, count=1)
    return texte


def environnements(
    prototype: Optional[str],
    embarque: Optional[str],
    app: Optional[str],
    ports: Mapping[str, int],
    t: Callable[[str], str],
    base: str = "",
    bouton: str = "",
) -> list:
    """Les liens d'un projet vers ses environnements, dans l'ordre : Prototype, Développement, UAT, Production.
    data-adresse / data-env : l'application (ou hub.js) les envoie vers les adresses réglées par le tech admin ; UAT et
    Production restent cachés tant que leur adresse n'est pas réglée ; sans implémentation, Dev aussi, sur le dépôt du
    prototype (HC Monitoring déployé en dev, 22/10/2026). embarque : la page de l'atelier posée dans
    prototypes/ (GovCo Proto). bouton : la classe des liens (des boutons sur la page du projet)."""
    classe = ' class="%s"' % bouton if bouton else ""
    fleche = '<span class="tag-fleche" aria-hidden="true">&#8599;</span>'
    ouvre = 'target="_blank" rel="noopener"'
    liens = []
    if prototype:
        liens.append(
            '<a%s href="http://localhost:%d" data-adresse="%s" data-env="proto" data-garder-texte %s>%s %s</a>'
            % (classe, ports[prototype], e(prototype), ouvre, e(t("Prototype")), fleche)
        )
    elif embarque:
        liens.append('<a%s href="%sprototypes/%s" %s>%s %s</a>' % (classe, base, e(embarque), ouvre, e(t("Prototype")), fleche))
    if app:
        liens.append(
            '<a%s href="http://localhost:%d" data-adresse="%s" data-env="dev" data-garder-texte %s>%s %s</a>'
            % (classe, ports[app], e(app), ouvre, e(t("Développement")), fleche)
        )
    deploye = app or prototype  # sans implémentation, le prototype déployé porte Dev, UAT et Prod (Bruno, 22/10/2026)
    if deploye:
        envs = (("uat", "UAT"), ("prod", "Production")) if app else (("dev", "Développement"), ("uat", "UAT"), ("prod", "Production"))
        liens.extend(
            '<a%s data-adresse="%s" data-env="%s" data-garder-texte hidden %s>%s %s</a>'
            % (classe, e(deploye), env, ouvre, e(t(nom)), fleche)
            for env, nom in envs
        )
    return liens
