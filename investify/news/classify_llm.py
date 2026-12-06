"""Optional enhancement. Any API failure leaves the conservative rules result intact."""

from __future__ import annotations

import json
import logging
import os

import requests

log = logging.getLogger(__name__)


def enhance(item: dict, rules: dict) -> dict:
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        return rules
    try:
        response = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": "claude-haiku-5-5", "max_tokens": 240,
                  "messages": [{"role": "user", "content":
                                "Classify this UK market headline. Return JSON with keys event_type, direction "
                                "(-1,0,1), materiality (1-5), confidence (0-1), why (one plain-English sentence). "
                                "Do not infer facts beyond the text. Text: " + item["title"] + " " + item.get("summary_text", "")[:400]}]},
            timeout=10,
        )
        response.raise_for_status()
        parsed = json.loads(response.json()["content"][0]["text"])
        if (parsed.get("direction") not in (-1, 0, 1) or
                not 1 <= parsed.get("materiality", 0) <= 5 or
                not 0 <= parsed.get("confidence", -1) <= 1 or
                not isinstance(parsed.get("why"), str) or len(parsed["why"]) > 300):
            return rules
        return {key: parsed[key] for key in rules}
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        log.warning("optional classifier unavailable: %s", exc)
        return rules
