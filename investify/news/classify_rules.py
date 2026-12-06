"""Conservative, auditable headline rules; neutral when direction is not explicit."""

from __future__ import annotations

import re


RULES = [
    ("profit warning", r"profit warning|below (market )?expectations|materially below|downgrad(e|ed) (its )?(profit|earnings)", -1, 5, .95,
     "Management signalled earnings below expectations; check the announcement for the size and cause."),
    ("takeover", r"rule 2\.7|firm offer|recommended cash offer|takeover offer", 1, 5, .90,
     "A firm offer or takeover announcement could materially change the share's value; review its terms."),
    ("guidance", r"ahead of (market )?expectations|raise[sd]? (its )?(guidance|outlook)|upgrad(e|ed) (its )?(profit|earnings)", 1, 4, .85,
     "Management signalled stronger trading or guidance than expected; check the details."),
    ("trading update", r"trading update|trading statement", 0, 3, .75,
     "A trading update gives new information on current performance; the headline alone does not establish direction."),
    ("results", r"annual results|interim results|final results|half.year results|full.year results", 0, 3, .80,
     "New financial results may change valuation; compare reported figures and outlook with prior expectations."),
    ("director dealing", r"director/pdmr shareholding|director dealing|pdmr", 0, 2, .75,
     "A director's share transaction was disclosed; check whether it was a purchase, sale or award."),
    ("buyback", r"transaction in own shares|share buyback|repurchase of (ordinary )?shares", 1, 1, .80,
     "The company bought back shares; assess the price paid and effect on share count."),
    ("dividend", r"dividend|distribution to shareholders", 0, 2, .75,
     "A dividend announcement affects cash returns; check whether the payment changed."),
    ("capital raise", r"placing|rights issue|capital raising|new share issue|issue of equity", -1, 4, .75,
     "New equity may dilute existing holders; review the issue price and purpose."),
    ("board change", r"board (change|appointment)|director (appointment|resignation)|chief executive (appointed|resigns)", 0, 2, .75,
     "A leadership change may affect strategy; its financial effect is not clear from the headline."),
    ("contract", r"contract (award|win)|awarded .*contract|major contract", 1, 3, .70,
     "A contract announcement may add revenue; check its value, duration and margin."),
    ("regulatory", r"regulatory|investigation|fine|sanction|licen[cs]e", 0, 3, .60,
     "A regulatory development could affect operations or costs; read the source for specifics."),
    ("M&A", r"acquisition|merger|disposal|sale of (a |the )?(business|subsidiary)", 0, 3, .70,
     "A corporate transaction may change the business or balance sheet; review the price and terms."),
]


def classify(title: str, summary: str = "", official: bool = False) -> dict:
    text = " ".join((title, summary)).lower()
    for kind, pattern, direction, materiality, confidence, why in RULES:
        if not re.search(pattern, text, re.I):
            continue
        if kind == "director dealing":
            if re.search(r"\b(purchas(e|ed)|bought|buying)\b", text):
                direction, materiality = 1, 3
                why = "A director bought shares, which may signal confidence; check the transaction size."
            elif re.search(r"\b(sale|sold|selling)\b", text):
                direction, materiality = -1, 2
                why = "A director sold shares; check the reason and transaction size before drawing conclusions."
        if kind == "dividend":
            if re.search(r"cut|cancel|suspend|reduce", text):
                direction, materiality = -1, 4
                why = "The dividend appears to have been reduced or stopped; check the company's cash position."
            elif re.search(r"increase|raised|special dividend", text):
                direction, materiality = 1, 3
        return {"event_type": kind, "direction": direction, "materiality": materiality,
                "confidence": confidence if official else round(confidence * .8, 2), "why": why}
    return {"event_type": "other", "direction": 0, "materiality": 1,
            "confidence": .5 if official else .35,
            "why": "A new item mentions this company; the headline does not establish a clear investment impact."}
