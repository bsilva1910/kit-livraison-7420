"""La fiche d'une exigence et la validation par le PO (Bruno, 30/10/2026) : la sélection dit combien et lesquelles, la
barre « Valider la sélection » ne paraît qu'avec elle, plus de renvoi en masse ; une exigence se lit sur sa fiche, en
lecture, d'où son PO la modifie, la supprime avec une raison, la valide (qui, quand, la justification, une capture
d'écran comme justificatif) ou la renvoie à revoir ; « Voir la fonctionnalité » ouvre l'écran qu'elle touche ; depuis
les livraisons, son numéro ouvre la fiche figée dans une fenêtre."""

from __future__ import annotations

import html
import re
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from markupsafe import escape
from sqlalchemy.orm import Session
from tests.tech import TECH, nommer_tech

from bnp_shared.auth import session_value
from bnp_shared.db import make_engine
from ia_project_hub import exigences, jobs, langue, modifications
from ia_project_hub.models import Address, RequirementChange
from ia_project_hub.settings import Settings
from ia_project_hub.site import SITE
from ia_project_hub.ui_web.app import create_app

FR = modifications.surveyed(SITE)["tprm"]
LIVREES = [x for x in FR if x["etat"] == "a-valider" and exigences.type_exigence(x) == "fonctionnelle"]
LIVREE = LIVREES[0]
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
AUJOURDHUI = datetime.now().strftime("%d/%m/%Y")
SIGNOFF = re.compile(r"Sign-off : Camille Durand, \d{1,2}(?:er)? \w+ \d{4} à \d\d:\d\d")  # à la minute


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)  # le tech admin vient de TECH_ADMINS seul (30/11/2026)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path))


def navigateur(settings: Settings, qui: str = "PO-TPRM", langue_choisie: str = "fr") -> TestClient:
    client = TestClient(create_app(settings))
    client.cookies.set(langue.COOKIE, langue_choisie, domain="testserver.local")
    client.cookies.set(settings.session_cookie, session_value(settings, qui), domain="testserver.local")
    return client


def jeton(page: str) -> str:
    return page.split('name="csrf" value="', 1)[1].split('"', 1)[0]


def fiche(client: TestClient, numero: str = LIVREE["numero"]) -> str:
    return client.get("/exigences/tprm/%s" % numero).text


@pytest.mark.exigence("EX-116")
def test_la_selection_dit_combien_et_lesquelles_et_la_barre_attend_une_case(settings: Settings):
    po = navigateur(settings)
    page = po.get("/projets/tprm-exigences.html").text
    barre = re.search(r'<form id="valider-tprm"[^>]*>', page)
    assert barre and "data-selection hidden" in barre.group(0)  # rien de coché : pas de bouton
    assert 'data-un="%d exigence(s) sélectionnée(s)"' in page and "data-selection-liste" in page
    assert ">Renvoyer à revoir<" not in page and "Raison du renvoi" not in page  # plus de renvoi en masse
    assert SIGNOFF.search(page) and 'name="justification"' in page
    anglais = navigateur(settings, langue_choisie="en").get("/projets/tprm-exigences.html").text
    assert 'data-un="%d requirement selected" data-plusieurs="%d requirements selected"' in anglais
    numeros = [x["numero"] for x in LIVREES[:2]]
    reponse = po.post("/exigences/tprm/valider", data={"csrf": jeton(page), "numeros": numeros, "justification": "essayées sur le dev"})
    assert "Exigences validées." in reponse.text
    with Session(make_engine(settings.database_url)) as db:
        assert all(db.get(RequirementChange, ("tprm", n)).validation_note == "essayées sur le dev" for n in numeros)


@pytest.mark.exigence("EX-117")
def test_la_fiche_se_lit_et_son_po_la_modifie_ou_la_supprime_avec_une_raison(settings: Settings):
    page = fiche(navigateur(settings))
    assert 'name="veux"' not in page and html.escape(LIVREE["veux"]) in page  # en lecture, jamais un formulaire
    assert 'href="/exigences/tprm/%s/modifier">Modifier</a>' % LIVREE["numero"] in page
    assert 'data-dialog-open="exig-supprimer"' in page and '<dialog class="modal" id="exig-supprimer"' in page
    supprimer = page.split('id="exig-supprimer"', 1)[1].split("</dialog>", 1)[0]
    assert 'name="raison"' in supprimer and "required" in supprimer
    assert 'data-dialog-open="exig-valider"' in page and 'href="/projets/tprm-exigences.html#%s"' % LIVREE["numero"] in page
    lecteur = fiche(navigateur(settings, "READER"))
    assert html.escape(LIVREE["veux"]) in lecteur and "data-dialog-open" not in lecteur and "/modifier" not in lecteur


@pytest.mark.exigence("EX-118")
def test_valider_une_exigence_avec_sa_justification_et_son_justificatif(settings: Settings, tmp_path: Path):
    po = navigateur(settings)
    page = fiche(po)
    fenetre = page.split('id="exig-valider"', 1)[1].split("</dialog>", 1)[0]
    assert SIGNOFF.search(fenetre) and 'enctype="multipart/form-data"' in fenetre
    assert 'name="justification" rows="3" required' in fenetre and 'type="file" name="justificatif"' in fenetre
    url = "/exigences/tprm/%s/valider" % LIVREE["numero"]
    sans = po.post(url, data={"csrf": jeton(page), "justification": " "})
    assert "Une justification est nécessaire" in sans.text
    pas_image = po.post(
        url, data={"csrf": jeton(page), "justification": "ok"}, files={"justificatif": ("capture.png", b"<script>", "image/png")}
    )
    assert "Le justificatif doit être une image" in pas_image.text
    assert not (tmp_path / "justificatifs" / "tprm").exists() or not any((tmp_path / "justificatifs" / "tprm").iterdir())
    reponse = po.post(
        url,
        data={"csrf": jeton(page), "justification": "filtre essayé sur le dev, il garde le choix"},
        files={"justificatif": ("capture.png", PNG, "image/png")},
    )
    assert "Exigence validée." in reponse.text
    signee = reponse.text.split('<div class="card exig-signoff">', 1)[1].split("</div>", 1)[0]
    assert re.search(r"Camille Durand, le \d{1,2}(?:er)? \w+ \d{4} à \d\d:\d\d", signee)
    assert "filtre essayé sur le dev, il garde le choix" in signee
    image = "/exigences/tprm/%s/justificatif" % LIVREE["numero"]
    assert 'src="%s"' % image in signee
    servie = po.get(image)
    assert servie.status_code == 200 and servie.content == PNG and servie.headers["content-type"] == "image/png"
    assert navigateur(settings, "READER").get(image).status_code == 200  # le justificatif se lit comme la fiche
    assert po.get("/exigences/tprm/%s/justificatif" % LIVREES[1]["numero"]).status_code == 404  # pas de justificatif
    with Session(make_engine(settings.database_url)) as db:
        ligne = db.get(RequirementChange, ("tprm", LIVREE["numero"]))
        assert ligne.validation_capture and (tmp_path / "justificatifs" / "tprm" / ligne.validation_capture).is_file()
    # l'historique garde la justification
    assert (
        "filtre essayé sur le dev"
        in po.get("/projets/tprm-exigences.html").text.split('id="%s"' % LIVREE["numero"], 1)[1].split("</tr>", 1)[0]
    )
    assert navigateur(settings, "READER").post(url, data={"csrf": jeton(page), "justification": "x"}).status_code == 403


@pytest.mark.exigence("EX-119")
def test_renvoyer_a_revoir_une_a_la_fois_depuis_la_fiche(settings: Settings):
    po = navigateur(settings)
    page = fiche(po)
    fenetre = page.split('id="exig-revoir"', 1)[1].split("</dialog>", 1)[0]
    assert 'name="raison"' in fenetre and "required" in fenetre
    reponse = po.post("/exigences/tprm/%s/revoir" % LIVREE["numero"], data={"csrf": jeton(page), "raison": "le tri se perd"})
    assert "Exigence renvoyée à revoir." in reponse.text and "le tri se perd" in reponse.text
    # le renvoi en masse n'existe plus : la décision « revoir » valide comme les autres ou rien
    autre = LIVREES[1]["numero"]
    po.post("/exigences/tprm/valider", data={"csrf": jeton(page), "numeros": [autre], "decision": "revoir", "raison": "x"})
    assert ">À revoir</span>" not in fiche(po, autre)


@pytest.mark.exigence("EX-120")
def test_voir_la_fonctionnalite_ouvre_l_ecran_sur_le_lien_dev(settings: Settings):
    po = navigateur(settings)
    assert 'href="http://localhost:8797" target="_blank" rel="noopener">Voir la fonctionnalité</a>' in fiche(po)
    avec_adresse = next((x for x in FR if any(p.strip().startswith("/") for p in str(x.get("ecran") or "").split(","))), None)
    with Session(make_engine(settings.database_url)) as db:
        db.add(
            Address(
                depot="tprm-platform",
                env="dev",
                url="https://dev.banque.example/tprm/",
                active=True,
                changed_by="Morgan Petit",
                changed_at=datetime.now(),
            )
        )
        db.commit()
    assert 'href="https://dev.banque.example/tprm/" target="_blank"' in fiche(po)
    if avec_adresse is not None:
        chemin = next(p.strip() for p in str(avec_adresse["ecran"]).split(",") if p.strip().startswith("/"))
        if not re.search(r"[{}<>:\s]", chemin):
            assert 'href="https://dev.banque.example/tprm%s"' % chemin in fiche(po, avec_adresse["numero"])
    with Session(make_engine(settings.database_url)) as db:
        db.get(Address, ("tprm-platform", "dev")).active = False
        db.commit()
    assert 'href="http://localhost:8796" target="_blank"' in fiche(po)  # Dev éteint : le Proto


@pytest.mark.exigence("EX-121")
def test_depuis_les_livraisons_la_fiche_figee_dans_une_fenetre(settings: Settings):
    po = navigateur(settings)
    page = fiche(po)
    po.post("/exigences/tprm/%s/valider" % LIVREE["numero"], data={"csrf": jeton(page), "justification": "vu en dev"})
    livraisons = po.get("/projets/tprm-livraisons.html").text
    assert 'data-fiche="/exigences/tprm/%s/fiche"' % LIVREE["numero"] in livraisons
    fenetre = po.get("/exigences/tprm/%s/fiche" % LIVREE["numero"]).text
    assert fenetre.lstrip().startswith('<div class="drawer-head">') and "<html" not in fenetre
    assert "data-dialog-close" in fenetre and "vu en dev" in fenetre and "Camille Durand, le " in fenetre
    assert "<form" not in fenetre and "<textarea" not in fenetre  # figée
    assert 'href="/exigences/tprm/%s">Ouvrir l&#39;exigence</a>' % LIVREE["numero"] in fenetre
    assert po.get("/exigences/inconnu/EX-001/fiche").status_code == 404
    assert po.get("/exigences/tprm/EX-99999/fiche").status_code == 404


@pytest.mark.exigence("EX-139")
def test_mise_en_forme_echappee_et_sans_marque_inchangee() -> None:
    dessin = exigences.mise_en_forme
    assert dessin("voir **ceci** et *cela*") == "voir <strong>ceci</strong> et <em>cela</em>"
    assert dessin("**tout *imbriqué***") == "<strong>tout <em>imbriqué</em></strong>"
    assert dessin("une ligne\r\nune autre") == dessin("une ligne<br>une autre") == "une ligne<br>une autre"
    assert dessin("avant\n- un\n- **deux**\naprès") == ('avant<ul class="exig-liste"><li>un</li><li><strong>deux</strong></li></ul>après')
    assert dessin("1. un\n2. deux") == '<ol class="exig-liste"><li>un</li><li>deux</li></ol>'
    assert dessin("3. trois") == '<ol class="exig-liste" start="3"><li>trois</li></ol>'
    # rien de ce qu'on saisit ne devient une balise, et les étoiles des listes des dépôts restent ce qu'elles sont
    assert dessin("<script>alert(1)</script> **<b>x</b>**") == (
        "&lt;script&gt;alert(1)&lt;/script&gt; <strong>&lt;b&gt;x&lt;/b&gt;</strong>"
    )
    for texte in ("les mesures Def_* et Scope_*", "assets/*.css et assets/*.js", "5 * 3 * 2", "l'accès d'un \"PO\" & <co>"):
        assert dessin(texte) == html.escape(texte)
    assert exigences.texte_seul("voir **ceci**\n- *un*\n- deux") == "voir ceci un deux"
    assert exigences.texte_seul("une phrase, sans marque") == "une phrase, sans marque"


@pytest.mark.exigence("EX-139")
def test_la_mise_en_forme_reste_a_l_affichage(settings: Settings) -> None:
    client = navigateur(settings)
    reponse = client.post(
        "/exigences/tprm/ajouter",
        data={
            "csrf": jeton(client.get("/exigences/tprm/ajouter").text),
            "persona": LIVREE["persona"],
            "fonction": LIVREE["fonction"],
            "veux": "exporter **la liste**\r\n- en PDF\r\n- en *Excel*",
            "pour": "la partager",
            "attendu": "Étant donné une liste\r\n\r\n\r\n1. quand j'exporte\r\n2. alors <b>le fichier</b> part",
        },
        follow_redirects=False,
    )
    assert reponse.status_code == 303
    with Session(make_engine(settings.database_url)) as db:
        ligne = db.query(RequirementChange).filter(RequirementChange.want.like("exporter%")).one()
        numero = ligne.number
        assert ligne.want == "exporter **la liste**\n- en PDF\n- en *Excel*"  # les lignes ne sont plus écrasées
        assert ligne.expected == "Étant donné une liste\n\n1. quand j'exporte\n2. alors <b>le fichier</b> part"
    liste = '<strong>la liste</strong><ul class="exig-liste"><li>en PDF</li><li>en <em>Excel</em></li></ul>'
    assert liste in client.get("/projets/tprm-exigences.html").text
    vue = fiche(client, numero)
    assert liste in vue
    assert '<ol class="exig-liste"><li>quand j&#x27;exporte</li><li>alors &lt;b&gt;le fichier&lt;/b&gt; part</li></ol>' in vue
    # le formulaire : la zone dessinée, le texte tel quel dans le textarea, le champ d'avant sans script
    formulaire = client.get("/exigences/tprm/%s/modifier" % numero).text
    assert 'contenteditable="true"' in formulaire and liste in formulaire
    assert "exporter **la liste**\n- en PDF\n- en *Excel*</textarea>" in formulaire
    # l'export reste une ligne par exigence, les lignes écrites <br>
    export = client.get("/exigences/tprm/export.md").text
    assert "exporter **la liste**<br>- en PDF<br>- en *Excel* | la partager" in export
    assert "Résultat attendu : Étant donné une liste<br><br>1. quand" in export


@pytest.mark.exigence("EX-139")
def test_champ_non_touche_du_depot_ne_change_pas(settings: Settings) -> None:
    client = navigateur(settings)
    assert str(escape(LIVREE["veux"])) + "</textarea>" in client.get("/exigences/tprm/%s/modifier" % LIVREE["numero"]).text
