# pipelines/etl/update_quotes.py

import logging
import sys
from datetime import date

import pandas as pd
import yfinance as yf
from sqlalchemy import Engine

from core import config
from core.db_engine import create_db_engine
from core.utils import setup_logging

logger = logging.getLogger(__name__)

DEFAULT_START_DATE = date(2020, 1, 1)


# ── Lecture en base ───────────────────────────────────────────────────────────

def get_tickers(engine: Engine) -> pd.DataFrame:
    """
    Récupère les actifs cotés et leur dernière date de cotation.

    Args:
        engine (Engine): Connexion à la base.

    Returns:
        pd.DataFrame: Colonnes asset_id, ticker et last_date (None si aucun cours).
    """
    query = """
        SELECT a.asset_id, a.ticker, MAX(q.quote_date) AS last_date
        FROM asset a
        LEFT JOIN quote q ON q.asset_id = a.asset_id
        WHERE a.ticker IS NOT NULL
        GROUP BY a.asset_id, a.ticker
    """
    return pd.read_sql(query, engine)


# ── Téléchargement ────────────────────────────────────────────────────────────

def download_quotes(ticker: str, asset_id: int, start_date: date) -> pd.DataFrame:
    """
    Télécharge les cours d'un ticker et les met au format de la table quote.

    Args:
        ticker (str): Symbole Yahoo Finance.
        asset_id (int): Identifiant de l'actif en base.
        start_date (date): Première date à télécharger.

    Returns:
        pd.DataFrame: Colonnes quote_date, price, asset_id (vide si rien de neuf).
    """
    raw_df = yf.download(ticker, start=start_date, multi_level_index=False)
    if raw_df.empty:
        return raw_df

    quotes_df = raw_df["Close"].reset_index()
    quotes_df.columns = ["quote_date", "price"]
    quotes_df["quote_date"] = pd.to_datetime(quotes_df["quote_date"]).dt.date
    quotes_df["asset_id"] = asset_id
    return quotes_df


# ── Orchestration ─────────────────────────────────────────────────────────────

def update_quotes(engine: Engine) -> int:
    """
    Met à jour les cours de tous les actifs cotés.

    Args:
        engine (Engine): Connexion à la base.

    Returns:
        int: Nombre de tickers en erreur.
    """
    error_count = 0
    for row in get_tickers(engine).itertuples():
        # On redemande le dernier jour connu : un ticker valide renvoie toujours au moins une ligne
        start_date = row.last_date or DEFAULT_START_DATE
        try:
            quotes_df = download_quotes(row.ticker, row.asset_id, start_date)
            if quotes_df.empty:
                logger.error("Aucune donnée reçue pour %s.", row.ticker)
                error_count += 1
                continue

            if row.last_date:
                quotes_df = quotes_df[quotes_df["quote_date"] > row.last_date]
            if quotes_df.empty:
                logger.info("%s déjà à jour.", row.ticker)
                continue

            quotes_df.to_sql("quote", engine, if_exists="append", index=False)
            logger.info("%d lignes ajoutées pour %s", len(quotes_df), row.ticker)
        except Exception:
            logger.exception("Erreur sur %s", row.ticker)
            error_count += 1
    return error_count


def main() -> int:
    """
    Point d'entrée du script.

    Returns:
        int: Code de sortie (0 si tout va bien, 1 sinon).
    """
    setup_logging(config.LOGS_DIR / "update_quotes.log")
    logger.info("-" * 50)
    logger.info("Démarrage de la mise à jour des cours.")
    engine = None
    try:
        engine = create_db_engine()
        error_count = update_quotes(engine)
    except Exception:
        logger.exception("Arrêt du script sur une erreur")
        return 1
    finally:
        if engine is not None:
            engine.dispose()

    logger.info("Terminé, %d ticker(s) en erreur.", error_count)
    return 1 if error_count else 0


if __name__ == "__main__":
    sys.exit(main())