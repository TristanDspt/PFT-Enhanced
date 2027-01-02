# pipelines/etl/import_bank_files.py

import logging
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import Engine, text

from core import config
from core.db_engine import create_db_engine
from core.utils import load_yaml, setup_logging

logger = logging.getLogger(__name__)


# ── Lecture des fichiers ──────────────────────────────────────────────────────

def find_file(folder: Path, keyword: str) -> Path | None:
    """
    Cherche le premier fichier dont le nom contient le mot-clé.

    Args:
        folder (Path): Dossier à parcourir.
        keyword (str): Texte recherché dans le nom du fichier.

    Returns:
        Path | None: Chemin du fichier, ou None si rien ne correspond.
    """
    return next((path for path in folder.iterdir() if keyword in path.name), None)


def read_bank_file(file_path: Path, read_params: dict) -> pd.DataFrame:
    """
    Lit un fichier bancaire CSV ou Excel, selon son extension.

    Args:
        file_path (Path): Fichier à lire.
        read_params (dict): Réglages pandas du format.

    Returns:
        pd.DataFrame: Colonnes quote_date et price.
    """
    if file_path.suffix.lower() == ".csv":
        return pd.read_csv(file_path, **read_params)
    return pd.read_excel(file_path, **read_params)


# ── Écriture en base ──────────────────────────────────────────────────────────

def get_asset_ids(engine: Engine) -> dict[str, int]:
    """
    Associe chaque nom d'actif à son identifiant.

    Args:
        engine (Engine): Connexion à la base.

    Returns:
        dict[str, int]: {asset_name: asset_id}.
    """
    assets_df = pd.read_sql("SELECT asset_id, asset_name FROM asset", engine)
    # tolist() donne des int Python : psycopg2 ne sait pas passer un int numpy
    return dict(zip(assets_df["asset_name"], assets_df["asset_id"].tolist()))


def insert_new_quotes(engine: Engine, asset_id: int, quotes_df: pd.DataFrame) -> int:
    """
    Insère les cours plus récents que le dernier cours connu de l'actif.

    Args:
        engine (Engine): Connexion à la base.
        asset_id (int): Identifiant de l'actif.
        quotes_df (pd.DataFrame): Cours lus dans le fichier.

    Returns:
        int: Nombre de lignes insérées.
    """
    query = text("SELECT MAX(quote_date) FROM quote WHERE asset_id = :asset_id")
    last_date = pd.read_sql(query, engine, params={"asset_id": asset_id}).iloc[0, 0]
    if last_date is not None:
        quotes_df = quotes_df[quotes_df["quote_date"] > pd.to_datetime(last_date)]

    if not quotes_df.empty:
        quotes_df.assign(asset_id=asset_id).to_sql("quote", engine, if_exists="append", index=False)
    return len(quotes_df)


# ── Orchestration ─────────────────────────────────────────────────────────────

def import_files(engine: Engine) -> int:
    """
    Importe le fichier de chaque actif décrit dans bank.yaml.

    Args:
        engine (Engine): Connexion à la base.

    Returns:
        int: Nombre d'actifs en erreur.
    """
    banks = load_yaml(config.BANK_CONFIG_PATH, required=True)
    asset_ids = get_asset_ids(engine)
    error_count = 0

    for name, asset in banks["assets"].items():
        asset_id = asset_ids.get(name)
        if asset_id is None:
            logger.error("Actif %s introuvable en base.", name)
            error_count += 1
            continue

        try:
            file_path = find_file(config.DOWNLOADS_DIR, asset["keyword"])
            if file_path is None:
                logger.warning("Fichier %s non trouvé dans le dossier.", name)
                continue

            read_params = banks["formats"][asset["format"]]
            quotes_df = read_bank_file(file_path, read_params)
            added_count = insert_new_quotes(engine, asset_id, quotes_df)
            if added_count:
                logger.info("%d lignes ajoutées pour %s", added_count, name)
            else:
                logger.info("%s déjà à jour.", name)
        except Exception:
            logger.exception("Erreur sur %s", name)
            error_count += 1
    return error_count


def main() -> int:
    """
    Point d'entrée du script.

    Returns:
        int: Code de sortie (0 si tout va bien, 1 sinon).
    """
    setup_logging(config.LOGS_DIR / "import_bank_files.log")
    logger.info("-" * 50, extra={"file_only": True})
    logger.info("Démarrage de l'import des fichiers bancaires.", extra={"file_only": True})
    engine = None
    try:
        engine = create_db_engine()
        error_count = import_files(engine)
    except Exception:
        logger.exception("Arrêt du script sur une erreur")
        return 1
    finally:
        if engine is not None:
            engine.dispose()

    logger.info("Terminé, %d actif(s) en erreur.", error_count, extra={"file_only": True})
    return 1 if error_count else 0


if __name__ == "__main__":
    sys.exit(main())