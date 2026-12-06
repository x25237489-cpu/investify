"""Offline contracts for RNS parsing, linking, dedupe, rules, scoring and alerts."""

from datetime import datetime, timezone

import pytest

from investify.alerts.ntfy import send_alerts, send_market_news, send_price_movers, send_rank_changes
from investify.lenses import apply_news_catalyst
from investify.news.classify_rules import classify
from investify.news.dedupe import dedupe
from investify.news.ingest import rns_items, rss_items
from investify.news.linker import aliases, link_item
from investify.news.pipeline import build_news
from investify.universe import Listing

NOW = datetime(2026, 12, 4, 18, 30, tzinfo=timezone.utc)
GAMA = Listing("GAMA.L", "GAMA", "Gamma Communications plc", "FTSE 250", "Telecommunications")
VOD = Listing("VOD.L", "VOD", "Vodafone Group plc", "FTSE 100", "Telecommunications")


def item(title, url="https://www.investegate.co.uk/announcement/rns/gamma-communications--gama/x/123",
         summary="Gamma Communications (GAMA)", official=True):
    return {"id": "123", "source": "Investegate RNS" if official else "BBC Business", "url": url,
            "title": title, "published_at": NOW.isoformat(), "summary_text": summary, "official": official}


def test_rns_listing_parses_only_official_current_rows():
    html = '''<table><tr><td>04 Dec 2026 06:20 PM</td><td>RNS</td>
      <td><a href="/company/GAMA">Gamma Communications (GAMA)</a></td>
      <td><a class="announcement-link" href="/announcement/rns/gamma-communications--gama/x/123">Trading Update</a></td></tr>
      <tr><td>04 Dec 2026 06:10 PM</td><td>PRN</td><td><a href="/company/VOD">Vodafone (VOD)</a></td>
      <td><a class="announcement-link" href="/announcement/prn/vodafone--vod/y/124">Trading Update</a></td></tr></table>'''
    result = rns_items(html, NOW)
    assert len(result) == 1
    assert result[0]["title"] == "Trading Update"
    assert result[0]["published_at"] == "2026-12-04T18:20:00+00:00"


def test_rss_parses_short_summary_without_html():
    xml = b'''<rss version="2.0"><channel><item><title>Gamma wins contract</title>
      <link>https://example.com/gamma</link><pubDate>Fri, 04 Dec 2026 17:00:00 GMT</pubDate>
      <description>&lt;b&gt;Gamma&lt;/b&gt; won a contract</description></item></channel></rss>'''
    result = rss_items(xml, "BBC Business", NOW)
    assert len(result) == 1
    assert result[0]["summary_text"] == "Gamma won a contract"


def test_linker_epic_and_company_aliases():
    assert link_item(item("Trading Update"), [GAMA, VOD]) == ["GAMA.L"]
    media = item("Vodafone wins contract", "https://example.com/news", "", False)
    assert link_item(media, [GAMA, VOD]) == ["VOD.L"]
    assert "vodafone" in aliases("Vodafone Group plc")


def test_dedupe_keeps_rns_and_does_not_merge_other_company_generic_title():
    official = {**item("Trading Update"), "tickers": ["GAMA.L"]}
    media = {**item("Trading Update", "https://example.com/gamma", "", False), "tickers": ["GAMA.L"]}
    other = {**item("Trading Update", "https://example.com/vod", "", False), "tickers": ["VOD.L"]}
    result = dedupe([media, official, other])
    assert len(result) == 2
    assert next(x for x in result if "GAMA.L" in x["tickers"])["official"] is True


def test_dedupe_keeps_distinct_daily_rns_with_same_headline():
    first = {**item("Transaction in Own Shares"), "tickers": ["GAMA.L"]}
    second = {**first, "id": "124", "url": first["url"].replace("/123", "/124"),
              "published_at": "2026-12-03T18:30:00+00:00"}
    assert len(dedupe([first, second])) == 2


@pytest.mark.parametrize("title,kind,direction,materiality", [
    ("Profit Warning", "profit warning", -1, 5),
    ("Trading below expectations", "profit warning", -1, 5),
    ("Rule 2.7 Firm Offer", "takeover", 1, 5),
    ("Ahead of expectations", "guidance", 1, 4),
    ("Trading Update", "trading update", 0, 3),
    ("Annual Results", "results", 0, 3),
    ("Director/PDMR Shareholding purchase", "director dealing", 1, 3),
    ("Director/PDMR Shareholding sale", "director dealing", -1, 2),
    ("Transaction in Own Shares", "buyback", 1, 1),
    ("Dividend cut", "dividend", -1, 4),
    ("Share placing", "capital raise", -1, 4),
    ("Board appointment", "board change", 0, 2),
    ("Major contract award", "contract", 1, 3),
    ("Regulatory investigation", "regulatory", 0, 3),
    ("Acquisition of subsidiary", "M&A", 0, 3),
    ("Total Voting Rights", "other", 0, 1),
])
def test_classifier_rules(title, kind, direction, materiality):
    result = classify(title, official=True)
    assert (result["event_type"], result["direction"], result["materiality"]) == (kind, direction, materiality)
    assert result["why"]


def test_rolling_news_preserves_old_and_drops_stale():
    incoming = [item("Profit Warning")]
    old_event = {"id": "old", "tickers": ["VOD.L"], "title": "Board change", "url": "https://example.com/old",
                 "source": "BBC Business", "official": False, "published_at": "2026-11-25T10:00:00+00:00",
                 "event_type": "board change", "direction": 0, "materiality": 2, "confidence": .6, "why": "Leadership changed."}
    stale = {**old_event, "id": "stale", "published_at": "2026-10-01T10:00:00+00:00"}
    result = build_news([GAMA, VOD], {"events": [old_event, stale], "sent_ids": ["opaque"]}, incoming, NOW)
    assert {e["id"] for e in result["events"]} == {"123", "old"}
    assert result["sent_ids"] == ["opaque"]


def test_catalyst_is_recomputed_from_base_not_compounded():
    payload = {"stocks": [
        {"ticker": "GAMA.L", "lenses": {"balanced": {"score": 70., "rank": 1, "reasons": ["Quality"]},
                                          "templeton_contrarian": {"checks": [{"label": "News sentiment at extreme pessimism", "pass": None}]}}},
        {"ticker": "VOD.L", "lenses": {"balanced": {"score": 60., "rank": 2, "reasons": []},
                                         "templeton_contrarian": {"checks": []}}},
    ]}
    news = {"events": [{"tickers": ["GAMA.L"], "published_at": NOW.isoformat(),
                         "direction": -1, "materiality": 5, "confidence": 1.0}]}
    apply_news_catalyst(payload, news, NOW)
    first = payload["stocks"][0]["lenses"]["balanced"]["score"]
    apply_news_catalyst(payload, news, NOW)
    assert payload["stocks"][0]["lenses"]["balanced"]["score"] == first
    assert payload["stocks"][0]["catalyst"] == -5


class FakeSession:
    def __init__(self):
        self.calls = []

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))

        class Response:
            def raise_for_status(self):
                pass

        return Response()


def test_alert_is_watchlist_only_and_deduped_with_opaque_id():
    event = {"id": "event-1", "tickers": ["GAMA.L"], "title": "Profit Warning",
             "url": "https://example.com/1", "why": "Below expectations.", "published_at": NOW.isoformat(),
             "materiality": 5, "event_type": "profit warning"}
    payload = {"events": [event, {**event, "id": "event-2", "tickers": ["VOD.L"]}], "sent_ids": []}
    session = FakeSession()
    assert send_alerts(payload, {"GAMA.L"}, "private-topic", NOW, session) == 1
    assert send_alerts(payload, {"GAMA.L"}, "private-topic", NOW, session) == 0
    assert len(session.calls) == 1
    assert payload["sent_ids"][0] != event["id"]


def ranking(ticker, rank, name=None):
    return {"ticker": ticker, "name": name or ticker,
            "lenses": {"balanced": {"rank": rank, "score": 100 - rank}}}


def test_market_news_and_morning_brief_are_deduped():
    now = datetime(2026, 12, 7, 7, 35, tzinfo=timezone.utc)
    event = {"id": "major", "tickers": ["GAMA.L"], "title": "Profit Warning",
             "url": "https://example.com/major", "why": "Earnings below expectations.",
             "published_at": now.isoformat(), "materiality": 5, "event_type": "profit warning"}
    payload = {"events": [event, {**event, "id": "minor", "materiality": 2}], "sent_ids": []}
    rankings = {"stocks": [ranking("GAMA.L", 1), ranking("VOD.L", 2)]}
    session = FakeSession()
    assert send_market_news(payload, rankings, "private-topic", now, session) == 2
    assert send_market_news(payload, rankings, "private-topic", now, session) == 0
    assert len(session.calls) == 2
    assert all("private-topic" not in tag for tag in payload["sent_ids"])


def test_rank_changes_only_when_new_stock_enters_top_ten():
    old = {"stocks": [ranking(f"OLD{i}.L", i) for i in range(1, 11)]}
    new = {"stocks": [ranking("NEW.L", 1)] + [ranking(f"OLD{i}.L", i + 1) for i in range(1, 10)]}
    state = {"sent_ids": []}
    session = FakeSession()
    assert send_rank_changes(old, new, state, "private-topic", NOW, session) == 1
    assert send_rank_changes(old, new, state, "private-topic", NOW, session) == 0
    assert len(session.calls) == 1
    assert "NEW.L" in session.calls[0][1]["data"].decode()


def test_price_movers_require_fresh_today_quotes_and_send_once():
    now = datetime(2026, 12, 7, 16, 40, tzinfo=timezone.utc)
    rankings = {"stocks": [ranking(t, i) for i, t in enumerate(["A.L", "B.L", "C.L"], 1)]}
    quotes = {"quotes": {
        "A.L": {"change_pct": .06, "as_of": "2026-12-07T16:20:00+00:00"},
        "B.L": {"change_pct": .08, "as_of": "2026-12-04T16:20:00+00:00"},
        "C.L": {"change_pct": .02, "as_of": "2026-12-07T16:20:00+00:00"},
    }}
    state = {"sent_ids": []}
    session = FakeSession()
    assert send_price_movers(quotes, rankings, state, "private-topic", now, session) == 1
    assert send_price_movers(quotes, rankings, state, "private-topic", now, session) == 0
    assert "A.L" in session.calls[0][1]["data"].decode()
    assert "B.L" not in session.calls[0][1]["data"].decode()
