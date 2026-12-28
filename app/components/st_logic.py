# app/components/st_logic.py

"""
Logique métier de l'application Personal Finance Tracker.

Ce module contient tous les calculs et transformations de données : KPIs,
performances sur période, tableaux mensuels, TRI, fiscalité.

Règles d'architecture :
- Fonctions pures uniquement : aucun code Streamlit, aucun accès à la base
    (ni engine, ni requête SQL). Les données arrivent déjà chargées en
    DataFrames, fournis par app/components/database.py.
- Les graphiques sont construits dans st_charts.py, pas ici.
- Les fonctions dépendantes de la date du jour (TRI) acceptent un paramètre
    optionnel `today` pour rester testables de façon déterministe.

Constantes :
- PORTFOLIO_TRI_TYPES / PRODUCT_TRI_TYPES : types de mouvement qui entrent dans
    le calcul du TRI. La différence (TRANSFERT seulement côté produit) est
    voulue ; ne pas harmoniser sans valider l'impact sur les TRI affichés.
- WRAPPER_GROUPS : catégories d'affichage → types d'enveloppe.
"""

import pandas as pd
from pyxirr import xirr

from core.constants import MovementType

# --------------------------------------------------------------------------------

PORTFOLIO_TRI_TYPES = (MovementType.APPORT, MovementType.ABONDEMENT)
PRODUCT_TRI_TYPES = (MovementType.APPORT, MovementType.ABONDEMENT, MovementType.TRANSFERT)

# Regroupements d'affichage par type d'enveloppe
WRAPPER_GROUPS = {
    "etf": ["PEA", "CTO"],
    "pee": ["PEE"],
    "savings": ["LIVRET"],
}

# --------------------------------------------------------------------------------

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


def get_months_count(period: str) -> int:
    """
    Convertit le label du slider en nombre de mois.
    Retourne 0 pour le cas "Début Mois" (non présent dans le mapping).

    Args:
        period (str): valeur du slider (ex: "6 Mois", "1 An", "Max", "Début Mois")

    Returns:
        int: nombre de mois correspondant, 0 si cas spécial
    """
    period_months = {
        "1 Mois": 1,
        "3 Mois": 3,
        "6 Mois": 6,
        "1 An": 12,
        "3 Ans": 36,
        "5 Ans": 60,
        "Max": 600
    }

    # "Début Mois" n'est pas dans le mapping → retourne 0
    if period in period_months:
        months_count = period_months[period]
    else:
        months_count = 0

    return months_count


def get_start_date(period: str, today: pd.Timestamp | None = None) -> pd.Timestamp:
    """
    Calcule la date de début de la période sélectionnée via le slider.
    Cas "Début Mois" : retourne le 1er du mois en cours.
    Autres cas : retourne aujourd'hui - months_count, normalisé à minuit.

    ⚠️ Le normalize() est essentiel pour éviter les décalages d'un jour
    liés à l'heure exacte d'exécution lors des comparaisons avec history_df.

    Args:
        period (str): valeur du slider
        today (pd.Timestamp): date considérée comme "aujourd'hui" (défaut : maintenant)

    Returns:
        pd.Timestamp: date de début de la période (minuit)
    """
    today = today if today is not None else pd.Timestamp.today()

    months_count = get_months_count(period)
    current_month_start = today.replace(day=1).normalize()

    if months_count > 0:
        # Cas normal : on recule de months_count à partir d'aujourd'hui
        start_date = today - pd.DateOffset(months=months_count)
    elif period == "15 Jours":
        # Cas "15 jours" : on recule de 15j à partir d'aujourd'hui
        start_date = today - pd.DateOffset(days=15)
    else:
        # Cas "Début Mois" : on repart du 1er du mois en cours
        start_date = current_month_start

    # Normalisation à minuit — évite les décalages lors des comparaisons avec les dates SQL
    start_date = pd.Timestamp(start_date).normalize()

    return start_date


def get_period_df(history_df: pd.DataFrame, start_date: pd.Timestamp) -> pd.DataFrame:
    """
    Filtre history_df sur la période sélectionnée.

    Args:
        history_df (DataFrame): view_historique_portefeuille
        start_date (pd.Timestamp): date de début calculée par get_start_date()

    Returns:
        DataFrame: history_df filtré >= start_date
    """
    # Conversion sécurisée en datetime (au cas où l'import SQL ne l'a pas fait)
    history_df = history_df.copy()
    history_df['snapshot_date'] = pd.to_datetime(history_df['snapshot_date'])
    period_df = history_df[history_df['snapshot_date'] >= start_date]
    return period_df


def get_etf_period_perf(
    history_df: pd.DataFrame,
    period_df: pd.DataFrame,
    start_date: pd.Timestamp,
    period: str,
) -> dict[str, float]:
    """
    Calcule la performance des ETF (PEA + CTO) sur la période sélectionnée.
    Gère les cas spéciaux "Début Mois" et "Max".

    ⚠️ Si snap_start['snapshot_date'] > start_date, cela signifie que la période demandée
    remonte avant le premier mouvement — on traite alors comme "Max" (profit total).
    ⚠️ Limite connue : en mode "Début Mois", IndexError si l'historique ne contient
    aucune donnée avant le 1er du mois (voir roadmap.md, bugs mineurs).

    Args:
        history_df (DataFrame): view_historique_portefeuille (complet, non filtré)
        period_df (DataFrame): history_df filtré sur la période
        start_date (pd.Timestamp): date de début calculée par get_start_date()
        period (str): valeur du slider

    Returns:
        dict: {"euro": float, "pct": float}
    """
    # Utilisé pour le cas "Début Mois" : on cherche le snapshot avant le 1er du mois
    current_month_start = pd.Timestamp.now().replace(day=1).normalize()

    # Agrégation journalière des deux ETF sur la période
    etf_period_df = (period_df.query("portfolio_id in [1, 2]")
                        .groupby('snapshot_date')[['current_value', 'profit_eur', 'invested_capital']]
                        .sum()
                        .reset_index()
                        .query("invested_capital > 1")  # filtre les jours sans position réelle
                        .sort_values('snapshot_date'))

    if not etf_period_df.empty:
        snap_end = etf_period_df.iloc[-1]  # dernier jour de la période

        if period == "Début Mois":
            # On cherche le dernier snapshot AVANT le 1er du mois dans l'historique complet
            snap_start = (history_df.query("portfolio_id in [1, 2] and snapshot_date < @current_month_start")
                            .groupby('snapshot_date')[['current_value', 'profit_eur', 'invested_capital']]
                            .sum()
                            .reset_index()
                            .query("invested_capital > 1")
                            .sort_values('snapshot_date')
                            .iloc[-1])
        else:
            snap_start = etf_period_df.iloc[0]  # premier jour de la période filtrée

        # Si snap_start est postérieur à start_date → la période remonte avant le 1er mouvement
        # On traite comme "Max" : profit total depuis le début
        if period == "Max" or snap_start['snapshot_date'] > start_date:
            perf_etf_period_euro = snap_end['profit_eur']
        else:
            # Variation de profit entre début et fin de période
            perf_etf_period_euro = snap_end['profit_eur'] - snap_start['profit_eur']

        perf_etf_period_pct = (perf_etf_period_euro / snap_end['invested_capital'] * 100) if snap_end['invested_capital'] > 0 else 0
    else:
        # Pas de données sur la période
        perf_etf_period_euro, perf_etf_period_pct = 0, 0

    return {"euro": perf_etf_period_euro, "pct": perf_etf_period_pct}


def get_portfolio_period_perf(
    history_df: pd.DataFrame,
    period_df: pd.DataFrame,
    period: str,
    start_date: pd.Timestamp,
    mapping: dict[int, str],
) -> dict[str, dict[str, float]]:
    """
    Calcule la performance de chaque portefeuille sur la période sélectionnée.
    Gère les cas spéciaux "Début Mois" et "Max".

    ⚠️ Si snap_start['snapshot_date'] > start_date, cela signifie que la période demandée
    remonte avant le premier mouvement — on traite alors comme "Max" (profit total).

    Args:
        history_df (DataFrame): view_historique_portefeuille (complet, non filtré)
        period_df (DataFrame): history_df filtré sur la période
        period (str): valeur du slider
        start_date (pd.Timestamp): date de début calculée par get_start_date()
        mapping (dict): {portfolio_id: nom_affiche} — ex: {1: "PEA", 2: "CTO"}

    Returns:
        dict: {"PEA": {"euro": float, "pct": float}, "CTO": {...}, ...}
    """
    current_month_start = pd.Timestamp.now().replace(day=1).normalize()

    portfolios = mapping
    perf = {}

    for portfolio_id, portfolio_name in portfolios.items():
        # Agrégation journalière pour ce portefeuille sur la période
        temp_df = (period_df.query("portfolio_id == @portfolio_id")
                    .groupby('snapshot_date')[['current_value', 'profit_eur', 'invested_capital', 'employer_match']]
                    .sum()
                    .reset_index()
                    .query("invested_capital + employer_match > 1")
                    .sort_values('snapshot_date'))

        if not temp_df.empty:
            snap_end = temp_df.iloc[-1]

            if period == "Début Mois":
                # Snapshot avant le 1er du mois dans l'historique complet
                snap_start = (history_df.query("portfolio_id == @portfolio_id and snapshot_date < @current_month_start")
                                .groupby('snapshot_date')[['current_value', 'profit_eur', 'invested_capital', 'employer_match']]
                                .sum()
                                .reset_index()
                                .query("invested_capital + employer_match > 1")
                                .sort_values('snapshot_date')
                                .iloc[-1])
            else:
                snap_start = temp_df.iloc[0]

            # Si snap_start est postérieur à start_date → la période remonte avant le 1er mouvement
            # On traite comme "Max" : profit total depuis le début
            if period == "Max" or snap_start['snapshot_date'] > start_date:
                euro = snap_end['profit_eur']
            else:
                euro = snap_end['profit_eur'] - snap_start['profit_eur']

            # Base = effort perso + abondement pour un calcul de ROI correct
            base = snap_end['invested_capital'] + snap_end['employer_match']
            pct = (euro / base * 100) if base > 0 else 0
        else:
            euro, pct = 0, 0

        perf[portfolio_name] = {"euro": euro, "pct": pct}

    return perf


def get_monthly_table_by_portfolio(
    history_df: pd.DataFrame,
    contributions_df: pd.DataFrame,
    period: str,
    portfolio_name_map: dict[int, str],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Construit le tableau mensuel du journal de bord.
    Retourne deux DataFrames :
    - table_df : version nettoyée pour l'affichage (tri décroissant, 1er mois viré)
    - table_buffer_df : version avec le mois de buffer nécessaire au calcul du graph
                            (trié croissant, 1er mois conservé pour le shift(1) de perf_graph)

    Args:
        history_df (DataFrame): view_historique_portefeuille
        contributions_df (DataFrame): view_apports_mensuels
        period (str): valeur du slider
        portfolio_name_map (dict): {portfolio_id: nom_enveloppe}
                        Les valeurs identiques permettent de regrouper plusieurs ptf sous une même colonne

    Returns:
        tuple: (table_df, table_buffer_df)
    """
    months_count = get_months_count(period)
    current_month_start = pd.Timestamp.now().replace(day=1).normalize()
    # Date de départ du tableau — inclut 1 mois de buffer pour permettre le calcul des évolutions m-1
    table_start_date = current_month_start - pd.DateOffset(months=months_count)

    # Copies pour ne pas modifier les DataFrames originaux
    monthly_df = history_df.copy()
    contributions_df = contributions_df.copy()

    # Ajout de la colonne enveloppe pour le regroupement
    monthly_df['Enveloppe'] = monthly_df['portfolio_id'].map(portfolio_name_map)

    # Agrégation journalière par enveloppe
    daily_df = (monthly_df.groupby(['Enveloppe', 'snapshot_date'])
                    .agg({'current_value': 'sum', 'invested_capital': 'sum'})
                    .reset_index())

    # Pivot mensuel : dernière valeur du mois par enveloppe
    pivot_df = (daily_df.groupby(['Enveloppe', pd.Grouper(key='snapshot_date', freq='ME')])
                .agg({'current_value': 'last', 'invested_capital': 'last'})
                .unstack(level=0))

    table_df = pivot_df['current_value'].copy()

    # --- Calcul des colonnes de performance ---
    table_df['Total'] = table_df.sum(axis=1)
    table_df['Evo Patrimoine'] = table_df['Total'].diff()
    table_df['Evo (%)'] = (table_df['Evo Patrimoine'] / table_df['Total'].shift(1)) * 100

    # Alignement des apports sur l'index mensuel du tableau
    # La vue SQL retourne des dates avec timezone → on la vire proprement avant le reindex
    contributions_df['month_end'] = contributions_df['month_end'].apply(lambda x: pd.Timestamp(x).replace(tzinfo=None).normalize())
    contributions_df = contributions_df.set_index('month_end')
    monthly_invested = contributions_df['net_contribution'].reindex(table_df.index, fill_value=0)

    # Perf marchés = variation patrimoine - argent injecté ce mois
    table_df['Perf Marchés (€)'] = table_df['Evo Patrimoine'] - monthly_invested
    table_df['Perf Marchés (%)'] = (table_df['Perf Marchés (€)'] / table_df['Total'].shift(1)) * 100

    # Colonnes glissantes sur 12 mois (activées via toggle dans Home.py)
    table_df['Evo 12m (€)'] = table_df['Total'] - table_df['Total'].shift(12)
    table_df['Evo 12m (%)'] = (table_df['Evo 12m (€)'] / table_df['Total'].shift(12)) * 100

    # --- Nettoyage ---
    # Filtre sur la période sélectionnée
    table_df = table_df.query("index >= @table_start_date")

    # Ordre d'affichage : enveloppes dynamiques (dédupliquées) + colonnes fixes
    column_order = list(dict.fromkeys(portfolio_name_map.values())) + [
        'Total', 'Evo Patrimoine', 'Evo (%)', 'Perf Marchés (€)', 'Perf Marchés (%)', 'Evo 12m (€)', 'Evo 12m (%)'
        ]

    # On n'affiche une enveloppe que si elle a des données non nulles
    account_columns = set(portfolio_name_map.values())
    visible_columns = []
    for c in column_order:
        if c in account_columns:
            if c in table_df.columns and table_df[c].notna().any() and table_df[c].sum() > 0:
                visible_columns.append(c)
        else:
            if c in table_df.columns and table_df[c].notna().any():
                visible_columns.append(c)

    table_df = table_df[visible_columns]

    # Buffer pour le graph : trié croissant, conserve le 1er mois
    # (nécessaire pour que get_chart_data puisse calculer perf_graph via shift(1))
    table_buffer_df = table_df.sort_index(ascending=True)

    # Tableau d'affichage : tri décroissant + suppression du 1er mois (artefact du diff())
    if months_count > 0:
        table_df = table_df.iloc[1:].sort_index(ascending=False)
    else:
        table_df = table_df.sort_index(ascending=False)

    table_df.index.name = 'Mois'

    return table_df, table_buffer_df


def get_chart_data(
    table_buffer_df: pd.DataFrame,
    contributions_df: pd.DataFrame,
    period: str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Prépare les deux DataFrames nécessaires au graphique principal.
    - contributions_chart_df : cumul des apports mensuels, filtré et réindexé sur la période
    - capital_chart_df : capital mensuel + perf, avec le 1er mois viré après calculs

    ⚠️ Reçoit table_buffer_df (avec mois de buffer) et non table_df (version affichage).
    Le buffer est indispensable pour calculer perf_graph via shift(1) sans perdre le 1er mois affiché.

    Args:
        table_buffer_df (DataFrame): résultat de get_monthly_table_by_portfolio()[1] — trié croissant avec buffer
        contributions_df (DataFrame): view_apports_mensuels brut (avec colonne 'mois')
        period (str): valeur du slider

    Returns:
        tuple: (contributions_chart_df, capital_chart_df)
    """
    months_count = get_months_count(period)
    current_month_start = pd.Timestamp.now().replace(day=1).normalize()
    table_start_date = current_month_start - pd.DateOffset(months=months_count)

    # --- Préparation contributions_chart_df ---

    # Tri croissant pour les calculs cumulatifs
    table_buffer_df = table_buffer_df.sort_index(ascending=True)

    contributions_df = contributions_df.copy()
    contributions_df = contributions_df.set_index('month_end')

    # La vue SQL retourne des dates propres (::date) — conversion simple sans timezone
    contributions_df.index = pd.to_datetime(contributions_df.index)

    # Cumul des apports depuis le début (toute l'histoire, pas juste la période)
    contributions_df['cumsum'] = contributions_df['net_contribution'].cumsum()

    # Remplissage des mois manquants (mois sans mouvement) par forward fill
    # Nécessaire pour avoir une courbe continue même les mois sans apport
    full_index = pd.date_range(
        start=pd.Timestamp(contributions_df.index.min()).tz_localize(None),
        end=pd.Timestamp.today() + pd.offsets.MonthEnd(0),
        freq='ME'
    )
    contributions_df = contributions_df.reindex(full_index).ffill()

    # Filtre sur la période + réindexation en début de mois pour aligner avec capital_chart_df
    contributions_chart_df = contributions_df[contributions_df.index >= table_start_date]
    contributions_chart_df.index = contributions_chart_df.index.to_period('M').to_timestamp()

    # Suppression du 1er mois : il sert de référence pour le diff() mais ne doit pas s'afficher
    contributions_chart_df = contributions_chart_df.iloc[1:]

    # --- Préparation capital_chart_df ---

    capital_chart_df = table_buffer_df

    # Perf marchés en % : variation mensuelle du patrimoine / total du mois précédent
    # Le shift(1) utilise le mois de buffer — c'est pour ça qu'on a besoin de table_buffer_df
    capital_chart_df['perf_graph'] = (capital_chart_df['Perf Marchés (€)'] / capital_chart_df['Total'].shift(1)) * 100

    # Réindexation en début de mois pour aligner avec contributions_chart_df
    capital_chart_df.index = capital_chart_df.index.to_period('M').to_timestamp()

    # Delta = écart entre capital réel et apports cumulés = performance pure des marchés en €
    capital_chart_df['delta'] = capital_chart_df['Total'] - contributions_chart_df['cumsum']

    # Suppression du 1er mois (buffer) — il a servi pour le shift(1), on ne l'affiche pas
    capital_chart_df = capital_chart_df.iloc[1:]

    return contributions_chart_df, capital_chart_df


def get_period_invested(
    history_df: pd.DataFrame,
    period_df: pd.DataFrame,
    period: str,
    start_date: pd.Timestamp,
    holding_ids: list[int],
) -> float:
    """
    Calcule le capital total injecté sur une liste de produits sur la période sélectionnée.
    Gère les cas spéciaux "Début Mois" et "Max".

    ⚠️ Basé sur invested_capital (cumulatif) — calcule la variation entre snap_start et snap_end.
    Si snap_start['snapshot_date'] > start_date, la période remonte avant le 1er mouvement :
    on traite alors comme "Max" et retourne le invested_capital total.

    Args:
        history_df (DataFrame): view_historique_portefeuille (complet, non filtré)
        period_df (DataFrame): history_df filtré sur la période
        period (str): valeur du slider
        start_date (pd.Timestamp): date de début calculée par get_start_date()
        holding_ids (list): liste des holding_id à inclure — ex: [1, 7] pour PEA (ETF + cash)

    Returns:
        float: somme du capital injecté sur les produits listés sur la période
    """
    current_month_start = pd.Timestamp.now().replace(day=1).normalize()

    invested = 0

    for holding_id in holding_ids:
        # Agrégation journalière pour ce produit sur la période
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

        # Produit cash ou inactif : rien à calculer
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


def get_portfolio_tri(
    df: pd.DataFrame,
    flows_df: pd.DataFrame,
    portfolio_ids: list[int],
    today: pd.Timestamp | None = None,
) -> float:
    """
    Calcule le TRI (XIRR) annualisé d'une ou plusieurs enveloppes.

    Args:
        df (DataFrame): view_global_portefeuille (snapshot instantané)
        flows_df (DataFrame): flux de get_tri_flows() (non filtré)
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


def get_product_tri(
    df: pd.DataFrame,
    flows_df: pd.DataFrame,
    holding_ids: list[int],
    today: pd.Timestamp | None = None,
) -> dict[int, float]:
    """
    Calcule le TRI (XIRR) annualisé de chaque produit d'une liste.

    Un XIRR indépendant est calculé par produit, sur ses propres flux
    (APPORT, ABONDEMENT, TRANSFERT) et son propre capital actuel. Les produits
    ne sont pas agrégés entre eux.

    Args:
        df (DataFrame): view_global_portefeuille (snapshot instantané)
        flows_df (DataFrame): flux de get_tri_flows() (non filtré)
        holding_ids (list): holding_id à inclure — ex: [4, 5, 6] pour le PEE CiC
        today (pd.Timestamp): date du flux final (défaut : aujourd'hui)

    Returns:
        dict: {holding_id: tri_annualisé_en_%}
    """
    today = today if today is not None else pd.Timestamp.today()
    tri = {}

    for holding_id in holding_ids:
        flows = flows_df[
            flows_df['movement_type'].isin(PRODUCT_TRI_TYPES)
            & (flows_df['holding_id'] == holding_id)
        ].sort_values('movement_date')

        amounts = flows['amount'].tolist()
        dates = flows['movement_date'].tolist()

        # Flux final : capital actuel de CE produit à la date du jour
        capital = df.query("holding_id == @holding_id")['current_value'].sum()
        amounts.append(capital)
        dates.append(today)

        tri[holding_id] = xirr(dates, amounts) * 100

    return tri


def get_product_period_perf(
    history_product_df: pd.DataFrame,
    period_product_df: pd.DataFrame,
    period: str,
    start_date: pd.Timestamp,
    holding_ids: list[int],
    aggregate: bool = False,
) -> dict[str, float] | dict[int, dict[str, float]]:
    """
    Calcule la performance de chaque produit sur la période sélectionnée.
    Gère les cas spéciaux "Début Mois" et "Max".

    ⚠️ Si snap_start['snapshot_date'] > start_date, cela signifie que la période demandée
    remonte avant le premier mouvement — on traite alors comme "Max" (profit total).

    Args:
        history_product_df (DataFrame): view_historique_portefeuille_pdt (complet, non filtré)
        period_product_df (DataFrame): history_product_df filtré sur la période
        period (str): valeur du slider
        start_date (pd.Timestamp): date de début calculée par get_start_date()
        holding_ids (list): liste des holding_id à inclure
        aggregate (bool): si True, retourne un dict agrégé {euro, pct} au lieu du détail par holding_id
                            ⚠️ le % est recalculé sur la base totale, pas une moyenne des % individuels

    Returns:
        dict: si aggregate=False → {holding_id: {"euro": float, "pct": float}}
            si aggregate=True  → {"euro": float, "pct": float}
    """
    current_month_start = pd.Timestamp.now().replace(day=1).normalize()

    perf = {}
    total_base = 0

    for holding_id in holding_ids:
        # Agrégation journalière pour ce produit sur la période
        temp_df = (period_product_df.query("holding_id == @holding_id")
                    .groupby('snapshot_date')[['current_value', 'profit_eur', 'invested_capital_with_transfers', 'employer_match']]
                    .sum()
                    .reset_index()
                    .query("invested_capital_with_transfers + employer_match > 1")
                    .sort_values('snapshot_date'))

        if not temp_df.empty:
            snap_end = temp_df.iloc[-1]

            if period == "Début Mois":
                # Snapshot avant le 1er du mois dans l'historique complet
                snap_start = (history_product_df.query("holding_id == @holding_id and snapshot_date < @current_month_start")
                                .groupby('snapshot_date')[['current_value', 'profit_eur', 'invested_capital_with_transfers', 'employer_match']]
                                .sum()
                                .reset_index()
                                .query("invested_capital_with_transfers + employer_match > 1")
                                .sort_values('snapshot_date')
                                .iloc[-1])
            else:
                snap_start = temp_df.iloc[0]

            # Si snap_start est postérieur à start_date → la période remonte avant le 1er mouvement
            # On traite comme "Max" : profit total depuis le début
            if period == "Max" or snap_start['snapshot_date'] > start_date:
                euro = snap_end['profit_eur']
            else:
                euro = snap_end['profit_eur'] - snap_start['profit_eur']

            # Base = effort perso + abondement pour un calcul de ROI correct
            base = snap_end['invested_capital_with_transfers'] + snap_end['employer_match']
            total_base += base
            pct = (euro / base * 100) if base > 0 else 0
        else:
            euro, pct = 0, 0

        perf[holding_id] = {"euro": euro, "pct": pct}

    if aggregate:
        # somme euros + recalcul pct sur base totale
        total_euro = sum(v['euro'] for v in perf.values())
        pct = (total_euro / total_base * 100) if total_base > 0 else 0
        return {"euro": total_euro, "pct": pct}
    
    return perf


def get_monthly_table_by_product(
    history_df: pd.DataFrame,
    contributions_df: pd.DataFrame,
    period: str,
    product_group_map: dict[int, str],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Construit le tableau mensuel du journal de bord.
    Retourne deux DataFrames :
    - table_df : version nettoyée pour l'affichage (tri décroissant, 1er mois viré)
    - table_buffer_df : version avec le mois de buffer nécessaire au calcul du graph
                            (trié croissant, 1er mois conservé pour le shift(1) de perf_graph)

    Args:
        history_df (DataFrame): view_historique_portefeuille
        contributions_df (DataFrame): view_apports_mensuels
        period (str): valeur du slider
        product_group_map (dict): {holding_id: nom_enveloppe}
                        Les valeurs identiques permettent de regrouper plusieurs ptf sous une même colonne

    Returns:
        tuple: (table_df, table_buffer_df)
    """
    months_count = get_months_count(period)
    current_month_start = pd.Timestamp.now().replace(day=1).normalize()
    # Date de départ du tableau — inclut 1 mois de buffer pour permettre le calcul des évolutions m-1
    table_start_date = current_month_start - pd.DateOffset(months=months_count)

    # Copies pour ne pas modifier les DataFrames originaux
    monthly_df = history_df.copy()
    contributions_df = contributions_df.copy()

    # Ajout de la colonne enveloppe pour le regroupement
    monthly_df['Enveloppe'] = monthly_df['holding_id'].map(product_group_map)

    # Agrégation journalière par enveloppe
    daily_df = (monthly_df.groupby(['Enveloppe', 'snapshot_date'])
                        .agg({'current_value': 'sum', 'invested_capital': 'sum'})
                        .reset_index())

    # Pivot mensuel : dernière valeur du mois par enveloppe
    pivot_df = (daily_df.groupby(['Enveloppe', pd.Grouper(key='snapshot_date', freq='ME')])
                .agg({'current_value': 'last', 'invested_capital': 'last'})
                .unstack(level=0))

    table_df = pivot_df['current_value'].copy()

    # --- Calcul des colonnes de performance ---
    table_df['Total'] = table_df.sum(axis=1)
    table_df['Evo Patrimoine'] = table_df['Total'].diff()
    table_df['Evo (%)'] = (table_df['Evo Patrimoine'] / table_df['Total'].shift(1)) * 100

    # Alignement des apports sur l'index mensuel du tableau
    # La vue SQL retourne des dates avec timezone → on la vire proprement avant le reindex
    contributions_df['month_end'] = contributions_df['month_end'].apply(lambda x: pd.Timestamp(x).replace(tzinfo=None).normalize())
    contributions_df = contributions_df.set_index('month_end')
    monthly_invested = contributions_df['net_contribution'].reindex(table_df.index, fill_value=0)

    # Perf marchés = variation patrimoine - argent injecté ce mois
    table_df['Perf Marchés (€)'] = table_df['Evo Patrimoine'] - monthly_invested
    table_df['Perf Marchés (%)'] = (table_df['Perf Marchés (€)'] / table_df['Total'].shift(1)) * 100

    # Colonnes glissantes sur 12 mois (activées via toggle dans Home.py)
    table_df['Evo 12m (€)'] = table_df['Total'] - table_df['Total'].shift(12)
    table_df['Evo 12m (%)'] = (table_df['Evo 12m (€)'] / table_df['Total'].shift(12)) * 100

    # --- Nettoyage ---
    # Filtre sur la période sélectionnée
    table_df = table_df.query("index >= @table_start_date")

    # Ordre d'affichage : enveloppes dynamiques (dédupliquées) + colonnes fixes
    column_order = list(dict.fromkeys(product_group_map.values())) + [
        'Total', 'Evo Patrimoine', 'Evo (%)', 'Perf Marchés (€)', 'Perf Marchés (%)', 'Evo 12m (€)', 'Evo 12m (%)'
        ]

    # On n'affiche une enveloppe que si elle a des données non nulles
    account_columns = set(product_group_map.values())
    visible_columns = []
    for c in column_order:
        if c in account_columns:
            if c in table_df.columns and table_df[c].notna().any() and table_df[c].sum() > 0:
                visible_columns.append(c)
        else:
            if c in table_df.columns and table_df[c].notna().any():
                visible_columns.append(c)

    table_df = table_df[visible_columns]

    # Buffer pour le graph : trié croissant, conserve le 1er mois
    # (nécessaire pour que get_chart_data puisse calculer perf_graph via shift(1))
    table_buffer_df = table_df.sort_index(ascending=True)

    # Tableau d'affichage : tri décroissant + suppression du 1er mois (artefact du diff())
    if months_count > 0:
        table_df = table_df.iloc[1:].sort_index(ascending=False)
    else:
        table_df = table_df.sort_index(ascending=False)

    table_df.index.name = 'Mois'

    return table_df, table_buffer_df