"""Send ntfy alerts using repository secrets; public JSON stores only HMAC dedupe tags."""

from __future__ import annotations

import hashlib
import hmac
from datetime import datetime
from zoneinfo import ZoneInfo

import requests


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
