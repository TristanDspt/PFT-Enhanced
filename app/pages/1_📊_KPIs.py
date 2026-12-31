# app/pages/KPIs.py

"""
Page KPIs : vue d'ensemble du patrimoine.

Affiche le patrimoine total, la performance des marchés, le TRI global, les
donuts de répartition par enveloppe (ETF, PEE, livrets), le journal de bord
sur la période choisie (slider), le tableau mensuel et le graphique global.

Architecture :
- Les données sont chargées en haut de page via app/components/database.py
    (vues SQL + flux pour les TRI), puis passées aux fonctions de logique.
- Aucun calcul ici : tout vient de st_logic.py.
- Aucune figure construite ici : tout vient de st_charts.py.
- La page ne contient que : chargement, sidebar, appels de fonctions et
    affichage Streamlit.
"""

import streamlit as st

import app.components.database as db
import app.components.st_charts as charts
import app.components.st_logic as logic

# ── 1. CONFIGURATION PAGE ───────────────────────────────────────────────────────────────────────────────

st.set_page_config(page_title="PFT", page_icon="🏠", layout="wide")

# Centrage des métriques via CSS
st.markdown("""
    <style>
    [data-testid="stMetric"] {
        text-align: center;
        display: flex;
        flex-direction: column;
        align-items: center;
    }
    [data-testid="stMetricLabel"] {
        justify-content: center;
        width: 100%;
        min-height: 2rem;
        display: flex;
        align-items: flex-end;
    }
    [data-testid="stMetricValue"] {
        width: 100%;
    }
    [data-testid="stMetricDelta"] {
    justify-content: center;
    }
    /* Libellés masqués (label_visibility="collapsed") : invisibles à l'écran,
       conservés pour les lecteurs d'écran */
    [data-testid="stMetricLabel"][visibility="2"] {
        position: absolute;
        width: 1px;
        height: 1px;
        min-height: 0;
        overflow: hidden;
        clip-path: inset(50%);
        white-space: nowrap;
    }
    </style>
    """, unsafe_allow_html=True)


# ── 2. CONNEXION & CHARGEMENT DES VUES SQL ───────────────────────────────────────────────────────────────────────────

engine = db.get_engine()

# Données de l'app : vues SQL + les flux pour les TRI
df                   = db.get_view("view_portfolio_overview", engine)       # snapshot instantané
history_df           = db.get_view("view_holding_history", engine)          # historique quotidien par holding_id (avec portfolio_id en colonne)
contributions_df     = db.get_view("view_monthly_contributions", engine)    # flux cash mensuels
# Un total par mois : la vue donne une ligne par détention
contributions_df     = contributions_df.groupby('month_end', as_index=False)['net_contribution'].sum()
flows_df             = db.get_view("view_tri_flows", engine)                # mouvements d'argent (apports, abondements) pour les TRI


# ── 3. SIDEBAR ───────────────────────────────────────────────────────────────────────────────────────────────────────

with st.sidebar:
    st.title("⚙️ Menu")

    # Affichage du cash en attente sur les poches broker (alerte si > 400€ sur le PEA)
    st.subheader("💰 Cash en attente")
    df_cash  = df.query("is_cash == True")
    cash_pea = df_cash.query("wrapper_type == 'PEA'")['current_value'].sum()
    cash_cto = df_cash.query("wrapper_type == 'CTO'")['current_value'].sum()
    st.write(f"**PEA :** `{cash_pea:,.2f} €`".replace(',', ' '))
    st.write(f"**CTO :** `{cash_cto:,.2f} €`".replace(',', ' '))
    if cash_pea > 400:
        st.warning(f"⚠️ {cash_pea:,.2f}€ sur le PEA !".replace(',', ' '))

    st.divider()

    # Slider de période — contrôle tous les blocs réactifs de la page
    st.subheader("🛠️ Configuration")
    period = st.select_slider(
        "Période d'analyse",
        options=["Début Mois", "1 Mois", "3 Mois", "6 Mois", "1 An", "3 Ans", "5 Ans", "Max"],
        value="6 Mois"
    )
    # Toggle pour afficher les colonnes d'évolution sur 12 mois glissants dans le tableau
    show_12m = st.toggle("12 mois roulants", value=False)


# ── 4. CALCULS GÉNÉRAUX ──────────────────────────────────────────────────────────────────────────────────────────────
# Ces valeurs ne changent pas quand on bouge le slider

# Un portefeuille par ligne (df en a une par détention)
portfolios_df = df[['portfolio_id', 'portfolio_name', 'wrapper_type']].drop_duplicates()
# Portefeuilles investis (hors livrets), lignes closes comprises
market_df     = portfolios_df.query("wrapper_type != 'LIVRET'")
market_ids    = market_df['portfolio_id'].tolist()

capital       = logic.get_total_wealth(df)
market_perf   = logic.get_market_perf(df)
totals        = logic.get_account_totals(df)
weights       = logic.get_account_weights(df)
tri_global    = logic.get_portfolio_tri(df, flows_df, market_ids)


# ── 5. LOGIQUE TEMPORELLE ────────────────────────────────────────────────────────────────────────────────────────────
# Ces valeurs sont recalculées à chaque changement de période

start_date = logic.get_start_date(period)
period_df  = logic.get_period_df(history_df, start_date)

# Cartes du journal : seulement les portefeuilles encore actifs
active_ids         = df.query("is_active == True")['portfolio_id']
cards_df           = market_df.query("portfolio_id in @active_ids")
portfolio_name_map = dict(zip(cards_df['portfolio_id'], cards_df['portfolio_name']))
perf_portfolio     = logic.get_portfolio_period_perf(history_df, period_df, period, start_date, portfolio_name_map)
perf_overall       = logic.get_group_period_perf(history_df, period_df, start_date, period, market_ids)

# Colonnes du tableau : PEA et CTO fusionnés en "ETF", les autres par portefeuille
table_group_map = {}
for portfolio_id, name, wrapper in zip(portfolios_df['portfolio_id'], portfolios_df['portfolio_name'], portfolios_df['wrapper_type']):
    if wrapper in logic.WRAPPER_GROUPS["etf"]:
        table_group_map[portfolio_id] = "ETF"
    else:
        table_group_map[portfolio_id] = name

# Le tableau doit être calculé avant le graph — get_chart_data dépend de table_buffer_df
# table_buffer_df : version avec mois de buffer, pour le calcul de perf_graph via shift(1)
table_df, table_buffer_df                = logic.get_monthly_table(history_df, contributions_df, period, table_group_map, group_col="portfolio_id")
contributions_chart_df, capital_chart_df = logic.get_chart_data(table_buffer_df, contributions_df, period)


# ── 6. INTERFACE GRAPHIQUE ───────────────────────────────────────────────────────────────────────────────────────────

st.markdown("<h1 style='text-align: center; margin-bottom: 0px;'>🏛️ Personnal Finance Tracker 🏛️</h1>", unsafe_allow_html=True)
st.divider()

# KPIs GÉNÉRAUX — Patrimoine total + perfs globales (hors période)
_, col1, col2, col3, _ = st.columns([0.5, 2, 2, 2, 0.5])

with col1:
    st.metric(
        label="Patrimoine Total",
        value=f"{capital:,.0f} €".replace(",", " "),
        help="Somme totale de tous les actifs (Cash + Titres)"
    )
with col2:
    st.metric(
        label="Performance Marchés",
        value=f"{market_perf['pct']:.0f} %",
        delta=f"{market_perf['euro']:,.0f} €".replace(",", " "),
        help="Rendement total par rapport au capital investi (Hors livrets d'épargne)"
    )
with col3:
    st.metric(
        label="Performance Annualisée",
        value=f"{tri_global:.1f} %",
        help="TRI : conversion de la performance en base annuelle"
    )

# DONUTS — une part par portefeuille (ETF, PEE), une part par livret
etf_wrappers = logic.WRAPPER_GROUPS["etf"]
etf_donut_df = df.query("wrapper_type in @etf_wrappers and is_cash == False").groupby('asset_name')['current_value'].sum().reset_index()

pee_donut_df = df.query("wrapper_type == 'PEE'").groupby('portfolio_name')['current_value'].sum().reset_index()

savings_donut_df = df.query("wrapper_type == 'LIVRET'").groupby('asset_name')['current_value'].sum().reset_index()

# Création des 3 donuts via st_charts (même fonction, params différents)
# Un nom absent de la palette prend une couleur par défaut de Plotly
fig_etf = charts.make_donuts(
    df=etf_donut_df, names='asset_name', values='current_value',
    color_discrete_map={"S&P 500": "#822A2A", "Gold": "#D3AF37"},
    center_label="ETF", weight=weights['etf']
)
fig_pee = charts.make_donuts(
    df=pee_donut_df, names='portfolio_name', values='current_value',
    color_discrete_map={"STEF": "#00519e", "CiC": "#018289", "PEE": "#018289"},
    center_label="PEE", weight=weights['pee']
)
fig_liv = charts.make_donuts(
    df=savings_donut_df, names='asset_name', values='current_value',
    color_discrete_map={"Livret A": "#FF8C00", "LEP": "#540A88"},
    center_label="Livrets", weight=weights['savings']
)

col4, col5, col6 = st.columns(3)
with col4:
    st.plotly_chart(fig_etf, width='stretch', config={'displayModeBar': False})
    st.metric("Total ETF", f"{totals['etf']:,.0f} €".replace(",", " "), label_visibility="collapsed")
with col5:
    st.plotly_chart(fig_pee, width='stretch', config={'displayModeBar': False})
    st.metric("Total PEE", f"{totals['pee']:,.0f} €".replace(",", " "), label_visibility="collapsed")
with col6:
    st.plotly_chart(fig_liv, width='stretch', config={'displayModeBar': False})
    st.metric("Total Livrets", f"{totals['savings']:,.0f} €".replace(",", " "), label_visibility="collapsed")

st.divider()

# JOURNAL DE BORD — perf globale et par portefeuille sur la période (réactif au slider)
st.markdown(f"<h4 style='text-align: center; margin-top: -20px; margin-bottom: 15px;'>📅 Journal de bord : {period}</h4>", unsafe_allow_html=True)

# Carte globale, puis une carte par portefeuille
global_col, *portfolio_cols = st.columns(1 + len(perf_portfolio))

with global_col:
    st.metric(
        label="Performance Globale",
        value=f"{perf_overall['euro']:,.0f} €".replace(",", " "),
        delta=f"{perf_overall['pct']:.0f} %"
    )

for col, (name, perf) in zip(portfolio_cols, perf_portfolio.items()):
    with col:
        st.metric(
            label=f"Performance {name}",
            value=f"{perf['euro']:,.0f} €".replace(",", " "),
            delta=f"{perf['pct']:.0f} %"
        )

# TABLEAU MENSUEL
# La traduction des mois en français et le formatage restent ici — c'est du pur affichage
french_months = {
    1: 'Janvier', 2: 'Février', 3: 'Mars', 4: 'Avril',
    5: 'Mai', 6: 'Juin', 7: 'Juillet', 8: 'Août',
    9: 'Septembre', 10: 'Octobre', 11: 'Novembre', 12: 'Décembre'
}

display_df = table_df.copy()

# Colonnes 12m roulants — ajoutées uniquement si le toggle est activé
if not show_12m:
    display_df = display_df.drop(columns=['Evo 12m (€)', 'Evo 12m (%)'])

# Traduction de l'index datetime en label lisible (ex: "Octobre 2025")
display_df.index = display_df.index.map(lambda x: f"{french_months[x.month]} {x.year}")

# Format d'affichage complet — on filtre ensuite sur les colonnes réellement présentes
full_format = {
    'Total': "{:,.2f} €", 'Evo Patrimoine': "{:,.2f} €", 'Injecté': "{:,.2f} €",
    'Perf Marchés': "{:,.2f} €", 'Perf Marchés (%)': "{:,.2f} %", 'Evo 12m (€)': "{:,.0f} €",
    'Evo (%)': "{:.2f} %", 'Evo 12m (%)': "{:.1f} %"
}
# Une colonne en euros par enveloppe, quel que soit son nom
for name in table_group_map.values():
    full_format[name] = "{:,.2f} €"

filtered_format = {k: v for k, v in full_format.items() if k in display_df.columns}

st.dataframe(
    display_df.style
    .format(filtered_format, na_rep='-', thousands=" ")
    # Coloration conditionnelle : rouge si négatif, vert si positif
    .map(
        lambda x: 'color: #ff4b4b' if x < 0 else 'color: #09ab3b',
        subset=[c for c in ['Evo Patrimoine', 'Evo (%)', 'Perf Marchés', 'Perf Marchés (%)'] if c in display_df.columns]
    ),
    column_config={"Mois": st.column_config.Column(width=140)},
    width='stretch',
    height=min(35 * len(display_df) + 38, 458)  # hauteur dynamique selon le nombre de lignes
)

# GRAPHIQUE GLOBAL — masqué sur les courtes périodes (pas assez de points pour être lisible)
if period not in ("1 Mois", "Début Mois"):
    fig_global = charts.make_global_chart(contributions_chart_df, capital_chart_df)
    st.plotly_chart(fig_global, width='stretch')