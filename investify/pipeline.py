"""End-to-end run for one market: universe -> download -> metrics -> lenses -> JSON for the site."""

from __future__ import annotations

import json
import logging
import math
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import universe as uni
from .lenses import LENSES, score_market
from .metrics import compute_metrics
from .sources.yahoo import YahooSource, major_unit

log = logging.getLogger(__name__)

# Metrics shown on each stock's page (raw numbers; the site formats them).
SHOWN_METRICS = [
    "price", "market_cap", "enterprise_value", "pe", "pe_3y_avg", "pb", "earnings_yield", "fcf_yield",
    "owner_earnings_yield", "dividend_yield", "dividend_cover", "roce", "roce_avg", "roe", "roe_avg",
    "return_on_capital_greenblatt", "gross_margin", "op_margin", "op_margin_stdev", "cash_conversion",
    "interest_cover", "net_debt_to_ebitda", "current_ratio", "revenue_cagr", "eps_cagr", "peg",
    "lynch_ratio", "share_count_change", "piotroski", "altman_z", "momentum_12_1", "momentum_6m",
    "drawdown_52w", "drawdown_3y", "volatility_1y", "above_200d", "years_of_data", "data_coverage",
    "trade_currency", "report_currency",
]


def clean(x):
    """Make values JSON-safe (NaN/inf -> None, numpy -> python)."""
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        return None if not math.isfinite(float(x)) else round(float(x), 6)
    return x


def run_uk(out_dir: Path, limit: int | None = None, cache_dir: Path | None = None,
           refresh_universe: bool = True) -> dict:
    started = datetime.now(timezone.utc)
    listings, universe_source = uni.uk_universe(refresh=refresh_universe)
    if limit:
        listings = listings[:limit]
    log.info("UK universe: %d listings (%s)", len(listings), universe_source)

    src = YahooSource(cache_dir=cache_dir)
    tickers = [l.ticker for l in listings]
    prices = src.price_history(tickers, period="3y")
    log.info("prices: %d tickers with data", int(prices.notna().any().sum()) if not prices.empty else 0)

    raws = {}
    for i, l in enumerate(listings, 1):
        raws[l.ticker] = src.company(l.ticker)
        if i % 25 == 0:
            log.info("fundamentals %d/%d", i, len(listings))

    ccys = set()
    for r in raws.values():
        ccys.add(major_unit(r.info.get("currency"))[0])
        if r.info.get("financialCurrency"):
            ccys.add(r.info["financialCurrency"].upper())
    fx = src.fx_rates(ccys, base="GBP")

    companies, failures = [], []
    for l in listings:
        raw = raws[l.ticker]
        if not raw.info and raw.statements.empty:
            failures.append({"ticker": l.ticker, "name": l.name, "reason": "; ".join(raw.errors) or "no data"})
            continue
        series = prices[l.ticker] if not prices.empty and l.ticker in prices.columns else None
        companies.append(compute_metrics(raw, series, fx, name=l.name, is_fund=l.is_fund))

    results = score_market(companies)
    by_listing = {l.ticker: l for l in listings}
    stocks = []
    for cm in companies:
        r = results[cm.ticker]
        flags = r.pop("_flags", [])
        l = by_listing[cm.ticker]
        stocks.append({
            "ticker": cm.ticker,
            "epic": l.epic,
            "name": cm.name or l.name,
            "index": l.index,
            "sector": cm.cls.sector or l.index_sector,
            "industry": cm.cls.industry,
            "is_fund": cm.cls.is_fund,
            "quote_currency": raws[cm.ticker].info.get("currency") or "GBp",
            "metrics": {k: cm.values.get(k) for k in SHOWN_METRICS},
            "history": cm.history,
            "price_history": cm.values.get("price_history", []),
            "lenses": {k: asdict(v) for k, v in r.items()},
            "flags": flags,
            "notes": cm.data_notes,
        })

    scored = sum(1 for s in stocks if s["lenses"]["balanced"]["score"] is not None)
    payload = {
        "generated_at": started.isoformat(timespec="seconds"),
        "market": {
            "code": "uk", "name": "United Kingdom", "index": "FTSE 350", "currency": "GBP",
            "universe_source": universe_source, "listings": len(listings), "downloaded": len(companies),
            "scored": scored, "failures": failures, "fx": fx,
        },
        "lenses": [asdict(x) for x in LENSES],
        "stocks": stocks,
    }
    payload = clean(payload)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "uk.json").write_text(json.dumps(payload, separators=(",", ":"), allow_nan=False))
    log.info("UK done: %d listings, %d downloaded, %d scored, %d failed", len(listings), len(companies),
             scored, len(failures))
    return payload


def health_ok(payload: dict) -> tuple[bool, str]:
    """Refuse to publish a bad run (e.g. Yahoo blocked us) over a good one."""
    m = payload["market"]
    if m["listings"] == 0:
        return False, "empty universe"
    ratio = m["scored"] / m["listings"]
    if ratio < 0.5:
        return False, f"only {m['scored']}/{m['listings']} stocks scored"
    return True, f"{m['scored']}/{m['listings']} stocks scored"


def latest_prices_frame(payload: dict) -> pd.DataFrame:  # small helper for tests / CLI
    return pd.DataFrame([{"ticker": s["ticker"], "price": s["metrics"]["price"]} for s in payload["stocks"]])
