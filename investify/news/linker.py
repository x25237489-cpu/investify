"""Link public headlines to companies without guessing from short, ambiguous names."""

from __future__ import annotations

import re
from urllib.parse import unquote

from investify.universe import Listing


def aliases(name: str) -> set[str]:
    clean = re.sub(r"[^a-z0-9 ]", " ", name.lower())
    clean = re.sub(r"\b(plc|limited|ltd|group|holdings|holding)\b", " ", clean)
    clean = " ".join(clean.split())
    full = " ".join(re.sub(r"[^a-z0-9 ]", " ", name.lower()).split())
    return {s for s in (full, clean) if len(s) >= 5}


def link_item(item: dict, listings: list[Listing]) -> list[str]:
    url = unquote(item.get("url", "")).lower()
    if item.get("official"):
        match = re.search(r"/announcement/rns/[^/]*--([a-z0-9.-]+)/", url)
        if match:
            epic = match.group(1).upper()
            hits = [l.ticker for l in listings if l.epic.upper().replace(".", "-") == epic]
            if hits:
                return hits
    text = " ".join((item.get("title", ""), item.get("summary_text", ""))).lower()
    text = " ".join(re.sub(r"[^a-z0-9 ]", " ", text).split())
    hits = []
    for listing in listings:
        if any(re.search(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", text) for alias in aliases(listing.name)):
            hits.append(listing.ticker)
    return hits
