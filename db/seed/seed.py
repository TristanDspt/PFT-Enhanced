# db/seed/seed.py

"""Remplit la base DEMO avec des données fictives reproductibles."""

import os
import random
import sys
from datetime import date

from sqlalchemy import text

from core import config
from core.db_engine import create_db_engine
from db.seed.checks import run_checks
from db.seed.fetch_quotes import END_DATE, OUTPUT_PATH, START_DATE
from db.seed.movements import (
    generate_broker_movements,
    generate_pee_movements,
    generate_savings_movements,
    load_quotes,
    month_starts,
)
from db.seed.structure import ASSETS, PORTFOLIOS

RNG_SEED = 42
PEE_FUNDS = {"Fonds PEE Actions": (1000, 3000), "Fonds PEE Obligations": (500, 1500)}
SAVINGS_ACCOUNTS = {"Livret A": (50, 150, 0.02), "LEP": (100, 250, 0.05)}
ID_COLUMNS = {
    "app_user": "user_id",
    "portfolio": "portfolio_id",
    "asset": "asset_id",
    "holding": "holding_id",
    "movement": "movement_id",
}


def check_demo_only() -> None:
    """Refuse de tourner hors de la base DEMO."""
    if config.ENVIRONMENT != "DEMO":
        sys.exit(f"Seed refusé : ENVIRONMENT={config.ENVIRONMENT!r} (attendu : DEMO).")
    same_db = os.getenv("DB_NAME_PROD") == config.DB_PARAMS["db_name"]
    same_host = os.getenv("HOST_PROD") == config.DB_PARAMS["host"]
    if os.getenv("DB_NAME_PROD") and same_db and same_host:
        sys.exit("Seed refusé : le bloc DEMO pointe sur la même base que PROD.")


def build_movements(quotes: dict[str, dict[date, float]], rng: random.Random) -> list[dict]:
    """
    Génère tous les mouvements fictifs de la démo (PEA, CTO, PEE, livrets).

    Fonction pure : elle ne lit aucun fichier et n'écrit rien en base. L'ordre des
    appels aux générateurs détermine les nombres tirés par le rng : ne pas l'intervertir
    si l'on veut retrouver les mêmes données.

    Args:
        quotes (dict): Cotations par actif, {asset_name: {date: prix}} (voir load_quotes).
        rng (random.Random): Générateur aléatoire seedé, partagé entre tous les générateurs.

    Returns:
        list[dict]: mouvements dans l'ordre de génération : PEA, CTO, PEE, livrets.
    """
    months = month_starts(date.fromisoformat(START_DATE), date.fromisoformat(END_DATE))
    pee_months = [date(year, 3, 1) for year in range(2023, 2027)]
    
    return (
        generate_broker_movements("PEA", "ETF S&P 500", "Cash PEA", quotes["ETF S&P 500"], months, rng, 200, 400)
        + generate_broker_movements("CTO", "ETF Gold", "Cash CTO", quotes["ETF Gold"], months, rng, 100, 250)
        + generate_pee_movements("PEE", PEE_FUNDS, quotes, pee_months, rng)
        + generate_savings_movements("Livrets", SAVINGS_ACCOUNTS, months, rng)
    )


def reset_tables(conn) -> None:
    """
    Vide toutes les tables et remet les compteurs d'ID à 1.

    Un seul TRUNCATE listant toutes les tables : évite le CASCADE malgré les clés étrangères.

    Args:
        conn (Connection): connexion SQLAlchemy ouverte dans une transaction.
    """
    conn.execute(text("TRUNCATE movement, holding, quote, asset, portfolio, app_user RESTART IDENTITY"))


def insert_returning_id(conn, table: str, row: dict) -> int:
    """
    Insère une ligne et retourne l'ID généré par la base.

    Seules les tables de ID_COLUMNS sont acceptées : le nom de table est inséré tel quel
    dans la requête (un paramètre SQL ne peut pas remplacer un identifiant), donc on le valide.

    Args:
        conn (Connection): connexion SQLAlchemy ouverte dans une transaction.
        table (str): nom de la table, doit être une clé de ID_COLUMNS.
        row (dict): {colonne: valeur}, les valeurs sont passées en paramètres SQL.

    Returns:
        int: l'ID créé par la base (colonne GENERATED ALWAYS).

    Raises:
        ValueError: si la table n'est pas dans la liste blanche.
    """
    if table not in ID_COLUMNS:
        raise ValueError(f"Table non autorisée : {table!r}")
    columns = ", ".join(row)
    placeholders = ", ".join(f":{name}" for name in row)
    query = text(f"INSERT INTO {table} ({columns}) VALUES ({placeholders}) RETURNING {ID_COLUMNS[table]}")

    return conn.execute(query, row).scalar_one()


def insert_portfolios_and_assets(conn) -> tuple[dict[str, int], dict[str, int]]:
    """
    Insère les portefeuilles et les actifs de structure.py.

    Args:
        conn (Connection): connexion SQLAlchemy ouverte dans une transaction.

    Returns:
        tuple: (portfolio_ids, asset_ids), deux dicts {nom: id}.
    """
    portfolio_ids = {p["portfolio_name"]: insert_returning_id(conn, "portfolio", p) for p in PORTFOLIOS}
    asset_ids = {a["asset_name"]: insert_returning_id(conn, "asset", a) for a in ASSETS}

    return portfolio_ids, asset_ids