import pytest

from investify.lenses import fmt, lynch_category, red_flags, score_market
from investify.metrics import compute_metrics

from .helpers import prices, raw

FX = {"GBP": 1.0}


def market():
    good = raw("GOOD.L", price_pence=2000)  # cheaper -> higher earnings yield
    pricey = raw("PRICEY.L", price_pence=9000)
    weak = raw("WEAK.L", ebit=[50, 40, 30, 20, 10], operating_income=[50, 40, 30, 20, 10],
               net_income=[30, 20, 10, 5, -5], price_pence=3000)
    bank = raw("BANK.L", sector="Financial Services", industry="Banks - Regional")
    fund = raw("FUND.L")
    out = [compute_metrics(r, prices(end=r.info["currentPrice"]), FX) for r in (good, pricey, weak, bank)]
    out.append(compute_metrics(fund, prices(), FX, is_fund=True))
    return {c.ticker: c for c in out}


def test_magic_formula_excludes_financials_and_funds_and_prefers_cheap():
    cos = market()
    res = score_market(list(cos.values()))
    mf = {t: res[t]["magic_formula"] for t in cos}
    assert not mf["BANK.L"].eligible and "Greenblatt" in mf["BANK.L"].why_not
    assert not mf["FUND.L"].eligible
    assert mf["GOOD.L"].score > mf["PRICEY.L"].score
    assert mf["GOOD.L"].rank == 1


def test_smith_excludes_banks():
    res = score_market(list(market().values()))
    assert not res["BANK.L"]["smith_quality"].eligible


def test_red_flags_catch_losses():
    cos = market()
    codes = {f["code"] for f in red_flags(cos["WEAK.L"].values, False)}
    assert "loss" in codes
    assert red_flags(cos["GOOD.L"].values, False) == []


def test_buffett_penalises_red_flags():
    res = score_market(list(market().values()))
    assert res["GOOD.L"]["buffett_munger"].score > res["WEAK.L"]["buffett_munger"].score


def test_graham_checks_listed():
    res = score_market(list(market().values()))
    g = res["GOOD.L"]["graham_defensive"]
    assert len(g.checks) >= 7
    assert g.tag.count("/") == 1


def test_every_scored_lens_has_score_in_range():
    res = score_market(list(market().values()))
    for t, lenses in res.items():
        for key, r in lenses.items():
            if key.startswith("_"):
                continue
            if r.score is not None:
                assert 0 <= r.score <= 100, (t, key, r.score)


def test_lynch_category_fast_grower():
    cm = compute_metrics(raw(net_income=[100, 120, 144, 173, 207]), prices(), FX)
    assert lynch_category(cm.values, cm) == "Fast grower"


@pytest.mark.parametrize("key,val,expected", [
    ("roce", 0.234, "23.4%"), ("net_debt_to_ebitda", -0.5, "net cash"), ("interest_cover", 150, "no debt cost"),
])
def test_fmt(key, val, expected):
    assert fmt(key, val) == expected
