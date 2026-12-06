"""Turn raw statements + prices into the measurements the investor lenses use.

Every formula here is referenced from docs/investor-playbook.md. Values are in the market's base
currency (GBP for the UK). Missing inputs give None, never a guess.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .sources.yahoo import NON_MONEY_FIELDS, RawCompany, major_unit

FINANCIAL_WORDS = ("bank", "insurance", "asset management", "capital markets", "credit services",
                   "financial", "mortgage", "brokers")


def div(a, b):
    """Safe division: None if either side is missing or b is zero."""
    try:
        if a is None or b is None or b == 0 or pd.isna(a) or pd.isna(b):
            return None
        out = float(a) / float(b)
        return out if math.isfinite(out) else None
    except (TypeError, ValueError):
        return None


def cagr(first, last, years):
    if first is None or last is None or years is None or years <= 0 or pd.isna(first) or pd.isna(last):
        return None
    if first <= 0 or last <= 0:
        return None
    return (last / first) ** (1 / years) - 1


def series_cagr(s: pd.Series | None):
    """Compound annual growth of a series.

    With 4+ years, growth runs from the average of the first two years to the average of the
    last two, so one unusually weak (or strong) year at either end cannot dominate the result.
    """
    if s is None:
        return None
    s = s.dropna()
    if len(s) < 2:
        return None
    if len(s) >= 4:
        start, end = s.iloc[:2].mean(), s.iloc[-2:].mean()
        mid_start = s.index[0] + (s.index[1] - s.index[0]) / 2
        mid_end = s.index[-2] + (s.index[-1] - s.index[-2]) / 2
        return cagr(float(start), float(end), (mid_end - mid_start).days / 365.25)
    span = (s.index[-1] - s.index[0]).days / 365.25
    return cagr(float(s.iloc[0]), float(s.iloc[-1]), span)


def _val(series: pd.Series | None, i: int = -1):
    if series is None or len(series) == 0 or (i < 0 and len(series) < -i) or (i >= 0 and len(series) <= i):
        return None
    v = series.iloc[i]
    return None if pd.isna(v) else float(v)


@dataclass
class Classification:
    sector: str = ""
    industry: str = ""
    is_financial: bool = False
    is_utility: bool = False
    is_real_estate: bool = False
    is_commodity_cyclical: bool = False
    is_fund: bool = False

    @classmethod
    def from_info(cls, sector: str | None, industry: str | None, is_fund: bool = False) -> "Classification":
        s, ind = (sector or ""), (industry or "")
        text = f"{s} {ind}".lower()
        return cls(
            sector=s,
            industry=ind,
            is_financial=s == "Financial Services" or any(w in text for w in FINANCIAL_WORDS),
            is_utility=s == "Utilities",
            is_real_estate=s == "Real Estate",
            is_commodity_cyclical=s in ("Energy", "Basic Materials"),
            is_fund=is_fund or "closed-end" in text,
        )


@dataclass
class CompanyMetrics:
    ticker: str
    name: str
    cls: Classification
    values: dict = field(default_factory=dict)  # metric name -> float | None
    history: dict = field(default_factory=dict)  # metric name -> {year: value}
    data_notes: list[str] = field(default_factory=list)


def compute_metrics(raw: RawCompany, prices: pd.Series | None, fx: dict[str, float],
                    name: str = "", is_fund: bool = False, base: str = "GBP") -> CompanyMetrics:
    info = raw.info or {}
    cls = Classification.from_info(info.get("sector"), info.get("industry"), is_fund)
    cm = CompanyMetrics(raw.ticker, info.get("longName") or info.get("shortName") or name, cls,
                        data_notes=list(raw.errors))
    v = cm.values

    # --- currency ------------------------------------------------------------------------------
    trade_ccy, divisor = major_unit(info.get("currency"))
    report_ccy = (info.get("financialCurrency") or trade_ccy).upper()
    trade_fx, report_fx = fx.get(trade_ccy), fx.get(report_ccy)
    if trade_fx is None or report_fx is None:
        cm.data_notes.append(f"no FX rate for {trade_ccy if trade_fx is None else report_ccy}->{base}")
        return cm
    if report_ccy != trade_ccy:
        cm.data_notes.append(f"accounts in {report_ccy}, shares trade in {trade_ccy}: converted to {base}")
    v["trade_currency"], v["report_currency"] = trade_ccy, report_ccy

    st = raw.statements.copy() if raw.statements is not None else pd.DataFrame()
    for c in st.columns:
        if c not in NON_MONEY_FIELDS:
            st[c] = st[c] * report_fx
    years = len(st)
    v["years_of_data"] = years
    # Net income already excludes Yahoo's "unusual items". Large non-operating gains/losses (e.g. a
    # legal settlement) are also removed, after tax, so earnings reflect the ongoing business.
    if {"net_income", "ebit", "other_non_operating"}.issubset(st.columns):
        other = st["other_non_operating"].fillna(0)
        big = other.abs() > 0.25 * st["ebit"].abs()
        if big.any():
            tax = st["tax_rate"].fillna(0.25).clip(0, 0.5) if "tax_rate" in st.columns else 0.25
            st["net_income"] = st["net_income"] - (other * (1 - tax)).where(big, 0)
            if big.iloc[-1]:
                cm.data_notes.append(f"large non-operating item ({other.iloc[-1] / 1e6:+,.0f}m {base}) "
                                     "excluded from latest earnings")

    def col(name: str) -> pd.Series | None:
        return st[name] if name in st.columns and st[name].notna().any() else None

    def last(name: str):
        s = col(name)
        return _val(s.dropna()) if s is not None else None

    # --- price & size --------------------------------------------------------------------------
    px = prices.dropna() / divisor * trade_fx if prices is not None and prices.notna().any() else None
    if px is None or px.empty:
        raw_price = info.get("currentPrice") or info.get("regularMarketPrice")
        price = raw_price / divisor * trade_fx if raw_price else None
    else:
        price = float(px.iloc[-1])
    shares = info.get("sharesOutstanding") or last("shares")
    v["price"] = price
    v["market_cap"] = price * shares if price and shares else None
    if v["market_cap"] and info.get("marketCap"):
        yahoo_cap = info["marketCap"] * trade_fx  # Yahoo reports cap in the major unit
        gap = abs(v["market_cap"] / yahoo_cap - 1)
        if gap > 0.10:
            cm.data_notes.append(f"market cap differs from Yahoo's figure by {gap:.0%}")
    if st.empty:
        cm.data_notes.append("no financial statements")
        _price_metrics(v, px)
        return cm

    # --- statement series ----------------------------------------------------------------------
    rev, ebit, ni = col("revenue"), col("ebit"), col("net_income")
    op = col("operating_income") if col("operating_income") is not None else ebit
    eq, ta, cl = col("equity"), col("total_assets"), col("current_liabilities")
    capex, ocf, dep = col("capex"), col("operating_cash_flow"), col("depreciation")
    fcf = col("free_cash_flow")
    if fcf is None and ocf is not None and capex is not None:
        fcf = ocf + capex  # Yahoo reports capex as a negative number

    def series_div(a, b):
        if a is None or b is None:
            return None
        out = a / b.replace(0, np.nan)
        return out.replace([np.inf, -np.inf], np.nan)

    capital_employed = (ta - cl) if ta is not None and cl is not None else None
    roce = series_div(ebit, capital_employed)
    roe = series_div(ni, eq)
    gross_margin = series_div(col("gross_profit"), rev)
    op_margin = series_div(op, rev)
    shares_series = col("shares")
    eps = series_div(ni, shares_series) if shares_series is not None else (ni / shares if ni is not None and shares else None)

    for key, s in {"roce": roce, "roe": roe, "gross_margin": gross_margin, "op_margin": op_margin,
                   "revenue": rev, "net_income": ni, "eps": eps, "free_cash_flow": fcf}.items():
        if s is not None:
            cm.history[key] = {str(d.year): (None if pd.isna(x) else round(float(x), 6)) for d, x in s.items()}

    def avg(s):
        return float(s.dropna().mean()) if s is not None and s.notna().any() else None

    v["roce"], v["roce_avg"] = _val(roce.dropna()) if roce is not None else None, avg(roce)
    v["roe"], v["roe_avg"] = _val(roe.dropna()) if roe is not None else None, avg(roe)
    v["roce_years_above_15"] = int((roce.dropna() >= 0.15).sum()) if roce is not None else None
    v["roe_years_above_15"] = int((roe.dropna() >= 0.15).sum()) if roe is not None else None
    v["gross_margin"] = _val(gross_margin.dropna()) if gross_margin is not None else None
    v["op_margin"] = _val(op_margin.dropna()) if op_margin is not None else None
    v["op_margin_stdev"] = float(op_margin.dropna().std()) if op_margin is not None and op_margin.notna().sum() >= 3 else None

    # --- balance sheet & valuation -------------------------------------------------------------
    cash, debt = last("cash") or 0.0, last("total_debt")
    if debt is None:
        debt = (last("current_debt") or 0.0) + (last("long_term_debt") or 0.0)
    minority = last("minority_interest") or 0.0
    ebit_l, ebitda_l, ni_l = last("ebit"), last("ebitda"), last("net_income")
    v["revenue_latest"], v["net_income_latest"], v["ebit_latest"] = last("revenue"), ni_l, ebit_l
    ev = v["market_cap"] + debt + minority - cash if v["market_cap"] else None
    v["enterprise_value"], v["net_debt"] = ev, debt - cash
    v["earnings_yield"] = div(ebit_l, ev) if ev and ev > 0 else None
    v["net_debt_to_ebitda"] = div(debt - cash, ebitda_l) if ebitda_l and ebitda_l > 0 else None

    ca_l, cl_l, cd_l = last("current_assets"), last("current_liabilities"), last("current_debt") or 0.0
    nwc = (ca_l - cash) - (cl_l - cd_l) if ca_l is not None and cl_l is not None else None
    net_ppe = last("net_ppe")
    if nwc is not None and net_ppe is not None:
        tangible_capital = max(nwc, 0.0) + net_ppe
        v["return_on_capital_greenblatt"] = div(ebit_l, tangible_capital) if tangible_capital > 0 else None
    v["current_ratio"] = div(ca_l, cl_l)
    v["net_current_assets"] = (ca_l - cl_l) if ca_l is not None and cl_l is not None else None
    v["long_term_debt"] = last("long_term_debt")
    v["ncav"] = (ca_l - (last("total_liabilities") or 0) - minority) if ca_l is not None else None

    interest = last("interest_expense")
    v["interest_cover"] = (div(ebit_l, abs(interest)) if interest else (100.0 if ebit_l and ebit_l > 0 else None))
    if v["interest_cover"] is not None:
        v["interest_cover"] = min(v["interest_cover"], 100.0)

    mcap = v["market_cap"]
    v["pe"] = div(mcap, ni_l) if ni_l and ni_l > 0 else None
    ni3 = ni.dropna().iloc[-3:].mean() if ni is not None and ni.notna().sum() >= 3 else None
    v["pe_3y_avg"] = div(mcap, ni3) if ni3 and ni3 > 0 else None
    ni5 = ni.dropna().mean() if ni is not None and ni.notna().sum() >= 4 else None
    v["pe_long_avg"] = div(mcap, ni5) if ni5 and ni5 > 0 else None
    eq_l = last("equity")
    v["pb"] = div(mcap, eq_l) if eq_l and eq_l > 0 else None
    v["fcf_yield"] = div(_val(fcf.dropna()) if fcf is not None else None, mcap)
    owner = None
    if ni_l is not None and dep is not None and capex is not None:
        owner = ni_l + (last("depreciation") or 0) + (last("capex") or 0)
    v["owner_earnings_yield"] = div(owner, mcap)
    fcf_l = _val(fcf.dropna()) if fcf is not None else None
    v["cash_conversion"] = div(fcf_l, ni_l) if ni_l and ni_l > 0 else None

    # --- growth & per-share --------------------------------------------------------------------
    v["revenue_cagr"] = series_cagr(rev)
    v["eps_cagr"] = series_cagr(eps)
    # Earnings can't outgrow sales for long (Lynch). If EPS growth beats revenue growth by more than
    # 15 points, it's usually recovery from a weak year: cap it for PEG / Lynch purposes.
    if v["eps_cagr"] is not None and v["revenue_cagr"] is not None and v["eps_cagr"] > v["revenue_cagr"] + 0.15:
        cm.data_notes.append(f"EPS growth {v['eps_cagr']:.0%}/yr far exceeds sales growth "
                             f"{v['revenue_cagr']:.0%}/yr: capped at {v['revenue_cagr'] + 0.10:.0%} for growth tests")
        v["eps_cagr"] = v["revenue_cagr"] + 0.10
    growth_pct = v["eps_cagr"] * 100 if v["eps_cagr"] is not None else None
    v["peg"] = div(v["pe"], growth_pct) if growth_pct and growth_pct > 0 else None
    divs = col("dividends_paid")
    div_l = abs(last("dividends_paid") or 0.0)
    v["dividend_yield"] = div(div_l, mcap) if mcap else None
    v["dividend_years"] = int((divs.fillna(0).abs() > 0).sum()) if divs is not None else 0
    v["dividend_cover"] = div(ni_l, div_l) if div_l else None
    gy = ((growth_pct or 0) + (v["dividend_yield"] or 0) * 100)
    v["lynch_ratio"] = div(gy, v["pe"]) if v["pe"] else None  # (growth% + yield%) / PE; >= 2 is excellent
    if shares_series is not None and shares_series.notna().sum() >= 2:
        s_ = shares_series.dropna()
        v["share_count_change"] = div(s_.iloc[-1], s_.iloc[0]) - 1 if s_.iloc[0] else None
    v["positive_earnings_years"] = int((ni.dropna() > 0).sum()) if ni is not None else 0
    v["earnings_years"] = int(ni.notna().sum()) if ni is not None else 0
    v["fcf_negative_last3"] = int((fcf.dropna().iloc[-3:] < 0).sum()) if fcf is not None else None

    # --- red-flag inputs -----------------------------------------------------------------------
    def yoy(s):
        s = s.dropna() if s is not None else None
        return div(s.iloc[-1] - s.iloc[-2], abs(s.iloc[-2])) if s is not None and len(s) >= 2 and s.iloc[-2] else None

    v["revenue_growth_1y"] = yoy(rev)
    v["receivables_growth_1y"] = yoy(col("receivables"))
    v["inventory_growth_1y"] = yoy(col("inventory"))
    if op_margin is not None and op_margin.notna().sum() >= 3:
        m = op_margin.dropna().iloc[-3:]
        v["op_margin_falling_2y"] = bool(m.iloc[2] < m.iloc[1] < m.iloc[0])
    dseries = col("total_debt")
    if dseries is not None and dseries.notna().sum() >= 2:
        d_ = dseries.dropna()
        v["debt_rising"] = bool(d_.iloc[-1] > d_.iloc[-2] * 1.05)

    v["piotroski"] = _piotroski(st, fcf)
    if not cls.is_financial and ta is not None:
        v["altman_z"] = _altman(st, mcap)

    _price_metrics(v, px)
    if cls.is_financial:
        # Bank/insurer cash flows include customer deposits and claims money: not "free cash".
        for k in ("fcf_yield", "owner_earnings_yield", "cash_conversion", "earnings_yield",
                  "return_on_capital_greenblatt", "roce", "roce_avg", "net_debt_to_ebitda"):
            v[k] = None
        v["fcf_negative_last3"] = None
    if cls.is_financial:  # banks/insurers have no meaningful EBIT, ROCE or EBITDA
        coverage_keys = ["roe", "pe", "pb", "eps_cagr", "dividend_yield", "momentum_12_1"]
    else:
        coverage_keys = ["roce", "earnings_yield", "pe", "op_margin", "net_debt_to_ebitda", "eps_cagr",
                         "momentum_12_1"]
    v["data_coverage"] = sum(v.get(k) is not None for k in coverage_keys) / len(coverage_keys)
    if years < 4:
        cm.data_notes.append(f"only {years} years of accounts available (Graham/Buffett ideally want 10)")
    return cm


def _price_metrics(v: dict, px: pd.Series | None) -> None:
    if px is None or len(px) < 30:
        return
    p = px.values
    n = len(p)
    if n > 252:
        v["momentum_12_1"] = p[-22] / p[-253] - 1
    if n > 126:
        v["momentum_6m"] = p[-1] / p[-127] - 1
    if n >= 200:
        v["above_200d"] = bool(p[-1] > p[-200:].mean())
    v["drawdown_52w"] = p[-1] / p[-min(n, 252):].max() - 1
    v["drawdown_3y"] = p[-1] / p.max() - 1
    v["volatility_1y"] = float(np.std(np.diff(np.log(p[-min(n, 252):]))) * np.sqrt(252))
    v["price_history"] = [round(float(x), 4) for x in px.iloc[-min(n, 260)::5].values]


def _piotroski(st: pd.DataFrame, fcf: pd.Series | None) -> int | None:
    need = {"net_income", "total_assets", "operating_cash_flow", "current_assets", "current_liabilities",
            "revenue"}
    if len(st) < 2 or not need.issubset(st.columns):
        return None
    a, b = st.iloc[-1], st.iloc[-2]

    def g(row, k, default=np.nan):
        x = row.get(k, default)
        return default if pd.isna(x) else x

    roa_a, roa_b = div(g(a, "net_income"), g(a, "total_assets")), div(g(b, "net_income"), g(b, "total_assets"))
    if roa_a is None or roa_b is None:
        return None
    lev_a = div(g(a, "long_term_debt", 0), g(a, "total_assets"))
    lev_b = div(g(b, "long_term_debt", 0), g(b, "total_assets"))
    cr_a = div(g(a, "current_assets"), g(a, "current_liabilities"))
    cr_b = div(g(b, "current_assets"), g(b, "current_liabilities"))
    gm_a, gm_b = div(g(a, "gross_profit"), g(a, "revenue")), div(g(b, "gross_profit"), g(b, "revenue"))
    at_a, at_b = div(g(a, "revenue"), g(a, "total_assets")), div(g(b, "revenue"), g(b, "total_assets"))
    tests = [
        roa_a > 0,
        g(a, "operating_cash_flow", 0) > 0,
        roa_a > roa_b,
        g(a, "operating_cash_flow", 0) > g(a, "net_income", 0),
        lev_a is not None and lev_b is not None and lev_a <= lev_b,
        cr_a is not None and cr_b is not None and cr_a > cr_b,
        not ("shares" in st.columns and g(a, "shares", 0) > g(b, "shares", 0) * 1.01),
        gm_a is not None and gm_b is not None and gm_a > gm_b,
        at_a is not None and at_b is not None and at_a > at_b,
    ]
    return int(sum(bool(t) for t in tests))


def _altman(st: pd.DataFrame, mcap: float | None) -> float | None:
    a = st.iloc[-1]
    ta = a.get("total_assets")
    tl = a.get("total_liabilities")
    if not ta or pd.isna(ta) or not mcap or not tl or pd.isna(tl):
        return None
    wc = (a.get("current_assets") or 0) - (a.get("current_liabilities") or 0)
    parts = [
        1.2 * wc / ta,
        1.4 * (a.get("retained_earnings") if not pd.isna(a.get("retained_earnings", np.nan)) else 0) / ta,
        3.3 * (a.get("ebit") if not pd.isna(a.get("ebit", np.nan)) else 0) / ta,
        0.6 * mcap / tl,
        1.0 * (a.get("revenue") if not pd.isna(a.get("revenue", np.nan)) else 0) / ta,
    ]
    return float(sum(parts))
