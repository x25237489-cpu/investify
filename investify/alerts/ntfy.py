"""Send ntfy alerts using repository secrets; public JSON stores only HMAC dedupe tags."""

from __future__ import annotations

import hashlib
import hmac
from datetime import datetime
from zoneinfo import ZoneInfo

import requests


def _tag(topic: str, key: str) -> str:
    return hmac.new(topic.encode(), key.encode(), hashlib.sha256).hexdigest()[:24]


def _post(session: requests.Session, topic: str, title: str, body: str, priority: str = "default") -> None:
    response = session.post("https://ntfy.sh/" + topic, data=body.encode(),
                            headers={"Title": title, "Priority": priority}, timeout=15)
    response.raise_for_status()


def _ranked(rankings: dict) -> list[dict]:
    return sorted((s for s in rankings.get("stocks", [])
                   if s.get("lenses", {}).get("balanced", {}).get("rank") is not None),
                  key=lambda s: s["lenses"]["balanced"]["rank"])


def send_market_news(payload: dict, rankings: dict, topic: str, now: datetime,
                     session: requests.Session | None = None) -> int:
    """Alert on fresh, material news for any covered stock, plus a weekday top-five brief."""
    if not topic:
        return 0
    session = session or requests.Session()
    sent = set(payload.get("sent_ids", []))
    covered = {s["ticker"] for s in rankings.get("stocks", [])}
    fresh = []
    for event in payload.get("events", []):
        if not (set(event.get("tickers", [])) & covered):
            continue
        if event.get("materiality", 0) < 4 and event.get("event_type") not in {"profit warning", "takeover"}:
            continue
        try:
            age = (now - datetime.fromisoformat(event["published_at"])).total_seconds()
        except (KeyError, ValueError, TypeError):
            continue
        if not 0 <= age <= 2 * 3600 or _tag(topic, "market-news:" + event["id"]) in sent:
            continue
        fresh.append(event)
    if fresh:
        lines = [f"{', '.join(e['tickers'])}: {e['title']} — {e['why']} {e['url']}" for e in fresh[:5]]
        _post(session, topic, "Investify: significant UK news", "\n".join(lines),
              "high" if any(e["materiality"] >= 5 for e in fresh[:5]) else "default")
        sent.update(_tag(topic, "market-news:" + e["id"]) for e in fresh[:5])
    london = now.astimezone(ZoneInfo("Europe/London"))
    brief_tag = _tag(topic, "market-brief:" + london.date().isoformat())
    brief_sent = False
    if london.weekday() < 5 and london.hour == 7 and london.minute >= 30 and brief_tag not in sent:
        top = _ranked(rankings)[:5]
        if top:
            body = "Today's top Balanced ranks: " + "; ".join(
                f"#{s['lenses']['balanced']['rank']} {s['name']} ({s['ticker']})"
                for s in top)
            _post(session, topic, "Investify: UK morning ranks", body)
            sent.add(brief_tag)
            brief_sent = True
    payload["sent_ids"] = list(sent)[-2000:]
    return bool(fresh) + brief_sent


def send_rank_changes(previous: dict, current: dict, state: dict, topic: str, now: datetime,
                      session: requests.Session | None = None) -> int:
    """Send one digest when companies newly enter the Balanced top ten."""
    if not topic or not previous.get("stocks"):
        return 0
    old = {s["ticker"] for s in _ranked(previous)[:10]}
    entered = [s for s in _ranked(current)[:10] if s["ticker"] not in old]
    if not entered:
        return 0
    tag = _tag(topic, "rank-changes:" + now.astimezone(ZoneInfo("Europe/London")).date().isoformat())
    sent = set(state.get("sent_ids", []))
    if tag in sent:
        return 0
    body = "New in the UK Balanced top 10: " + "; ".join(
        f"#{s['lenses']['balanced']['rank']} {s['name']} ({s['ticker']})" for s in entered)
    _post(session or requests.Session(), topic, "Investify: ranking changes", body)
    sent.add(tag)
    state["sent_ids"] = list(sent)[-2000:]
    return 1


def send_price_movers(quotes: dict, rankings: dict, state: dict, topic: str, now: datetime,
                      session: requests.Session | None = None) -> int:
    """Send one late-day digest of the strongest UK gainers with fresh quotes."""
    if not topic:
        return 0
    london = now.astimezone(ZoneInfo("Europe/London"))
    if london.weekday() >= 5 or (london.hour, london.minute) < (16, 30):
        return 0
    tag = _tag(topic, "price-movers:" + london.date().isoformat())
    sent = set(state.get("sent_ids", []))
    if tag in sent:
        return 0
    names = {s["ticker"]: s["name"] for s in rankings.get("stocks", [])}
    movers = []
    for ticker, quote in quotes.get("quotes", {}).items():
        if ticker not in names or quote.get("change_pct") is None or quote["change_pct"] < .03:
            continue
        try:
            as_of = datetime.fromisoformat(quote["as_of"]).astimezone(ZoneInfo("Europe/London"))
        except (KeyError, ValueError, TypeError):
            continue
        if as_of.date() != london.date() or (now - as_of).total_seconds() > 90 * 60:
            continue
        movers.append((quote["change_pct"], ticker))
    if not movers:
        return 0
    movers.sort(reverse=True)
    body = "Top UK daily gainers (quotes delayed): " + "; ".join(
        f"{names[ticker]} ({ticker}) {change:+.1%}" for change, ticker in movers[:5])
    _post(session or requests.Session(), topic, "Investify: UK price movers", body)
    sent.add(tag)
    state["sent_ids"] = list(sent)[-2000:]
    return 1


def send_alerts(payload: dict, watchlist: set[str], topic: str, now: datetime,
                session: requests.Session | None = None) -> int:
    if not topic or not watchlist:
        return 0
    session = session or requests.Session()
    sent = set(payload.get("sent_ids", []))
    count = 0
    for event in payload.get("events", []):
        if (now - datetime.fromisoformat(event["published_at"])).total_seconds() > 2 * 3600:
            continue
        if not (set(event["tickers"]) & watchlist):
            continue
        if event["materiality"] < 3 and event["event_type"] not in {"profit warning", "takeover"}:
            continue
        tag = hmac.new(topic.encode(), event["id"].encode(), hashlib.sha256).hexdigest()[:24]
        if tag in sent:
            continue
        response = session.post("https://ntfy.sh/" + topic,
                                data=(event["title"] + "\n" + event["why"] + "\n" + event["url"]).encode(),
                                headers={"Title": "Investify: " + ", ".join(event["tickers"]),
                                         "Priority": "high" if event["materiality"] >= 5 else "default"}, timeout=15)
        response.raise_for_status()
        sent.add(tag)
        count += 1
    london = now.astimezone(ZoneInfo("Europe/London"))
    if london.weekday() < 5 and london.hour == 7 and london.minute >= 30:
        day_tag = hmac.new(topic.encode(), ("brief:" + london.date().isoformat()).encode(), hashlib.sha256).hexdigest()[:24]
        if day_tag not in sent:
            today = [e for e in payload.get("events", []) if set(e["tickers"]) & watchlist and
                     e["published_at"][:10] == london.date().isoformat()]
            text = "Morning brief: " + ("; ".join(e["title"] for e in today[:5]) if today else "No new watched-company events yet.")
            response = session.post("https://ntfy.sh/" + topic, data=text.encode(),
                                    headers={"Title": "Investify morning brief"}, timeout=15)
            response.raise_for_status()
            sent.add(day_tag)
            count += 1
    payload["sent_ids"] = list(sent)[-2000:]
    return count
