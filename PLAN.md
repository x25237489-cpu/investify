# Investify — Build Plan

> A personal investment intelligence app that **ranks stocks in the UK, Ireland and Nigeria** using the methods of the world's best investors, and **watches the news in near real time** to tell you what matters to your stocks — built entirely on free data.

**Owner:** personal use only · **Builder:** Claude (code + tests) · **Publisher:** Codex (commits + pushes to GitHub)

---

## 1. What "top tier" means here

| Pillar | Promise | How we deliver it for free |
|---|---|---|
| **Trustworthy data** | Numbers you can rely on | Official sources first; every key number cross-checked against a second source; disagreements flagged, never hidden |
| **Fast news** | Know within minutes | Poll official announcement pages (RNS, EDGAR, NGX, Euronext Dublin) every ~10 min via GitHub Actions; RSS for media |
| **Smart news** | Only what matters, explained | AI tags each event: which stock, what type, good/bad, how material, 2-line "why it matters" |
| **Honest rankings** | Rankings you understand | Investor "lenses" (Buffett, Greenblatt, Graham, Lynch, Momentum); every rank shows *why* |
| **Learns over time** | Gets smarter | Event-impact study: measures how prices actually reacted to each event type, per market, and feeds that back into scoring |
| **Never silently broken** | You know when something fails | Source health checks + Telegram alert + automatic fallback |

---

## 2. Architecture

```
┌──────────────────────────── SOURCES (all free) ─────────────────────────────┐
│ UK: Investegate/LSE RNS · yfinance · stockmarketapi.ai · Companies House    │
│ IE: SEC EDGAR · Euronext Dublin · yfinance                                  │
│ NG: NGX disclosures + daily price list · Kobo Terminal · NGX Data Portal    │
│ News: RSS (Reuters, City AM, Irish Times, RTÉ, Nairametrics, BusinessDay,   │
│       Proshare) · Google News RSS per company · Marketaux (free tier)       │
│ Macro: Bank of England · ECB · CBN (rates + official NGN FX) · ONS/CSO/NBS  │
└──────────────────────────────────┬──────────────────────────────────────────┘
                                   ▼
                    Source adapters (one class per source,
                    common interface, retries, rate limits, cache)
                                   ▼
        ┌──────────────────────────┴──────────────────────────┐
        ▼                                                     ▼
  FUNDAMENTALS & PRICES                                NEWS & ANNOUNCEMENTS
  nightly / 15-min jobs                                every 1–2 min
        │                                                     │
  Cross-check (2 sources,                             De-duplicate + cluster
  flag >2% disagreement)                              Entity link → ticker
        │                                             Classify (rules / Ollama,
        │                                             Claude optional)
        ▼                                                     ▼
  ┌──────────────────────── SQLite database ───────────────────────────┐
  │ companies · prices · fundamentals · events · scores · alerts ·      │
  │ source_health · data_flags · event_impact                           │
  └───────────────┬───────────────────────┬────────────────────────────┘
                  ▼                       ▼
          SCORING ENGINE           EVENT-IMPACT STUDY
          factors → lenses →       abnormal returns 1/3/5 days
          composite + catalyst ◄── by event type × market
          + risk flags + "why"
                  │
        ┌─────────┴──────────┐
        ▼                    ▼
  STREAMLIT DASHBOARD   PHONE ALERTS (ntfy)
  rankings, stock       instant alerts for watchlist,
  pages, news feed,     morning brief 07:30 UK,
  data health           /rank /stock /news commands
```

### Runs entirely on GitHub — nothing runs on your PC

| Piece | Where it lives | How |
|---|---|---|
| **Code** | `main` branch | Public repo `x25237489-cpu/investify` |
| **Scheduled jobs** | **GitHub Actions** (free, unlimited minutes for public repos) | Cron workflows: news ~every 10 min, prices hourly in market hours, fundamentals + scores nightly, morning brief 07:30 UK |
| **Database** | `data` branch | Each job downloads the SQLite file, updates it, commits it back. Keeps `main` clean; full history of every refresh |
| **Dashboard** | **GitHub Pages** — https://x25237489-cpu.github.io/investify/ | A static site (HTML + JavaScript + JSON) rebuilt by Actions after every refresh. Opens on your phone from anywhere |
| **Phone alerts** | ntfy push, sent from Actions | Topic name stored as an encrypted **repository secret** |
| **Your watchlist / holdings** | Encrypted repository secret, never in public files | Used only to decide alerts; the public site shows general rankings and news only |

**Honest limits of GitHub-only:**
- GitHub's scheduler can run late by 5–15+ minutes when busy, so news arrives in **~10–20 minutes**, not 1–2.
- Some sites rate-limit or block cloud servers (Yahoo sometimes does); every source has a fallback and a health check.
- The repo and Pages site are **public** — scores, news and data are visible to anyone with the link. Personal data stays in secrets.
- GitHub pauses scheduled workflows in a repo with no activity for 60 days; the jobs commit data regularly, which counts as activity.

---

## 3. Tech stack

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.12 | Best finance/data/AI ecosystem; already installed |
| Database | SQLite via SQLAlchemy 2, stored on the repo's `data` branch | Zero setup, free, versioned |
| Data | pandas, numpy | Factor maths |
| HTTP / scraping | httpx, selectolax, feedparser | Fast, polite, testable |
| Market data | yfinance (+ cross-check sources) | Best free LSE/ISE coverage |
| Dedupe | rapidfuzz | Fuzzy headline matching |
| AI | Rule classifier (default) · Ollama local model (free) · Claude Haiku 5.5 (`claude-haiku-5-5`, optional) | Works with no key; upgrade any time |
| Scheduling | GitHub Actions cron workflows | Runs in the cloud for free; nothing on your PC |
| Dashboard | Static site on GitHub Pages (HTML + Tailwind + Plotly.js, generated by Python/Jinja) | Fast, free, works on any phone, no server |
| Alerts | ntfy push from GitHub Actions; Telegram optional | Free, instant on your phone, no keys |
| Config | pydantic-settings + `.env` | Keys never in code |
| Tests | pytest, saved fixtures (no network in tests), respx for HTTP mocks | Reliable, repeatable |
| Quality | ruff (lint/format), mypy (types) | Clean code for Codex to commit |

---

## 4. Project structure

```
Investify/
├── PLAN.md                  ← this file
├── README.md                ← how to install, configure, run
├── pyproject.toml
├── .env.example             ← every setting, no secrets
├── .gitignore               ← excludes .env, data/, *.db, caches
├── investify/
│   ├── config.py
│   ├── cli.py               ← `investify run | refresh | rank | backfill | health`
│   ├── scheduler.py
│   ├── db/                  ← models.py, session.py, migrations
│   ├── universe/            ← ticker lists + name aliases per market
│   ├── sources/
│   │   ├── base.py          ← Source interface, retry, rate-limit, cache
│   │   ├── yahoo.py  stockmarketapi.py  companies_house.py  edgar.py
│   │   ├── investegate.py  lse_news.py  euronext_dublin.py
│   │   ├── ngx.py  kobo.py
│   │   ├── rss.py  google_news.py  marketaux.py
│   │   └── macro/           ← boe.py  ecb.py  cbn.py
│   ├── quality/             ← crosscheck.py  health.py
│   ├── news/                ← dedupe.py  linker.py  classify_llm.py
│   │                          classify_rules.py  pipeline.py
│   ├── scoring/             ← factors.py  lenses.py  composite.py
│   │                          catalyst.py  risk.py  explain.py
│   ├── impact/              ← event_study.py
│   └── alerts/              ← telegram.py  rules.py  brief.py
├── .github/workflows/       ← scheduled jobs (news, prices, nightly, brief, deploy site)
├── site/                    ← static dashboard templates → built to GitHub Pages
├── docs/investor-playbook.md← the ten investors' strategies → app rules
├── tests/                   ← unit + fixtures/ (saved HTML/JSON)
└── data/                    ← SQLite DB (git-ignored on main; lives on the `data` branch)
```

---

## 5. Data sources — primary and fallback

| Data | Market | Primary | Fallback / cross-check | Refresh |
|---|---|---|---|---|
| Regulatory news | UK | Investegate | LSE "Today's News" | ~10 min (07:00–18:00 UK) |
| Regulatory news | IE | Euronext Dublin + EDGAR (US-listed Irish cos) | Google News RSS | 2 min |
| Regulatory news | NG | NGX corporate disclosures | Nairametrics/Proshare RSS | 5 min (10:00–14:30 WAT market hours + after) |
| Prices | UK/IE | yfinance (~15 min delay) | stockmarketapi.ai | 15 min in market hours |
| Prices | NG | NGX daily price list | Kobo Terminal | 15 min / end of day |
| Fundamentals | UK/IE | yfinance | stockmarketapi.ai, Companies House, EDGAR | Nightly |
| Fundamentals | NG | AI-extracted from company reports on NGX | Kobo / NGX Data Portal | On new report |
| Media news | All | RSS feeds | Google News RSS, Marketaux | 2 min |
| Macro | All | BoE, ECB, CBN, ONS, CSO, NBS | — | Hourly / on release |

**Ground rules:** low request rates, caching, respect each site's terms, generic User-Agent. SEC EDGAR requires a contact User-Agent — set by you in `.env` (`SEC_USER_AGENT`), never hard-coded.

---

## 6. Scoring engine

All factors are **percentile ranks (0–100) within each market**, sector-neutral where it makes sense — Nigerian banks are never compared directly to UK tech.

**Universe filter:** minimum market cap and minimum average daily traded value per market (thin NGX stocks are flagged, not silently ranked high).

| Factor | Inputs |
|---|---|
| **Value** | Earnings yield (EBIT/EV), free-cash-flow yield, book-to-market |
| **Quality** | ROCE, gross-margin stability (5y), net debt/EBITDA (lower better), Piotroski F-score |
| **Growth** | Revenue and EPS 3-year CAGR, PEG |
| **Momentum** | 12-month return excluding last month; 6-month return |
| **Income** | Dividend yield, dividend cover, years of unbroken payments |
| **Magic Formula** | rank(EBIT/EV) + rank(EBIT / (net working capital + net fixed assets)); excludes financials & utilities |
| **Catalyst (news)** | Σ direction × materiality × confidence × learned event weight × e^(−age / 5 days) |

**Investor lenses** — defined rule-by-rule in **[docs/investor-playbook.md](docs/investor-playbook.md)**, built from what each investor has written or said about their own method:

| Lens | Source investor(s) | Core of the rule |
|---|---|---|
| Buffett–Munger | Buffett, Munger | Sustained ROE/ROCE ≥ 15%, low debt, owner-earnings yield, capital allocation, red-flag filter |
| Graham Defensive | Graham | The 7 tests from *The Intelligent Investor* ch. 14; net-nets flagged |
| Lynch GARP | Lynch | Six-category classification, PEG, insider buying, inventory warning |
| Magic Formula | Greenblatt | Rank(EBIT/EV) + Rank(EBIT / (NWC + net fixed assets)), ex-financials/utilities |
| Templeton Contrarian | Templeton | Quality stocks at maximum pessimism, compared across countries in common currency |
| Smith Quality | Terry Smith | ROCE ≥ 20%, gross margin ≥ 50%, cash conversion ≥ 90%, interest cover, FCF yield |
| Momentum / Quant | Simons | 12-1 momentum, earnings drift, backtested signals |
| Balanced (default) | all | Blend; weights shift with Marks's market temperature and Druckenmiller's macro regime |

**Market-wide tools:** Market temperature gauge (Marks), macro regime panel (Druckenmiller), red-flag scanner (Munger), event-impact insights (Simons).

**Risk flags (shown, not hidden):** high leverage, falling earnings, low liquidity, Altman Z distress zone, stale data, sources disagree.

**Currency:** every return shown in local currency **and** GBP/USD — essential for naira stocks.

**Explainability:** each ranked stock carries a generated "why" line, e.g.
*"#3 in UK Quality — ROCE 24% (top 8%), net cash, 11 years of rising dividends; director bought £420k on 2 Dec."*

---

## 7. News intelligence pipeline

1. **Ingest** from all news sources → raw items with timestamp, source, URL, text.
2. **De-duplicate** — URL hash + fuzzy headline match (rapidfuzz) → one *event* per story, with all sources attached. Official announcement is marked canonical.
3. **Entity link** — alias table (ticker, full name, short names, common misspellings) + AI fallback → affected tickers, including obvious peers/suppliers.
4. **Classify** each event:
   - `event_type`: results, trading update, profit warning, guidance change, M&A/takeover, dividend change, director dealing, buyback, capital raise, management change, regulatory/legal, contract win, macro (rates/FX/inflation/oil), other
   - `direction` (−1/0/+1), `materiality` (1–5), `confidence` (0–1)
   - `summary`: two plain-English lines — what happened, why it matters
   - Claude Haiku when an API key is set; otherwise the free rule-based classifier (keyword + pattern rules tuned to RNS/NGX headline conventions).
5. **Store + score** → updates the catalyst factor immediately.
6. **Alert** if the event hits your watchlist/holdings and passes your threshold (default: materiality ≥ 3, or any profit warning/takeover).

**Event-impact study (the learning loop):** for every event, compute the stock's abnormal return vs its market index (FTSE All-Share, ISEQ, NGX ASI) at +1, +3, +5 trading days. Aggregate by `event_type × market` → learned weights that replace the starting guesses once there is enough history (with a minimum sample size, shrunk toward the prior).

---

## 8. Dashboard (static site on GitHub Pages)

| Page | Contents |
|---|---|
| **Home** | Market snapshot (FTSE 100, ISEQ, NGX ASI, GBP/NGN, EUR/GBP), today's top events, your watchlist movers |
| **Rankings** | Market selector · lens selector · sortable table with scores, sparkline, risk flags, "why" |
| **Stock** | Price chart with news events plotted on it, fundamentals (5y), factor radar, news timeline with AI summaries, your notes |
| **News feed** | Live events, filter by market/type/materiality, official vs media |
| **Watchlist & holdings** | Your positions, P/L in local and GBP, alert settings |
| **Insights** | Event-impact study results — "what actually moves NGX stocks" |
| **Data health** | Source status, last update, cross-check disagreements, coverage per market |

Clean dark/light theme, consistent colours, mobile-first — open it on your phone from anywhere. The public site shows rankings and news only; the Watchlist page reads your list from your phone's local storage, so it is never published.

---

## 9. Phone alerts (ntfy by default; Telegram bot optional)

- Instant alerts for material events on your stocks (with "why it matters" + link to the official announcement)
- **Morning brief** at 07:30 UK: overnight events, results due today, macro calendar, watchlist moves
- Telegram-only extras (if enabled) — commands: `/rank uk quality`, `/stock VOD.L`, `/news`, `/watch TICKER`, `/health`
- Source-down warnings

---

## 10. Build milestones

Each milestone ends with tests passing and something you can run.

**Progress (6 Dec 2026):** First slice shipped — FTSE 350 universe, Yahoo data with currency conversion, all playbook lenses + red flags, static dashboard on Pages, nightly GitHub Actions build, offline test suite. Covers most of M0–M3 (no SQLite store yet — not needed until the news engine in M4).

| # | Milestone | Done when |
|---|---|---|
| **M0** | Foundation — project scaffold, config, database models, CLI, logging, test harness, `.gitignore`, README | `pytest` green; `investify health` runs |
| **M1** | UK data — universe (FTSE 350 + liquid AIM), yfinance adapter, cross-check adapter, nightly fundamentals, price refresh, data-quality flags | UK fundamentals for 300+ stocks stored; disagreements reported |
| **M2** | Scoring — all factors, Magic Formula, lenses, risk flags, explanations | `investify rank uk --lens buffett` prints a sensible top 20 with reasons; factor maths unit-tested against hand-calculated cases |
| **M3** | Dashboard v1 — Home, Rankings, Stock, Data health | Site live at x25237489-cpu.github.io/investify, rebuilt automatically by Actions |
| **M4** | News engine — RNS + RSS ingestion, dedupe, linker, rule classifier, optional Claude classifier, catalyst score | New RNS appears tagged in the DB within 2 minutes |
| **M5** | Alerts — ntfy push from GitHub Actions (Telegram optional), watchlist rules, morning brief, health warnings | You receive a real alert on your phone |
| **M6** | Ireland — Euronext Dublin, EDGAR, ISEQ universe | Irish rankings + news live |
| **M7** | Nigeria — NGX prices + disclosures, Kobo fallback, AI extraction of fundamentals from reports, CBN rates + FX, NGN/GBP views | NGX rankings + news live; returns shown in NGN and GBP |
| **M8** | Learning loop — event-impact study, learned catalyst weights, Insights page | Insights page shows reaction stats per event type × market |
| **M9** | Polish — backtests per lens, notes, theming, performance, full README, workflow monitoring | Final review; handed to Codex |

---

## 11. Testing strategy

- **Unit tests** for all factor/score maths against hand-worked examples.
- **Parser tests** for every source using saved real HTML/JSON fixtures — no network needed, so tests never flake.
- **HTTP mocking** (respx) for retry, rate-limit and fallback behaviour.
- **Pipeline tests**: fixture news items → dedupe → link → classify → expected events.
- **Live smoke test** (`pytest -m live`, opt-in) that hits each real source once to confirm it still works.
- **Data-quality report** after each refresh: coverage %, stale records, cross-check disagreements.
- Lint (ruff) + type check (mypy) clean before each handoff.

---

## 12. Keyless by default

The app runs **with zero API keys**. Every source in the default setup is public and needs no sign-up:

| Need | Keyless default | Optional upgrade (if you ever want it) |
|---|---|---|
| UK/IE prices & fundamentals | yfinance | stockmarketapi.ai free key (extra cross-check) |
| Cross-check of fundamentals | Companies House **bulk accounts download** (free, no key) + SEC EDGAR + company reports | Companies House API key |
| Regulatory news | Investegate, LSE, Euronext Dublin, NGX public pages | — |
| Media news | RSS feeds + Google News RSS | Marketaux free key |
| Nigeria prices | NGX public daily price list | Kobo Terminal free key |
| AI news tagging | Built-in rule classifier, or a free local model via **Ollama** | Claude API key (best quality, pennies/day) |
| Phone alerts | **ntfy** (free app, no account — subscribe to a private random topic, kept in a repository secret) | Telegram bot |

The only thing you set is **`SEC_USER_AGENT`** — not a key, just a text header SEC asks for (a name and contact of your choice) when reading EDGAR.

**Never used:** leaked or shared "public" keys found online — they break the provider's terms, get revoked without warning, and would make the app unreliable.

Settings live in a local `.env` file, which is never committed.

---

## 13. Handoff to Codex (commit & publish)

- Commit everything **except**: `.env`, `data/`, `*.db`, caches, virtual env (all covered by `.gitignore`).
- Suggested commits: one per milestone (`M0: foundation`, `M1: UK data`, …).
- Optional: a GitHub Actions workflow running `ruff` + `pytest` (offline tests only) on every push.
- Keep the repository **private** — it's a personal tool and the scraped data is for personal use.

---

## 14. Honest limits of the free approach

- News arrives in **~10–20 minutes** (GitHub's scheduler), not milliseconds; prices are **~15 min delayed**. Fine for investing, not for day trading.
- yfinance is unofficial and occasionally breaks — mitigated by cross-check sources and health alerts.
- Nigerian fundamentals are the weakest data; AI extraction from reports closes most of the gap but should be spot-checked.
- Rankings are a research tool, not a guarantee — always read the underlying announcement before acting.
