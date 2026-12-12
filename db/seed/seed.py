# db/seed/seed.py

"""Remplit la base DEMO avec des données fictives reproductibles."""

import os
import random
import sys
from datetime import date

from argon2 import PasswordHasher
from sqlalchemy import text

from core import config
from core.db_engine import create_db_engine
from db.seed.checks import run_checks
from db.seed.movements import (
    generate_broker_movements,
    generate_pee_movements,
    generate_savings_movements,
    load_quotes,
    month_starts,
)
from db.seed.structure import ASSETS, END_DATE, HOLDINGS, OUTPUT_PATH, PORTFOLIOS, START_DATE, USERS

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


def insert_holdings(
    conn, portfolio_ids: dict[str, int], asset_ids: dict[str, int]
) -> dict[tuple[str, str], int]:
    """
    Insère les lignes de détention de structure.py (un actif dans un portefeuille).

    Args:
        conn (Connection): connexion SQLAlchemy ouverte dans une transaction.
        portfolio_ids (dict): {portfolio_name: portfolio_id}, retourné par insert_portfolios_and_assets.
        asset_ids (dict): {asset_name: asset_id}, retourné par insert_portfolios_and_assets.

    Returns:
        dict: {(portfolio_name, asset_name): holding_id}
    """
    holding_ids = {}
    for portfolio_name, asset_name in HOLDINGS:
        row = {"portfolio_id": portfolio_ids[portfolio_name], "asset_id": asset_ids[asset_name]}
        holding_ids[(portfolio_name, asset_name)] = insert_returning_id(conn, "holding", row)

    return holding_ids


def insert_users(conn) -> dict[str, int]:
    """
    Insère les comptes de démo avec leur mot de passe haché (argon2).

    Args:
        conn (Connection): connexion SQLAlchemy ouverte dans une transaction.

    Returns:
        dict: {email: user_id}
    """
    hasher = PasswordHasher()
    user_ids = {}
    for user in USERS:
        row = {
            "email": user["email"],
            "role": user["role"],
            "password_hash": hasher.hash(user["password"]),
        }
        user_ids[user["email"]] = insert_returning_id(conn, "app_user", row)

    return user_ids


def insert_quotes(conn, quotes: dict[str, dict[date, float]], asset_ids: dict[str, int]) -> int:
    """
    Insère toutes les cotations du CSV en une seule requête groupée.

    Args:
        conn (Connection): connexion SQLAlchemy ouverte dans une transaction.
        quotes (dict): cotations par actif, {asset_name: {date: prix}} (voir load_quotes).
        asset_ids (dict): {asset_name: asset_id}, retourné par insert_portfolios_and_assets.

    Returns:
        int: nombre de cotations insérées.
    """
    rows = [
        {"asset_id": asset_ids[asset_name], "quote_date": quote_date, "price": price}
        for asset_name, prices in quotes.items()
        for quote_date, price in prices.items()
    ]
    conn.execute(
        text("INSERT INTO quote (asset_id, quote_date, price) VALUES (:asset_id, :quote_date, :price)"),
        rows,
    )
    return len(rows)


def insert_movements(
    conn, movements: list[dict], holding_ids: dict[tuple[str, str], int]
) -> int:
    """
    Insère tous les mouvements en une seule requête groupée.

    Args:
        conn (Connection): connexion SQLAlchemy ouverte dans une transaction.
        movements (list[dict]): mouvements générés par build_movements.
        holding_ids (dict): {(portfolio_name, asset_name): holding_id}, retourné par insert_holdings.

    Returns:
        int: nombre de mouvements insérés.
    """
    rows = [
        {
            "holding_id": holding_ids[(m["portfolio_name"], m["asset_name"])],
            "movement_date": m["movement_date"],
            "movement_type": str(m["movement_type"]),
            "quantity": m["quantity"],
            "unit_price": m["unit_price"],
            "fees": m["fees"],
        }
        for m in movements
    ]
    conn.execute(
        text(
            "INSERT INTO movement (holding_id, movement_date, movement_type, quantity, unit_price, fees) "
            "VALUES (:holding_id, :movement_date, :movement_type, :quantity, :unit_price, :fees)"
        ),
        rows,
    )
    return len(rows)


def main() -> None:
    """
    Remplit la base DEMO avec les données fictives (structure, comptes, ...).

    Tout se passe dans une seule transaction : si une étape échoue, rien n'est écrit en base.
    """
    check_demo_only()

    # Tout ce qui se calcule en mémoire, avant de toucher à la base
    quotes = load_quotes(OUTPUT_PATH)
    movements = build_movements(quotes, random.Random(RNG_SEED))
    run_checks(movements)

    engine = create_db_engine()
    with engine.begin() as conn:
        reset_tables(conn)
        portfolio_ids, asset_ids = insert_portfolios_and_assets(conn)
        holding_ids = insert_holdings(conn, portfolio_ids, asset_ids)
        user_ids = insert_users(conn)
        quote_count = insert_quotes(conn, quotes, asset_ids)
        movement_count = insert_movements(conn, movements, holding_ids)
        print(
            f"{len(portfolio_ids)} portefeuilles, {len(asset_ids)} actifs, "
            f"{len(holding_ids)} lignes de détention, {len(user_ids)} comptes, "
            f"{quote_count} cotations, {movement_count} mouvements"
        )


if __name__ == "__main__":
    main()