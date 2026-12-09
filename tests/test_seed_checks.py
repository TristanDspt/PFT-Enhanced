# tests/test_seed_check.py

from datetime import date

from core.constants import MovementType
from db.seed.checks import check_balances, check_mirrors


def _movement(asset: str, movement_type: str, day: date, quantity: float, unit_price: float) -> dict:
    """Construit un mouvement fictif pour le portefeuille PEA."""
    return {
        "portfolio_name": "PEA", "asset_name": asset, "movement_date": day,
        "movement_type": movement_type, "quantity": quantity, "unit_price": unit_price, "fees": 0,
    }


def _valid_movements() -> list[dict]:
    """Un apport de 300 €, un achat de 10 parts à 20 €, et son miroir de -200 €."""
    return [
        _movement("Cash PEA", MovementType.APPORT, date(2023, 1, 21), 300, 1),
        _movement("ETF S&P 500", MovementType.ACHAT, date(2023, 1, 23), 10, 20),
        _movement("Cash PEA", MovementType.RETRAIT_MIROIR, date(2023, 1, 23), -200, 1),
    ]


def test_valid_movements_have_no_errors():
    """Des mouvements cohérents (apport, achat, miroir) ne déclenchent aucune erreur."""
    assert check_balances(_valid_movements()) == []
    assert check_mirrors(_valid_movements()) == []


def test_missing_mirror_is_detected():
    """Un achat sans RETRAIT_MIROIR est signalé par check_mirrors."""
    movements = [m for m in _valid_movements() if m["movement_type"] != MovementType.RETRAIT_MIROIR]
    assert len(check_mirrors(movements)) == 1


def test_negative_balance_is_detected():
    """Un retrait supérieur au cash disponible est signalé par check_balances."""
    movements = _valid_movements()
    movements[2]["quantity"] = -400  # le miroir (3e élément de la liste) retire 400 € alors qu'il n'y en a que 300
    assert len(check_balances(movements)) == 1