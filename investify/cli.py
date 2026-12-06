"""Command line: used by GitHub Actions (and for local testing).

    investify run uk --out _site/data          download, score, write JSON
    investify site --out _site                 copy the static dashboard
    investify snapshot-universe                refresh the committed FTSE 350 fallback list
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="investify")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="build rankings for a market")
    r.add_argument("market", choices=["uk"])
    r.add_argument("--out", type=Path, default=ROOT / "_site" / "data")
    r.add_argument("--limit", type=int, default=None, help="only the first N stocks (testing)")
    r.add_argument("--cache", type=Path, default=None, help="cache downloads here (local dev)")
    r.add_argument("--no-refresh-universe", action="store_true")
    r.add_argument("--previous", type=Path, default=None,
                   help="last published JSON; kept if this run fails the health check")

    s = sub.add_parser("site", help="copy the static dashboard into the output folder")
    s.add_argument("--out", type=Path, default=ROOT / "_site")

    sub.add_parser("snapshot-universe", help="save the live FTSE 350 list as the fallback")

    q = sub.add_parser("quotes", help="intraday quotes for every stock in a rankings file")
    q.add_argument("--rankings", type=Path, default=ROOT / "_site" / "data" / "uk.json")
    q.add_argument("--out", type=Path, default=ROOT / "_site" / "data" / "quotes-uk.json")

    n = sub.add_parser("news", help="refresh the rolling UK news feed and optional phone alerts")
    n.add_argument("--rankings", type=Path, default=ROOT / "_site" / "data" / "uk.json")
    n.add_argument("--previous", type=Path, default=ROOT / "previous-news.json")
    n.add_argument("--out", type=Path, default=ROOT / "_site" / "data" / "news-uk.json")

    ns = sub.add_parser("news-score", help="apply news catalyst to published rankings")
    ns.add_argument("--rankings", type=Path, default=ROOT / "_site" / "data" / "uk.json")
    ns.add_argument("--news", type=Path, default=ROOT / "_site" / "data" / "news-uk.json")

    a = sub.add_parser("alerts", help="send dynamic UK ranking or price alerts")
    a.add_argument("kind", choices=["rankings", "prices"])
    a.add_argument("--rankings", type=Path, default=ROOT / "_site" / "data" / "uk.json")
    a.add_argument("--previous", type=Path, default=ROOT / "previous-uk.json")
    a.add_argument("--quotes", type=Path, default=ROOT / "_site" / "data" / "quotes-uk.json")
    a.add_argument("--news", type=Path, default=ROOT / "_site" / "data" / "news-uk.json")

    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    if args.cmd == "run":
        from .pipeline import health_ok, run_uk

        payload = run_uk(args.out, limit=args.limit, cache_dir=args.cache,
                         refresh_universe=not args.no_refresh_universe)
        ok, msg = health_ok(payload)
        print(f"health: {'OK' if ok else 'FAILED'} — {msg}")
        if not ok:
            if args.previous and args.previous.exists():
                shutil.copy(args.previous, args.out / "uk.json")
                print("kept the previous published data")
            return 1
        return 0

    if args.cmd == "site":
        src = ROOT / "site"
        args.out.mkdir(parents=True, exist_ok=True)
        for f in src.iterdir():
            if f.is_file():
                shutil.copy(f, args.out / f.name)
        (args.out / ".nojekyll").write_text("")
        print(f"site copied to {args.out}")
        return 0

    if args.cmd == "quotes":
        from .quotes import quotes_from_rankings

        payload = quotes_from_rankings(args.rankings, args.out)
        print(f"quotes: {payload['count']} stocks")
        return 0 if payload["count"] else 1

    if args.cmd == "news":
        from datetime import datetime, timezone

        from .alerts.ntfy import send_alerts, send_market_news
        from .news.pipeline import run_news, watchlist_events

        watchlist = {s.strip().upper() for s in os.getenv("WATCHLIST", "").split(",") if s.strip()}
        watchlist = {s if "." in s else s + ".L" for s in watchlist}
        payload = run_news(args.rankings, args.previous, args.out)
        topic = os.getenv("NTFY_TOPIC", "")
        if topic:
            try:
                rankings = json.loads(args.rankings.read_text(encoding="utf-8"))
                sent = send_market_news(payload, rankings, topic, datetime.now(timezone.utc))
                if watchlist:
                    private = watchlist_events(args.rankings, watchlist)
                    alert_payload = {"events": private, "sent_ids": payload["sent_ids"]}
                    sent += send_alerts(alert_payload, watchlist, topic, datetime.now(timezone.utc))
                    payload["sent_ids"] = alert_payload["sent_ids"]
                args.out.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
                print(f"alerts sent: {sent}")
            except Exception as exc:
                logging.warning("phone alerts unavailable (%s)", type(exc).__name__)
        print(f"news events: {len(payload['events'])}")
        return 0

    if args.cmd == "alerts":
        from datetime import datetime, timezone

        from .alerts.ntfy import send_price_movers, send_rank_changes

        topic = os.getenv("NTFY_TOPIC", "")
        if not topic or not args.news.exists():
            return 0
        try:
            state = json.loads(args.news.read_text(encoding="utf-8"))
            rankings = json.loads(args.rankings.read_text(encoding="utf-8"))
            now = datetime.now(timezone.utc)
            if args.kind == "rankings":
                if not args.previous.exists():
                    return 0
                previous = json.loads(args.previous.read_text(encoding="utf-8"))
                count = send_rank_changes(previous, rankings, state, topic, now)
            else:
                quotes = json.loads(args.quotes.read_text(encoding="utf-8"))
                count = send_price_movers(quotes, rankings, state, topic, now)
            args.news.write_text(json.dumps(state, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
            print(f"alerts sent: {count}")
        except Exception as exc:
            logging.warning("phone alerts unavailable (%s)", type(exc).__name__)
        return 0

    if args.cmd == "news-score":
        from .lenses import apply_news_catalyst

        if args.news.exists() and args.rankings.exists():
            try:
                news = json.loads(args.news.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                logging.warning("news file is not valid JSON; keeping base rankings")
            else:
                payload = json.loads(args.rankings.read_text(encoding="utf-8"))
                apply_news_catalyst(payload, news)
                args.rankings.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
        return 0

    if args.cmd == "snapshot-universe":
        from . import universe as uni

        listings = uni.fetch_uk_live()
        uni.save_snapshot(listings)
        print(json.dumps({"saved": len(listings)}))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
