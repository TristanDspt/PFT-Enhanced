# app/components/logic/journal.py

"""
Journal de bord : périodes du slider, tableau mensuel et données des graphiques.
"""

import pandas as pd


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
        history_df (DataFrame): view_holding_history
        start_date (pd.Timestamp): date de début calculée par get_start_date()

    Returns:
        DataFrame: history_df filtré >= start_date
    """
    # Conversion sécurisée en datetime (au cas où l'import SQL ne l'a pas fait)
    history_df = history_df.copy()
    history_df['snapshot_date'] = pd.to_datetime(history_df['snapshot_date'])
    period_df = history_df[history_df['snapshot_date'] >= start_date]
    return period_df


def get_monthly_contributions(
    contributions_df: pd.DataFrame,
    ids: list[int] | None = None,
    id_col: str = "portfolio_id",
    value_col: str = "net_contribution",
) -> pd.DataFrame:
    """
    Calcule le total des apports par mois.

    Args:
        contributions_df (DataFrame): view_monthly_contributions
        ids (list): identifiants à garder, None pour tout garder
        id_col (str): colonne à laquelle correspondent les ids
        value_col (str): colonne des apports à sommer (avec ou sans transferts)

    Returns:
        DataFrame: colonnes 'month_end' et 'net_contribution', triées par mois
    """
    if ids is not None:
        contributions_df = contributions_df[contributions_df[id_col].isin(ids)]

    monthly_df = contributions_df.groupby('month_end', as_index=False)[value_col].sum()

    # get_monthly_table et get_chart_data attendent toujours ce nom de colonne
    return monthly_df.rename(columns={value_col: 'net_contribution'})


def get_monthly_table(
    history_df: pd.DataFrame,
    contributions_df: pd.DataFrame,
    period: str,
    group_map: dict[int, str],
    group_col: str = "portfolio_id",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Construit le tableau mensuel du journal de bord.

    Args:
        history_df (DataFrame): view_holding_history
        contributions_df (DataFrame): view_monthly_contributions (colonnes 'month_end', 'net_contribution')
        period (str): valeur du slider
        group_map (dict): {id: nom_colonne}, des noms identiques regroupent plusieurs ids
        group_col (str): colonne de history_df à laquelle correspondent les clés de group_map

    Returns:
        tuple: (table_df, table_buffer_df) — table_df pour l'affichage (tri décroissant,
            1er mois retiré), table_buffer_df pour le graphique (tri croissant, 1er mois conservé)
    """
    months_count = get_months_count(period)
    # « 1 Mois » : on affiche M-1 et M
    if months_count == 1:
        months_count = 2
    current_month_start = pd.Timestamp.now().replace(day=1).normalize()
    # Date de départ du tableau — inclut 1 mois de buffer pour permettre le calcul des évolutions m-1
    table_start_date = current_month_start - pd.DateOffset(months=months_count)

    # Copies pour ne pas modifier les DataFrames originaux
    monthly_df = history_df.copy()
    contributions_df = contributions_df.copy()

    # Ajout de la colonne enveloppe pour le regroupement
    monthly_df['Enveloppe'] = monthly_df[group_col].map(group_map)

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
    table_df['Injecté'] = monthly_invested

    # Perf marchés = variation patrimoine - argent injecté ce mois
    table_df['Perf Marchés'] = table_df['Evo Patrimoine'] - monthly_invested
    table_df['Perf Marchés (%)'] = (table_df['Perf Marchés'] / table_df['Total'].shift(1)) * 100

    # Colonnes glissantes sur 12 mois (activées via toggle dans Home.py)
    table_df['Evo 12m (€)'] = table_df['Total'] - table_df['Total'].shift(12)
    table_df['Evo 12m (%)'] = (table_df['Evo 12m (€)'] / table_df['Total'].shift(12)) * 100

    # --- Nettoyage ---
    # Filtre sur la période sélectionnée
    table_df = table_df.query("index >= @table_start_date")

    # Ordre d'affichage : enveloppes dynamiques (dédupliquées) + colonnes fixes
    column_order = list(dict.fromkeys(group_map.values())) + [
        'Total', 'Evo Patrimoine', 'Evo (%)', 'Injecté', 'Perf Marchés', 'Perf Marchés (%)', 'Evo 12m (€)', 'Evo 12m (%)'
        ]

    # On n'affiche une enveloppe que si elle a des données non nulles
    account_columns = set(group_map.values())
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
        table_buffer_df (DataFrame): résultat de get_monthly_table()[1] — trié croissant avec buffer
        contributions_df (DataFrame): view_monthly_contributions brut (avec colonne 'month_end')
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
    capital_chart_df['perf_graph'] = (capital_chart_df['Perf Marchés'] / capital_chart_df['Total'].shift(1)) * 100

    # Réindexation en début de mois pour aligner avec contributions_chart_df
    capital_chart_df.index = capital_chart_df.index.to_period('M').to_timestamp()

    # Delta = écart entre capital réel et apports cumulés = performance pure des marchés en €
    capital_chart_df['delta'] = capital_chart_df['Total'] - contributions_chart_df['cumsum']

    # Suppression du 1er mois (buffer) — il a servi pour le shift(1), on ne l'affiche pas
    capital_chart_df = capital_chart_df.iloc[1:]

    return contributions_chart_df, capital_chart_df
