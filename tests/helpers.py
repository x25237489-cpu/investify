"""Synthetic companies with hand-checkable numbers (no network)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from investify.sources.yahoo import RawCompany

YEARS = pd.to_datetime(["2021-12-31", "2022-12-31", "2023-12-31", "2024-12-31", "2025-12-31"])


def statements(**overrides) -> pd.DataFrame:
    base = {
        "revenue": [1000, 1100, 1210, 1331, 1464.1],
        "gross_profit": [600, 660, 726, 798.6, 878.46],
        "ebit": [200, 220, 242, 266.2, 292.82],
        "operating_income": [200, 220, 242, 266.2, 292.82],
        "ebitda": [250, 275, 302.5, 332.75, 366.0],
        "net_income": [150, 165, 181.5, 199.65, 219.6],
        "interest_expense": [10, 10, 10, 10, 10],
        "total_assets": [2000, 2100, 2200, 2300, 2400],
        "current_assets": [800, 820, 840, 860, 900],
        "current_liabilities": [400, 400, 400, 400, 400],
        "total_liabilities": [900, 900, 900, 900, 900],
        "cash": [200, 200, 200, 200, 300],
        "current_debt": [50, 50, 50, 50, 50],
        "long_term_debt": [300, 300, 300, 300, 300],
        "total_debt": [350, 350, 350, 350, 350],
        "equity": [1100, 1200, 1300, 1400, 1500],
        "net_ppe": [600, 620, 640, 660, 700],
        "receivables": [100, 110, 121, 133, 146],
        "inventory": [100, 110, 121, 133, 146],
        "retained_earnings": [500, 600, 700, 800, 900],
        "operating_cash_flow": [220, 240, 260, 280, 300],
        "capex": [-50, -50, -50, -50, -60],
        "dividends_paid": [-50, -55, -60, -65, -70],
        "depreciation": [50, 55, 60, 66, 73],
        "shares": [100, 100, 100, 100, 100],
    }
    base.update(overrides)
    return pd.DataFrame(base, index=YEARS)


def raw(ticker="TEST.L", currency="GBp", fin_ccy="GBP", sector="Industrials", industry="Machinery",
        shares=100, price_pence=3000, **overrides) -> RawCompany:
    info = {"longName": f"{ticker} plc", "sector": sector, "industry": industry, "currency": currency,
            "financialCurrency": fin_ccy, "sharesOutstanding": shares, "marketCap": shares * price_pence / 100,
            "currentPrice": price_pence}
    return RawCompany(ticker, info, statements(**overrides))


def prices(start=2000.0, end=3000.0, n=760) -> pd.Series:
    idx = pd.bdate_range(end="2025-12-31", periods=n)
    return pd.Series(np.linspace(start, end, n), index=idx)
