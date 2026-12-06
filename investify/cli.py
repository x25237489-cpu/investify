"""Command line: used by GitHub Actions (and for local testing).

    investify run uk --out _site/data          download, score, write JSON
    investify site --out _site                 copy the static dashboard
    investify snapshot-universe                refresh the committed FTSE 350 fallback list
"""

from __future__ import annotations

import argparse
import json
import logging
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

    if args.cmd == "snapshot-universe":
        from . import universe as uni

        listings = uni.fetch_uk_live()
        uni.save_snapshot(listings)
        print(json.dumps({"saved": len(listings)}))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
