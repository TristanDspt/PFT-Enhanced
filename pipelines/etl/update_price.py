# pipelines/etl/update_price.py

import logging
import sys
from datetime import datetime, timedelta

import pandas as pd
import yfinance as yf

from core import config
from core.db_engine import create_db_engine

# --------------------------------------------------------------------------------

# Configure le journal (va créer un fichier update_price.log)
config.LOGS_DIR.mkdir(exist_ok=True)
logging.basicConfig(
    filename=config.LOGS_DIR / "update_price.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    encoding="utf-8",
)

logging.debug("Démarrage de la mise à jour automatique.")

# 1. Connection à la DB
engine = create_db_engine()

logging.debug("Connexion établie !")

# 2. Récupérer uniquement les actifs cotés (ceux qui ont un ticker)
query = """
    SELECT asset_id, ticker
    FROM asset
    WHERE ticker IS NOT NULL
"""
ticker_list_df = pd.read_sql(query, engine)

# 3. On demande à la base la date la plus récente qu'on possède
query_last_date = "SELECT MAX(quote_date) FROM quote"  # SELECT MAX renvoie NONE si la table est vide
last_date_in_db = pd.read_sql(query_last_date, engine).iloc[0, 0]

# 4. On définit la date de début pour Yahoo Finance
if last_date_in_db is None:
    start_date = "2020-01-01"
    logging.debug("Base vide, on récupère tout depuis 2020.")
else:
    # On ajoute +1 jour pour ne pas re-télécharger le dernier jour déjà présent
    start_date = last_date_in_db + timedelta(days=1)
    if start_date > datetime.now().date():
        logging.info(f"Déjà à jour (Dernière date : {last_date_in_db}).")
        logging.info("-" * 50)
        engine.dispose()
        sys.exit()
    logging.info(f"Dernière donnée en base : {last_date_in_db}. Ajout à partir du {start_date}")

# 5. LA BOUCLE
for index, row in ticker_list_df.iterrows():
    ticker   = row["ticker"]
    asset_id = row["asset_id"]

    try:
        temp_df = yf.download(ticker, start=start_date, multi_level_index=False)

        if not temp_df.empty:
            temp_df = temp_df["Close"].reset_index()
            temp_df.columns = ["quote_date", "price"]
            temp_df["asset_id"] = asset_id
            temp_df["quote_date"] = pd.to_datetime(temp_df["quote_date"]).dt.date

            # On injecte uniquement les nouvelles lignes
            temp_df.to_sql("quote", engine, if_exists="append", index=False)
            logging.info(f"Ajout de {len(temp_df)} nouvelles lignes pour {ticker}")
        else:
            logging.info(f"Déjà à jour pour {ticker}.")
    except Exception as e:  # noqa: BLE001
        logging.error(f"Erreur sur {ticker} : {e}")
engine.dispose()
logging.debug("Connexion fermée. Traitement terminé !")
logging.info("-" * 50)
