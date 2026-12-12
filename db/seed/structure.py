# db/seed/structure.py

"""
Structure fixe de la base de démo : période, chemin du CSV, portefeuilles, actifs,
lignes de détention et comptes.
"""

from pathlib import Path

START_DATE = "2023-01-01"
END_DATE = "2026-11-30"
OUTPUT_PATH = Path(__file__).parent / "data" / "quotes.csv"

PORTFOLIOS = [
    {"portfolio_name": "PEA", "institution_name": "Banque Démo", "wrapper_type": "PEA"},
    {"portfolio_name": "CTO", "institution_name": "Courtier Démo", "wrapper_type": "CTO"},
    {"portfolio_name": "PEE", "institution_name": "Épargne Salariale Démo", "wrapper_type": "PEE"},
    {"portfolio_name": "Livrets", "institution_name": "Caisse Démo", "wrapper_type": "LIVRET"},
]

ASSETS = [
    {"asset_name": "ETF S&P 500", "ticker": "ESE.PA", "is_cash": False},
    {"asset_name": "ETF Gold", "ticker": "EGLN.L", "is_cash": False},
    {"asset_name": "Fonds PEE Actions", "ticker": None, "is_cash": False},
    {"asset_name": "Fonds PEE Obligations", "ticker": None, "is_cash": False},
    {"asset_name": "Cash PEA", "ticker": None, "is_cash": True},
    {"asset_name": "Cash CTO", "ticker": None, "is_cash": True},
    {"asset_name": "Livret A", "ticker": None, "is_cash": True},
    {"asset_name": "LEP", "ticker": None, "is_cash": True},
]

# (portfolio_name, asset_name) : une ligne de détention par couple (RG4)
HOLDINGS = [
    ("PEA", "ETF S&P 500"),
    ("PEA", "Cash PEA"),
    ("CTO", "ETF Gold"),
    ("CTO", "Cash CTO"),
    ("PEE", "Fonds PEE Actions"),
    ("PEE", "Fonds PEE Obligations"),
    ("Livrets", "Livret A"),
    ("Livrets", "LEP"),
]

USERS = [
    {"email": "admin@example.com", "role": "admin", "password": "demo-admin-2026"},
    {"email": "viewer@example.com", "role": "viewer", "password": "demo-viewer-2026"},
]