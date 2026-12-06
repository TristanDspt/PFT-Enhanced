# db/seed/movements.py

"""Génération des mouvements fictifs (fonctions pures : cotations en entrée, mouvements en sortie)."""

import random
from datetime import date
from pathlib import Path

import pandas as pd

from core.constants import MovementType


def load_quotes(path: Path) -> dict[str, dict[date, float]]:
    """Lit le CSV et retourne {asset_name: {date: prix}}."""
    df = pd.read_csv(path)
    df["quote_date"] = pd.to_datetime(df["quote_date"]).dt.date

    return {name: dict(zip(g["quote_date"], g["price"])) for name, g in df.groupby("asset_name")}


def next_quote_date(prices: dict[date, float], target: date) -> date:
    """Premier jour coté à partir de target (inclus)."""
    return min(d for d in prices if d >= target)


def month_starts(start: date, end: date) -> list[date]:
    """Premier jour de chaque mois entre start et end."""
    return [d.date() for d in pd.date_range(start, end, freq="MS")]


def generate_broker_movements(
    portfolio_name: str,
    etf_name: str,
    cash_name: str,
    etf_prices: dict[date, float],
    months: list[date],
    rng: random.Random,
    min_amount: int,
    max_amount: int,
) -> list[dict]:
    """Chaque mois : APPORT cash, puis ACHAT ETF (parts entières) + RETRAIT_MIROIR."""
    movements = []
    cash_balance = 0.0

    for month in months:
        deposit_date = month.replace(day=rng.randint(1, 28))
        amount = rng.randint(min_amount, max_amount)
        cash_balance += amount
        movements.append({
            "portfolio_name": portfolio_name, "asset_name": cash_name,
            "movement_date": deposit_date, "movement_type": MovementType.APPORT,
            "quantity": amount, "unit_price": 1, "fees": 0,
        })

        buy_date = next_quote_date(etf_prices, deposit_date)
        price = etf_prices[buy_date]
        parts = int(cash_balance // price)
        if parts == 0:
            continue  # pas assez de cash ce mois-ci, il reste pour le mois suivant

        cost = round(parts * price, 6)
        cash_balance = round(cash_balance - cost, 6)

        movements.append({
            "portfolio_name": portfolio_name, "asset_name": etf_name,
            "movement_date": buy_date, "movement_type": MovementType.ACHAT,
            "quantity": parts, "unit_price": price, "fees": 0,
        })
        movements.append({
            "portfolio_name": portfolio_name, "asset_name": cash_name,
            "movement_date": buy_date, "movement_type": MovementType.RETRAIT_MIROIR,
            "quantity": -cost, "unit_price": 1, "fees": 0,
        })

    return movements


def generate_pee_movements(
    portfolio_name: str,
    funds: dict[str, tuple[int, int]],
    quotes: dict[str, dict[date, float]],
    months: list[date],
    rng: random.Random,
) -> list[dict]:
    """Chaque mois, sur chaque fonds : APPORT + ABONDEMENT (50 % de l'apport), en parts."""
    movements = []
    for month in months:
        target = month.replace(day=rng.randint(1, 28))
        for fund_name, (min_amount, max_amount) in funds.items():
            prices = quotes[fund_name]
            movement_date = next_quote_date(prices, target)
            price = prices[movement_date]
            amount = rng.randint(min_amount, max_amount)
            for movement_type, share in ((MovementType.APPORT, 1.0), (MovementType.ABONDEMENT, 0.5)):
                movements.append({
                    "portfolio_name": portfolio_name, "asset_name": fund_name,
                    "movement_date": movement_date, "movement_type": movement_type,
                    "quantity": round(amount * share / price, 4), "unit_price": price, "fees": 0,
                })

    return movements


def generate_savings_movements(
    portfolio_name: str,
    accounts: dict[str, tuple[int, int, float]],
    months: list[date],
    rng: random.Random,
) -> list[dict]:
    """Par livret : APPORT mensuel, RETRAIT rare, INTERET chaque 31 décembre."""
    movements = []
    for account_name, (min_amount, max_amount, rate) in accounts.items():
        balance = 0.0
        for month in months:
            amount = rng.randint(min_amount, max_amount)
            balance += amount
            movements.append({
                "portfolio_name": portfolio_name, "asset_name": account_name,
                "movement_date": month.replace(day=rng.randint(1, 14)),
                "movement_type": MovementType.APPORT,
                "quantity": amount, "unit_price": 1, "fees": 0,
            })

            if rng.random() < 0.1:  # plus d'un retrait par an
                withdrawal = rng.randint(100, 500)
                if withdrawal <= balance:
                    balance -= withdrawal
                    movements.append({
                        "portfolio_name": portfolio_name, "asset_name": account_name,
                        "movement_date": month.replace(day=rng.randint(15, 28)),
                        "movement_type": MovementType.RETRAIT,
                        "quantity": -withdrawal, "unit_price": 1, "fees": 0,
                    })

            if month.month == 12:
                interest = round(balance * rate, 2)
                balance += interest
                movements.append({
                    "portfolio_name": portfolio_name, "asset_name": account_name,
                    "movement_date": date(month.year, 12, 31),
                    "movement_type": MovementType.INTERET,
                    "quantity": interest, "unit_price": 1, "fees": 0,
                })

    return movements