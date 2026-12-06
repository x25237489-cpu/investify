"""Intraday quotes for every stock we cover, refreshed every 15 minutes by GitHub Actions.

Yahoo quotes for London are ~15 minutes delayed; with the schedule, the site is typically
15-30 minutes behind the market. Output: a small quotes.json the dashboard polls.
"""

from __future__ import annotations

import json
import logging
import math
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .sources.yahoo import major_unit

log = logging.getLogger(__name__)


def _num(x):
    try:
        x = float(x)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def build_quotes(tickers: list[str], currencies: dict[str, str], out_file: Path,
                 fx: dict[str, float] | None = None) -> dict:
    """currencies: ticker -> Yahoo quote currency (e.g. 'GBp'); fx: GBP per unit, to show all in GBP."""
    fx = fx or {"GBP": 1.0}
    import yfinance as yf

    frames = []
    for i in range(0, len(tickers), 100):
        batch = tickers[i: i + 100]
        for attempt in range(3):
            try:
                df = yf.download(batch, period="5d", interval="5m", auto_adjust=False, progress=False,
                                 threads=True, group_by="column")
                frames.append(df)
                break
            except Exception as exc:
                log.warning("quote batch failed (%s), retry %d", exc, attempt + 1)
                time.sleep(10 * (attempt + 1))
    if not frames:
        raise RuntimeError("no quote data downloaded")
    data = pd.concat(frames, axis=1)

    quotes = {}
    for t in tickers:
        try:
            close = data["Close"][t].dropna()
        except KeyError:
            continue
        if close.empty:
            continue
        major, divisor = major_unit(currencies.get(t))
        if major not in fx:
            continue
        divisor = divisor / fx[major]  # price / divisor -> GBP
        idx = close.index.tz_convert("Europe/London") if close.index.tz is not None else close.index
        close.index = idx
        days = sorted(set(idx.date))
        today = days[-1]
        today_close = close[idx.date == today]
        prev = close[idx.date == days[-2]] if len(days) > 1 else None
        high = data["High"][t].dropna()
        low = data["Low"][t].dropna()
        vol = data["Volume"][t].dropna()
        high.index = high.index.tz_convert("Europe/London") if high.index.tz is not None else high.index
        low.index = low.index.tz_convert("Europe/London") if low.index.tz is not None else low.index
        vol.index = vol.index.tz_convert("Europe/London") if vol.index.tz is not None else vol.index
        last = _num(today_close.iloc[-1]) / divisor
        prev_close = _num(prev.iloc[-1]) / divisor if prev is not None and not prev.empty else None
        quotes[t] = {
            "price": round(last, 4),
            "prev_close": round(prev_close, 4) if prev_close else None,
            "change_pct": round(last / prev_close - 1, 5) if prev_close else None,
            "day_high": _num(high[high.index.date == today].max() / divisor),
            "day_low": _num(low[low.index.date == today].min() / divisor),
            "volume": _num(vol[vol.index.date == today].sum()),
            "as_of": today_close.index[-1].isoformat(),
            "day": str(today),
            "intraday": [round(float(x) / divisor, 4) for x in today_close.values],
        }
    payload = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "delay_note": "Prices ~15 min delayed at source; refreshed every 15 min in market hours.",
               "count": len(quotes), "quotes": quotes}
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(payload, separators=(",", ":"), allow_nan=False))
    log.info("quotes: %d of %d tickers", len(quotes), len(tickers))
    return payload


def quotes_from_rankings(rankings_file: Path, out_file: Path) -> dict:
    """Quote every stock in the published rankings file."""
    d = json.loads(rankings_file.read_text())
    tickers = [s["ticker"] for s in d["stocks"]]
    currencies = {s["ticker"]: s.get("quote_currency") or "GBp" for s in d["stocks"]}
    return build_quotes(tickers, currencies, out_file, fx=d["market"].get("fx"))
