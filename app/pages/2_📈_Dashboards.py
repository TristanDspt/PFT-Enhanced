# app/pages/Dashboards.py

"""
Page Dashboards : détail par enveloppe (ETF, PEA, CTO, STEF, CiC).

Un menu latéral choisit l'enveloppe affichée (bloc `match`). Chaque dashboard
présente le capital, la performance, le TRI, le capital net, le journal de
bord sur la période choisie (slider) et le graphique d'évolution. Le dashboard
CiC propose en plus une vue détaillée par produit (Obligation, Equilibre,
Stratégie).

Architecture :
- Les données sont chargées une seule fois en haut de page via
    app/components/database.py (vues SQL + flux pour les TRI), puis filtrées
    par enveloppe dans chaque `case`.
- Aucun calcul ici : tout vient de st_logic.py.
- Aucune figure construite ici : tout vient de st_charts.py.
- La page ne contient que : chargement, sidebar, appels de fonctions et
    affichage Streamlit.
"""

import streamlit as st

import app.components.database as db
import app.components.st_charts as charts
import app.components.st_logic as logic
from core.config import TAX_RATES

# ── 1. CONFIGURATION PAGE ───────────────────────────────────────────────────────────────────────────────

st.set_page_config(page_title="Dashboard", page_icon="📊", layout="wide")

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
    </style>
    """, unsafe_allow_html=True)


# ── 2. CONNEXION & CHARGEMENT DES VUES SQL ─────────────────────────────────────────────────────────────────

engine = db.get_engine()

# Données de l'app : vues SQL + les flux pour les TRI
df               = db.get_view("view_portfolio_overview", engine)       # snapshot instantané
history_df       = db.get_view("view_holding_history", engine)          # historique quotidien par holding_id
contributions_df = db.get_view("view_monthly_contributions", engine)    # flux cash mensuels par holding_id
flows_df         = db.get_view("view_tri_flows", engine)                # mouvements d'argent pour les TRI


# ── 3. SIDEBAR ─────────────────────────────────────────────────────────────────────────────────────────────

with st.sidebar:
    st.title("⚙️ Menu")

    # Onglets construits depuis la base : ETF + un par portefeuille investi actif
    portfolios_df = df.query("wrapper_type != 'LIVRET' and is_active == True")
    portfolios_df = portfolios_df[['portfolio_id', 'portfolio_name', 'wrapper_type']].drop_duplicates()
    options       = ["ETF"] + portfolios_df['portfolio_name'].tolist()
    selected_view = st.radio("Menu", options, label_visibility="collapsed")

    # Le modèle d'affichage dépend du type d'enveloppe, pas du nom
    if selected_view == "ETF":
        selected_wrapper = "ETF"
    else:
        selected_row     = portfolios_df.query("portfolio_name == @selected_view").iloc[0]
        selected_wrapper = selected_row['wrapper_type']
        selected_id      = selected_row['portfolio_id']

    st.divider()

    # Slider de période — contrôle tous les blocs réactifs de la page
    st.subheader("🛠️ Configuration")
    period = st.select_slider(
        "Période d'analyse",
        options=["Début Mois", "1 Mois", "3 Mois", "6 Mois", "1 An", "3 Ans", "5 Ans", "Max"],
        value="6 Mois"
    )
    # Toggle pour afficher les graphs détaillés sur le desh CiC
    if selected_wrapper == "PEE":
        show_detail = st.toggle("Vue détaillée", value=False)


# ── 4. LOGIQUE TEMPORELLE ────────────────────────────────────────────────────────────────────────────────

start_date = logic.get_start_date(period)
period_df  = logic.get_period_df(history_df, start_date)


# ── 5. INTERFACE GRAPHIQUE ───────────────────────────────────────────────────────────────────────────────

st.markdown("<h1 style='text-align: center;'>📊 Dashboards</h1>", unsafe_allow_html=True)

match selected_wrapper:

# DASH ETF

    case "ETF":
        etf_wrappers = logic.WRAPPER_GROUPS["etf"]
        etf_df       = df.query("wrapper_type in @etf_wrappers")
        etf_ids      = etf_df['portfolio_id'].unique().tolist()

        capital          = logic.get_total_wealth(etf_df)
        perf             = logic.get_market_perf(etf_df)
        invested_capital = etf_df['invested_capital'].sum()
        tri              = logic.get_portfolio_tri(df, flows_df, etf_ids)

        # DONUT — une part par titre (le cash est exclu)
        donut_df = etf_df.query("is_cash == False").groupby('asset_name')['current_value'].sum().reset_index()

        fig = charts.make_donuts(
            df=donut_df, names='asset_name', values='current_value',
            color_discrete_map={"S&P 500": "#822A2A", "Gold": "#D3AF37"},
            center_label="Poids ETF", height=194
        )

        st.markdown("<h2 style='text-align: center;'>ETF : PEA & CTO</h2>", unsafe_allow_html=True)
    
        st.divider()

        # KPIs GÉNÉRAUX — Capital total + perfs globales (hors période)
        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric(
                label="Capital Total",
                value=f"{capital:,.0f} €".replace(",", " ")
            )
            st.metric(
                label="Capital injecté",
                value=f"{invested_capital:,.0f} €".replace(",", " ")
            )

        with col2:
            st.metric(
                label="Performance Annualisée",
                value=f"{tri:.1f} %",
                help="TRI : conversion de la performance en base annuelle"
            )
            st.metric(
                label="Performance",
                value=f"{perf['euro']:,.0f} €".replace(",", " "),
                delta=f"{perf['pct']:.0f} %"
            )


        with col3: st.plotly_chart(fig, width='stretch', config={'displayModeBar': False})

        st.divider()

        # JOURNAL DE BORD — KPIs par enveloppe sur la période sélectionnée (réactif au slider)
        st.markdown(f"<h4 style='text-align: center; margin-top: -20px; margin-bottom: 15px;'>📅 Journal de bord : {period}</h4>", unsafe_allow_html=True)
    
        portfolio_name_map = dict(zip(etf_df['portfolio_id'], etf_df['portfolio_name']))
        perf_portfolio     = logic.get_portfolio_period_perf(history_df, period_df, period, start_date, portfolio_name_map)
        perf_etf_period    = logic.get_group_period_perf(history_df, period_df, start_date, period, etf_ids)
        invested           = logic.get_period_invested(history_df, period_df, period, start_date, etf_df['holding_id'].tolist())

        # Deux cartes fixes (ETF, Injecté), puis une par portefeuille
        etf_col, invested_col, *portfolio_cols = st.columns(2 + len(perf_portfolio))

        with etf_col:
            st.metric(
                label="Performance ETF",
                value=f"{perf_etf_period['euro']:,.0f} €".replace(",", " "),
                delta=f"{perf_etf_period['pct']:.0f} %"
            )
        with invested_col:
            st.metric(
                label="Injecté",
                value=f"{invested:,.0f} €".replace(",", " "),
                help="Somme des dépots sur la periode"
            )
        for col, (name, perf_ptf) in zip(portfolio_cols, perf_portfolio.items()):
            with col:
                st.metric(
                    label=f"Performance {name}",
                    value=f"{perf_ptf['euro']:,.0f} €".replace(",", " "),
                    delta=f"{perf_ptf['pct']:.0f} %"
                )

        # GRAPHIQUES — (réactif au slider)

        # Apports mensuels des portefeuilles ETF, un total par mois
        etf_contributions = contributions_df.query("portfolio_id in @etf_ids")
        etf_contributions = etf_contributions.groupby('month_end', as_index=False)['net_contribution'].sum()

        table_group_map                          = portfolio_name_map
        table_df, table_buffer_df                = logic.get_monthly_table(history_df, etf_contributions, period, table_group_map, group_col="portfolio_id")
        contributions_chart_df, capital_chart_df = logic.get_chart_data(table_buffer_df, etf_contributions, period)

        if period not in ("1 Mois", "15 Jours", "Début Mois"):
            fig_global = charts.make_global_chart(contributions_chart_df, capital_chart_df)
            st.plotly_chart(fig_global, width='stretch')


# DASH COURTIER (PEA, CTO)

    case "PEA" | "CTO":
        portfolio_df        = df.query("portfolio_id == @selected_id")
        securities_df = portfolio_df.query("is_cash == False and is_active == True").sort_values('current_value', ascending=False)

        # Cours affiché : le titre le plus lourd du portefeuille
        main_asset = securities_df.iloc[0]
        quote_df   = db.get_asset_quotes(engine, int(main_asset['asset_id']), start_date)
        last       = quote_df.iloc[0]['price']

        capital          = logic.get_total_wealth(portfolio_df)
        perf             = logic.get_market_perf(portfolio_df)
        invested_capital = portfolio_df['invested_capital'].sum()
        net_capital      = logic.get_net_capital(df, securities_df['holding_id'].tolist(), TAX_RATES)
        tri              = logic.get_portfolio_tri(df, flows_df, [selected_id])
        tax_rate         = TAX_RATES[selected_wrapper]

        st.markdown(f"<h2 style='text-align: center;'>{selected_view} : {main_asset['asset_name']}</h2>", unsafe_allow_html=True)

        st.metric(
            label="Dernier Cours",
            value=f"{last:,.2f} €".replace(",", " ")
        )

        st.divider()

        # KPIs GÉNÉRAUX — Capital total + perfs globales (hors période)
        _, col1, col2, col3, _ = st.columns([0.5, 2, 2, 2, 0.5])

        with col1:
            st.metric(label="Capital Total", value=f"{capital:,.0f} €".replace(",", " "))
        with col2:
            st.metric(
                label="Performance",
                value=f"{perf['euro']:,.0f} €".replace(",", " "),
                delta=f"{perf['pct']:.0f} %"
            )
        with col3:
            st.metric(
                label="Performance Annualisée",
                value=f"{tri:.1f} %",
                help="TRI : conversion de la performance en base annuelle"
            )

        _, col4, col5, _ = st.columns([0.5, 1, 1, 0.5])

        with col4:
            st.metric(
                label="Capital net",
                value=f"{sum(net_capital.values()):,.0f} €".replace(",", " "),
                help=f"Capital net d'impots : {tax_rate * 100:.1f} %"
            )
        with col5:
            st.metric(label="Capital injecté", value=f"{invested_capital:,.0f} €".replace(",", " "))

        st.divider()

        # JOURNAL DE BORD — sur la période sélectionnée
        st.markdown(f"<h4 style='text-align: center; margin-top: -20px; margin-bottom: 15px;'>📅 Journal de bord : {period}</h4>", unsafe_allow_html=True)

        portfolio_name_map = {selected_id: selected_view}
        perf_portfolio     = logic.get_portfolio_period_perf(history_df, period_df, period, start_date, portfolio_name_map)
        invested           = logic.get_period_invested(history_df, period_df, period, start_date, portfolio_df['holding_id'].tolist())
        high               = quote_df.iloc[0]['max']
        low                = quote_df.iloc[0]['min']

        col6, col7, col8, col9 = st.columns(4)

        with col6:
            st.metric(
                label="Performance",
                value=f"{perf_portfolio[selected_view]['euro']:,.0f} €".replace(",", " "),
                delta=f"{perf_portfolio[selected_view]['pct']:.0f} %"
            )
        with col7:
            st.metric(label="Injecté", value=f"{invested:,.0f} €".replace(",", " "), help="Somme des dépots sur la periode")
        with col8:
            st.metric(label="Haut", value=f"{high:,.2f} €".replace(",", " "), help="Cours le plus haut sur la periode")
        with col9:
            st.metric(label="Bas", value=f"{low:,.2f} €".replace(",", " "), help="Cours le plus bas sur la periode")

        # GRAPHIQUES — (réactif au slider)
        ptf_contributions = contributions_df.query("portfolio_id == @selected_id")
        ptf_contributions = ptf_contributions.groupby('month_end', as_index=False)['net_contribution'].sum()

        table_df, table_buffer_df                = logic.get_monthly_table(history_df, ptf_contributions, period, portfolio_name_map, group_col="portfolio_id")
        contributions_chart_df, capital_chart_df = logic.get_chart_data(table_buffer_df, ptf_contributions, period)

        if period not in ("1 Mois", "15 Jours", "Début Mois"):
            fig_global = charts.make_global_chart(contributions_chart_df, capital_chart_df)
            st.plotly_chart(fig_global, width='stretch')


# DASH PEE (un fonds : cours ; plusieurs fonds : détail par fonds)

    case "PEE":
        portfolio_df   = df.query("portfolio_id == @selected_id")
        funds_df = portfolio_df.query("is_cash == False and is_active == True").sort_values('holding_id')
        fund_ids = funds_df['holding_id'].tolist()

        has_detail = len(fund_ids) > 1
        if not has_detail:
            quote_df = db.get_asset_quotes(engine, int(funds_df.iloc[0]['asset_id']), start_date)

        capital          = logic.get_total_wealth(portfolio_df)
        employer_match   = portfolio_df['employer_match'].sum()
        perf             = logic.get_market_perf(portfolio_df)
        invested_capital = portfolio_df['invested_capital'].sum()
        net_capital      = logic.get_net_capital(df, fund_ids, TAX_RATES)
        tri              = logic.get_portfolio_tri(df, flows_df, [selected_id])
        tax_rate         = TAX_RATES[selected_wrapper]

        st.markdown(f"<h2 style='text-align: center;'>PEE : {selected_view}</h2>", unsafe_allow_html=True)

        if not has_detail:
            st.metric(label="Dernier Cours", value=f"{quote_df.iloc[0]['price']:,.2f} €".replace(",", " "))

        st.divider()

        # KPIs GÉNÉRAUX — avec plusieurs fonds, une 4e colonne pour le donut
        if has_detail:
            col1, col2, col3, donut_col = st.columns(4)
        else:
            col1, col2, col3 = st.columns(3)

        with col1:
            st.metric(label="Capital Total", value=f"{capital:,.0f} €".replace(",", " "))
            st.metric(
                label="Capital net",
                value=f"{sum(net_capital.values()):,.0f} €".replace(",", " "),
                help=f"Capital net d'impôts : {tax_rate * 100:.1f} %"
            )
        with col2:
            st.metric(
                label="Performance",
                value=f"{perf['euro']:,.0f} €".replace(",", " "),
                delta=f"{perf['pct']:.0f} %"
            )
            st.metric(label="Capital injecté", value=f"{invested_capital:,.0f} €".replace(",", " "))
        with col3:
            st.metric(
                label="Performance Annualisée",
                value=f"{tri:.1f} %",
                help="TRI : conversion de la performance en base annuelle"
            )
            st.metric(label="Abondement reçu", value=f"{employer_match:,.0f} €".replace(",", " "))

        if has_detail:
            fig = charts.make_donuts(
                df=funds_df, names='asset_name', values='current_value',
                color_discrete_map={"Obligation": "#018289", "Equilibre": "#0f228b", "Stratégie": "#fe330f"},
                center_label=f"Poids {selected_view}", height=194
            )
            with donut_col:
                st.plotly_chart(fig, width='stretch', config={'displayModeBar': False})

            st.divider()

            # Une colonne par fonds (hors période)
            perf_funds_max = logic.get_holding_period_perf(history_df, period_df, period='Max', start_date=None, holding_ids=fund_ids)
            tri_funds      = logic.get_holding_tri(df, flows_df, fund_ids)

            for col, holding_id, name in zip(st.columns(len(fund_ids)), fund_ids, funds_df['asset_name']):
                with col:
                    st.metric(
                        label=f"Performance {name}",
                        value=f"{perf_funds_max[holding_id]['euro']:,.0f} €".replace(",", " "),
                        delta=f"{perf_funds_max[holding_id]['pct']:.0f} %"
                    )
                    st.metric(label="Performance Annualisée", value=f"{tri_funds[holding_id]:.1f} %")

        st.divider()

        # JOURNAL DE BORD — sur la période sélectionnée
        st.markdown(f"<h4 style='text-align: center; margin-top: -20px; margin-bottom: 15px;'>📅 Journal de bord : {period}</h4>", unsafe_allow_html=True)

        portfolio_name_map = {selected_id: selected_view}
        perf_portfolio     = logic.get_portfolio_period_perf(history_df, period_df, period, start_date, portfolio_name_map)

        if has_detail:
            # Carte du portefeuille, puis une par fonds
            perf_funds = logic.get_holding_period_perf(history_df, period_df, period, start_date, fund_ids)
            ptf_col, *fund_cols = st.columns(1 + len(fund_ids))

            with ptf_col:
                st.metric(
                    label=f"Performance {selected_view}",
                    value=f"{perf_portfolio[selected_view]['euro']:,.0f} €".replace(",", " "),
                    delta=f"{perf_portfolio[selected_view]['pct']:.0f} %"
                )
            for col, holding_id, name in zip(fund_cols, fund_ids, funds_df['asset_name']):
                with col:
                    st.metric(
                        label=f"Performance {name}",
                        value=f"{perf_funds[holding_id]['euro']:,.0f} €".replace(",", " "),
                        delta=f"{perf_funds[holding_id]['pct']:.0f} %"
                    )
        else:
            invested = logic.get_period_invested(history_df, period_df, period, start_date, fund_ids)
            col4, col5, col6, col7 = st.columns(4)

            with col4:
                st.metric(
                    label="Performance",
                    value=f"{perf_portfolio[selected_view]['euro']:,.0f} €".replace(",", " "),
                    delta=f"{perf_portfolio[selected_view]['pct']:.0f} %"
                )
            with col5:
                st.metric(label="Injecté", value=f"{invested:,.0f} €".replace(",", " "), help="Somme des dépots sur la periode")
            with col6:
                st.metric(label="Haut", value=f"{quote_df.iloc[0]['max']:,.2f} €".replace(",", " "), help="Cours le plus haut sur la periode")
            with col7:
                st.metric(label="Bas", value=f"{quote_df.iloc[0]['min']:,.2f} €".replace(",", " "), help="Cours le plus bas sur la periode")

        # GRAPHIQUES — (réactif au slider)
        ptf_contributions = contributions_df.query("portfolio_id == @selected_id")
        ptf_contributions = ptf_contributions.groupby('month_end', as_index=False)['net_contribution'].sum()

        table_df, table_buffer_df                = logic.get_monthly_table(history_df, ptf_contributions, period, portfolio_name_map, group_col="portfolio_id")
        contributions_chart_df, capital_chart_df = logic.get_chart_data(table_buffer_df, ptf_contributions, period)

        if period not in ("1 Mois", "15 Jours", "Début Mois"):
            if not (has_detail and show_detail):
                fig_global = charts.make_global_chart(contributions_chart_df, capital_chart_df)
                st.plotly_chart(fig_global, width='stretch')
            else:
                # Un onglet par fonds
                for tab, holding_id, name in zip(st.tabs(funds_df['asset_name'].tolist()), fund_ids, funds_df['asset_name']):
                    # Au niveau d'un fonds, un transfert reçu compte comme un apport
                    fund_contributions = contributions_df.query("holding_id == @holding_id")
                    fund_contributions = fund_contributions[['month_end', 'net_contribution_with_transfers']]
                    fund_contributions = fund_contributions.rename(columns={'net_contribution_with_transfers': 'net_contribution'})

                    _, fund_buffer_df = logic.get_monthly_table(history_df, fund_contributions, period, {holding_id: name}, group_col="holding_id")
                    fund_chart_df     = fund_buffer_df[[name, 'Evo Patrimoine', 'Perf Marchés']].rename(columns={name: 'Total'})
                    fund_contrib_chart_df, fund_capital_chart_df = logic.get_chart_data(fund_chart_df, fund_contributions, period)

                    with tab:
                        fig_global = charts.make_global_chart(fund_contrib_chart_df, fund_capital_chart_df)
                        st.plotly_chart(fig_global, width='stretch')