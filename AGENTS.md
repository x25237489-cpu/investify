# AGENTS.md — Investify handoff

Read this first. It is the working brief for any agent (Codex, Claude) continuing this project.
Deeper context: [PLAN.md](PLAN.md) (roadmap) and [docs/investor-playbook.md](docs/investor-playbook.md)
(the rules every score comes from).

## 1. What this is

A **personal** investment research app for its owner. It ranks stocks in the **UK** (done), **Ireland**
and **Nigeria** (to do) using the published methods of ten great investors, and will watch market-moving
news. Hard requirements from the owner:

- **Runs entirely on GitHub.** GitHub Actions does all work; GitHub Pages hosts the dashboard. The owner's
  PC must never need to be on.
- **Free and keyless.** No paid data, no API keys required. Optional upgrades must stay optional.
- **Phone-first.** The owner uses the site on a phone: https://x25237489-cpu.github.io/investify/
- **Search any company** and see everything: price today, scores under every lens, checks, red flags,
  ratios, yearly financials, full statements, news.
- **Honest data.** Missing data is shown as missing, never guessed. Every adjustment is explained on the
  stock's page (`notes`).
- Repo is **public**: never publish personal data (watchlist/holdings go in repo secrets or the phone's
  local storage only). Never commit `.env`, `data/`, `_site/`.

## 2. Current state (6 Dec 2026, after UK news milestone)

| Area | Status |
|---|---|
| UK universe: FTSE 100 + 250 from Wikipedia, fallback `investify/universe/uk.csv` | ✅ |
| Yahoo (yfinance) download: 4–5 yrs annual statements + 3 yrs prices, retries, cache | ✅ |
| Metrics: ROCE/ROE, Greenblatt ROC & EY, margins, cash conversion, PEG, Lynch ratio, Piotroski, Altman Z, momentum, drawdowns… | ✅ |
| 8 lenses + Munger red flags, with checks and reasons (`investify/lenses.py`) | ✅ |
| Static dashboard (`site/`): ranking list, lens chips, search, sector filter, stock detail sheet | ✅ |
| Intraday quotes every 15 min in market hours (`investify/quotes.py`, `quotes.yml`) | ✅ manual GitHub run succeeded |
| Nightly rankings + Pages deploy (`rankings.yml`) | ✅ manual GitHub run succeeded; `uk.json` has 350 listings and 246 scored |
| Tests (46, offline) + CI (`tests.yml`) | ✅ |
| **GitHub Pages source = "GitHub Actions"** | ✅ verified via GitHub API |
| News engine | ✅ public RNS/RSS feed, 30-day timeline, catalyst hook, ntfy phone delivery tested |
| Ireland, Nigeria, macro panel, market temperature, event-impact study | ❌ later |

**Immediate next tasks:** ntfy is subscribed and a test alert reached the owner's phone. Dynamic UK
alerts use top-ranked stocks, significant news, and daily gainers without a fixed watchlist. Verify
the scheduled alerts after deployment, then build M6 Ireland and M7 Nigeria: both market buttons remain
disabled until their data and scoring pipelines are live. The UK site and JSON files are published on Pages.

## 3. Layout

```
investify/
  universe/__init__.py   FTSE 350 list (Wikipedia) + snapshot fallback; Listing.is_fund (investment trusts)
  sources/yahoo.py       YahooSource: company(), price_history(), fx_rates(); STATEMENT_FIELDS mapping
  metrics.py             compute_metrics(): all measurements, currency conversion, data notes
  lenses.py              score_market(): 8 lenses, red_flags(), lynch_category(), LENSES specs
  pipeline.py            run_uk(): universe → download → metrics → lenses → _site/data/uk.json; health_ok()
  quotes.py              build_quotes(): 5-min intraday bars → _site/data/quotes-uk.json
  news/                  public RNS/RSS ingestion, dedupe, linking, rules, rolling 30-day JSON
  alerts/ntfy.py         optional phone alerts; HMAC sent IDs preserve watchlist privacy
  cli.py                 `investify run uk | quotes | site | snapshot-universe`
site/                    index.html, app.js (vanilla JS, no build step), style.css — copied into _site/
.github/workflows/       rankings.yml (nightly 05:30 UTC Tue–Sat + manual + on push), quotes.yml
                         (*/15 07–16 UTC Mon–Fri), news.yml (~10 min weekdays, hourly otherwise), tests.yml
tests/                   helpers.py builds synthetic companies with hand-checkable numbers
docs/investor-playbook.md
```

Data flow: each workflow builds a full `_site/` and deploys it with `actions/deploy-pages`. Because a
deploy replaces the whole site, every workflow first **downloads the currently published JSON files from
the Pages URL** and includes them (quotes job keeps `uk.json`; rankings job keeps `quotes-uk.json`). Any new
workflow that deploys must do the same for every data file, or it will wipe them. All deploying workflows
share `concurrency: group: pages`.

## 4. Conventions

- Python 3.12, `pip install -e ".[dev]"`, `pytest -q`, `ruff check investify tests --select E9,F`.
- Tests are **offline** (synthetic data / saved fixtures). Anything hitting the network is marked
  `@pytest.mark.live` and excluded by default.
- Every money value is converted to **GBP** before any ratio. `major_unit()` handles pence (`GBp`).
- Scores are percentile ranks **within one market**, 0–100. A stock missing >40% of a lens's weight is
  left unscored ("not enough data"), never scored on guesses.
- Every rule must trace to `docs/investor-playbook.md`. If you change a rule, update the playbook.
- JSON output goes through `pipeline.clean()` (NaN/inf → null). The site must tolerate nulls everywhere.
- Frontend: vanilla JS, no frameworks, no build step, no external scripts except TradingView's financials
  widget. Must work at 412 px width. Escape all text with `esc()`.

## 5. Lessons already learned (don't regress these)

1. **Currencies:** many LSE stocks report in USD/EUR/CAD/GEL but trade in pence. Convert statements with
   FX from yfinance (`EURGBP=X`); missing pairs go via USD (`GEL=X`). Covered by tests.
2. **One-off gains:** Yahoo's `EBIT` includes non-operating items (Genus: £210m settlement). We use
   `Operating Income` as EBIT, `Normalized Income` as net income, and strip large "Other Non Operating
   Income Expenses" after tax. A note is added to the stock.
3. **Banks/insurers:** ROCE, EBIT, EBITDA, FCF and cash conversion are meaningless — set to null for
   financials; quality uses ROE; Buffett value uses 1/PE; Graham's balance-sheet test counts as *not
   passed* (no free point); Greenblatt and Smith exclude them.
4. **Growth from a weak base year:** growth uses 2-year averages at each end; EPS growth more than 15 pts
   above sales growth is capped at sales growth + 10 pts (Tesco case).
5. **Lynch cyclicals:** low P/E on a cyclical often means peak earnings → score × 0.75 and a check line.
6. **Investment trusts** (sectors "Investment Trusts", "Closed End/Equity/Collective Investments") are not
   ranked — they're valued on NAV.
7. **TradingView free widgets:** the *financials* widget works for LSE symbols (`LSE:TSCO`). Price,
   chart, symbol-info and news (timeline) widgets do **not** show LSE data ("only available on
   TradingView" / "no stories"). Don't re-add them; prices come from our quotes job.
8. **yfinance threads** can hit `database is locked`; `price_history()` retries missing tickers one by
   one.
9. Headless Edge screenshots (`--screenshot`) don't wait for iframes; use Playwright with
   `channel="msedge"` to check the site visually at 412 px.

## 6. News engine specification (PLAN.md §7, milestone M4–M5)

Goal: on every stock page a **news timeline** with "why it matters"; a **"Today's news"** view on the home
page; **phone alerts** for important events on the owner's watchlist. All free, keyless, on GitHub.

**Sources (poll every ~10 min via a new `news.yml`, 07:00–18:00 UK on weekdays, hourly otherwise):**
- RNS (official announcements): Investegate — company pages `https://www.investegate.co.uk/company/{EPIC}`
  are confirmed to work; also its "today's announcements" listing. Polite: one listing request per run,
  per-company pages only when needed, generic User-Agent, respect robots/terms.
- Media RSS: City AM, Reuters UK business (if available), BBC Business, Proactive, Sharecast, plus Google
  News RSS per company only for the watchlist (rate-limited — Google returns 429 to scripts quickly).

**Current source availability:** public BBC Business and City AM RSS work. Reuters returns 401, Sharecast
returns 403, and no confirmed public Proactive RSS feed was found; do not bypass their restrictions.
Google News watchlist queries are private alert candidates and must never be published in Pages JSON.

**Storage:** keep it simple and Pages-compatible: `_site/data/news-uk.json` holding the last ~30 days of
events (rolling window), carried forward between runs by downloading the published file first (same
pattern as §3). No database needed yet.

**Pipeline (`investify/news/`):**
1. `ingest.py` — fetch items → `{id, source, url, title, published_at, summary_text}`; `id` = hash of URL.
2. `dedupe.py` — exact URL + fuzzy title (`rapidfuzz` ratio ≥ 90) → one event, official RNS canonical.
3. `linker.py` — match to tickers via EPIC in RNS URLs/titles, then alias table (company name variants
   built from the universe: strip "plc", "Group", "Holdings").
4. `classify_rules.py` (default, free) — RNS headline conventions → `event_type` (results, trading
   update, profit warning, guidance, M&A/offer, director dealing/PDMR, buyback, dividend, capital raise,
   board change, contract, regulatory, other), `direction` (−1/0/+1), `materiality` (1–5), `confidence`.
   Keyword patterns e.g. "profit warning", "below expectations" → −1, 5; "ahead of expectations" → +1, 4;
   "Rule 2.7"/"firm offer" → takeover, 5; "Transaction in Own Shares" → buyback, 1;
   "Director/PDMR Shareholding" → director dealing (buy +1 / sell −1, 2–3). Write table-driven tests.
5. Optional `classify_llm.py` — only if `ANTHROPIC_API_KEY` repo secret exists; model `claude-haiku-5-5`;
   must fall back to rules on any error. Never required.
6. Output per event: `{id, tickers, title, url, source, official, published_at, event_type, direction,
   materiality, confidence, why}` where `why` is a 1–2 line plain-English explanation.

**Scoring hook:** add `catalyst` to `lenses.py`: Σ direction × materiality × confidence ×
e^(−age_days/5); use in Balanced (10%) and complete Templeton's third check (news sentiment at extreme
pessimism: 30-day sentiment in bottom 10%).

**Site:** stock page "News" section → timeline from `news-uk.json` (keep the external links below it);
home page tab "Today's news" filterable by type/materiality; event badges on ranking rows.

**Alerts (`investify/alerts/`):** ntfy (`https://ntfy.sh/<topic>`), topic in repo secret `NTFY_TOPIC`,
watchlist tickers in repo secret `WATCHLIST` (comma-separated). Send when an event hits the watchlist with
materiality ≥ 3 or type in {profit warning, takeover}. Keep a sent-id list in the published JSON to avoid
duplicates. Also a 07:30 UK morning brief. If secrets are absent, skip alerts silently.

**Owner update (6 Dec 2026):** the owner chose dynamic alerts for both investor rankings and daily price
moves, with significant news across the covered UK universe; a fixed watchlist is no longer required.
`NTFY_TOPIC` alone enables them. The weekday 07:30 London brief lists the Balanced top five; a new
entrant to the top ten triggers one ranking digest per day; fresh daily gainers of at least 3% trigger
one late-day digest after 16:30 London. Materiality 4–5 news or profit warning/takeover triggers a timely
news digest. Optional `WATCHLIST` still provides private company-specific Google News candidates.

**Done when:** a real RNS appears on the site, tagged, within ~20 min of release; tests cover dedupe,
linking and every classifier rule; a test alert reaches the owner's phone.

## 7. If GitHub runs fail

- Yahoo blocks/rate-limits: lower batch size, add `time.sleep`, set a browser-like session via
  `curl_cffi` (yfinance supports `session=`), or reduce universe for a test (`limit` input on the
  workflow). The health check refuses to publish if < 50% scored, so the old site stays up.
- Wikipedia layout change: universe falls back to the committed snapshot automatically; refresh it with
  `investify snapshot-universe`.
- Pages deploy errors: confirm Settings → Pages → Source = GitHub Actions and that the workflow has
  `pages: write` and `id-token: write`.

## 8. Roadmap after news

M6 Ireland (Euronext Dublin + SEC EDGAR for US-listed Irish firms; set `SEC_USER_AGENT` secret) →
M7 Nigeria (NGX daily price list + disclosures; returns in NGN and GBP; CBN rates/FX) → macro regime panel
(Druckenmiller) and market temperature (Marks) → event-impact study (Simons) → backtests per lens.
Each new market gets its own JSON (`ie.json`, `ng.json`) and the disabled market buttons in
`site/index.html` get enabled.

## 9. Git

Commit per milestone with clear messages; keep `main` deployable (tests green). End commit messages with
the attribution line your tooling requires. Not financial advice — keep that line in the site footer.
