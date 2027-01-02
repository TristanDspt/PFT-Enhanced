# app/components/logic/overview.py

"""
Patrimoine et vue d'ensemble : valeur totale, totaux et poids par catégorie,
performance des marchés, capital net après fiscalité.

Constantes :
- WRAPPER_GROUPS : catégories d'affichage → types d'enveloppe.
"""

import pandas as pd

# Regroupements d'affichage par type d'enveloppe
WRAPPER_GROUPS = {
    "etf": ["PEA", "CTO"],
    "pee": ["PEE"],
    "savings": ["LIVRET"],
}


def get_total_wealth(df: pd.DataFrame) -> float:
    """
    Calcule la valeur totale du patrimoine (cash + titres).

    Args:
        df (DataFrame): view_portfolio_overview (ou sous-ensemble filtré)

    Returns:
        float: somme de current_value sur toutes les lignes
    """
    return df['current_value'].sum()


def get_market_perf(df: pd.DataFrame) -> dict[str, float]:
    """
    Calcule la performance globale des marchés (hors lignes cash).
    Inclut l'abondement dans la base de calcul du pourcentage.

    Args:
        df (DataFrame): view_portfolio_overview (ou sous-ensemble filtré)

    Returns:
        dict: {"euro": float, "pct": float}
    """
    # On exclut le cash (livrets, poches broker) — ils ne font pas de perf boursière
    market_df = df.query("is_cash == False")
    profit_eur = market_df['profit_eur'].sum()

    # Base de calcul : effort perso + abondement employeur
    market_invested = market_df['invested_capital'].sum()
    employer_match = market_df['employer_match'].sum()
    total_invested = market_invested + employer_match

    # Garde-fou pour éviter une division par zéro
    profit_pct = (profit_eur / total_invested * 100) if total_invested > 0 else 0

    return {"euro": profit_eur, "pct": profit_pct}


def get_account_totals(df: pd.DataFrame) -> dict[str, float]:
    """
    Calcule le capital de chaque catégorie (en euros), lignes actives uniquement.

    Args:
        df (DataFrame): view_portfolio_overview

    Returns:
        dict: {"etf": float, "pee": float, "savings": float}
    """
    active_df = df.query("is_active == True")

    return {
        name: active_df.query("wrapper_type in @wrappers")["current_value"].sum()
        for name, wrappers in WRAPPER_GROUPS.items()
    }


def get_account_weights(df: pd.DataFrame) -> dict[str, float]:
    """
    Calcule le poids de chaque catégorie dans le patrimoine actif (en %).

    Args:
        df (DataFrame): view_portfolio_overview

    Returns:
        dict: {"etf": float, "pee": float, "savings": float}
    """
    # Appel des fonction dédiées pour éviter de recalculer
    active_df = df.query("is_active == True")
    capital = get_total_wealth(active_df)
    totals = get_account_totals(df)

    weights = {}
    for name, total in totals.items():
        if capital > 0:
            weights[name] = total / capital * 100
        else:
            weights[name] = 0
    return weights


def get_net_capital(
    df: pd.DataFrame,
    holding_ids: list[int],
    tax_rates: dict[str, float],
) -> dict[int, float]:
    """
    Calcule le capital net par ligne de détention, après fiscalité sur les plus-values.

    Le taux appliqué dépend du type d'enveloppe (colonne wrapper_type).
    Sans plus-value, le capital net est le capital actuel brut.

    Args:
        df (DataFrame): view_portfolio_overview
        holding_ids (list): holding_id à inclure.
        tax_rates (dict): {wrapper_type: taux}, taux en fraction (0.186 = 18,6 %),
            ex : TAX_RATES de core.config.

    Returns:
        dict: {holding_id: capital_net}.

    Raises:
        ValueError: Si le type d'enveloppe d'une ligne n'a pas de taux dans tax_rates.
    """
    net_capital = {}

    for holding_id in holding_ids:
        temp_df = df.query("holding_id == @holding_id and is_cash == False and is_active == True")

        # Ligne cash ou inactive : rien à calculer
        if temp_df.empty:
            net_capital[holding_id] = 0.0
            continue

        envelope = temp_df["wrapper_type"].iloc[0]
        if envelope not in tax_rates:
            raise ValueError(
                f"Pas de taux d'imposition pour l'enveloppe {envelope!r} "
                f"(holding_id={holding_id}) : à ajouter dans config.yaml"
            )

        capital_gain = temp_df["profit_eur"].sum()
        current_capital = temp_df["current_value"].sum()

        # Fiscalité uniquement si plus-value positive
        taxable_gain = max(capital_gain, 0)   # pas d'impôt sur une moins-value
        tax = taxable_gain * tax_rates[envelope]
        net_capital[holding_id] = current_capital - tax

    return net_capital


def get_donut_data(
    df: pd.DataFrame,
    wrappers: list[str],
    names_col: str,
    exclude_cash: bool = False,
) -> pd.DataFrame:
    """
    Prépare les données d'un donut : capital actuel sommé par nom.

    Args:
        df (DataFrame): view_portfolio_overview (ou sous-ensemble filtré)
        wrappers (list): types d'enveloppe à garder
        names_col (str): colonne qui définit les parts du donut
        exclude_cash (bool): si True, ignore les lignes cash

    Returns:
        DataFrame: colonnes names_col et 'current_value'
    """
    donut_df = df[df["wrapper_type"].isin(wrappers)]
    if exclude_cash:
        donut_df = donut_df[donut_df["is_cash"] == False]

    return donut_df.groupby(names_col)["current_value"].sum().reset_index()