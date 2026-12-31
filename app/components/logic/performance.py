# app/components/logic/performance.py

"""
Performances sur une période, capital injecté et TRI.

Les fonctions dépendantes de la date du jour (TRI) acceptent un paramètre
optionnel `today` pour rester testables de façon déterministe.

Constantes :
- PORTFOLIO_TRI_TYPES / HOLDING_TRI_TYPES : types de mouvement qui entrent dans
  le calcul du TRI. La différence (TRANSFERT seulement côté ligne de détention)
  est voulue ; ne pas harmoniser sans valider l'impact sur les TRI affichés.
"""

import pandas as pd
from pyxirr import xirr

from core.constants import MovementType

PORTFOLIO_TRI_TYPES = (MovementType.APPORT, MovementType.ABONDEMENT)
HOLDING_TRI_TYPES = (MovementType.APPORT, MovementType.ABONDEMENT, MovementType.TRANSFERT)


def get_group_period_perf(
    history_df: pd.DataFrame,
    period_df: pd.DataFrame,
    start_date: pd.Timestamp,
    period: str,
    ids: list[int],
    id_col: str = "portfolio_id",
    capital_col: str = "invested_capital",
) -> dict[str, float]:
    """
    Calcule la performance cumulée d'un groupe de lignes sur la période.

    ⚠️ Si la période remonte avant le premier mouvement, on la traite comme "Max" (profit total).
    ⚠️ Limite connue : en mode "Début Mois", IndexError si l'historique ne contient
    aucune donnée avant le 1er du mois (voir roadmap.md, bugs mineurs).

    Args:
        history_df (DataFrame): view_holding_history (complet, non filtré)
        period_df (DataFrame): history_df filtré sur la période
        start_date (pd.Timestamp): date de début calculée par get_start_date()
        period (str): valeur du slider
        ids (list): identifiants à additionner
        id_col (str): colonne à laquelle correspondent les ids
        capital_col (str): colonne du capital investi servant de base

    Returns:
        dict: {"euro": float, "pct": float}
    """
    # Utilisé pour le cas "Début Mois" : on cherche le snapshot avant le 1er du mois
    current_month_start = pd.Timestamp.now().replace(day=1).normalize()
    columns = ['current_value', 'profit_eur', capital_col, 'employer_match']

    # Agrégation journalière du groupe
    group_df = (period_df.query(f"{id_col} in @ids")
                    .groupby('snapshot_date')[columns]
                    .sum()
                    .reset_index()
                    .query(f"{capital_col} + employer_match > 1")  # filtre les jours sans position réelle
                    .sort_values('snapshot_date'))

    if group_df.empty:
        # Pas de données sur la période
        return {"euro": 0, "pct": 0}

    snap_end = group_df.iloc[-1]  # dernier jour de la période

    if period == "Début Mois":
        # On cherche le dernier snapshot AVANT le 1er du mois dans l'historique complet
        snap_start = (history_df.query(f"{id_col} in @ids and snapshot_date < @current_month_start")
                        .groupby('snapshot_date')[columns]
                        .sum()
                        .reset_index()
                        .query(f"{capital_col} + employer_match > 1")
                        .sort_values('snapshot_date')
                        .iloc[-1])
    else:
        snap_start = group_df.iloc[0]  # premier jour de la période filtrée

    # Si snap_start est postérieur à start_date → la période remonte avant le 1er mouvement
    # On traite comme "Max" : profit total depuis le début
    if period == "Max" or snap_start['snapshot_date'] > start_date:
        euro = snap_end['profit_eur']
    else:
        # Variation de profit entre début et fin de période
        euro = snap_end['profit_eur'] - snap_start['profit_eur']

    # Base = effort perso + abondement
    base = snap_end[capital_col] + snap_end['employer_match']
    pct = (euro / base * 100) if base > 0 else 0

    return {"euro": euro, "pct": pct}


def get_portfolio_period_perf(
    history_df: pd.DataFrame,
    period_df: pd.DataFrame,
    period: str,
    start_date: pd.Timestamp,
    mapping: dict[int, str],
) -> dict[str, dict[str, float]]:
    """
    Calcule la performance de chaque portefeuille sur la période sélectionnée.

    Args:
        history_df (DataFrame): view_holding_history (complet, non filtré)
        period_df (DataFrame): history_df filtré sur la période
        period (str): valeur du slider
        start_date (pd.Timestamp): date de début calculée par get_start_date()
        mapping (dict): {portfolio_id: nom_affiche} — ex: {1: "PEA", 2: "CTO"}

    Returns:
        dict: {"PEA": {"euro": float, "pct": float}, "CTO": {...}, ...}
    """
    perf = {}
    for portfolio_id, name in mapping.items():
        # Un portefeuille = un groupe d'un seul élément
        perf[name] = get_group_period_perf(history_df, period_df, start_date, period, [portfolio_id])

    return perf


def get_holding_period_perf(
    history_df: pd.DataFrame,
    period_df: pd.DataFrame,
    period: str,
    start_date: pd.Timestamp,
    holding_ids: list[int],
) -> dict[int, dict[str, float]]:
    """
    Calcule la performance de chaque ligne de détention sur la période sélectionnée.

    Args:
        history_df (DataFrame): view_holding_history (complet, non filtré)
        period_df (DataFrame): history_df filtré sur la période
        period (str): valeur du slider
        start_date (pd.Timestamp): date de début calculée par get_start_date()
        holding_ids (list): holding_id à calculer

    Returns:
        dict: {holding_id: {"euro": float, "pct": float}}
    """
    return {
        holding_id: get_group_period_perf(
            history_df, period_df, start_date, period, [holding_id],
            id_col="holding_id", capital_col="invested_capital_with_transfers",
        )
        for holding_id in holding_ids
    }


def get_period_invested(
    history_df: pd.DataFrame,
    period_df: pd.DataFrame,
    period: str,
    start_date: pd.Timestamp,
    holding_ids: list[int],
) -> float:
    """
    Calcule le capital total injecté sur une liste de lignes de détention sur la période sélectionnée.
    Gère les cas spéciaux "Début Mois" et "Max".

    ⚠️ Basé sur invested_capital (cumulatif) — calcule la variation entre snap_start et snap_end.
    Si snap_start['snapshot_date'] > start_date, la période remonte avant le 1er mouvement :
    on traite alors comme "Max" et retourne le invested_capital total.

    Args:
        history_df (DataFrame): view_holding_history (complet, non filtré)
        period_df (DataFrame): history_df filtré sur la période
        period (str): valeur du slider
        start_date (pd.Timestamp): date de début calculée par get_start_date()
        holding_ids (list): liste des holding_id à inclure — ex: [1, 7] pour PEA (ETF + cash)

    Returns:
        float: somme du capital injecté sur les lignes listées sur la période
    """
    current_month_start = pd.Timestamp.now().replace(day=1).normalize()

    invested = 0

    for holding_id in holding_ids:
        # Agrégation journalière pour cette ligne sur la période
        temp_df = (period_df.query("holding_id == @holding_id")
                    .groupby('snapshot_date')[['current_value', 'profit_eur', 'invested_capital', 'employer_match']]
                    .sum()
                    .reset_index()
                    .query("invested_capital + employer_match > 1")
                    .sort_values('snapshot_date'))

        if not temp_df.empty:
            snap_end = temp_df.iloc[-1]

            if period == "Début Mois":
                # Snapshot avant le 1er du mois dans l'historique complet
                snap_start = (history_df.query("holding_id == @holding_id and snapshot_date < @current_month_start")
                                .groupby('snapshot_date')[['current_value', 'profit_eur', 'invested_capital', 'employer_match']]
                                .sum()
                                .reset_index()
                                .query("invested_capital + employer_match > 1")
                                .sort_values('snapshot_date')
                                .iloc[-1])
            else:
                snap_start = temp_df.iloc[0]

            # Si snap_start est postérieur à start_date → la période remonte avant le 1er mouvement
            # On traite comme "Max" : capital investi total depuis le début
            if period == "Max" or snap_start['snapshot_date'] > start_date:
                invested += snap_end['invested_capital']
            else:
                invested += snap_end['invested_capital'] - snap_start['invested_capital']

        else:
            invested += 0

    return invested


def get_portfolio_tri(
    df: pd.DataFrame,
    flows_df: pd.DataFrame,
    portfolio_ids: list[int],
    today: pd.Timestamp | None = None,
) -> float:
    """
    Calcule le TRI (XIRR) annualisé d'une ou plusieurs enveloppes.

    Args:
        df (DataFrame): view_portfolio_overview (snapshot instantané)
        flows_df (DataFrame): flux de view_tri_flows (non filtré)
        portfolio_ids (list): portfolio_id à inclure
        today (pd.Timestamp): date du flux final (défaut : aujourd'hui)

    Returns:
        float: TRI annualisé en %
    """
    today = today if today is not None else pd.Timestamp.today()

    flows = flows_df[
        flows_df['movement_type'].isin(PORTFOLIO_TRI_TYPES)
        & flows_df['portfolio_id'].isin(portfolio_ids)
    ].sort_values('movement_date')

    amounts = flows['amount'].tolist()
    dates = flows['movement_date'].tolist()

    capital = df.query("portfolio_id == @portfolio_ids")['current_value'].sum()
    amounts.append(capital)
    dates.append(today)

    return xirr(dates, amounts) * 100


def get_holding_tri(
    df: pd.DataFrame,
    flows_df: pd.DataFrame,
    holding_ids: list[int],
    today: pd.Timestamp | None = None,
) -> dict[int, float]:
    """
    Calcule le TRI (XIRR) annualisé de chaque ligne de détention d'une liste.

    Un XIRR indépendant est calculé par ligne, sur ses propres flux
    (APPORT, ABONDEMENT, TRANSFERT) et son propre capital actuel. Les lignes
    ne sont pas agrégées entre elles.

    Args:
        df (DataFrame): view_portfolio_overview (snapshot instantané)
        flows_df (DataFrame): flux de view_tri_flows (non filtré)
        holding_ids (list): holding_id à inclure — ex: [4, 5, 6] pour le PEE CiC
        today (pd.Timestamp): date du flux final (défaut : aujourd'hui)

    Returns:
        dict: {holding_id: tri_annualisé_en_%}
    """
    today = today if today is not None else pd.Timestamp.today()
    tri = {}

    for holding_id in holding_ids:
        flows = flows_df[
            flows_df['movement_type'].isin(HOLDING_TRI_TYPES)
            & (flows_df['holding_id'] == holding_id)
        ].sort_values('movement_date')

        amounts = flows['amount'].tolist()
        dates = flows['movement_date'].tolist()

        # Flux final : capital actuel de CETTE ligne à la date du jour
        capital = df.query("holding_id == @holding_id")['current_value'].sum()
        amounts.append(capital)
        dates.append(today)

        tri[holding_id] = xirr(dates, amounts) * 100

    return tri
