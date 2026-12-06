"""Merge the same event across official RNS and media, keeping the official URL."""

from __future__ import annotations

from datetime import datetime
from urllib.parse import urlsplit, urlunsplit

from rapidfuzz.fuzz import ratio


def clean_url(url: str) -> str:
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc.lower(), p.path.rstrip("/"), "", ""))


def dedupe(items: list[dict]) -> list[dict]:
    out: list[dict] = []
    for item in sorted(items, key=lambda x: (not x.get("official", False), x.get("published_at", ""))):
        match = None
        for kept in out:
            same_url = clean_url(item["url"]) == clean_url(kept["url"])
            linked = bool(set(item.get("tickers", [])) & set(kept.get("tickers", [])))
            gap = abs((datetime.fromisoformat(item["published_at"]) -
                       datetime.fromisoformat(kept["published_at"])).total_seconds())
            close = gap < (86400 if item.get("source") != kept.get("source") else 2 * 3600)
            same_title = ratio(item["title"].lower(), kept["title"].lower()) >= 90
            distinct_rns = item.get("official") and kept.get("official") and not same_url
            if same_url or (linked and close and same_title and not distinct_rns):
                match = kept
                break
        if match is None:
            out.append({**item, "tickers": sorted(set(item.get("tickers", [])))})
        else:
            match["tickers"] = sorted(set(match.get("tickers", [])) | set(item.get("tickers", [])))
            if item.get("official") and not match.get("official"):
                match.update({k: item[k] for k in ("id", "url", "title", "source", "official", "published_at")})
    return out
