"""Maintain a public 30-day news file without publishing watchlist data."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from investify.universe import Listing

from .classify_llm import enhance
from .classify_rules import classify
from .dedupe import dedupe
from .ingest import fetch_items, fetch_watchlist_items
from .linker import link_item


def build_news(listings: list[Listing], previous: dict | None = None,
               incoming: list[dict] | None = None, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    old = (previous or {}).get("events", [])
    raw = fetch_items() if incoming is None else incoming
    linked = []
    for item in raw:
        tickers = link_item(item, listings)
        if tickers:
            linked.append({**item, "tickers": tickers})
    cutoff = now - timedelta(days=30)
    kept = []
    for item in old:
        try:
            if datetime.fromisoformat(item["published_at"]) >= cutoff:
                kept.append(item)
        except (KeyError, ValueError):
            continue
    events = []
    for item in dedupe(linked + kept):
        rules = item if "event_type" in item else enhance(
            item, classify(item["title"], item.get("summary_text", ""), item.get("official", False)))
        event = {key: item[key] for key in ("id", "tickers", "title", "url", "source", "official", "published_at")}
        event.update({key: rules[key] for key in ("event_type", "direction", "materiality", "confidence", "why")})
        events.append(event)
    events = sorted(events, key=lambda x: x["published_at"], reverse=True)
    return {"generated_at": now.isoformat(timespec="seconds"), "events": events,
            # HMAC digests, never raw watched tickers or event IDs.
            "sent_ids": (previous or {}).get("sent_ids", [])[-2000:]}


def run_news(rankings: Path, previous: Path, output: Path) -> dict:
    data = json.loads(rankings.read_text(encoding="utf-8"))
    listings = [Listing(s["ticker"], s["epic"], s["name"], s.get("index", ""), s.get("sector", ""))
                for s in data["stocks"]]
    try:
        old = json.loads(previous.read_text(encoding="utf-8")) if previous.exists() else None
    except (OSError, json.JSONDecodeError):
        old = None
    result = build_news(listings, old)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    return result


def watchlist_events(rankings: Path, watchlist: set[str]) -> list[dict]:
    """Private candidates for alerts; never written to the public news JSON."""
    data = json.loads(rankings.read_text(encoding="utf-8"))
    listings = [Listing(s["ticker"], s["epic"], s["name"], s.get("index", ""), s.get("sector", ""))
                for s in data["stocks"]]
    names = [(s["ticker"], s["name"]) for s in data["stocks"] if s["ticker"] in watchlist]
    return build_news(listings, incoming=fetch_watchlist_items(names))["events"]
