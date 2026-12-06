"""Fetch only public headlines and short RSS summaries; one RNS listing request per run."""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urljoin
from zoneinfo import ZoneInfo

import feedparser
import lxml.html
import requests

log = logging.getLogger(__name__)
HEADERS = {"User-Agent": "Investify/0.1 (personal research; public headlines)"}
RNS_URL = "https://www.investegate.co.uk/"
FEEDS = {
    "BBC Business": "https://feeds.bbci.co.uk/news/business/rss.xml",
    "City AM": "https://www.cityam.com/category/business/feed/",
}


def item_id(url: str) -> str:
    return hashlib.sha256(url.split("#", 1)[0].encode()).hexdigest()[:20]


def rns_items(html: str, now: datetime | None = None) -> list[dict]:
    """Parse Investegate's latest-announcements table; ignore stale or non-RNS rows."""
    now = now or datetime.now(timezone.utc)
    root = lxml.html.fromstring(html)
    out = []
    for row in root.xpath("//tr[.//a[contains(@class, 'announcement-link')]]"):
        links = row.xpath(".//a[contains(@class, 'announcement-link')]")
        companies = row.xpath(".//a[contains(@href, '/company/')]")
        cells = row.xpath("./td")
        if not links or not companies or not cells or "/announcement/rns/" not in (links[0].get("href") or ""):
            continue
        try:
            published = datetime.strptime(cells[0].text_content().strip(), "%d %b %Y %I:%M %p")
            published = published.replace(tzinfo=ZoneInfo("Europe/London")).astimezone(timezone.utc)
        except ValueError:
            continue
        if abs((now - published).total_seconds()) > 3 * 86400:
            continue
        url = urljoin(RNS_URL, links[0].get("href"))
        title = links[0].text_content().strip()
        company = companies[-1].text_content().strip()
        out.append({"id": item_id(url), "source": "Investegate RNS", "url": url,
                    "title": title, "published_at": published.isoformat(),
                    "summary_text": company, "official": True})
    return out


def rss_items(content: bytes, source: str, now: datetime | None = None) -> list[dict]:
    now = now or datetime.now(timezone.utc)
    feed = feedparser.parse(content)
    out = []
    for entry in feed.entries[:80]:
        url = entry.get("link", "").split("#", 1)[0]
        if not url.startswith("https://"):
            continue
        stamp = entry.get("published_parsed") or entry.get("updated_parsed")
        if not stamp:
            continue
        published = datetime(*stamp[:6], tzinfo=timezone.utc)
        if not (now - timedelta(days=3) <= published <= now + timedelta(hours=2)):
            continue
        summary = lxml.html.fromstring("<div>" + entry.get("summary", "") + "</div>").text_content()
        out.append({"id": item_id(url), "source": source, "url": url,
                    "title": entry.get("title", "").strip(), "published_at": published.isoformat(),
                    "summary_text": " ".join(summary.split())[:500], "official": False})
    return out


def fetch_items() -> list[dict]:
    """Network failures are isolated so one unavailable feed cannot empty the site."""
    session = requests.Session()
    session.headers.update(HEADERS)
    items = []
    try:
        response = session.get(RNS_URL, timeout=20)
        response.raise_for_status()
        items.extend(rns_items(response.text))
    except (requests.RequestException, ValueError) as exc:
        log.warning("RNS listing unavailable: %s", exc)
    for source, url in FEEDS.items():
        try:
            response = session.get(url, timeout=15)
            response.raise_for_status()
            items.extend(rss_items(response.content, source))
        except (requests.RequestException, ValueError) as exc:
            log.warning("%s feed unavailable: %s", source, exc)
    return items


def fetch_watchlist_items(watchlist: list[tuple[str, str]]) -> list[dict]:
    """Private Google News queries feed alerts only; never publish their results or query names."""
    if datetime.now(timezone.utc).minute >= 10:
        return []
    session = requests.Session()
    session.headers.update(HEADERS)
    items = []
    for _, name in watchlist[:10]:
        url = ("https://news.google.com/rss/search?q=" + quote('"' + name + '" stock') +
               "&hl=en-GB&gl=GB&ceid=GB:en")
        try:
            response = session.get(url, timeout=15)
            response.raise_for_status()
            items.extend(rss_items(response.content, "Google News"))
        except requests.RequestException:
            log.warning("Google News watchlist query unavailable")
    return items
