"""Yahoo Finance (via yfinance): prices and annual financial statements. Free, no key.

Every money value is converted to one currency (GBP for the UK market) before any ratio is
computed. This matters: e.g. Unilever trades in pence (GBp) but reports in euros.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

log = logging.getLogger(__name__)

# Our field name -> Yahoo row names to try, in order.
STATEMENT_FIELDS: dict[str, list[str]] = {
    "revenue": ["Total Revenue", "Operating Revenue"],
    "gross_profit": ["Gross Profit"],
    # Operating profit, not Yahoo's "EBIT" (which also contains non-operating gains such as legal
    # settlements). Greenblatt's EBIT is operating earnings.
    "ebit": ["Operating Income", "Total Operating Income As Reported", "EBIT"],
    "other_non_operating": ["Other Non Operating Income Expenses"],
    "tax_rate": ["Tax Rate For Calcs"],
    "operating_income": ["Operating Income", "Total Operating Income As Reported", "EBIT"],
    "ebitda": ["Normalized EBITDA", "EBITDA"],
    # Underlying earnings: one-off gains/losses removed (what Graham, Buffett and Lynch judge on).
    "net_income": ["Normalized Income", "Net Income Common Stockholders", "Net Income"],
    "net_income_reported": ["Net Income Common Stockholders", "Net Income"],
    "unusual_items": ["Total Unusual Items"],
    "interest_expense": ["Interest Expense", "Interest Expense Non Operating"],
    "total_assets": ["Total Assets"],
    "current_assets": ["Current Assets"],
    "current_liabilities": ["Current Liabilities"],
    "total_liabilities": ["Total Liabilities Net Minority Interest"],
    "cash": ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"],
    "current_debt": ["Current Debt And Capital Lease Obligation", "Current Debt"],
    "long_term_debt": ["Long Term Debt And Capital Lease Obligation", "Long Term Debt"],
    "total_debt": ["Total Debt"],
    "equity": ["Stockholders Equity", "Common Stock Equity"],
    "minority_interest": ["Minority Interest"],
    "net_ppe": ["Net PPE"],
    "receivables": ["Accounts Receivable", "Receivables"],
    "inventory": ["Inventory"],
    "retained_earnings": ["Retained Earnings"],
    "operating_cash_flow": ["Operating Cash Flow"],
    "capex": ["Capital Expenditure"],
    "free_cash_flow": ["Free Cash Flow"],
    "dividends_paid": ["Cash Dividends Paid", "Common Stock Dividend Paid"],
    "depreciation": ["Depreciation And Amortization", "Reconciled Depreciation"],
    "buybacks": ["Repurchase Of Capital Stock"],
    "shares": ["Ordinary Shares Number", "Share Issued"],
}
NON_MONEY_FIELDS = {"shares", "tax_rate"}

INFO_KEYS = [
    "longName", "shortName", "sector", "industry", "currency", "financialCurrency", "quoteType",
    "sharesOutstanding", "marketCap", "currentPrice", "regularMarketPrice", "longBusinessSummary",
]


@dataclass
class RawCompany:
    """What we downloaded for one ticker, before any analysis."""

    ticker: str
    info: dict
    statements: pd.DataFrame  # index = fiscal year end (ascending), columns = STATEMENT_FIELDS, reporting ccy
    errors: list[str] = field(default_factory=list)


def _pick(frames: list[pd.DataFrame], names: list[str]) -> pd.Series | None:
    for name in names:
        for df in frames:
            if df is not None and not df.empty and name in df.index:
                s = pd.to_numeric(df.loc[name], errors="coerce")
                if s.notna().any():
                    return s
    return None


def tidy_statements(income: pd.DataFrame, balance: pd.DataFrame, cashflow: pd.DataFrame) -> pd.DataFrame:
    """Merge Yahoo's three statements into one table: rows = fiscal years, columns = our fields."""
    frames = [income, balance, cashflow]
    cols = {}
    for fld, names in STATEMENT_FIELDS.items():
        s = _pick(frames, names)
        if s is not None:
            cols[fld] = s
    if not cols:
        return pd.DataFrame()
    df = pd.DataFrame(cols)
    df.index = pd.to_datetime(df.index)
    df = df.sort_index()
    # Yahoo sometimes returns a partial extra year with almost everything missing: drop those.
    df = df[df.notna().sum(axis=1) >= max(3, len(df.columns) // 4)]
    return df


class YahooSource:
    """Downloads with polite pacing, retries and an optional on-disk cache (for local development)."""

    def __init__(self, cache_dir: Path | None = None, cache_hours: float = 20, pause: float = 0.4):
        self.cache_dir = cache_dir
        self.cache_hours = cache_hours
        self.pause = pause
        if cache_dir:
            cache_dir.mkdir(parents=True, exist_ok=True)

    # --- cache -------------------------------------------------------------------------------
    def _cache_file(self, ticker: str) -> Path | None:
        return self.cache_dir / f"{ticker}.json" if self.cache_dir else None

    def _load_cache(self, ticker: str) -> RawCompany | None:
        f = self._cache_file(ticker)
        if not f or not f.exists() or time.time() - f.stat().st_mtime > self.cache_hours * 3600:
            return None
        d = json.loads(f.read_text())
        st = pd.read_json(io_str(d["statements"]), orient="split") if d["statements"] else pd.DataFrame()
        if not st.empty:
            st.index = pd.to_datetime(st.index)
        return RawCompany(d["ticker"], d["info"], st, d.get("errors", []))

    def _save_cache(self, raw: RawCompany) -> None:
        f = self._cache_file(raw.ticker)
        if not f:
            return
        st = raw.statements.to_json(orient="split", date_format="iso") if not raw.statements.empty else ""
        f.write_text(json.dumps({"ticker": raw.ticker, "info": raw.info, "statements": st, "errors": raw.errors}))

    # --- download ----------------------------------------------------------------------------
    def company(self, ticker: str, retries: int = 3) -> RawCompany:
        cached = self._load_cache(ticker)
        if cached is not None:
            return cached
        import yfinance as yf

        last_err = ""
        for attempt in range(retries):
            try:
                t = yf.Ticker(ticker)
                info = t.info or {}
                info = {k: info.get(k) for k in INFO_KEYS}
                st = tidy_statements(t.income_stmt, t.balance_sheet, t.cashflow)
                raw = RawCompany(ticker, info, st)
                if st.empty:
                    raw.errors.append("no financial statements")
                self._save_cache(raw)
                time.sleep(self.pause)
                return raw
            except Exception as exc:  # rate limit, network, parsing
                last_err = f"{type(exc).__name__}: {exc}"
                wait = 5 * (2**attempt)
                log.warning("%s attempt %d failed (%s); retrying in %ss", ticker, attempt + 1, last_err, wait)
                time.sleep(wait)
        return RawCompany(ticker, {}, pd.DataFrame(), [f"download failed: {last_err}"])

    def price_history(self, tickers: list[str], period: str = "3y") -> pd.DataFrame:
        """Daily adjusted closes, one column per ticker, in each ticker's trading currency."""
        import yfinance as yf

        frames = []
        for i in range(0, len(tickers), 100):
            batch = tickers[i : i + 100]
            for attempt in range(3):
                try:
                    df = yf.download(batch, period=period, auto_adjust=True, progress=False, threads=True)
                    close = df["Close"] if isinstance(df.columns, pd.MultiIndex) else df[["Close"]]
                    if not isinstance(df.columns, pd.MultiIndex):
                        close.columns = batch
                    frames.append(close)
                    break
                except Exception as exc:
                    log.warning("price batch failed (%s), retry %d", exc, attempt + 1)
                    time.sleep(10 * (attempt + 1))
            time.sleep(self.pause)
        out = pd.concat(frames, axis=1) if frames else pd.DataFrame()
        # Retry, one by one, any ticker that came back empty (yfinance occasionally drops some).
        missing = [t for t in tickers if t not in out.columns or out[t].notna().sum() == 0]
        for t in missing:
            try:
                h = yf.Ticker(t).history(period=period, auto_adjust=True)["Close"]
                if not h.empty:
                    h.index = (h.index.tz_localize(None) if h.index.tz is not None else h.index).normalize()
                    out = out.drop(columns=[t], errors="ignore")
                    out = out.join(h.rename(t), how="outer")
            except Exception as exc:
                log.warning("price retry failed for %s: %s", t, exc)
            time.sleep(self.pause)
        return out

    def fx_rates(self, currencies: set[str], base: str = "GBP") -> dict[str, float]:
        """Units of `base` per 1 unit of each currency (e.g. EUR -> ~0.85 GBP)."""
        import yfinance as yf

        def last_close(symbol: str) -> float | None:
            try:
                hist = yf.Ticker(symbol).history(period="5d")
                s = hist["Close"].dropna()
                return float(s.iloc[-1]) if not s.empty else None
            except Exception:
                return None

        rates = {base: 1.0}
        usd_base = None
        for ccy in sorted(c for c in currencies if c and c != base):
            rate = last_close(f"{ccy}{base}=X")
            if rate is None:  # no direct pair (e.g. GEL): go via US dollars
                usd_base = usd_base or last_close(f"USD{base}=X")
                per_usd = last_close(f"{ccy}=X")  # units of ccy per 1 USD
                if usd_base and per_usd:
                    rate = usd_base / per_usd
            if rate is None:
                log.warning("FX %s->%s unavailable", ccy, base)
            else:
                rates[ccy] = rate
        return rates


def io_str(s: str):
    import io

    return io.StringIO(s)


def major_unit(currency: str | None) -> tuple[str, float]:
    """Pence/agorot/cents quotes -> (major currency, divisor). 'GBp' -> ('GBP', 100)."""
    if not currency:
        return "GBP", 1.0
    if currency in ("GBp", "GBX"):
        return "GBP", 100.0
    if currency == "ZAc":
        return "ZAR", 100.0
    if currency == "ILA":
        return "ILS", 100.0
    return currency.upper(), 1.0
