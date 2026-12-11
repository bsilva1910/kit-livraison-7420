"""Revenir à une version précédente (30/10/2026) : le hub de la banque ramené de la livraison 262 à la 257 ne démarrait
plus, la base était en 0017 et la 257 ne la connaissait pas (« Can't locate revision »). Une version plus ancienne
démarre désormais sur une base qu'une version plus récente a migrée, sans rien supprimer ; et une migration ne fait
qu'ajouter, sans quoi la version précédente ne saurait plus lire la base."""

from __future__ import annotations

import ast
import io
import shutil
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from bnp_shared.db import make_engine
from ia_project_hub import diagnostics, jobs, schema
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

VERSIONS = jobs.ROOT / "migrations" / "versions"
# Depuis 0014, chaque migration n'ajoute que : on peut revenir à toute version qui accepte une base en avance
ADDITIVES_DEPUIS = "0014"
INTERDITES = {"drop_column", "drop_table", "drop_index", "drop_constraint", "alter_column", "rename_table"}


def version_precedente(tmp_path: Path, sans: str) -> Path:
    """Le dossier d'une version plus ancienne : les mêmes migrations, sans les plus récentes à partir de « sans »."""
    racine = tmp_path / "ancienne"
    (racine / "migrations").mkdir(parents=True)
    shutil.copy(jobs.ROOT / "alembic.ini", racine / "alembic.ini")
    shutil.copy(jobs.ROOT / "migrations" / "env.py", racine / "migrations" / "env.py")
    shutil.copytree(
        VERSIONS,
        racine / "migrations" / "versions",
        ignore=lambda _, noms: [n for n in noms if n[:4].isdigit() and n[:4] >= sans or n == "__pycache__"],
    )
    return racine


@pytest.mark.exigence("EX-122")
def test_une_version_precedente_demarre_sur_une_base_plus_recente_sans_rien_perdre(tmp_path: Path, monkeypatch):
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["seed-demo"]) == 0  # la version récente : base en tête
    engine = make_engine(url)
    with engine.begin() as con:
        con.execute(
            text(
                "INSERT INTO hub_requirement_changes (project, number, added, changed_by, changed_at, "
                "validation_note) VALUES ('tprm', 'EX-500', 1, 'Camille Durand', '2026-10-30 10:00:00', "
                "'Essayé en dev')"
            )
        )
    tete = schema.known()[0]
    monkeypatch.setattr(schema, "ROOT", version_precedente(tmp_path, tete))  # retour à la version d'avant
    assert schema.ahead(url) == [tete]
    assert jobs.main(["init-db"]) == 0  # avant le 30/10/2026 : « Can't locate revision », le conteneur s'arrêtait
    settings = Settings(env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path))
    check = diagnostics.database_schema(settings)
    assert check.state == diagnostics.WARN and "migrated by a later version" in check.detail
    with engine.begin() as con:  # la version d'avant écrit dans la base sans voir les colonnes ajoutées après elle
        con.execute(
            text(
                "INSERT INTO hub_requirement_changes (project, number, added, changed_by, changed_at) "
                "VALUES ('tprm', 'EX-501', 1, 'Camille Durand', '2026-10-30 11:00:00')"
            )
        )
    monkeypatch.setattr(schema, "ROOT", jobs.ROOT)  # puis de nouveau la version récente
    assert jobs.init_db(settings) == [] and schema.current(url) == [tete]
    with engine.connect() as con:  # rien de perdu, rien à refaire
        assert con.execute(text("SELECT validation_note FROM hub_requirement_changes WHERE number = 'EX-500'")).scalar() == "Essayé en dev"
    assert diagnostics.database_schema(settings).state == diagnostics.OK
    assert TestClient(create_app(settings)).get("/health").status_code == 200


@pytest.mark.exigence("EX-122")
def test_une_base_inconnue_ne_bloque_pas_le_demarrage(tmp_path: Path, monkeypatch):
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    assert jobs.main(["init-db"]) == 0
    with make_engine(url).begin() as con:  # une version plus récente que toutes, avec sa colonne
        con.execute(text("UPDATE alembic_version_ia_project_hub SET version_num = '0999'"))
        con.execute(text("ALTER TABLE hub_people ADD COLUMN futur VARCHAR(20)"))
    monkeypatch.setenv("ENVIRONMENT", "DEV")
    assert jobs.main(["seed-demo"]) == 0  # le script de démarrage de l'image : la personne déclarée quand même
    with make_engine(url).connect() as con:
        assert con.execute(text("SELECT COUNT(*) FROM hub_people")).scalar() == 3  # deux PO et un lecteur, aucun tech admin


@pytest.mark.exigence("EX-122")
@pytest.mark.parametrize("fichier", sorted(p.name for p in VERSIONS.glob("*.py") if p.name[:4] >= ADDITIVES_DEPUIS))
def test_une_migration_ne_fait_qu_ajouter(fichier: str):
    """Ni colonne ni table retirée, renommée ou modifiée, et une colonne ajoutée vide ou avec sa valeur par défaut :
    la version précédente lit et écrit la base sans la connaître. Retirer se fait en deux temps, quand plus aucune
    version en service ne lit ce qui part, par une migration décidée avec Bruno."""
    arbre = ast.parse((VERSIONS / fichier).read_text(encoding="utf-8"))
    [upgrade] = [n for n in arbre.body if isinstance(n, ast.FunctionDef) and n.name == "upgrade"]
    for appel in (n for n in ast.walk(upgrade) if isinstance(n, ast.Call)):
        nom = appel.func.attr if isinstance(appel.func, ast.Attribute) else getattr(appel.func, "id", "")
        assert nom not in INTERDITES, "%s : %s retire ou modifie" % (fichier, nom)
        if nom == "execute":
            sql = ast.unparse(appel.args[0]).upper()
            assert not any(mot in sql for mot in ("DELETE", "DROP", "ALTER", "RENAME")), fichier
        for colonne in (a for a in appel.args if nom == "add_column" and isinstance(a, ast.Call)):
            options = {k.arg: k.value for k in colonne.keywords}  # une table neuve, l'ancienne version n'y touche pas
            vide = options.get("nullable")
            assert (isinstance(vide, ast.Constant) and vide.value is True) or "server_default" in options, (
                "%s : une colonne ajoutée doit accepter NULL ou avoir server_default" % fichier
            )


def zip_avec(*revisions: str) -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("pyproject.toml", '[project]\nname = "ia-project-hub"\nversion = "0.1.0"\n')
        for numero in revisions:
            archive.writestr("migrations/versions/%s_x.py" % numero, "revision: str = '%s'\ndown_revision = None\n" % numero)
    return data.getvalue()


def test_les_revisions_d_un_zip(tmp_path: Path):
    chemin = tmp_path / "a.zip"
    chemin.write_bytes(zip_avec("0016", "0017"))
    assert schema.of_zip(chemin) == {"0016", "0017"}
    chemin.write_bytes(zip_avec())
    assert schema.of_zip(chemin) is None  # aucune migration
    assert schema.of_zip(tmp_path / "absent.zip") is None
