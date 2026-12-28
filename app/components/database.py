# app/components/database.py

import pandas as pd
import streamlit as st

from core.db_engine import create_db_engine

# --------------------------------------------------------------------------------

@st.cache_resource
def get_engine():
    """Retourne l'engine de l'application, mis en cache par Streamlit."""
    return create_db_engine()


@st.cache_data
def get_view(view_name, _engine):
    """
    Charge une vue SQL complète en DataFrame et la met en cache.
    
    Args:
        view_name (str): nom de la vue SQL (ex: "view_global_portefeuille")
        _engine: connexion SQLAlchemy (préfixe _ pour exclure du cache Streamlit)
    
    Returns:
        DataFrame: contenu complet de la vue
    """
    df = pd.read_sql(f"SELECT * FROM {view_name}", _engine)
    # Le type date de PostgreSQL arrive en "object" : conversion pour pandas
    if "snapshot_date" in df.columns:
        df["snapshot_date"] = pd.to_datetime(df["snapshot_date"])
    return df


def get_asset_quotes(engine, asset_id, start_date):
    """
    Récupère le dernier cours d'un actif et ses extrêmes sur la période sélectionnée.

    Args:
        engine: connexion SQLAlchemy
        asset_id (int): id de l'actif
        start_date (pd.Timestamp): date de début de la période (depuis get_start_date())

    Returns:
        DataFrame: une ligne avec [max, min, quote_date, price]
    """
    query = """
        WITH period_range AS (
            -- Plus haut et plus bas sur la période filtrée
            SELECT MAX(price) AS max, MIN(price) AS min
            FROM quote
            WHERE asset_id = %(asset_id)s
              AND quote_date >= %(start_date)s
        ),
        latest AS (
            -- Dernière cotation connue (sans filtre de période)
            SELECT quote_date, price
            FROM quote
            WHERE asset_id = %(asset_id)s
            ORDER BY quote_date DESC
            LIMIT 1
        )
        -- Une seule ligne de chaque côté : jointure sans clé
        SELECT r.max, r.min, l.quote_date, l.price
        FROM latest l
        CROSS JOIN period_range r
    """
    quote_df = pd.read_sql(query, engine, params={"asset_id": asset_id, "start_date": start_date})
    cols = ['min', 'max', 'price']
    quote_df[cols] = quote_df[cols].astype(float)
    quote_df['min'] = quote_df['min'].fillna(quote_df['price'])
    quote_df['max'] = quote_df['max'].fillna(quote_df['price'])

    return quote_df