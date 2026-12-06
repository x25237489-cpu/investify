# Investify

Personal investment research app that ranks stocks in the **UK, Ireland and Nigeria** using the published methods of ten great investors, and (coming next) watches market-moving news. Built entirely on free, keyless data, and runs entirely on GitHub.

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
| `Rankings + site` | 05:30 UTC Tue–Sat, on demand, and on code pushes | Download → score → publish to Pages. A bad run (e.g. data source blocked) fails and leaves the last good site up |
| `Intraday quotes` | Every 15 min, Mon–Fri 07:00–16:59 UTC | Price, day change, day range, volume and intraday chart for every stock (~15–30 min behind the market) |
| `Tests` | Every push | Offline unit tests |

**Searching a company** shows: today's price and intraday chart, past-year chart, scores and checks under all 8 lenses, red flags, ~30 key ratios, a year-by-year financials table, full financial statements (TradingView widget), and links to official RNS announcements and news. Companies outside the FTSE 350 can be looked up by LSE ticker (financials + news links, no scores).

Run it by hand: **Actions → Rankings + site → Run workflow** (optionally limit to the first N stocks).

**One-time setting:** *Settings → Pages → Build and deployment → Source: **GitHub Actions***.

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
