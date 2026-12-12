# db/seed/movements.py

"""
Génération des mouvements fictifs de la démo.

Fonctions pures : cotations et générateur aléatoire en entrée, liste de mouvements
(dicts) en sortie. Rien n'est lu ni écrit en base, sauf load_quotes qui lit le CSV.
"""

import random
from datetime import date
from pathlib import Path

import pandas as pd

from core.constants import MovementType


def load_quotes(path: Path) -> dict[str, dict[date, float]]:
    """
    Lit le CSV de cotations et le range par actif.

    Args:
        path (Path): chemin du CSV (colonnes asset_name, quote_date, price).

    Returns:
        dict: {asset_name: {date: prix}}
    """
    df = pd.read_csv(path)
    df["quote_date"] = pd.to_datetime(df["quote_date"]).dt.date

    return {name: dict(zip(g["quote_date"], g["price"])) for name, g in df.groupby("asset_name")}


def next_quote_date(prices: dict[date, float], target: date) -> date:
    """
    Retourne le premier jour coté à partir de target (inclus).

    Args:
        prices (dict): cotations d'UN seul actif, {date: prix} (chaque actif a son calendrier).
        target (date): date souhaitée.

    Returns:
        date: la première date de cotation >= target.

    Raises:
        ValueError: si aucune cotation n'existe à partir de target (fin de période dépassée).
    """
    return min(d for d in prices if d >= target)


def month_starts(start: date, end: date) -> list[date]:
    """
    Liste le premier jour de chaque mois entre start et end.

    Args:
        start (date): début de la période.
        end (date): fin de la période.

    Returns:
        list[date]: un élément par mois, au 1er du mois.
    """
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
    """
    Génère les mouvements d'un portefeuille de courtage (PEA, CTO).

    Chaque mois : un APPORT sur la poche cash, puis, au premier jour coté suivant, un ACHAT
    d'ETF en parts entières avec tout le cash disponible et son RETRAIT_MIROIR (RG7).
    Si le cash ne permet pas d'acheter une part, il est reporté au mois suivant.

    Args:
        portfolio_name (str): nom du portefeuille.
        etf_name (str): nom de l'ETF acheté.
        cash_name (str): nom de la poche cash du portefeuille.
        etf_prices (dict): cotations de l'ETF, {date: prix}.
        months (list[date]): un élément par mois à simuler (1er du mois).
        rng (random.Random): générateur aléatoire seedé.
        min_amount (int): apport mensuel minimum, en euros.
        max_amount (int): apport mensuel maximum, en euros.

    Returns:
        list[dict]: mouvements (APPORT, ACHAT, RETRAIT_MIROIR), dans l'ordre de génération.
    """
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
    """
    Génère les mouvements d'un PEE : versement et abondement employeur, en parts (RG8).

    À chaque date de months, sur chaque fonds : un APPORT et un ABONDEMENT égal à 50 % de
    l'apport. La quantité est le montant divisé par la VL du jour.

    Args:
        portfolio_name (str): nom du portefeuille.
        funds (dict): {nom du fonds: (apport minimum, apport maximum)}, en euros.
        quotes (dict): cotations par actif, {asset_name: {date: prix}}.
        months (list[date]): dates de versement (ex. une par an).
        rng (random.Random): générateur aléatoire seedé.

    Returns:
        list[dict]: mouvements (APPORT, ABONDEMENT), dans l'ordre de génération.
    """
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
    """
    Génère les mouvements des livrets : apport mensuel, retraits rares, intérêts annuels.

    Chaque mois : un APPORT (entre le 1er et le 14), et dans environ 10 % des cas un RETRAIT
    (entre le 15 et le 28) si le solde le permet. Chaque 31 décembre : un INTERET calculé
    sur le solde (approximation de démo : en réel, il est saisi à la main).

    Args:
        portfolio_name (str): nom du portefeuille.
        accounts (dict): {nom du livret: (apport minimum, apport maximum, taux annuel)}.
        months (list[date]): un élément par mois à simuler (1er du mois).
        rng (random.Random): générateur aléatoire seedé.

    Returns:
        list[dict]: mouvements (APPORT, RETRAIT, INTERET), dans l'ordre de génération.
    """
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