import pytest

from investify.metrics import cagr, compute_metrics, div
from investify.sources.yahoo import major_unit

from .helpers import prices, raw

FX = {"GBP": 1.0, "EUR": 0.85, "USD": 0.75}


def test_safe_division():
    assert div(1, 0) is None
    assert div(None, 2) is None
    assert div(6, 3) == 2


def test_cagr():
    assert cagr(100, 121, 2) == pytest.approx(0.10)
    assert cagr(-1, 10, 2) is None


def test_pence_are_converted_to_pounds():
    assert major_unit("GBp") == ("GBP", 100.0)
    m = compute_metrics(raw(), prices(), FX).values
    assert m["price"] == pytest.approx(30.0)  # 3000p -> £30
    assert m["market_cap"] == pytest.approx(3000.0)  # 100 shares x £30


def test_core_ratios_hand_checked():
    m = compute_metrics(raw(), prices(), FX).values
    # EV = 3000 cap + 350 debt - 300 cash = 3050
    assert m["enterprise_value"] == pytest.approx(3050)
    assert m["earnings_yield"] == pytest.approx(292.82 / 3050)
    # ROCE = EBIT / (total assets - current liabilities) = 292.82 / 2000
    assert m["roce"] == pytest.approx(292.82 / 2000)
    # Greenblatt: NWC = (900-300) - (400-50) = 250; capital = 250 + 700 = 950
    assert m["return_on_capital_greenblatt"] == pytest.approx(292.82 / 950)
    assert m["pe"] == pytest.approx(3000 / 219.6)
    assert m["pb"] == pytest.approx(3000 / 1500)
    assert m["revenue_cagr"] == pytest.approx(0.10, abs=0.002)
    assert m["interest_cover"] == pytest.approx(29.282)
    assert m["dividend_yield"] == pytest.approx(70 / 3000)
    assert m["gross_margin"] == pytest.approx(0.6)
    assert m["positive_earnings_years"] == 5


def test_accounts_in_other_currency_are_converted():
    # Same company but reporting in EUR: earnings in GBP shrink by 0.85, so P/E rises.
    gbp = compute_metrics(raw(), prices(), FX).values
    eur = compute_metrics(raw(fin_ccy="EUR"), prices(), FX)
    assert eur.values["pe"] == pytest.approx(gbp["pe"] / 0.85)
    assert any("converted" in n for n in eur.data_notes)


def test_momentum_and_drawdown():
    m = compute_metrics(raw(), prices(2000, 3000), FX).values
    assert m["momentum_12_1"] > 0
    assert m["drawdown_3y"] == pytest.approx(0.0)
    assert m["above_200d"] is True


def test_missing_fx_is_reported_not_guessed():
    cm = compute_metrics(raw(currency="JPY"), prices(), FX)
    assert "no FX rate" in cm.data_notes[-1]
    assert "pe" not in cm.values


def test_large_non_operating_gain_is_removed_from_earnings():
    clean = compute_metrics(raw(), prices(), FX).values
    # A +500 settlement lands in net income (after 20% tax = +400), not in operating profit.
    windfall = compute_metrics(raw(other_non_operating=[0, 0, 0, 0, 500], tax_rate=[0.2] * 5,
                                   net_income=[150, 165, 181.5, 199.65, 219.6 + 400]), prices(), FX)
    assert windfall.values["pe"] == pytest.approx(clean["pe"])
    assert windfall.values["earnings_yield"] == pytest.approx(clean["earnings_yield"])
    assert any("non-operating" in n for n in windfall.data_notes)


def test_piotroski_and_altman_present():
    m = compute_metrics(raw(), prices(), FX).values
    assert 0 <= m["piotroski"] <= 9
    assert m["altman_z"] > 1.81
