"""The investor lenses and the red-flag scanner, exactly as written in docs/investor-playbook.md.

Each lens scores every eligible stock 0-100 against the rest of the same market, and explains
itself: a list of pass/fail checks and the strongest reasons behind the score.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from math import exp

import numpy as np
import pandas as pd

from .metrics import CompanyMetrics

# How each metric is shown to a person.
PERCENT = {"roce", "roce_avg", "roe", "roe_avg", "gross_margin", "op_margin", "op_margin_stdev",
           "earnings_yield", "fcf_yield", "owner_earnings_yield", "dividend_yield", "revenue_cagr",
           "eps_cagr", "momentum_12_1", "momentum_6m", "drawdown_3y", "drawdown_52w",
           "return_on_capital_greenblatt", "cash_conversion", "share_count_change"}
LABELS = {
    "roce": "ROCE", "roce_avg": "average ROCE", "roe": "ROE", "roe_avg": "average ROE",
    "gross_margin": "gross margin", "op_margin": "operating margin", "op_margin_stdev": "margin volatility",
    "earnings_yield": "earnings yield (EBIT/EV)", "fcf_yield": "free-cash-flow yield",
    "owner_earnings_yield": "owner-earnings yield", "dividend_yield": "dividend yield",
    "revenue_cagr": "revenue growth/yr", "eps_cagr": "EPS growth/yr", "momentum_12_1": "12-month momentum",
    "momentum_6m": "6-month return", "drawdown_3y": "fall from 3-year high", "pe": "P/E",
    "pe_long_avg": "P/E on average earnings", "peg": "PEG", "lynch_ratio": "Lynch ratio",
    "net_debt_to_ebitda": "net debt/EBITDA", "interest_cover": "interest cover",
    "return_on_capital_greenblatt": "return on capital (Greenblatt)", "cash_conversion": "cash conversion",
    "share_count_change": "change in share count", "above_200d": "above 200-day average",
}


def fmt(metric: str, value) -> str:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "n/a"
    if isinstance(value, (bool, np.bool_)):
        return "yes" if value else "no"
    if metric in PERCENT:
        return f"{value * 100:.1f}%"
    if metric == "interest_cover":
        return "no debt cost" if value >= 100 else f"{value:.1f}x"
    if metric == "net_debt_to_ebitda" and value < 0:
        return "net cash"
    return f"{value:.2f}" if abs(value) < 100 else f"{value:,.0f}"


@dataclass
class LensResult:
    score: float | None = None  # 0-100
    rank: int | None = None
    eligible: bool = True
    why_not: str = ""
    reasons: list[str] = field(default_factory=list)
    checks: list[dict] = field(default_factory=list)
    tag: str = ""


@dataclass
class LensSpec:
    key: str
    name: str
    investor: str
    summary: str


LENSES = [
    LensSpec("balanced", "Balanced", "All ten", "A blend of every lens below."),
    LensSpec("buffett_munger", "Buffett–Munger", "Warren Buffett & Charlie Munger",
             "Wonderful businesses at fair prices: high, steady returns on capital, little debt, "
             "real cash earnings, and no red flags."),
    LensSpec("magic_formula", "Magic Formula", "Joel Greenblatt",
             "Greenblatt's published ranking: high return on capital plus high earnings yield."),
    LensSpec("smith_quality", "Smith Quality", "Terry Smith",
             "Fundsmith's tests: ROCE, gross margin, cash conversion, interest cover, at a sensible price."),
    LensSpec("graham_defensive", "Graham Defensive", "Benjamin Graham",
             "The seven tests for the defensive investor in The Intelligent Investor."),
    LensSpec("lynch_garp", "Lynch GARP", "Peter Lynch",
             "Growth at a reasonable price: (growth + yield) compared with P/E, by Lynch category."),
    LensSpec("templeton_contrarian", "Templeton Contrarian", "Sir John Templeton",
             "Good businesses at points of maximum pessimism."),
    LensSpec("momentum", "Momentum", "Jim Simons (systematic)",
             "Price trend signals: 12-month momentum, 6-month return, 200-day trend."),
]


def pct(s: pd.Series, higher_better: bool = True) -> pd.Series:
    """Percentile rank 0..1 among non-missing values."""
    s = pd.to_numeric(s, errors="coerce")
    r = s.rank(pct=True, ascending=higher_better)
    return r


def composite(df: pd.DataFrame, parts: dict[str, tuple[float, bool]], mask: pd.Series,
              min_weight: float = 0.6) -> tuple[pd.Series, pd.DataFrame]:
    """Weighted average of percentile ranks. Stocks missing > 40% of the weight are left unscored."""
    pcts = pd.DataFrame(index=df.index)
    for metric, (w, hb) in parts.items():
        col = df[metric] if metric in df.columns else pd.Series(np.nan, index=df.index)
        pcts[metric] = np.nan
        pcts.loc[mask, metric] = pct(col[mask].astype(float), hb)
    weights = pd.Series({m: w for m, (w, _) in parts.items()})
    present = pcts.notna().mul(weights, axis=1).sum(axis=1)
    total = pcts.fillna(0).mul(weights, axis=1).sum(axis=1)
    score = (total / present.replace(0, np.nan)) * 100
    score[(present / weights.sum()) < min_weight] = np.nan
    score[~mask] = np.nan
    return score, pcts


def top_reasons(row_pcts: pd.Series, row_vals: pd.Series, n: int = 3) -> list[str]:
    out = []
    for metric, p in row_pcts.dropna().sort_values(ascending=False).items():
        if p < 0.6 or len(out) >= n:
            break
        top = max(1, round((1 - p) * 100))
        out.append(f"{LABELS.get(metric, metric)} {fmt(metric, row_vals.get(metric))} (top {top}%)")
    return out


def check(label: str, passed, value: str = "") -> dict:
    return {"label": label, "pass": None if passed is None else bool(passed), "value": value}


# ------------------------------------------------------------------------------------------------
# Red flags (Munger: "invert, always invert")
# ------------------------------------------------------------------------------------------------
def red_flags(v: dict, is_financial: bool) -> list[dict]:
    flags = []

    def add(code, text, severity):
        flags.append({"code": code, "text": text, "severity": severity})

    nd = v.get("net_debt_to_ebitda")
    if not is_financial and nd is not None and nd > 3:
        add("high_debt", f"Net debt is {nd:.1f}x EBITDA (above 3x)", "high")
    if v.get("net_income_latest") is not None and v["net_income_latest"] <= 0:
        add("loss", "Lost money in the latest year", "high")
    z = v.get("altman_z")
    if z is not None and z < 1.81:
        add("distress", f"Altman Z-score {z:.2f} is in the distress zone (< 1.81)", "high")
    rg, recg, invg = v.get("revenue_growth_1y"), v.get("receivables_growth_1y"), v.get("inventory_growth_1y")
    if rg is not None and recg is not None and recg - rg > 0.15 and recg > 0.10:
        add("receivables", f"Receivables grew {recg:.0%} vs sales {rg:.0%}", "medium")
    if rg is not None and invg is not None and invg - rg > 0.15 and invg > 0.10:
        add("inventory", f"Inventory grew {invg:.0%} vs sales {rg:.0%} (Lynch warning)", "medium")
    sc = v.get("share_count_change")
    if sc is not None and sc > 0.10:
        add("dilution", f"Share count up {sc:.0%} over the period", "medium")
    if v.get("op_margin_falling_2y") and v.get("debt_rising"):
        add("margin_debt", "Margins falling two years running while debt rises", "medium")
    if (v.get("fcf_negative_last3") or 0) >= 2:
        add("cash_burn", "Negative free cash flow in 2 of the last 3 years", "medium")
    ic = v.get("interest_cover")
    if not is_financial and ic is not None and ic < 3:
        add("interest", f"Interest cover only {ic:.1f}x", "medium")
    return flags


# ------------------------------------------------------------------------------------------------
# Lynch categories
# ------------------------------------------------------------------------------------------------
def lynch_category(v: dict, cm: CompanyMetrics) -> str:
    ni_hist = cm.history.get("net_income", {})
    vals = [x for x in ni_hist.values() if x is not None]
    if len(vals) >= 2 and vals[-1] > 0 and min(vals[:-1]) < 0:
        return "Turnaround"
    if cm.cls.is_commodity_cyclical or (v.get("op_margin_stdev") or 0) > 0.08:
        return "Cyclical"
    if v.get("pb") is not None and v["pb"] < 1 and not cm.cls.is_financial:
        return "Asset play"
    g = v.get("eps_cagr")
    if g is None:
        return "Unclassified"
    if g >= 0.15:
        return "Fast grower"
    if g >= 0.05:
        return "Stalwart"
    return "Slow grower"


# ------------------------------------------------------------------------------------------------
# Scoring
# ------------------------------------------------------------------------------------------------
def score_market(companies: list[CompanyMetrics]) -> dict[str, dict[str, LensResult]]:
    """Return {ticker: {lens_key: LensResult}}."""
    df = pd.DataFrame({c.ticker: c.values for c in companies}).T
    tickers = list(df.index)
    by = {c.ticker: c for c in companies}
    fin = pd.Series({t: by[t].cls.is_financial for t in tickers})
    util = pd.Series({t: by[t].cls.is_utility for t in tickers})
    reit = pd.Series({t: by[t].cls.is_real_estate for t in tickers})
    cyc = pd.Series({t: by[t].cls.is_commodity_cyclical for t in tickers})
    fund = pd.Series({t: by[t].cls.is_fund for t in tickers})
    has_data = pd.Series({t: (by[t].values.get("data_coverage") or 0) >= 0.4 for t in tickers})
    for colname in ["above_200d"]:
        if colname in df.columns:
            df[colname] = df[colname].map(lambda x: np.nan if x is None else float(bool(x)))
    num = df.apply(pd.to_numeric, errors="coerce")
    needed = ["roe_avg", "roce_avg", "op_margin_stdev", "net_debt_to_ebitda", "owner_earnings_yield",
              "share_count_change", "ebit_latest", "enterprise_value", "return_on_capital_greenblatt",
              "earnings_yield", "cash_conversion", "gross_margin", "op_margin", "interest_cover", "fcf_yield",
              "revenue_latest", "pe_3y_avg", "pe", "lynch_ratio", "peg", "revenue_cagr", "drawdown_3y",
              "pe_long_avg", "momentum_12_1", "momentum_6m", "above_200d"]
    for c in needed:
        if c not in num.columns:
            num[c] = np.nan
    # Financials: ROCE/margins are not meaningful, so their quality uses ROE.
    num["quality_core"] = np.where(fin, num.get("roe_avg"), num.get("roce_avg"))

    res: dict[str, dict[str, LensResult]] = {t: {} for t in tickers}
    flags = {t: red_flags(by[t].values, by[t].cls.is_financial) for t in tickers}

    def store(key: str, score: pd.Series, pcts: pd.DataFrame | None, mask: pd.Series, why_not: str,
              extra=None):
        ranks = score.rank(ascending=False, method="min")
        for t in tickers:
            r = LensResult()
            if not mask[t]:
                r.eligible, r.why_not = False, why_not
            elif pd.isna(score[t]):
                r.eligible, r.why_not = False, "not enough data to score"
            else:
                r.score = round(float(score[t]), 1)
                r.rank = int(ranks[t])
                if pcts is not None:
                    r.reasons = top_reasons(pcts.loc[t], by[t].values)
            if extra and mask[t]:
                extra(t, r)
            res[t][key] = r

    base_mask = ~fund & has_data

    # --- Buffett-Munger --------------------------------------------------------------------------
    # Banks/insurers have no owner earnings: value them on earnings yield (1 / P/E) instead.
    num["owner_earnings_yield"] = num["owner_earnings_yield"].fillna(1 / num["pe"].where(num["pe"] > 0))
    parts = {"quality_core": (25, True), "roe_avg": (15, True), "op_margin_stdev": (15, False),
             "net_debt_to_ebitda": (15, False), "owner_earnings_yield": (20, True),
             "share_count_change": (10, False)}
    s, p = composite(num, parts, base_mask, min_weight=0.55)
    penalty = pd.Series({t: sum(12 if f["severity"] == "high" else 5 for f in flags[t]) for t in tickers})
    s = (s - penalty).clip(lower=0)

    def bm_checks(t, r):
        v = by[t].values
        yrs = v.get("years_of_data") or 0
        q_key = "roe_years_above_15" if by[t].cls.is_financial else "roce_years_above_15"
        q_years = v.get(q_key)
        r.checks = [
            check(f"{'ROE' if by[t].cls.is_financial else 'ROCE'} >= 15% in most years",
                  None if q_years is None or not yrs else q_years >= max(1, round(yrs * 0.7)),
                  f"{q_years}/{yrs} years" if q_years is not None else "n/a"),
            check("Net debt <= 1.5x EBITDA (or net cash)",
                  None if by[t].cls.is_financial or v.get("net_debt_to_ebitda") is None
                  else v["net_debt_to_ebitda"] <= 1.5, fmt("net_debt_to_ebitda", v.get("net_debt_to_ebitda"))),
            check("Share count flat or falling", None if v.get("share_count_change") is None
                  else v["share_count_change"] <= 0.01, fmt("share_count_change", v.get("share_count_change"))),
            check("Owner-earnings yield >= market median",
                  None if v.get("owner_earnings_yield") is None
                  else v["owner_earnings_yield"] >= num["owner_earnings_yield"].median(),
                  fmt("owner_earnings_yield", v.get("owner_earnings_yield"))),
            check("No red flags", not flags[t], f"{len(flags[t])} flag(s)"),
        ]
    store("buffett_munger", s, p, base_mask, "investment fund (valued on assets, not earnings)", bm_checks)

    # --- Magic Formula ---------------------------------------------------------------------------
    mf_mask = base_mask & ~fin & ~util & (num.get("ebit_latest") > 0) & (num.get("enterprise_value") > 0)
    mf_mask = mf_mask.fillna(False) & num["return_on_capital_greenblatt"].notna() & num["earnings_yield"].notna()
    roc_rank = num.loc[mf_mask, "return_on_capital_greenblatt"].rank(ascending=False)
    ey_rank = num.loc[mf_mask, "earnings_yield"].rank(ascending=False)
    combined = (roc_rank + ey_rank).reindex(tickers)
    n = int(mf_mask.sum())
    mf_score = (1 - (combined.rank(method="min") - 1) / max(n - 1, 1)) * 100
    mf_p = pd.DataFrame({"return_on_capital_greenblatt": pct(num.loc[mf_mask, "return_on_capital_greenblatt"]),
                         "earnings_yield": pct(num.loc[mf_mask, "earnings_yield"])}).reindex(tickers)

    def mf_checks(t, r):
        v = by[t].values
        r.checks = [
            check("Return on capital rank", None if pd.isna(roc_rank.get(t, np.nan)) else True,
                  f"#{int(roc_rank[t])} of {n} ({fmt('return_on_capital_greenblatt', v.get('return_on_capital_greenblatt'))})"
                  if t in roc_rank else "n/a"),
            check("Earnings yield rank", None if pd.isna(ey_rank.get(t, np.nan)) else True,
                  f"#{int(ey_rank[t])} of {n} ({fmt('earnings_yield', v.get('earnings_yield'))})"
                  if t in ey_rank else "n/a"),
        ]
    why = "excluded by Greenblatt (financials, utilities, funds, or negative EBIT)"
    store("magic_formula", mf_score, mf_p, mf_mask, why, mf_checks)

    # --- Smith Quality ---------------------------------------------------------------------------
    sm_mask = base_mask & ~fin & ~util & ~reit & ~cyc
    num["cash_conversion_capped"] = num["cash_conversion"].clip(upper=1.5)
    parts = {"roce_avg": (30, True), "gross_margin": (20, True), "op_margin": (15, True),
             "cash_conversion_capped": (15, True), "interest_cover": (10, True), "fcf_yield": (10, True)}
    s, p = composite(num, parts, sm_mask)
    if p is not None:
        p = p.rename(columns={"cash_conversion_capped": "cash_conversion"})

    def sm_checks(t, r):
        v = by[t].values
        r.checks = [
            check("ROCE >= 20%", None if v.get("roce_avg") is None else v["roce_avg"] >= 0.20, fmt("roce", v.get("roce_avg"))),
            check("Gross margin >= 50%", None if v.get("gross_margin") is None else v["gross_margin"] >= 0.5,
                  fmt("gross_margin", v.get("gross_margin"))),
            check("Operating margin >= 20%", None if v.get("op_margin") is None else v["op_margin"] >= 0.2,
                  fmt("op_margin", v.get("op_margin"))),
            check("Cash conversion >= 90%", None if v.get("cash_conversion") is None else v["cash_conversion"] >= 0.9,
                  fmt("cash_conversion", v.get("cash_conversion"))),
            check("Interest cover >= 15x", None if v.get("interest_cover") is None else v["interest_cover"] >= 15,
                  fmt("interest_cover", v.get("interest_cover"))),
        ]
    store("smith_quality", s, p, sm_mask,
          "Smith avoids banks, utilities, property and commodity businesses", sm_checks)

    # --- Graham Defensive ------------------------------------------------------------------------
    rev_cut = num["revenue_latest"].quantile(0.30)
    med_ey = num["pe_3y_avg"]
    g_scores = pd.Series(np.nan, index=tickers)
    g_checks: dict[str, list] = {}
    for t in tickers:
        if not base_mask[t]:
            continue
        v, isfin = by[t].values, by[t].cls.is_financial
        yrs = v.get("earnings_years") or 0
        pe3, pb = v.get("pe_3y_avg"), v.get("pb")
        tests = [
            check("Adequate size (top 70% by revenue)", None if v.get("revenue_latest") is None
                  else v["revenue_latest"] >= rev_cut),
            check("Strong finances: current ratio >= 2 and LT debt <= net current assets",
                  None if isfin or v.get("current_ratio") is None
                  else v["current_ratio"] >= 2 and (v.get("long_term_debt") or 0) <= (v.get("net_current_assets") or 0),
                  fmt("current_ratio", v.get("current_ratio"))),
            check("Positive earnings every year", None if not yrs else v["positive_earnings_years"] == yrs,
                  f"{v.get('positive_earnings_years')}/{yrs} years"),
            check("Dividends paid every year", None if not v.get("years_of_data") else
                  v["dividend_years"] >= v["years_of_data"], f"{v.get('dividend_years')}/{v.get('years_of_data')} years"),
            check("EPS growth (Graham: +33% per decade ≈ 2.9%/yr)",
                  None if v.get("eps_cagr") is None else v["eps_cagr"] >= 0.029, fmt("eps_cagr", v.get("eps_cagr"))),
            check("P/E <= 15 on 3-year average earnings", None if pe3 is None else pe3 <= 15, fmt("pe", pe3)),
            check("P/B <= 1.5 or P/E x P/B <= 22.5",
                  None if pb is None or pe3 is None else (pb <= 1.5 or pe3 * pb <= 22.5),
                  f"P/B {fmt('pb', pb)}"),
        ]
        if isfin:  # Graham's balance-sheet test cannot be applied to banks/insurers: no free point
            tests[1] = check("Strong finances (not applicable to financials — counts as not passed)", False)
        scored = [c for c in tests if c["pass"] is not None]
        if len(scored) < 5:
            continue
        passed = sum(c["pass"] for c in scored)
        ncav = v.get("ncav")
        if ncav and v.get("market_cap") and v["market_cap"] < ncav * 2 / 3:
            tests.append(check("Net-net: price below 2/3 of net current assets (rare)", True))
        g_checks[t] = tests
        g_scores[t] = passed / len(scored) * 80
    value_p = pct(1 / med_ey.where(med_ey > 0))
    g_scores = g_scores + 20 * value_p.fillna(0)
    g_scores[g_scores.isna()] = np.nan

    def g_extra(t, r):
        r.checks = g_checks.get(t, [])
        if r.checks:
            n_pass = sum(1 for c in r.checks[:7] if c["pass"])
            n_sc = sum(1 for c in r.checks[:7] if c["pass"] is not None)
            r.reasons = [f"Passes {n_pass} of {n_sc} Graham tests"] + (
                ["Net-net bargain"] if len(r.checks) > 7 else [])
            r.tag = f"{n_pass}/{n_sc}"
    store("graham_defensive", g_scores, None, base_mask, "investment fund", g_extra)

    # --- Lynch GARP ------------------------------------------------------------------------------
    ly_mask = base_mask & num["pe"].notna()
    parts = {"lynch_ratio": (45, True), "peg": (20, False), "net_debt_to_ebitda": (15, False),
             "share_count_change": (10, False), "revenue_cagr": (10, True)}
    s, p = composite(num, parts, ly_mask)
    inv_flag = pd.Series({t: any(f["code"] == "inventory" for f in flags[t]) for t in tickers})
    s = s - inv_flag * 10
    # Lynch: a low P/E on a cyclical often marks peak earnings, so cyclicals are marked down.
    categories = {t: lynch_category(by[t].values, by[t]) for t in tickers}
    cyc_cat = pd.Series({t: categories[t] == "Cyclical" for t in tickers})
    s = s.where(~cyc_cat, s * 0.75)

    def ly_extra(t, r):
        v = by[t].values
        r.tag = categories[t]
        lr, peg = v.get("lynch_ratio"), v.get("peg")
        r.checks = [
            check(f"Lynch category: {r.tag}", None),
            *([check("Cyclical: low P/E may mean peak earnings (score marked down 25%)", False)]
              if r.tag == "Cyclical" else []),
            check("PEG < 1 (good), < 0.5 (excellent)", None if peg is None else peg < 1, fmt("peg", peg)),
            check("(Growth + yield) / P/E >= 2 (excellent)", None if lr is None else lr >= 2, fmt("lynch_ratio", lr)),
            check("Inventory not outgrowing sales", not inv_flag[t]),
        ]
    store("lynch_garp", s, p, ly_mask, "no positive earnings (P/E undefined)", ly_extra)

    # --- Templeton Contrarian --------------------------------------------------------------------
    parts = {"drawdown_3y": (30, False), "quality_core": (35, True), "pe_long_avg": (35, False)}
    s, p = composite(num, parts, base_mask)
    qpct = pct(num["quality_core"])

    def tp_extra(t, r):
        v = by[t].values
        dd = v.get("drawdown_3y")
        cand = dd is not None and dd <= -0.30 and (qpct.get(t, 0) or 0) >= 0.5
        r.tag = "Candidate" if cand else ""
        r.checks = [
            check("Down >= 30% from 3-year high", None if dd is None else dd <= -0.30, fmt("drawdown_3y", dd)),
            check("Quality above market median", None if pd.isna(qpct.get(t)) else qpct[t] >= 0.5),
            check("News sentiment at extreme pessimism", None, "added when the news engine goes live"),
        ]
    store("templeton_contrarian", s, p, base_mask, "investment fund", tp_extra)

    # --- Momentum --------------------------------------------------------------------------------
    mo_mask = ~fund & num["momentum_12_1"].notna()
    parts = {"momentum_12_1": (60, True), "momentum_6m": (25, True), "above_200d": (15, True)}
    s, p = composite(num, parts, mo_mask)

    def mo_extra(t, r):
        v = by[t].values
        r.checks = [check("Price above 200-day average", v.get("above_200d"))]
    store("momentum", s, p, mo_mask, "not enough price history", mo_extra)

    # --- Balanced --------------------------------------------------------------------------------
    weights = {"buffett_munger": 25, "magic_formula": 20, "smith_quality": 15, "lynch_garp": 15,
               "graham_defensive": 10, "momentum": 15}
    bal = pd.Series(np.nan, index=tickers)
    for t in tickers:
        got = [(res[t][k].score, w) for k, w in weights.items() if res[t][k].score is not None]
        if sum(w for _, w in got) >= 40:
            bal[t] = sum(sc * w for sc, w in got) / sum(w for _, w in got)

    def bal_extra(t, r):
        scored = sorted(((res[t][k].score, k) for k in weights if res[t][k].score is not None), reverse=True)
        names = {l.key: l.name for l in LENSES}
        if scored:
            r.reasons = ["Strongest: " + ", ".join(f"{names[k]} {sc:.0f}" for sc, k in scored[:2])]
        if flags[t]:
            r.reasons.append(f"{len(flags[t])} red flag(s) — see below")
    store("balanced", bal, None, base_mask, "investment fund (valued on assets, not earnings)", bal_extra)

    for t in tickers:
        res[t]["_flags"] = flags[t]  # type: ignore[assignment]
    return res


def apply_news_catalyst(payload: dict, news: dict, now: datetime | None = None) -> dict:
    """Refresh Balanced's 10% catalyst and Templeton's sentiment check without score drift.

    The nightly ranking creates a fresh base score. News runs retain that base score so each
    refresh recalculates from original fundamentals rather than compounding adjustments.
    """
    now = now or datetime.now(timezone.utc)
    stocks = payload.get("stocks", [])
    raw = {s["ticker"]: 0.0 for s in stocks}
    sentiment = {s["ticker"]: 0.0 for s in stocks}
    counts = {s["ticker"]: 0 for s in stocks}
    for event in news.get("events", []):
        try:
            age = max(0, (now - datetime.fromisoformat(event["published_at"])).total_seconds() / 86400)
        except (KeyError, ValueError):
            continue
        if age > 30:
            continue
        impact = event.get("direction", 0) * event.get("materiality", 0) * event.get("confidence", 0)
        for ticker in event.get("tickers", []):
            if ticker in raw:
                raw[ticker] += impact * exp(-age / 5)
                sentiment[ticker] += impact
                counts[ticker] += 1
    values = pd.Series(raw)
    # Neutral 50 when there are no events, avoiding a blanket penalty for quiet companies.
    ranks = values.rank(pct=True).mul(100) if values.nunique() > 1 else pd.Series(50.0, index=values.index)
    sentiment_values = pd.Series({t: sentiment[t] for t in raw if counts[t]})
    threshold = sentiment_values.quantile(.1) if len(sentiment_values) >= 10 else None
    for stock in stocks:
        ticker = stock["ticker"]
        stock["catalyst"] = round(raw[ticker], 3)
        balanced = stock["lenses"].get("balanced", {})
        if balanced.get("score") is not None:
            base = balanced.setdefault("base_score", balanced["score"])
            base_reasons = balanced.setdefault("base_reasons", list(balanced.get("reasons", [])))
            balanced["score"] = round(.9 * base + .1 * float(ranks[ticker]), 1)
            balanced["reasons"] = base_reasons + ([f"News catalyst {raw[ticker]:+.1f} (10% of Balanced)"]
                                                    if counts[ticker] else [])
        templeton = stock["lenses"].get("templeton_contrarian", {})
        for check in templeton.get("checks", []):
            if check.get("label") == "News sentiment at extreme pessimism":
                check["pass"] = None if threshold is None or not counts[ticker] else bool(sentiment[ticker] <= threshold)
                check["value"] = "not enough 30-day news" if threshold is None else f"30-day sentiment {sentiment[ticker]:+.1f}"
        checks = templeton.get("checks", [])
        if checks:
            templeton["tag"] = "Candidate" if all(c.get("pass") is True for c in checks) else ""
    ranked = [s for s in stocks if s["lenses"].get("balanced", {}).get("score") is not None]
    for rank, stock in enumerate(sorted(ranked, key=lambda s: -s["lenses"]["balanced"]["score"]), 1):
        stock["lenses"]["balanced"]["rank"] = rank
    return payload
