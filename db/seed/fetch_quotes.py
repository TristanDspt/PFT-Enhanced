# db/seed/fetch_quotes.py

"""Télécharge les cotations réelles (Yahoo Finance) et les fige dans data/quotes.csv."""

import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import yfinance as yf

from db.seed.structure import ASSETS

START_DATE = "2023-01-01"
END_DATE = "2026-11-30"
OUTPUT_PATH = Path(__file__).parent / "data" / "quotes.csv"

RNG_SEED = 42
# (VL de départ, dérive quotidienne, volatilité quotidienne)
FUND_PARAMS = {
    "Fonds PEE Actions": (100.0, 0.0004, 0.009),
    "Fonds PEE Obligations": (100.0, 0.0001, 0.002),
}



def fetch_asset_quotes(asset_name: str, ticker: str) -> pd.DataFrame:
    """Retourne les cotations d'un actif : colonnes asset_name, quote_date, price."""
    # Le paramètre end de yfinance est exclu : on ajoute un jour pour inclure END_DATE
    end_exclusive = (date.fromisoformat(END_DATE) + timedelta(days=1)).isoformat()
    raw = yf.download(ticker, start=START_DATE, end=end_exclusive, multi_level_index=False)
    if raw.empty:
        raise ValueError(f"Aucune cotation reçue pour {ticker}")

    df = raw["Close"].reset_index()
    df.columns = ["quote_date", "price"]
    df["quote_date"] = pd.to_datetime(df["quote_date"]).dt.date
    df["price"] = df["price"].round(6)  # NUMERIC(12,6) en base
    df.insert(0, "asset_name", asset_name)

    return df.dropna()


def generate_fund_quotes(
    asset_name: str, start_price: float, drift: float, volatility: float, rng: random.Random
) -> pd.DataFrame:
    """Génère une VL fictive (marche aléatoire) sur les jours ouvrés de la période."""
    price = start_price
    rows = []
    for day in pd.bdate_range(START_DATE, END_DATE):
        price *= 1 + rng.gauss(drift, volatility)
        rows.append((asset_name, day.date(), round(price, 6)))
        
    return pd.DataFrame(rows, columns=["asset_name", "quote_date", "price"])


def main() -> None:
    frames = []
    for asset in ASSETS:
        if asset["ticker"] is None:
            continue
        df = fetch_asset_quotes(asset["asset_name"], asset["ticker"])
        print(f"{asset['ticker']} : {len(df)} cotations, du {df['quote_date'].min()} au {df['quote_date'].max()}")
        frames.append(df)

    rng = random.Random(RNG_SEED)
    for name, params in FUND_PARAMS.items():
        frames.append(generate_fund_quotes(name, *params, rng))

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    pd.concat(frames).to_csv(OUTPUT_PATH, index=False)


if __name__ == "__main__":
    main()