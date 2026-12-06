# db/seed/checks.py

"""Contrôles de cohérence des mouvements générés (fonctions pures)."""

from collections import defaultdict

from core.constants import MovementType

TOLERANCE = 1e-6  # les montants sont des float : on tolère des écarts d'arrondi


def check_balances(movements: list[dict]) -> list[str]:
    """Aucun solde (cash ou parts) ne doit passer sous zéro, à aucune date."""
    errors = []
    balances = defaultdict(float)
    # Tri stable : à date égale, l'ordre de génération est conservé (apport avant achat)
    for m in sorted(movements, key=lambda m: m["movement_date"]):
        key = (m["portfolio_name"], m["asset_name"])
        balances[key] += m["quantity"]
        if balances[key] < -TOLERANCE:
            errors.append(f"Solde négatif {key} au {m['movement_date']} : {balances[key]:.6f}")

    return errors


def check_mirrors(movements: list[dict]) -> list[str]:
    """Chaque ACHAT a son RETRAIT_MIROIR (même portefeuille, même date, montant opposé)."""
    errors = []

    # 1. Ranger les miroirs dans un dict : clé = (portfolio_name, movement_date)
    mirrors = {}
    for m in movements:
        if m["movement_type"] == MovementType.RETRAIT_MIROIR:
            mirrors[(m["portfolio_name"], m["movement_date"])] = m

    # 2. Pour chaque ACHAT : retirer son miroir du dict (pop), puis comparer les montants
    for m in movements:
        if m["movement_type"] != MovementType.ACHAT:
            continue
        key = (m["portfolio_name"], m["movement_date"])
        mirror = mirrors.pop(key, None)
        if mirror is None:
            errors.append(f"ACHAT sans miroir : {key}")
            continue
        expected = -(m["quantity"] * m["unit_price"])
        if abs(mirror["quantity"] - expected) > TOLERANCE:
            errors.append(f"Miroir incorrect {key} : {mirror['quantity']} au lieu de {expected}")

    return errors


def run_checks(movements: list[dict]) -> None:
    """Lance tous les contrôles et lève une erreur listant toutes les violations."""
    errors = check_balances(movements) + check_mirrors(movements)
    if errors:
        raise ValueError(f"{len(errors)} règle(s) violée(s) :\n" + "\n".join(errors))