# Investify

Personal investment research app that ranks stocks in the **UK** using the published methods of ten great investors, and watches market-moving news. Ireland and Nigeria remain on the roadmap. Built entirely on free, keyless data, and runs entirely on GitHub.

**Live dashboard:** https://x25237489-cpu.github.io/investify/

## What it does today (UK, FTSE 350)

Every weekday night GitHub Actions downloads prices and five years of accounts for the FTSE 350, scores every company through eight investor lenses, and republishes the dashboard.

| Lens | From | Idea |
|---|---|---|
| Balanced | all | Blend of the lenses below |
| Buffett–Munger | Buffett, Munger | High, steady returns on capital, low debt, owner earnings, no red flags |
| Magic Formula | Greenblatt | Rank on return on capital + earnings yield (as published) |
| Smith Quality | Terry Smith | ROCE, gross margin, cash conversion, interest cover |
| Graham Defensive | Graham | The seven tests from *The Intelligent Investor* |
| Lynch GARP | Lynch | (Growth + yield) vs P/E, by Lynch's six categories |
| Templeton Contrarian | Templeton | Quality stocks well below their highs |
| Momentum | Simons (systematic) | 12-month momentum, 6-month return, 200-day trend |

Plus a **red-flag scanner** (Munger's "invert"), and every score shows the checks behind it.
The rules come from [docs/investor-playbook.md](docs/investor-playbook.md); the roadmap is in [PLAN.md](PLAN.md).

## How it runs

| Workflow | When | What |
|---|---|---|
| `Rankings + site` | 05:30 UTC Tue–Sat, on demand, and on code pushes | Download → score → publish to Pages; alert when a stock enters the UK Balanced top ten. A bad run (e.g. data source blocked) fails and leaves the last good site up |
| `Intraday quotes` | Every 15 min, Mon–Fri 07:00–16:59 UTC | Price, day change, day range, volume and intraday chart for every stock (~15–30 min behind the market); one late-day digest of the strongest gainers above 3% |
| `UK news` | About every 10 min on weekdays; hourly otherwise | Public RNS and RSS headlines, 30-day timeline, significant news alerts, and a weekday morning top-five Balanced summary |
| `Tests` | Every push | Offline unit tests |

**Searching a company** shows: today's price and intraday chart, past-year chart, scores and checks under all 8 lenses, red flags, ~30 key ratios, a year-by-year financials table, full financial statements (TradingView widget), and a linked news timeline with the reason each item may matter. Companies outside the FTSE 350 can be looked up by LSE ticker (financials + external news links, no scores).

News uses Investegate's official RNS listing plus the public BBC Business and City AM RSS feeds. Reuters and Sharecast feeds currently deny scripted access; Proactive does not expose a confirmed public RSS feed. The app does not bypass their restrictions. Headlines are classified by rules by default; `ANTHROPIC_API_KEY` is an optional secret and any API error falls back to the rules.

To receive private phone alerts, subscribe in the ntfy app to a hard-to-guess topic and set the GitHub Actions repository secret `NTFY_TOPIC` to that topic name. No fixed watchlist is needed: alerts follow the current UK rankings, significant company news (materiality 4–5 or profit warning/takeover), and fresh daily price gainers. The morning summary runs at 07:30 London time on weekdays; the price summary runs after 16:30 London time when a fresh quote is available. If the secret is absent, alerts are skipped. Optional `WATCHLIST` still enables private company-specific Google News candidates. The published news file stores only keyed hashes of sent alert IDs.

Run it by hand: **Actions → Rankings + site → Run workflow** (optionally limit to the first N stocks).

**Pages source:** *Settings → Pages → Build and deployment → Source: **GitHub Actions***.

## Local development (optional)

```bash
python -m venv .venv && .venv/Scripts/pip install -e ".[dev]"   # Windows path shown
pytest -q
investify run uk --limit 20 --cache data/cache --out _site/data
investify site --out _site && python -m http.server -d _site 8000
```

## Data

Prices and accounts: Yahoo Finance via `yfinance` (free, unofficial). Index members: Wikipedia, with a committed fallback list. All money is converted to GBP before any ratio (e.g. companies reporting in USD or EUR). Missing data is shown as missing, never guessed.

Not financial advice. A personal research tool.
