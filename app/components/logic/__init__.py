# app/components/logic/__init__.py

"""
Logique métier de l'application Personal Finance Tracker.

Modules :
- overview : patrimoine, poids, performance des marchés, capital net.
- performance : performances sur une période, capital injecté, TRI.
- journal : périodes du slider, tableau mensuel, données des graphiques.

Règles d'architecture :
- Fonctions pures uniquement : aucun code Streamlit, aucun accès à la base
  (ni engine, ni requête SQL). Les données arrivent déjà chargées en
  DataFrames, fournis par app/components/database.py.
- Les graphiques sont construits dans st_charts.py, pas ici.
"""

from .journal import (
    get_chart_data,
    get_monthly_contributions,
    get_monthly_table,
    get_months_count,
    get_period_df,
    get_start_date,
)
from .overview import (
    WRAPPER_GROUPS,
    get_account_totals,
    get_account_weights,
    get_donut_data,
    get_market_perf,
    get_net_capital,
    get_total_wealth,
)
from .performance import (
    HOLDING_TRI_TYPES,
    PORTFOLIO_TRI_TYPES,
    get_group_period_perf,
    get_holding_period_perf,
    get_holding_tri,
    get_period_invested,
    get_portfolio_period_perf,
    get_portfolio_tri,
)

__all__ = [
    "HOLDING_TRI_TYPES",
    "PORTFOLIO_TRI_TYPES",
    "WRAPPER_GROUPS",
    "get_account_totals",
    "get_account_weights",
    "get_chart_data",
    "get_donut_data",
    "get_group_period_perf",
    "get_holding_period_perf",
    "get_holding_tri",
    "get_market_perf",
    "get_monthly_table",
    "get_months_count",
    "get_monthly_contributions",
    "get_net_capital",
    "get_period_df",
    "get_period_invested",
    "get_portfolio_period_perf",
    "get_portfolio_tri",
    "get_start_date",
    "get_total_wealth",
]
