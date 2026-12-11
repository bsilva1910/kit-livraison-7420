"""Synchronisation des exigences entre deux hubs (Tech admin, 26/10/2026, Bruno : des exigences saisies pour GovCo sur le
hub de dev à reporter sur celui de prod, « de manière sécurisée »). Deux hubs, deux bases : un fichier signé par
HUB_SYNC_KEY exporté de l'un, déposé sur l'autre, un aperçu, puis l'import de ce qui est coché."""

from __future__ import annotations

import html
import json
import re
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from tests.tech import TECH, nommer_tech

from bnp_shared.db import make_engine, make_session_factory
from ia_project_hub import access, jobs, langue, modifications, synchro
from ia_project_hub.access import AdminError
from ia_project_hub.models import RequirementChange, RequirementSync, RequirementVersion
from ia_project_hub.settings import Settings
from ia_project_hub.site import SITE
from ia_project_hub.ui_web.app import create_app

CLE = "k" * 40
CHEF = access.User("CHEF", "Patrick Chef", role=access.TECH_ADMIN)
NOUVELLE = {
    "persona": "Tous les utilisateurs",
    "fonction": "Accès",
    "veux": "voir le tableau des incidents ouverts",
    "pour": "suivre la journée",
    "attendu": "Le tableau liste les incidents ouverts.",
}


def hub(tmp_path: Path, monkeypatch, nom: str, env: str, cle: str = CLE, **autres: object) -> Settings:
    dossier = tmp_path / nom
    dossier.mkdir()
    url = "sqlite:///%s" % (dossier / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(dossier))
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)  # le tech admin vient de TECH_ADMINS seul (30/11/2026)
    return Settings(
        tech_admins_raw=TECH,
        env=env,
        database_url=url,
        secret_key="test-" + nom,
        data_dir=str(dossier),
        sync_key=cle,
        app_base_url="https://hub-%s.example" % nom,
        **autres,
    )  # type: ignore[arg-type]


@contextmanager
def base(settings: Settings) -> Iterator[Session]:
    moteur = make_engine(settings.database_url)
    try:
        with make_session_factory(moteur)() as db:
            yield db
    finally:
        moteur.dispose()


def navigateur(settings: Settings, qui: str = "TECH") -> TestClient:
    client = TestClient(create_app(settings))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    client.post("/view-as", data={"login": qui, "csrf": jeton(client.get("/index.html").text)})
    return client


def jeton(page: str) -> str:
    return page.split('name="csrf" value="', 1)[1].split('"', 1)[0]


def exporter(client: TestClient, *projets: str) -> bytes:
    page = client.get("/admin/synchro").text
    reponse = client.post("/admin/synchro/exporter", data={"csrf": jeton(page), "projets": list(projets)})
    assert reponse.status_code == 200, reponse.text
    assert reponse.headers["content-type"].startswith("application/json")
    return reponse.content


def apercu(client: TestClient, fichier: bytes):
    page = client.get("/admin/synchro").text
    return client.post(
        "/admin/synchro/apercu", data={"csrf": jeton(page)}, files={"fichier": ("exigences.json", fichier, "application/json")}
    )


def importer(client: TestClient, page: str, choix=None):
    cle = re.findall(r'name="choix" value="([^"]+)"[^>]*?( checked)?>', page)
    fichier = html.unescape(page.split('name="fichier" value="', 1)[1].split('"', 1)[0])
    coches = [c for c, ok in cle if ok] if choix is None else choix
    return client.post("/admin/synchro/importer", data={"csrf": jeton(page), "fichier": fichier, "choix": coches}, follow_redirects=False)


@pytest.fixture()
def deux(tmp_path: Path, monkeypatch):
    dev = hub(tmp_path, monkeypatch, "dev", "dev")
    prod = hub(tmp_path, monkeypatch, "prod", "prod")
    liste = modifications.surveyed(SITE)["govco"]
    with base(dev) as db:  # le chef saisit une exigence et en réécrit une relevée, sur le dev
        numero = modifications.add(db, "govco", liste, CHEF, datetime.now(), NOUVELLE, langue.FR)
        modifications.edit(
            db,
            "govco",
            liste,
            "EX-001",
            CHEF,
            datetime.now(),
            dict(liste[0], veux="ouvrir le portail par le SSO de la banque", attendu=""),
            langue.FR,
        )
        db.commit()
    return dev, prod, numero


@pytest.mark.exigence("EX-091")
def test_les_exigences_du_dev_passent_en_prod_avec_leur_historique(deux):
    dev, prod, numero = deux
    with base(prod) as db:  # un PO a déjà ajouté une exigence en prod : le même numéro y est pris
        pris = modifications.add(
            db, "govco", modifications.surveyed(SITE)["govco"], CHEF, datetime.now(), dict(NOUVELLE, veux="exporter le tableau"), langue.FR
        )
        db.commit()
    assert pris == numero
    fichier = exporter(navigateur(dev), "govco")
    client = navigateur(prod)
    page = apercu(client, fichier)
    assert page.status_code == 200
    texte = page.text
    assert "Nouvelle" in texte and "Modification" in texte and "voir le tableau des incidents ouverts" in texte
    assert "%s là-bas" % numero in texte  # renumérotée : son numéro est pris ici
    with base(prod) as db:
        assert db.query(RequirementChange).count() == 1  # l'aperçu n'écrit rien
    fait = importer(client, texte)
    assert fait.status_code == 303 and "/admin/synchro?message=" in fait.headers["location"]
    with base(prod) as db:
        lignes = modifications.changes(db, "govco")
        importee = next(r for r in lignes.values() if r.origin and r.added)
        assert importee.number != numero and importee.want == NOUVELLE["veux"]
        assert importee.changed_by == "Patrick Chef"  # écrite telle qu'au dev : qui et quand
        assert lignes["EX-001"].want == "ouvrir le portail par le SSO de la banque"
        actions = [v.action for v in db.query(RequirementVersion).filter_by(number=importee.number)]
        assert actions == ["ajoutee", "importee"]
        assert [x.direction for x in db.query(RequirementSync)] == ["import"]
    affichee = client.get("/projets/govco-exigences.html").text
    assert "voir le tableau des incidents ouverts" in affichee
    journal = client.get("/admin/synchro").text
    assert "Nouvelle 1" in journal and "Modification 1" in journal


@pytest.mark.exigence("EX-092")
def test_un_second_import_ne_double_rien(deux):
    dev, prod, _ = deux
    fichier = exporter(navigateur(dev), "govco")
    client = navigateur(prod)
    importer(client, apercu(client, fichier).text)
    texte = apercu(client, fichier).text
    assert 'name="choix"' not in texte and "Déjà à jour" in texte
    with base(prod) as db:
        assert db.query(RequirementChange).count() == 2


@pytest.mark.exigence("EX-092")
def test_une_mise_a_jour_passe_un_conflit_attend(deux):
    dev, prod, numero = deux
    client_dev, client = navigateur(dev), navigateur(prod)
    importer(client, apercu(client, exporter(client_dev, "govco")).text)
    liste = modifications.surveyed(SITE)["govco"]
    with base(prod) as db:  # réécrite aussi en prod depuis
        modifications.edit(db, "govco", liste, "EX-001", CHEF, datetime.now(), dict(liste[0], veux="entrer en prod"), langue.FR)
        db.commit()
    with base(dev) as db:
        modifications.edit(db, "govco", liste, numero, CHEF, datetime.now(), dict(NOUVELLE, veux="voir les incidents"), langue.FR)
        modifications.edit(db, "govco", liste, "EX-001", CHEF, datetime.now(), dict(liste[0], veux="entrer en dev"), langue.FR)
        db.commit()
    texte = apercu(client, exporter(client_dev, "govco")).text
    assert re.search(r'value="govco\|%s" aria-label="%s" checked' % (numero, numero), texte)  # mise à jour
    assert re.search(r'value="govco\|EX-001" aria-label="EX-001">', texte)  # conflit : pas coché
    assert "Conflit" in texte and "entrer en prod" in texte and "entrer en dev" in texte
    importer(client, texte)
    with base(prod) as db:
        lignes = modifications.changes(db, "govco")
        assert lignes["EX-001"].want == "entrer en prod" and lignes[numero].want == "voir les incidents"


@pytest.mark.exigence("EX-092")
def test_un_fichier_douteux_est_refuse(deux, tmp_path, monkeypatch):
    dev, prod, _ = deux
    fichier = exporter(navigateur(dev), "govco")
    client = navigateur(prod)
    externe = json.loads(fichier)
    externe["content"] = externe["content"].replace("voir le tableau", "supprimer le tableau")
    refus = apercu(client, json.dumps(externe).encode())
    assert refus.status_code == 400 and "Signature refusée" in refus.text
    assert "pas un export d&#39;exigences" in apercu(client, b"{pas du json").text
    assert "vient de ce serveur" in apercu(navigateur(dev), fichier).text
    autre = hub(tmp_path, monkeypatch, "uat", "uat", cle="u" * 40)
    assert "Signature refusée" in apercu(navigateur(autre), fichier).text
    with pytest.raises(AdminError, match="trop ancien"):
        synchro.read(prod, fichier, datetime.now() + timedelta(days=synchro.MAX_DAYS + 1))
    falsifie = {"csrf": jeton(client.get("/admin/synchro").text), "fichier": json.dumps(externe), "choix": ["govco|EX-001"]}
    assert "erreur=" in client.post("/admin/synchro/importer", data=falsifie, follow_redirects=False).headers["location"]
    with base(prod) as db:
        assert db.query(RequirementChange).count() == 0


@pytest.mark.exigence("EX-091")
def test_reserve_au_tech_admin_et_a_la_cle(tmp_path, monkeypatch):
    sans = hub(tmp_path, monkeypatch, "sans", "dev", cle="court")
    client = navigateur(sans)
    page = client.get("/admin/synchro").text
    assert "HUB_SYNC_KEY n&#39;est pas réglée" in page and "/admin/synchro/exporter" not in page
    assert "/admin/synchro" in client.get("/index.html").text  # l'entrée du menu Tech admin
    refus = client.post("/admin/synchro/exporter", data={"csrf": jeton(page), "projets": ["govco"]}, follow_redirects=False)
    assert "erreur=" in refus.headers["location"]
    lecteur = navigateur(sans, "READER")
    assert lecteur.get("/admin/synchro").status_code == 403
    assert "/admin/synchro" not in lecteur.get("/index.html").text
    assert navigateur(sans, "PO-TPRM").post("/admin/synchro/exporter", data={"csrf": "x"}).status_code == 403
    en_ligne = hub(tmp_path, monkeypatch, "ligne", "demo", liens_en_ligne="govco=https://x.example")
    assert navigateur(en_ligne).get("/admin/synchro").status_code == 404


# Les deux séries de numéros (03/11/2026, Bruno) : EX-nnn écrite dans le dépôt, EXPO-nnn saisie sur un hub. Le chef a
# presque tout validé sur GovCo en dev : ces essais rejouent le passage du dev à la prod.
PNG = b"\x89PNG\r\n\x1a\n" + b"preuve"
LISTE = modifications.surveyed(SITE)["govco"]
A_VALIDER = [x for x in LISTE if x["etat"] == "a-valider"]


def ligne_saisie(numero: str, veux: str, **autres: object) -> RequirementChange:
    """Une exigence saisie sur le portail avant les deux séries, comme la base de la banque en garde."""
    return RequirementChange(
        project="govco",
        number=numero,
        added=True,
        persona="Tous les utilisateurs",
        function="Accès",
        role="utilisateur",
        want=veux,
        lang="fr",
        changed_by="Patrick Chef",
        changed_at=datetime(2026, 10, 23, 10, 0),
        **autres,
    )


def comme_avant(db: Session) -> None:
    """Le hub tel qu'avant cette version : rien de renommé encore."""
    db.delete(db.get(synchro.Setting, synchro.RETYPED))
    db.flush()


@pytest.mark.exigence("EX-132")
def test_une_saisie_prend_un_numero_expo_sans_toucher_au_numero_du_depot(deux):
    dev, _, numero = deux
    assert numero == "EXPO-001"
    with base(dev) as db:
        suivante = modifications.add(db, "govco", LISTE, CHEF, datetime.now(), dict(NOUVELLE, veux="autre"), langue.FR)
        assert suivante == "EXPO-002"
        modifications.remove(db, "govco", LISTE, suivante, CHEF, datetime.now(), "")
        db.commit()
        # supprimée, son numéro garde son historique : il n'est pas repris
        assert modifications.add(db, "govco", LISTE, CHEF, datetime.now(), NOUVELLE, langue.FR) == "EXPO-003"
    client = navigateur(dev)
    assert client.get("/exigences/govco/%s" % numero).status_code == 200
    assert 'id="%s"' % numero in client.get("/projets/govco-exigences.html").text


@pytest.mark.exigence("EX-133")
def test_le_stock_est_renomme_une_fois_et_ce_que_le_depot_tient_ne_bouge_pas(tmp_path, monkeypatch):
    dev = hub(tmp_path, monkeypatch, "dev", "dev")
    tenue = str(A_VALIDER[0]["numero"])
    with base(dev) as db:
        comme_avant(db)
        db.add(ligne_saisie("EX-900", "voir le tableau", origin="PROD https://hub#EX-900"))
        db.add(ligne_saisie("EX-901", "exporter le tableau", links="EX-900, EX-001"))
        db.add(ligne_saisie(tenue, str(A_VALIDER[0]["veux"]), validated_by="Patrick Chef", validated_at=datetime(2026, 10, 30, 9, 0)))
        db.add(
            RequirementVersion(
                project="govco",
                number="EX-900",
                action="ajoutee",
                by="Patrick Chef",
                at=datetime(2026, 10, 23, 10, 0),
                want="voir le tableau",
            )
        )
        db.commit()
        assert synchro.retype_once(db, dev, {"govco": LISTE}, datetime.now()) == {"govco": 2}
        db.commit()
        lignes = modifications.changes(db, "govco")
        assert set(lignes) == {"EXPO-900", "EXPO-901", tenue}
        assert lignes["EXPO-900"].origin == "PROD https://hub#EXPO-900"
        assert lignes["EXPO-901"].links == "EXPO-900, EX-001"
        assert lignes[tenue].validated_at is not None  # le dépôt la tient : elle reste, avec sa validation
        assert [v.action for v in modifications.history(db, "govco")["EXPO-900"]] == ["ajoutee", "renommee"]
        assert [x.direction for x in db.query(RequirementSync)] == ["renommage"]
        db.add(ligne_saisie("EX-902", "plus tard"))
        db.commit()
        assert synchro.retype_once(db, dev, {"govco": LISTE}, datetime.now()) == {}  # une fois seulement
        assert "EX-902" in modifications.changes(db, "govco")
    assert "Renommage" in navigateur(dev).get("/admin/synchro").text


@pytest.mark.exigence("EX-134")
def test_un_texte_different_est_la_meme_exigence_sans_rien_arbitrer(tmp_path, monkeypatch):
    """Bruno, 12/11/2026 : « que tout se fasse tout seul ». Un texte saisi sous un numéro que le dépôt tient est toujours la
    même exigence reformulée : elle garde l'état de la liste (ses tests), le texte tapé reste dans son historique."""
    dev = hub(tmp_path, monkeypatch, "dev", "dev")
    meme = str(A_VALIDER[0]["numero"])
    with base(dev) as db:
        comme_avant(db)
        db.add(ligne_saisie(meme, "le texte du métier, reformulé ensuite"))
        db.commit()
        assert synchro.retype_once(db, dev, {"govco": LISTE}, datetime.now()) == {}  # aucune d'office
        db.commit()
    client = navigateur(dev)
    assert "arbitrer" not in client.get("/admin/synchro").text
    assert client.post("/admin/synchro/arbitrer", data={"csrf": "x"}).status_code in (404, 405)
    rang = client.get("/projets/govco-exigences.html").text.split('id="%s"' % meme, 1)[1].split("</tr>", 1)[0]
    assert "Saisie sur le portail avec un autre texte" in html.unescape(rang)
    assert 'id="EXPO-' + meme[3:] + '"' not in client.get("/projets/govco-exigences.html").text


def autre_exigence(db: Session, numero: str, veux: str, quand: datetime) -> str:
    """Ce que faisait « Autre exigence » de Tech admin > Synchronisation jusqu'au 12/11/2026 (GovCo EX-258 à EX-267 sur le
    hub de dev de la banque) : le texte tapé devenu EXPO, à faire, la validation restée à l'EX."""
    expo = "EXPO-" + numero[3:]
    db.add(ligne_saisie(expo, veux))
    db.add(
        RequirementChange(
            project="govco",
            number=numero,
            added=False,
            changed_by="Patrick Chef",
            changed_at=quand,
            validated_by="Patrick Chef",
            validated_at=quand,
        )
    )
    db.add(RequirementVersion(project="govco", number=expo, action="ajoutee", by="Damien Métier", at=quand, want=veux))
    db.add(
        RequirementVersion(
            project="govco", number=expo, action="renommee", by="Patrick Chef", at=quand, want=veux, reason="%s -> %s" % (numero, expo)
        )
    )
    db.add(
        RequirementVersion(
            project="govco", number=numero, action="arbitree", by="Patrick Chef", at=quand, reason="Autre exigence : devenue %s" % expo
        )
    )
    db.commit()
    return expo


def coche(page: str, cle: str) -> bool:
    return bool(re.search(r'value="%s"[^>]*checked' % re.escape(cle), page))


def redemarrer(settings: Settings, monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", settings.database_url)
    monkeypatch.setenv("DATA_DIR", settings.data_dir)
    assert jobs.main(["init-db"]) == 0


def grille(settings: Settings) -> str:
    return navigateur(settings).get("/projets/govco-exigences.html").text


@pytest.mark.exigence("EX-142")
def test_une_expo_faite_par_l_arbitrage_revient_a_son_ex_sur_les_deux_hubs(tmp_path, monkeypatch):
    dev = hub(tmp_path, monkeypatch, "dev", "dev")
    prod = hub(tmp_path, monkeypatch, "prod", "prod")
    numero = str(A_VALIDER[0]["numero"])
    quand = datetime.now() - timedelta(days=2)
    with base(dev) as db:
        expo = autre_exigence(db, numero, "le texte du métier", quand)
        db.add(ligne_saisie("EXPO-900", "une vraie nouvelle demande", links=expo))
        db.commit()
    ancien = exporter(navigateur(dev), "govco")  # avant la retouche, la prod avait reçu l'EXPO
    client = navigateur(prod)
    assert importer(client, apercu(client, ancien).text).status_code == 303
    assert 'id="%s"' % expo in grille(prod)

    redemarrer(dev, monkeypatch)  # la nouvelle version démarre : le rattachement se fait seul
    page = grille(dev)
    assert 'id="%s"' % expo not in page
    rang = page.split('id="%s"' % numero, 1)[1].split("</tr>", 1)[0]
    assert "Validée" in rang  # l'état de la liste et sa validation, plus « à faire »
    with base(dev) as db:
        lignes = modifications.changes(db, "govco")
        assert lignes[numero].added and lignes[numero].want == "le texte du métier"
        assert lignes[expo].rejoined_to == numero and not lignes[expo].added
        assert lignes["EXPO-900"].links == numero  # ce qui la citait suit
        actions = [v.action for v in modifications.history(db, "govco")[numero]]
        assert "ajoutee" in actions and actions[-1] == "rattachee"
        assert [x.direction for x in db.query(RequirementSync)][-1] == "rattachement"
    redemarrer(dev, monkeypatch)
    with base(dev) as db:  # une fois suffit : rien ne bouge au démarrage suivant
        assert [x.direction for x in db.query(RequirementSync)].count("rattachement") == 1

    page = apercu(client, exporter(navigateur(dev), "govco")).text
    assert "Rattachement" in page and coche(page, "govco|" + expo)
    assert importer(client, page).status_code == 303
    page = grille(prod)
    assert 'id="%s"' % expo not in page and 'id="EXPO-900"' in page
    assert "Validée" in page.split('id="%s"' % numero, 1)[1].split("</tr>", 1)[0]
    with base(prod) as db:
        assert modifications.changes(db, "govco")[expo].rejoined_to == numero

    # l'ancien fichier, encore valable, ne la ramène pas ; le nouveau, une seconde fois, ne change rien
    page = apercu(client, ancien).text
    assert not coche(page, "govco|" + expo) and ">Nouvelle</span>" not in page
    page = apercu(client, exporter(navigateur(dev), "govco")).text
    assert ">Rattachement</span>" not in page and ">Nouvelle</span>" not in page


@pytest.mark.exigence("EX-142")
def test_le_rattachement_ne_touche_pas_une_expo_saisie_pour_elle_meme(tmp_path, monkeypatch):
    dev = hub(tmp_path, monkeypatch, "dev", "dev")
    with base(dev) as db:
        db.add(ligne_saisie("EXPO-" + str(LISTE[0]["numero"])[3:], "une demande à elle"))
        db.commit()
    redemarrer(dev, monkeypatch)
    assert 'id="EXPO-%s"' % str(LISTE[0]["numero"])[3:] in grille(dev)


@pytest.mark.exigence("EX-143")
def test_hors_production_la_saisie_dit_qu_elle_ne_compte_pas(tmp_path, monkeypatch):
    dev = hub(tmp_path, monkeypatch, "dev", "dev")
    prod = hub(tmp_path, monkeypatch, "prod", "prod")
    phrase = "Ce que vous saisissez ici ne sera pas pris en compte"
    for adresse in ("/exigences/govco/ajouter", "/exigences/govco/EX-001/modifier"):
        page = html.unescape(navigateur(dev).get(adresse).text)
        assert "vous êtes sur le hub de DEV" in page and phrase in page
        assert phrase not in html.unescape(navigateur(prod).get(adresse).text)


@pytest.mark.exigence("EX-135")
def test_le_dev_valide_passe_en_prod_avec_ses_justificatifs_sans_doublon(tmp_path, monkeypatch):
    dev = hub(tmp_path, monkeypatch, "dev", "dev")
    prod = hub(tmp_path, monkeypatch, "prod", "prod")
    reportee, validee = str(A_VALIDER[0]["numero"]), str(A_VALIDER[1]["numero"])
    jour = datetime(2026, 10, 30, 9, 0)
    dossier = synchro.proofs_dir(dev, "govco")
    dossier.mkdir(parents=True)
    (dossier / (validee + "-20261030-090000.png")).write_bytes(PNG)
    with base(dev) as db:
        # saisie sur le portail, reportée dans le dépôt, puis validée par le chef : c'est elle que l'ancien import perdait
        db.add(ligne_saisie(reportee, str(A_VALIDER[0]["veux"]), validated_by="Patrick Chef", validated_at=jour))
        db.add(
            RequirementChange(
                project="govco",
                number=validee,
                added=False,
                changed_by="Patrick Chef",
                changed_at=jour,
                validated_by="Patrick Chef",
                validated_at=jour,
                validation_note="Essayée en dev",
                validation_capture=validee + "-20261030-090000.png",
            )
        )
        modifications.add(db, "govco", LISTE, CHEF, jour, NOUVELLE, langue.FR)
        db.commit()
    client = navigateur(prod)
    fichier = exporter(navigateur(dev), "govco")
    page = apercu(client, fichier).text
    assert "Conflit" not in page and "Inconnue ici" not in page
    assert importer(client, page).status_code == 303
    with base(prod) as db:
        lignes = modifications.changes(db, "govco")
        assert set(lignes) == {reportee, validee, "EXPO-001"}  # aucune en double, chacune à son numéro
        fusion = {str(x["numero"]): x for x in modifications.merged(LISTE, lignes, langue.FR)}
    assert fusion[reportee]["etat"] == "validee" and fusion[validee]["etat"] == "validee"
    assert "Patrick Chef" in str(fusion[reportee]["detail"]) and "30/10/2026" in str(fusion[reportee]["detail"])
    assert fusion[validee]["validation"]["justification"] == "Essayée en dev"  # type: ignore[index]
    assert fusion["EXPO-001"]["etat"] == "a-faire"
    preuve = client.get("/exigences/govco/%s/justificatif" % validee)
    assert preuve.status_code == 200 and preuve.content == PNG
    # et un second passage ne double rien
    page = apercu(client, exporter(navigateur(dev), "govco")).text
    assert "Déjà à jour" in page and ">Nouvelle</span>" not in page


@pytest.mark.exigence("EX-135")
def test_une_exigence_deja_importee_ne_se_double_pas_apres_le_renommage(tmp_path, monkeypatch):
    dev = hub(tmp_path, monkeypatch, "dev", "dev")
    prod = hub(tmp_path, monkeypatch, "prod", "prod")
    quand = datetime(2026, 10, 23, 10, 0)
    source = synchro.source_of(dev)
    empreinte = synchro.fingerprint({c: getattr(ligne_saisie("EX-900", "voir le tableau"), c) for c in synchro.CONTENT})
    with base(dev) as db:
        comme_avant(db)
        db.add(ligne_saisie("EX-900", "voir le tableau"))
        db.commit()
        synchro.retype_once(db, dev, {"govco": LISTE}, quand)
        db.commit()
    with base(prod) as db:  # importée en prod par l'ancienne version, sous le nom qu'elle avait en dev
        comme_avant(db)
        db.add(ligne_saisie("EX-900", "voir le tableau", origin="%s#EX-900" % source, synced_hash=empreinte))
        db.commit()
        synchro.retype_once(db, prod, {"govco": LISTE}, quand)
        db.commit()
    page = apercu(navigateur(prod), exporter(navigateur(dev), "govco")).text
    assert "Déjà à jour" in page and 'value="govco|EXPO-900"' not in page


@pytest.mark.exigence("EX-135")
def test_un_export_de_l_ancienne_version_est_refuse(tmp_path, monkeypatch):
    prod = hub(tmp_path, monkeypatch, "prod", "prod")
    contenu = json.dumps(
        {
            "format": synchro.FORMAT,
            "version": 1,
            "source": "DEV https://x",
            "exported_by": "P",
            "exported_at": datetime.now().isoformat(timespec="seconds"),
            "projects": {},
        }
    )
    fichier = json.dumps({"content": contenu, "signature": synchro._signature(prod, contenu)}).encode("utf-8")
    reponse = apercu(navigateur(prod), fichier)
    assert reponse.status_code == 400 and "même version" in html.unescape(reponse.text)


@pytest.mark.exigence("EX-136")
def test_une_exigence_du_depot_modifiee_garde_son_numero_et_le_dit(deux):
    dev, _, _ = deux
    page = navigateur(dev).get("/projets/govco-exigences.html").text
    rang = page.split('id="EX-001"', 1)[1].split("</tr>", 1)[0]
    assert '<span class="badge badge-info">Modifiée</span>' in rang
    assert '<span class="badge badge-info">Modifiée</span>' not in page.split('id="EX-002"', 1)[1].split("</tr>", 1)[0]


@pytest.mark.exigence("EX-137")
def test_l_export_donne_le_texte_saisi_par_le_metier(tmp_path, monkeypatch):
    dev = hub(tmp_path, monkeypatch, "dev", "dev")
    numero = str(LISTE[0]["numero"])
    with base(dev) as db:
        db.add(ligne_saisie(numero, "le texte du métier, reformulé ensuite"))
        db.commit()
    texte = navigateur(dev).get("/exigences/govco/export.md").text
    assert "## Saisies sur le portail avec un autre texte que la liste" in texte
    assert "| %s | le texte du métier, reformulé ensuite |" % numero in texte


@pytest.mark.exigence("EX-135")
def test_un_export_de_plus_d_un_mega_s_importe(tmp_path, monkeypatch):
    """L'aperçu porte le fichier dans un champ du formulaire, qu'un formulaire arrête à 1 Mo sans réglage : un export
    avec une seule capture de justificatif le dépasse."""
    dev = hub(tmp_path, monkeypatch, "dev", "dev")
    prod = hub(tmp_path, monkeypatch, "prod", "prod")
    validee = str(A_VALIDER[1]["numero"])
    jour = datetime(2026, 10, 30, 9, 0)
    image = PNG + bytes(range(256)) * 4000  # une capture d'un mega
    dossier = synchro.proofs_dir(dev, "govco")
    dossier.mkdir(parents=True)
    (dossier / (validee + "-20261030-090000.png")).write_bytes(image)
    with base(dev) as db:
        db.add(
            RequirementChange(
                project="govco",
                number=validee,
                added=False,
                changed_by="Patrick Chef",
                changed_at=jour,
                validated_by="Patrick Chef",
                validated_at=jour,
                validation_note="Essayée en dev",
                validation_capture=validee + "-20261030-090000.png",
            )
        )
        db.commit()
    client = navigateur(prod)
    fichier = exporter(navigateur(dev), "govco")
    assert len(fichier) > 1024 * 1024
    assert importer(client, apercu(client, fichier).text).status_code == 303
    assert client.get("/exigences/govco/%s/justificatif" % validee).content == image


def test_le_diagnostic_dit_la_cle_de_synchronisation(tmp_path, monkeypatch):
    from ia_project_hub import diagnostics

    reglee = hub(tmp_path, monkeypatch, "dev", "dev")
    assert diagnostics.requirements_sync(reglee).state == diagnostics.OK
    assert diagnostics.requirements_sync(reglee) in diagnostics.run_checks(reglee, tmp_path, model=False)
    courte = diagnostics.requirements_sync(hub(tmp_path, monkeypatch, "court", "dev", cle="trop-courte"))
    assert courte.state == diagnostics.WARN and "11 characters" in courte.detail and "trop-courte" not in courte.detail
    absente = diagnostics.requirements_sync(hub(tmp_path, monkeypatch, "sans", "dev", cle=""))
    assert absente.state == diagnostics.OK and "not set" in absente.detail
