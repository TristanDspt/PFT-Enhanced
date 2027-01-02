# db/migrations/migrate_v1_to_v2.py

"""
Copie les données de la base v1 (schéma FR) vers la base v2 (schéma EN).

La base v2 doit déjà contenir le schéma et les vues. La base v1 est lue en lecture
seule, et toute l'écriture se fait dans une seule transaction.

Usage : python -m db.migrations.migrate_v1_to_v2 --source PFT [--reset]
"""

import argparse
import re
import sys

import pandas as pd
from sqlalchemy import Engine, create_engine, text

from core import config
from core.db_engine import create_db_engine
from db.seed.seed import insert_returning_id

V1_QUERIES = {
    "portfolios": "SELECT * FROM portefeuille_ptf ORDER BY ptf_id",
    "products": "SELECT * FROM produit_financier_pdt ORDER BY pdt_id",
    "quotes": "SELECT * FROM cotation_cot ORDER BY pdt_id, cot_date",
    "movements": "SELECT * FROM mouvement_mvt ORDER BY mvt_id",
}
SCHEMA_FILE = config.PROJECT_ROOT / "db" / "schema" / "create_schema_v2.sql"
VIEWS_DIR = config.PROJECT_ROOT / "db" / "views"
# L'ordre compte : portfolio_overview dépend de positions
VIEW_FILES = [
    "positions.sql",
    "contributions.sql",
    "history.sql",
    "portfolio_overview.sql",
    "tri_flows.sql",
]
# Noms v1 raccourcis en v2 : ils servent de libellés dans l'app
ASSET_RENAMES = {
    "ETF S&P 500": "S&P 500",
    "ETF GOLD": "GOLD",
    "Obligation CiC": "Obligation",
    "Equilibre CiC": "Equilibre",
    "Stratégie CiC": "Stratégie",
}


# ── Lecture v1 ────────────────────────────────────────────────────────────────

def create_v1_engine(v2_engine: Engine, v1_name: str) -> Engine:
    """
    Crée une connexion en lecture seule vers la base v1.

    Args:
        v2_engine (Engine): connexion v2, dont on reprend hôte et identifiants.
        v1_name (str): nom de la base v1.

    Returns:
        Engine: connexion à la base v1.
    """
    if v1_name == v2_engine.url.database:
        sys.exit("La base source doit être différente de la base v2.")
    return create_engine(
        v2_engine.url.set(database=v1_name),
        execution_options={"postgresql_readonly": True},
    )


def read_v1(engine: Engine) -> dict[str, pd.DataFrame]:
    """
    Charge les 4 tables v1 en mémoire.

    Args:
        engine (Engine): connexion à la base v1.

    Returns:
        dict[str, pd.DataFrame]: un DataFrame par clé de V1_QUERIES.
    """
    with engine.connect() as conn:
        # coerce_float=False garde les NUMERIC en Decimal (pas d'arrondi float)
        return {
            name: pd.read_sql(query, conn, coerce_float=False)
            for name, query in V1_QUERIES.items()
        }


# ── Écriture v2 ───────────────────────────────────────────────────────────────

def create_structure(conn) -> None:
    """
    Crée les tables si elles manquent, puis crée ou remplace les vues.

    Args:
        conn (Connection): connexion v2 ouverte dans une transaction.

    Returns:
        None: la structure est créée dans la transaction en cours.
    """
    scripts = [VIEWS_DIR / name for name in VIEW_FILES]
    if conn.execute(text("SELECT to_regclass('portfolio') IS NULL")).scalar_one():
        scripts.insert(0, SCHEMA_FILE)

    for path in scripts:
        # BEGIN / COMMIT retirés : ils casseraient la transaction du script
        sql = re.sub(
            r"^(BEGIN|COMMIT);", "", path.read_text(encoding="utf-8"), flags=re.MULTILINE
        )
        # no_parameters : le driver n'interprète pas les % du fichier
        conn.exec_driver_sql(sql, execution_options={"no_parameters": True})


def prepare_v2(conn, reset: bool) -> None:
    """
    Vérifie que la base v2 est vide, ou la vide si demandé.

    Args:
        conn (Connection): connexion v2 ouverte dans une transaction.
        reset (bool): autorise à vider les tables déjà remplies.

    Returns:
        None: arrête le script si la base est remplie et reset est False.
    """
    has_data = conn.execute(text("SELECT EXISTS (SELECT 1 FROM portfolio)")).scalar_one()
    if has_data and not reset:
        sys.exit("Base v2 non vide : relancer avec --reset pour l'écraser.")
    # app_user n'est pas dans la liste : les comptes sont conservés
    conn.execute(text("TRUNCATE movement, holding, quote, asset, portfolio RESTART IDENTITY"))


def insert_portfolios(conn, portfolios_df: pd.DataFrame) -> dict[int, int]:
    """
    Insère les portefeuilles.

    Args:
        conn (Connection): connexion v2 ouverte dans une transaction.
        portfolios_df (pd.DataFrame): table portefeuille_ptf.

    Returns:
        dict[int, int]: {ptf_id: portfolio_id}.
    """
    portfolio_ids = {}
    for row in portfolios_df.to_dict("records"):
        envelope = row["ptf_type_enveloppe"]
        # Deux PEE possibles : c'est l'établissement qui les distingue
        name = row["ptf_nom_banque"] if envelope == "PEE" else envelope
        portfolio_ids[row["ptf_id"]] = insert_returning_id(conn, "portfolio", {
            "portfolio_name": name,
            "institution_name": row["ptf_nom_banque"],
            "wrapper_type": "LIVRET" if envelope == "Livrets" else envelope,
            "is_active": row["ptf_est_actif"],
        })
    return portfolio_ids


def insert_assets(conn, products_df: pd.DataFrame) -> dict[int, int]:
    """
    Insère les actifs, une seule fois chacun.

    Args:
        conn (Connection): connexion v2 ouverte dans une transaction.
        products_df (pd.DataFrame): table produit_financier_pdt.

    Returns:
        dict[int, int]: {pdt_id: asset_id}.
    """
    asset_ids = {}
    inserted = {}  # {ticker ou nom: asset_id}
    for row in products_df.to_dict("records"):
        key = row["pdt_ticker"] or row["pdt_nom_produit"]
        if key not in inserted:
            inserted[key] = insert_returning_id(conn, "asset", {
                "asset_name": ASSET_RENAMES.get(
                    row["pdt_nom_produit"], row["pdt_nom_produit"]
                ),
                "ticker": row["pdt_ticker"] or None,
                "is_cash": row["pdt_cash"],
            })
        asset_ids[row["pdt_id"]] = inserted[key]
    return asset_ids


def insert_holdings(
    conn,
    products_df: pd.DataFrame,
    portfolio_ids: dict[int, int],
    asset_ids: dict[int, int],
) -> dict[int, int]:
    """
    Insère une ligne de détention par produit v1.

    Args:
        conn (Connection): connexion v2 ouverte dans une transaction.
        products_df (pd.DataFrame): table produit_financier_pdt.
        portfolio_ids (dict): {ptf_id: portfolio_id}.
        asset_ids (dict): {pdt_id: asset_id}.

    Returns:
        dict[int, int]: {pdt_id: holding_id}.
    """
    return {
        row["pdt_id"]: insert_returning_id(conn, "holding", {
            "portfolio_id": portfolio_ids[row["ptf_id"]],
            "asset_id": asset_ids[row["pdt_id"]],
            "is_active": row["pdt_est_actif"],
        })
        for row in products_df.to_dict("records")
    }


def insert_quotes(conn, quotes_df: pd.DataFrame, asset_ids: dict[int, int]) -> int:
    """
    Insère les cotations, rattachées aux actifs.

    Args:
        conn (Connection): connexion v2 ouverte dans une transaction.
        quotes_df (pd.DataFrame): table cotation_cot.
        asset_ids (dict): {pdt_id: asset_id}.

    Returns:
        int: nombre de cotations insérées.
    """
    df = quotes_df.assign(asset_id=quotes_df["pdt_id"].map(asset_ids))
    df = df.rename(columns={"cot_date": "quote_date", "cot_prix": "price"})
    # Les doublons exacts (actifs fusionnés) disparaissent
    df = df[["asset_id", "quote_date", "price"]].drop_duplicates()
    if df.duplicated(["asset_id", "quote_date"]).any():
        sys.exit("Deux prix différents pour un même actif à la même date.")
    df.to_sql("quote", conn, if_exists="append", index=False)
    return len(df)


def insert_movements(
    conn, movements_df: pd.DataFrame, holding_ids: dict[int, int]
) -> None:
    """
    Insère les mouvements, rattachés aux lignes de détention.

    Args:
        conn (Connection): connexion v2 ouverte dans une transaction.
        movements_df (pd.DataFrame): table mouvement_mvt.
        holding_ids (dict): {pdt_id: holding_id}.

    Returns:
        None: les lignes sont écrites dans la transaction.
    """
    df = movements_df.assign(holding_id=movements_df["pdt_id"].map(holding_ids))
    df = df.rename(columns={
        "mvt_date": "movement_date",
        "mvt_type_mouvement": "movement_type",
        "mvt_nb_parts": "quantity",
        "mvt_prix": "unit_price",
        "mvt_frais": "fees",
    })
    columns = [
        "holding_id", "movement_date", "movement_type",
        "quantity", "unit_price", "fees",
    ]
    df[columns].to_sql("movement", conn, if_exists="append", index=False)


def check_counts(conn, expected: dict[str, int]) -> None:
    """
    Compare le nombre de lignes v2 à ce qui est attendu.

    Args:
        conn (Connection): connexion v2 ouverte dans une transaction.
        expected (dict): {table: nombre de lignes attendu}.

    Returns:
        None: arrête le script (et annule tout) au premier écart.
    """
    for table, count in expected.items():
        actual = conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one()
        print(f"{table} : {actual} / {count}")
        if actual != count:
            sys.exit(f"Écart sur {table}, migration annulée.")


# ── Orchestration ─────────────────────────────────────────────────────────────

def main() -> None:
    """
    Lance la migration dans une seule transaction.

    Returns:
        None: rien n'est écrit si une étape échoue.
    """
    parser = argparse.ArgumentParser(description="Migration v1 vers v2")
    parser.add_argument("--reset", action="store_true", help="vide la base v2 avant")
    parser.add_argument("--source", required=True, help="nom de la base v1")
    args = parser.parse_args()

    if config.ENVIRONMENT != "PROD":
        sys.exit("Migration refusée : ENVIRONMENT doit valoir PROD.")

    v2_engine = create_db_engine()
    data = read_v1(create_v1_engine(v2_engine, args.source))

    with v2_engine.begin() as conn:
        create_structure(conn)
        prepare_v2(conn, args.reset)
        portfolio_ids = insert_portfolios(conn, data["portfolios"])
        asset_ids = insert_assets(conn, data["products"])
        holding_ids = insert_holdings(conn, data["products"], portfolio_ids, asset_ids)
        quote_count = insert_quotes(conn, data["quotes"], asset_ids)
        insert_movements(conn, data["movements"], holding_ids)
        check_counts(conn, {
            "portfolio": len(data["portfolios"]),
            "asset": len(set(asset_ids.values())),
            "holding": len(data["products"]),
            "quote": quote_count,
            "movement": len(data["movements"]),
        })

    print("Migration terminée.")


if __name__ == "__main__":
    main()