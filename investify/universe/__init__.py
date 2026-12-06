"""Which stocks each market ranks.

UK: FTSE 100 + FTSE 250 constituents, read from Wikipedia (public, no key). If that fails, a
snapshot committed in this folder is used so the nightly job never stops.
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import requests

log = logging.getLogger(__name__)

HERE = Path(__file__).parent
USER_AGENT = "investify/0.1 (personal research tool)"

UK_SOURCES = {
    "FTSE 100": "https://en.wikipedia.org/wiki/FTSE_100_Index",
    "FTSE 250": "https://en.wikipedia.org/wiki/FTSE_250_Index",
}

# Sector labels (from the index tables) for closed-end funds. They are valued on net asset
# value, not earnings, so the lenses do not rank them.
FUND_SECTORS = ("investment trust", "closed end investment", "closed-end", "equity investment",
                "collective investment")


@dataclass(frozen=True)
class Listing:
    ticker: str  # Yahoo symbol, e.g. "BT-A.L"
    epic: str  # exchange code, e.g. "BT.A"
    name: str
    index: str
    index_sector: str

    @property
    def is_fund(self) -> bool:
        s = self.index_sector.lower()
        return any(f in s for f in FUND_SECTORS)


def yahoo_symbol(epic: str, suffix: str = ".L") -> str:
    """LSE code -> Yahoo symbol: 'BT.A' -> 'BT-A.L', 'VOD' -> 'VOD.L'."""
    epic = epic.strip().upper().rstrip(".")
    return epic.replace(".", "-") + suffix


def _find_table(html: str) -> pd.DataFrame:
    for table in pd.read_html(io.StringIO(html)):
        cols = [str(c) for c in table.columns]
        if any(c.startswith(("Ticker", "EPIC")) for c in cols) and any(c.startswith("Company") for c in cols):
            return table
    raise ValueError("constituent table not found")


def _parse(table: pd.DataFrame, index_name: str) -> list[Listing]:
    cols = {str(c): c for c in table.columns}
    tick_col = next(cols[c] for c in cols if c.startswith(("Ticker", "EPIC")))
    name_col = next(cols[c] for c in cols if c.startswith("Company"))
    sector_col = next((cols[c] for c in cols if "sector" in c.lower()), None)
    out = []
    for _, row in table.iterrows():
        epic = str(row[tick_col]).strip()
        if not epic or epic.lower() == "nan":
            continue
        sector = str(row[sector_col]) if sector_col is not None else ""
        out.append(Listing(yahoo_symbol(epic), epic, str(row[name_col]).strip(), index_name, sector))
    return out


def fetch_uk_live(timeout: int = 30) -> list[Listing]:
    listings: list[Listing] = []
    for index_name, url in UK_SOURCES.items():
        html = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout).text
        listings += _parse(_find_table(html), index_name)
    return listings


def _snapshot_path() -> Path:
    return HERE / "uk.csv"


def save_snapshot(listings: list[Listing]) -> None:
    pd.DataFrame([l.__dict__ for l in listings]).to_csv(_snapshot_path(), index=False)


def load_snapshot() -> list[Listing]:
    df = pd.read_csv(_snapshot_path(), dtype=str).fillna("")
    return [Listing(**rec) for rec in df.to_dict("records")]


def uk_universe(refresh: bool = True) -> tuple[list[Listing], str]:
    """Return (listings, source_note). Falls back to the committed snapshot."""
    if refresh:
        try:
            listings = fetch_uk_live()
            if len(listings) >= 300:  # sanity check: FTSE 350 should be ~350
                seen: dict[str, Listing] = {}
                for l in listings:
                    seen.setdefault(l.ticker, l)
                return list(seen.values()), "Wikipedia (live)"
            log.warning("universe looked too small (%d); using snapshot", len(listings))
        except Exception as exc:  # network or layout change
            log.warning("universe fetch failed (%s); using snapshot", exc)
    return load_snapshot(), "committed snapshot"
