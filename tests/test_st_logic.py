# tests/test_st_logic.py

import pandas as pd
import pytest

from app.components import st_logic
from core.constants import MovementType


@pytest.fixture
def global_df():
    """Mini view_global_portefeuille : PEA en plus-value, CTO en moins-value,
    + un produit cash et un produit inactif."""
    return pd.DataFrame({
        "pdt_id":             [1, 2, 3, 4],
        "pdt_cash":           [False, False, True, False],
        "pdt_est_actif":      [True, True, True, False],
        "ptf_type_enveloppe": ["PEA", "CTO", "PEA", "PEA"],
        "capital_actuel":     [1100.0, 900.0, 500.0, 300.0],
        "profit_euro":        [100.0, -100.0, 0.0, 50.0],
    })


# ── get_net_capital ─────────────────────────────────────────────────────────────────────────────

def test_net_capital_taxes_gain(global_df):
    """Plus-value : l'impôt du PEA (18,6 %) est déduit du capital."""
    result = st_logic.get_net_capital(global_df, [1], {"PEA": 0.186, "CTO": 0.314})
    assert result[1] == pytest.approx(1100 - 100 * 0.186)


def test_net_capital_no_tax_on_loss(global_df):
    """Moins-value : aucun impôt, le capital net est le capital brut."""
    result = st_logic.get_net_capital(global_df, [2], {"PEA": 0.186, "CTO": 0.314})
    assert result[2] == pytest.approx(900.0)


@pytest.mark.parametrize("product_id", [3, 4], ids=["cash", "inactif"])
def test_net_capital_ignores_cash_and_inactive(global_df, product_id):
    """Un produit cash ou inactif est exclu du calcul : capital net = 0."""
    result = st_logic.get_net_capital(global_df, [product_id], {"PEA": 0.186})
    assert result[product_id] == 0.0


def test_net_capital_unknown_envelope_raises(global_df):
    """Une enveloppe absente de tax_rates lève une ValueError explicite."""
    with pytest.raises(ValueError, match="PEA"):
        st_logic.get_net_capital(global_df, [1], {"CTO": 0.314})


# ── get_portfolio_tri ─────────────────────────────────────────────────────────────────────────────

def test_portfolio_tri_simple_case(flows_df):
    """1000 € investis, 1100 € un an plus tard : TRI de 10 %."""
    df = pd.DataFrame({"ptf_id": [1], "capital_actuel": [1100.0]})
    result = st_logic.get_portfolio_tri(df, flows_df, [1], today=pd.Timestamp("2026-01-01"))
    assert result == pytest.approx(10.0, abs=0.01)


def test_portfolio_tri_ignores_transfert():
    """Un transfert entre deux produits du même portefeuille ne change pas le TRI :
    1000 € investis, 1130 € un an plus tard (800 + 330) : TRI de 13 %."""
    flows = pd.DataFrame({
        "ptf_id":             [1, 1, 1],
        "pdt_id":             [1, 1, 2],
        "mvt_type_mouvement": [MovementType.APPORT, MovementType.TRANSFERT, MovementType.TRANSFERT],
        "mvt_date":           [pd.Timestamp("2025-01-01"), pd.Timestamp("2025-07-01"), pd.Timestamp("2025-07-01")],
        "amount":             [-1000.0, 300.0, -300.0],
    })
    df = pd.DataFrame({"ptf_id": [1, 1], "capital_actuel": [800.0, 330.0]})

    result = st_logic.get_portfolio_tri(df, flows, [1], today=pd.Timestamp("2026-01-01"))

    assert result == pytest.approx(13.0, abs=0.01)


# ── get_product_tri ───────────────────────────────────────────────────────────────────────────────

def test_product_tri_simple_case(flows_df):
    """1000 € investis, 1100 € un an plus tard : TRI de 10 %."""
    df = pd.DataFrame({"pdt_id": [1], "capital_actuel": [1100.0]})
    result = st_logic.get_product_tri(df, flows_df, [1], today=pd.Timestamp("2026-01-01"))
    assert result[1] == pytest.approx(10.0, abs=0.01)


def test_product_tri_ignores_achat():
    """Un flux ACHAT n'entre pas dans le TRI : même résultat qu'avec l'apport seul."""
    flows = pd.DataFrame({
        "ptf_id":             [1, 1],
        "pdt_id":             [1, 1],
        "mvt_type_mouvement": [MovementType.APPORT, MovementType.ACHAT],
        "mvt_date":           [pd.Timestamp("2025-01-01"), pd.Timestamp("2025-07-01")],
        "amount":             [-1000.0, -500.0],
    })
    df = pd.DataFrame({"pdt_id": [1], "capital_actuel": [1100.0]})

    result = st_logic.get_product_tri(df, flows, [1], today=pd.Timestamp("2026-01-01"))

    assert result[1] == pytest.approx(10.0, abs=0.01)


def test_product_tri_includes_transfert():
    """Côté produit, un transfert entrant est un vrai flux :
    300 € reçus par transfert, 330 € un an plus tard : TRI de 10 %."""
    flows = pd.DataFrame({
        "ptf_id":             [1],
        "pdt_id":             [2],
        "mvt_type_mouvement": [MovementType.TRANSFERT],
        "mvt_date":           [pd.Timestamp("2025-01-01")],
        "amount":             [-300.0],
    })
    df = pd.DataFrame({"pdt_id": [2], "capital_actuel": [330.0]})

    result = st_logic.get_product_tri(df, flows, [2], today=pd.Timestamp("2026-01-01"))

    assert result[2] == pytest.approx(10.0, abs=0.01)


# ── get_total_wealth ─────────────────────────────────────────────────────────────────────────────

def test_total_wealth_includes_cash_and_inactive(global_df):
    """Le patrimoine total additionne tous les produits, cash et inactifs compris."""
    assert st_logic.get_total_wealth(global_df) == pytest.approx(2800.0)


# ── get_market_perf ──────────────────────────────────────────────────────────────────────────────

def test_market_perf_excludes_cash_and_counts_employer_match():
    """
    Le cash est exclu du calcul ; l'abondement entre dans la base :
    140 € de profit sur 1400 € investis (900 + 400 + 100 d'abondement) = 10 %.
    """
    df = pd.DataFrame({
        "pdt_cash":        [False, False, True],
        "profit_euro":     [100, 40, 999],
        "capital_investi": [900, 400, 5000],
        "abondement_recu": [0, 100, 0]
    })

    result = st_logic.get_market_perf(df)

    assert result["euro"] == pytest.approx(140.0)
    assert result["pct"] == pytest.approx(10.0)


def test_market_perf_zero_invested_gives_zero_pct():
    """Sans capital investi, le pourcentage est 0 (pas de division par zéro), le profit en € est conservé."""
    df = pd.DataFrame({
        "pdt_cash":        [False],
        "profit_euro":     [50],
        "capital_investi": [0],
        "abondement_recu": [0]
    })

    result = st_logic.get_market_perf(df)

    assert result["euro"] == pytest.approx(50)
    assert result["pct"] == 0


# ── get_account_totals ───────────────────────────────────────────────────────────────────────────

def test_account_totals_sums_each_envelope():
    """Chaque enveloppe additionne le capital de ses portefeuilles : ETF = PEA + CTO, PEE = STEF + CiC."""
    df = pd.DataFrame({
        "ptf_id":         [1, 2, 3, 4, 6],
        "pdt_est_actif":  [True, True, True, True, True],
        "capital_actuel": [500.0, 100.0, 300.0, 50.0, 200.0],
    })

    result = st_logic.get_account_totals(df)

    assert result["etf"] == pytest.approx(600.0)
    assert result["pee"] == pytest.approx(350.0)
    assert result["savings"] == pytest.approx(200.0)


def test_account_totals_ignores_inactive_products():
    """Un produit inactif n'entre pas dans le total de son enveloppe, comme pour les poids."""
    df = pd.DataFrame({
        "ptf_id":         [1, 1],
        "pdt_est_actif":  [True, False],
        "capital_actuel": [500.0, 500.0],
    })

    result = st_logic.get_account_totals(df)

    assert result["etf"] == pytest.approx(500.0)


# ── get_account_weights ──────────────────────────────────────────────────────────────────────────

def test_account_weights_nominal_split():
    """Chaque catégorie pèse sa part du patrimoine : 500 / 300 / 200 sur 1000 = 50 / 30 / 20 %."""
    df = pd.DataFrame({
        "ptf_id":         [1, 3, 6],
        "pdt_est_actif":  [True, True, True],
        "capital_actuel": [500.0, 300.0, 200.0],
    })

    result = st_logic.get_account_weights(df)

    assert result["etf"] == pytest.approx(50.0)
    assert result["pee"] == pytest.approx(30.0)
    assert result["savings"] == pytest.approx(20.0)


def test_account_weights_ignores_inactive_products():
    """Un produit inactif n'entre ni dans le poids de son enveloppe ni dans le total :
    500 € actifs sur 500 € de patrimoine actif = 100 %."""
    df = pd.DataFrame({
        "ptf_id":         [1, 1],
        "pdt_est_actif":  [True, False],
        "capital_actuel": [500.0, 500.0],
    })

    result = st_logic.get_account_weights(df)

    assert result["etf"] == pytest.approx(100.0)


def test_account_weights_empty_wealth_gives_zero():
    """Patrimoine vide : les trois poids valent 0, sans division par zéro."""
    df = pd.DataFrame({
        "ptf_id":         [1, 3, 6],
        "pdt_est_actif":  [True, True, True],
        "capital_actuel": [0, 0, 0],
    })

    result = st_logic.get_account_weights(df)

    assert result["etf"] == 0
    assert result["pee"] == 0
    assert result["savings"] == 0


# ── get_start_date ───────────────────────────────────────────────────────────────────────────

def test_start_date_goes_back_n_months():
    """3 Mois depuis le 15 mars 2026 à 14h30 : début le 15 décembre 2025, à minuit."""
    result = st_logic.get_start_date("3 Mois", today=pd.Timestamp("2026-03-15 14:30"))
    assert result == pd.Timestamp("2025-12-15")


def test_start_date_beginning_of_month():
    """'Début Mois' en milieu de mois renvoie le 1er du mois, à minuit."""
    result = st_logic.get_start_date("Début Mois", today=pd.Timestamp("2026-03-15 14:30"))
    assert result == pd.Timestamp("2026-03-01")


def test_start_date_first_of_month_stays_same_day():
    """Le 1er du mois, 'Début Mois' renvoie ce même jour à minuit (pas le mois précédent)."""
    result = st_logic.get_start_date("Début Mois", today=pd.Timestamp("2026-03-01 14:30"))
    assert result == pd.Timestamp("2026-03-01")


def test_start_date_15_days_goes_back_15_days():
    """'15 Jours' recule de 15 jours (pas du début du mois), à minuit."""
    result = st_logic.get_start_date("15 Jours", today=pd.Timestamp("2026-04-10 14:30"))
    assert result == pd.Timestamp("2026-03-26")


# ── get_period_df ─────────────────────────────────────────────────────────────────────────────

def test_period_df_keeps_rows_from_start_date():
    """Seules les lignes dont 'jour' est >= start_date sont gardées (la date exacte incluse)."""
    history_df = pd.DataFrame({
        "jour": ["2026-03-01", "2026-03-05", "2026-03-10"],
        "capital_actuel": [100.0, 200.0, 300.0],
    })
    start_date = pd.Timestamp("2026-03-05")
    result = st_logic.get_period_df(history_df, start_date)

    assert len(result) == 2
    assert result["capital_actuel"].tolist() == [200.0, 300.0]