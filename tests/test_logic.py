# tests/test_logic.py

import pandas as pd
import pytest

from app.components import logic
from core.constants import MovementType


@pytest.fixture
def global_df():
    """Mini view_portfolio_overview : PEA en plus-value, CTO en moins-value,
    + une ligne cash et une ligne inactive."""
    return pd.DataFrame({
        "holding_id":    [1, 2, 3, 4],
        "is_cash":       [False, False, True, False],
        "is_active":     [True, True, True, False],
        "wrapper_type":  ["PEA", "CTO", "PEA", "PEA"],
        "current_value": [1100.0, 900.0, 500.0, 300.0],
        "profit_eur":    [100.0, -100.0, 0.0, 50.0],
    })


# ── get_net_capital ─────────────────────────────────────────────────────────────────────────────

def test_net_capital_taxes_gain(global_df):
    """Plus-value : l'impôt du PEA (18,6 %) est déduit du capital."""
    result = logic.get_net_capital(global_df, [1], {"PEA": 0.186, "CTO": 0.314})
    assert result[1] == pytest.approx(1100 - 100 * 0.186)


def test_net_capital_no_tax_on_loss(global_df):
    """Moins-value : aucun impôt, le capital net est le capital brut."""
    result = logic.get_net_capital(global_df, [2], {"PEA": 0.186, "CTO": 0.314})
    assert result[2] == pytest.approx(900.0)


@pytest.mark.parametrize("holding_id", [3, 4], ids=["cash", "inactif"])
def test_net_capital_ignores_cash_and_inactive(global_df, holding_id):
    """Une ligne cash ou inactive est exclue du calcul : capital net = 0."""
    result = logic.get_net_capital(global_df, [holding_id], {"PEA": 0.186})
    assert result[holding_id] == 0.0


def test_net_capital_unknown_envelope_raises(global_df):
    """Une enveloppe absente de tax_rates lève une ValueError explicite."""
    with pytest.raises(ValueError, match="PEA"):
        logic.get_net_capital(global_df, [1], {"CTO": 0.314})


# ── get_portfolio_tri ─────────────────────────────────────────────────────────────────────────────

def test_portfolio_tri_simple_case(flows_df):
    """1000 € investis, 1100 € un an plus tard : TRI de 10 %."""
    df = pd.DataFrame({"portfolio_id": [1], "current_value": [1100.0]})
    result = logic.get_portfolio_tri(df, flows_df, [1], today=pd.Timestamp("2026-01-01"))
    assert result == pytest.approx(10.0, abs=0.01)


def test_portfolio_tri_ignores_transfert():
    """Un transfert entre deux lignes du même portefeuille ne change pas le TRI :
    1000 € investis, 1130 € un an plus tard (800 + 330) : TRI de 13 %."""
    flows = pd.DataFrame({
        "portfolio_id":             [1, 1, 1],
        "holding_id":             [1, 1, 2],
        "movement_type": [MovementType.APPORT, MovementType.TRANSFERT, MovementType.TRANSFERT],
        "movement_date":           [pd.Timestamp("2025-01-01"), pd.Timestamp("2025-07-01"), pd.Timestamp("2025-07-01")],
        "amount":             [-1000.0, 300.0, -300.0],
    })
    df = pd.DataFrame({"portfolio_id": [1, 1], "current_value": [800.0, 330.0]})

    result = logic.get_portfolio_tri(df, flows, [1], today=pd.Timestamp("2026-01-01"))

    assert result == pytest.approx(13.0, abs=0.01)


# ── get_holding_tri ───────────────────────────────────────────────────────────────────────────────

def test_holding_tri_simple_case(flows_df):
    """1000 € investis, 1100 € un an plus tard : TRI de 10 %."""
    df = pd.DataFrame({"holding_id": [1], "current_value": [1100.0]})
    result = logic.get_holding_tri(df, flows_df, [1], today=pd.Timestamp("2026-01-01"))
    assert result[1] == pytest.approx(10.0, abs=0.01)


def test_holding_tri_ignores_achat():
    """Un flux ACHAT n'entre pas dans le TRI : même résultat qu'avec l'apport seul."""
    flows = pd.DataFrame({
        "portfolio_id":             [1, 1],
        "holding_id":             [1, 1],
        "movement_type": [MovementType.APPORT, MovementType.ACHAT],
        "movement_date":           [pd.Timestamp("2025-01-01"), pd.Timestamp("2025-07-01")],
        "amount":             [-1000.0, -500.0],
    })
    df = pd.DataFrame({"holding_id": [1], "current_value": [1100.0]})

    result = logic.get_holding_tri(df, flows, [1], today=pd.Timestamp("2026-01-01"))

    assert result[1] == pytest.approx(10.0, abs=0.01)


def test_holding_tri_includes_transfert():
    """Côté ligne de détention, un transfert entrant est un vrai flux :
    300 € reçus par transfert, 330 € un an plus tard : TRI de 10 %."""
    flows = pd.DataFrame({
        "portfolio_id":             [1],
        "holding_id":             [2],
        "movement_type": [MovementType.TRANSFERT],
        "movement_date":           [pd.Timestamp("2025-01-01")],
        "amount":             [-300.0],
    })
    df = pd.DataFrame({"holding_id": [2], "current_value": [330.0]})

    result = logic.get_holding_tri(df, flows, [2], today=pd.Timestamp("2026-01-01"))

    assert result[2] == pytest.approx(10.0, abs=0.01)


# ── get_total_wealth ─────────────────────────────────────────────────────────────────────────────

def test_total_wealth_includes_cash_and_inactive(global_df):
    """Le patrimoine total additionne toutes les lignes, cash et inactives comprises."""
    assert logic.get_total_wealth(global_df) == pytest.approx(2800.0)


# ── get_market_perf ──────────────────────────────────────────────────────────────────────────────

def test_market_perf_excludes_cash_and_counts_employer_match():
    """
    Le cash est exclu du calcul ; l'abondement entre dans la base :
    140 € de profit sur 1400 € investis (900 + 400 + 100 d'abondement) = 10 %.
    """
    df = pd.DataFrame({
        "is_cash":          [False, False, True],
        "profit_eur":       [100, 40, 999],
        "invested_capital": [900, 400, 5000],
        "employer_match":   [0, 100, 0]
    })

    result = logic.get_market_perf(df)

    assert result["euro"] == pytest.approx(140.0)
    assert result["pct"] == pytest.approx(10.0)


def test_market_perf_zero_invested_gives_zero_pct():
    """Sans capital investi, le pourcentage est 0 (pas de division par zéro), le profit en € est conservé."""
    df = pd.DataFrame({
        "is_cash":          [False],
        "profit_eur":       [50],
        "invested_capital": [0],
        "employer_match":   [0]
    })

    result = logic.get_market_perf(df)

    assert result["euro"] == pytest.approx(50)
    assert result["pct"] == 0


# ── get_account_totals ───────────────────────────────────────────────────────────────────────────

def test_account_totals_sums_each_envelope():
    """Chaque enveloppe additionne le capital de ses portefeuilles : ETF = PEA + CTO, PEE = STEF + CiC."""
    df = pd.DataFrame({
        "wrapper_type":  ["PEA", "CTO", "PEE", "PEE", "LIVRET"],
        "is_active":     [True, True, True, True, True],
        "current_value": [500.0, 100.0, 300.0, 50.0, 200.0],
    })

    result = logic.get_account_totals(df)

    assert result["etf"] == pytest.approx(600.0)
    assert result["pee"] == pytest.approx(350.0)
    assert result["savings"] == pytest.approx(200.0)


def test_account_totals_ignores_inactive_products():
    """Une ligne inactive n'entre pas dans le total de son enveloppe, comme pour les poids."""
    df = pd.DataFrame({
        "wrapper_type":  ["PEA", "PEA"],
        "is_active":     [True, False],
        "current_value": [500.0, 500.0],
    })

    result = logic.get_account_totals(df)

    assert result["etf"] == pytest.approx(500.0)


# ── get_account_weights ──────────────────────────────────────────────────────────────────────────

def test_account_weights_nominal_split():
    """Chaque catégorie pèse sa part du patrimoine : 500 / 300 / 200 sur 1000 = 50 / 30 / 20 %."""
    df = pd.DataFrame({
        "wrapper_type":  ["PEA", "PEE", "LIVRET"],
        "is_active":     [True, True, True],
        "current_value": [500.0, 300.0, 200.0],
    })

    result = logic.get_account_weights(df)

    assert result["etf"] == pytest.approx(50.0)
    assert result["pee"] == pytest.approx(30.0)
    assert result["savings"] == pytest.approx(20.0)


def test_account_weights_ignores_inactive_products():
    """Une ligne inactive n'entre ni dans le poids de son enveloppe ni dans le total :
    500 € actifs sur 500 € de patrimoine actif = 100 %."""
    df = pd.DataFrame({
        "wrapper_type":  ["PEA", "PEA"],
        "is_active":     [True, False],
        "current_value": [500.0, 500.0],
    })

    result = logic.get_account_weights(df)

    assert result["etf"] == pytest.approx(100.0)


def test_account_weights_empty_wealth_gives_zero():
    """Patrimoine vide : les trois poids valent 0, sans division par zéro."""
    df = pd.DataFrame({
        "wrapper_type":  ["PEA", "PEE", "LIVRET"],
        "is_active":     [True, True, True],
        "current_value": [0, 0, 0],
    })

    result = logic.get_account_weights(df)

    assert result["etf"] == 0
    assert result["pee"] == 0
    assert result["savings"] == 0


# ── get_start_date ───────────────────────────────────────────────────────────────────────────

def test_start_date_goes_back_n_months():
    """3 Mois depuis le 15 mars 2026 à 14h30 : début le 15 décembre 2025, à minuit."""
    result = logic.get_start_date("3 Mois", today=pd.Timestamp("2026-03-15 14:30"))
    assert result == pd.Timestamp("2025-12-15")


def test_start_date_beginning_of_month():
    """'Début Mois' en milieu de mois renvoie le 1er du mois, à minuit."""
    result = logic.get_start_date("Début Mois", today=pd.Timestamp("2026-03-15 14:30"))
    assert result == pd.Timestamp("2026-03-01")


def test_start_date_first_of_month_stays_same_day():
    """Le 1er du mois, 'Début Mois' renvoie ce même jour à minuit (pas le mois précédent)."""
    result = logic.get_start_date("Début Mois", today=pd.Timestamp("2026-03-01 14:30"))
    assert result == pd.Timestamp("2026-03-01")


def test_start_date_15_days_goes_back_15_days():
    """'15 Jours' recule de 15 jours (pas du début du mois), à minuit."""
    result = logic.get_start_date("15 Jours", today=pd.Timestamp("2026-04-10 14:30"))
    assert result == pd.Timestamp("2026-03-26")


# ── get_period_df ─────────────────────────────────────────────────────────────────────────────

def test_period_df_keeps_rows_from_start_date():
    """Seules les lignes dont 'jour' est >= start_date sont gardées (la date exacte incluse)."""
    history_df = pd.DataFrame({
        "snapshot_date": ["2026-03-01", "2026-03-05", "2026-03-10"],
        "current_value": [100.0, 200.0, 300.0],
    })
    start_date = pd.Timestamp("2026-03-05")
    result = logic.get_period_df(history_df, start_date)

    assert len(result) == 2
    assert result["current_value"].tolist() == [200.0, 300.0]


# ── get_monthly_table ─────────────────────────────────────────────────────────────────────────

def test_monthly_table_injected_and_market_perf():
    """
    L'apport tombe sur le bon mois, et Evo Patrimoine = Injecté + Perf Marchés.
    """
    history_df = pd.DataFrame({
        "portfolio_id":     1,
        "snapshot_date":    pd.to_datetime(["2026-01-31", "2026-02-28", "2026-03-31"]),
        "current_value":    [1000.0, 1080.0, 1100.0],
        "invested_capital": [1000.0, 1050.0, 1050.0],
    })
    contributions_df = pd.DataFrame({"month_end": ["2026-02-28"], "net_contribution": [50.0]})

    table_df, _ = logic.get_monthly_table(history_df, contributions_df, "Max", {1: "ETF"})

    # Tri décroissant : mars puis février
    assert table_df["Injecté"].tolist() == [0.0, 50.0]
    assert table_df["Evo Patrimoine"].tolist() == pytest.approx(
        (table_df["Injecté"] + table_df["Perf Marchés"]).tolist()
    )


# ── get_holding_period_perf ─────────────────────────────────────────────────────────────────────

def test_holding_period_perf_uses_capital_with_transfers():
    """
    Perf calculée par ligne, avec une base qui inclut les transferts et l'abondement.
    """
    history_df = pd.DataFrame({
        "holding_id":                      [4, 4, 5, 5],
        "snapshot_date":                   pd.to_datetime(["2026-01-31", "2026-03-31"] * 2),
        "current_value":                   [1000.0, 1300.0, 500.0, 500.0],
        "profit_eur":                      [50.0, 150.0, 0.0, -20.0],
        "invested_capital":                [700.0, 900.0, 500.0, 520.0],
        "invested_capital_with_transfers": [950.0, 950.0, 500.0, 500.0],
        "employer_match":                  [0.0, 50.0, 0.0, 0.0],
    })

    result = logic.get_holding_period_perf(
        history_df, history_df, "3 Mois", pd.Timestamp("2026-01-31"), [4, 5, 6]
    )

    assert result[4] == pytest.approx({"euro": 100.0, "pct": 10.0})
    assert result[5] == pytest.approx({"euro": -20.0, "pct": -4.0})
    assert result[6] == {"euro": 0, "pct": 0}


# ── get_monthly_contributions ───────────────────────────────────────────────────────────────────

def test_monthly_contributions_sums_by_month_and_filters():
    """
    Un total par mois, trié, limité aux ids demandés ; la colonne choisie sort en net_contribution.
    """
    contributions_df = pd.DataFrame({
        "month_end":                       ["2026-02-28", "2026-01-31", "2026-01-31", "2026-01-31"],
        "holding_id":                      [1, 1, 2, 3],
        "portfolio_id":                    [1, 1, 1, 2],
        "net_contribution":                [10.0, 100.0, 50.0, 999.0],
        "net_contribution_with_transfers": [10.0, 120.0, 50.0, 999.0],
    })

    result = logic.get_monthly_contributions(contributions_df, [1])
    assert result["month_end"].tolist() == ["2026-01-31", "2026-02-28"]
    assert result["net_contribution"].tolist() == [150.0, 10.0]

    assert logic.get_monthly_contributions(contributions_df)["net_contribution"].tolist() == [1149.0, 10.0]

    result = logic.get_monthly_contributions(
        contributions_df, [1], id_col="holding_id", value_col="net_contribution_with_transfers"
    )
    assert result["net_contribution"].tolist() == [120.0, 10.0]


# ── get_donut_data ──────────────────────────────────────────────────────────────────────────────

def test_donut_data_sums_by_name_and_can_exclude_cash():
    """
    Seules les enveloppes demandées sont gardées, sommées par nom, avec ou sans le cash.
    """
    df = pd.DataFrame({
        "wrapper_type":  ["PEA", "CTO", "PEA", "PEE"],
        "asset_name":    ["ETF", "ETF", "Cash", "Fonds"],
        "is_cash":       [False, False, True, False],
        "current_value": [100.0, 50.0, 20.0, 999.0],
    })

    result = logic.get_donut_data(df, ["PEA", "CTO"], "asset_name", exclude_cash=True)
    assert result.to_dict("list") == {"asset_name": ["ETF"], "current_value": [150.0]}

    result = logic.get_donut_data(df, ["PEA", "CTO"], "asset_name")
    assert result.to_dict("list") == {"asset_name": ["Cash", "ETF"], "current_value": [20.0, 150.0]}
