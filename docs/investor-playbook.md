# The Investor Playbook

**What the world's best investors have said about their own strategy, and how Investify turns each idea into rules a computer can check.**

This is the starting point for the app. Every ranking lens, score and alert comes from something one of these investors wrote or said. If a rule isn't on this page, it isn't in the app.

---

## How to read this

For each investor:
- **Record:** why they're on the list. Figures are the commonly cited ones; sources vary slightly.
- **In their own words:** where they explained their method (letters, books, memos, interviews).
- **Core principles:** what they actually do.
- **Investify rules:** the principles turned into measurable checks.
- **Can't be automated:** what the app *can't* do, stated plainly.

---

## The ten

| # | Investor | Style | Primary sources |
|---|---|---|---|
| 1 | Warren Buffett | Quality at a fair price, long holding | Berkshire Hathaway shareholder letters (1965 onward), annual meetings |
| 2 | Charlie Munger | Great businesses, avoiding mistakes | *Poor Charlie's Almanack*, Daily Journal and Berkshire meetings, speeches |
| 3 | Benjamin Graham | Value, margin of safety | *The Intelligent Investor* (1949, rev. 1973), *Security Analysis* (1934) |
| 4 | Peter Lynch | Growth at a reasonable price | *One Up on Wall Street* (1989), *Beating the Street* (1993) |
| 5 | Joel Greenblatt | Magic Formula (quality + cheapness, ranked) | *The Little Book That Beats the Market* (2005), magicformulainvesting.com |
| 6 | Sir John Templeton | Global contrarian, maximum pessimism | Templeton Growth Fund reports, *The Templeton Touch*, interviews |
| 7 | Terry Smith | Quality compounders (UK) | Fundsmith annual owner's letters, *Investing for Growth* (2020) |
| 8 | Howard Marks | Risk, cycles, second-level thinking | Oaktree memos (1990 onward), *The Most Important Thing* (2011), *Mastering the Market Cycle* (2018) |
| 9 | Stanley Druckenmiller | Macro and liquidity, concentrated bets | Interviews and talks (Lost Tree Club 2015, Sohn, Bloomberg) |
| 10 | Jim Simons | Quantitative, data-driven | Talks (TED 2015, Numberphile, MIT); Zuckerman, *The Man Who Solved the Market* (2019) |

---

### 1. Warren Buffett

**Record:** Berkshire Hathaway's book value and share price compounded at roughly 20% a year from 1965 to 2024, about double the S&P 500.

**In their own words:** "It's far better to buy a wonderful company at a fair price than a fair company at a wonderful price." (1989 letter) · "Be fearful when others are greedy and greedy when others are fearful." (1986 letter) · "Our favorite holding period is forever." (1988 letter) · "Owner earnings" defined in the 1986 letter.

**Core principles**
1. Durable competitive advantage (a "moat") shown by consistently high returns on capital.
2. Consistent, predictable earnings: no wild swings.
3. Little or no debt.
4. Honest, capable management that allocates capital well: sensible buybacks, no empire-building.
5. Buy at a fair price relative to *owner earnings* (cash the business really generates).
6. Stay inside your circle of competence; hold for years.

**Investify rules**
| Principle | Check |
|---|---|
| Moat | ROE ≥ 15% **and** ROCE ≥ 15% in ≥ 7 of the last 10 years (or all available years) |
| Consistency | Standard deviation of operating margin over 5–10 years in the lowest third of the market |
| Low debt | Net debt / EBITDA ≤ 1.5, or net cash |
| Owner earnings | Owner earnings ≈ net income + depreciation − maintenance capex (approximated by total capex); yield ≥ market median |
| Capital allocation | Shares outstanding flat or falling over 5 years; retained earnings turned into market value (5-year increase in market cap ≥ 5-year retained earnings) |
| Contrarian entry | Bonus when a high-quality stock is down ≥ 20% from its 52-week high on negative sentiment that is *not* about the business's fundamentals |

**Can't be automated:** judging management integrity, and how durable a moat really is. The app flags candidates; you judge.

---

### 2. Charlie Munger

**Record:** His partnership compounded at about 19.8% a year from 1962 to 1975. As Berkshire's vice-chairman, he pushed it from buying "cigar butts" to buying quality.

**In their own words:** "A great business at a fair price is superior to a fair business at a great price." · "Invert, always invert" (borrowed from Jacobi): work out what would make an investment fail, then avoid that.

**Core principles**
1. Quality first: high returns on capital sustained for a long time.
2. **Inversion:** avoid stupidity rather than seek brilliance. Look for reasons to say no.
3. Concentrate in a few great ideas, and sit still.
4. Use many mental models (incentives, psychology, economics).

**Investify rules**
| Principle | Check |
|---|---|
| Quality | ROCE ≥ 20% sustained over 5 years scores highest |
| Inversion ("red-flag" filter) | Automatic warning on: rising debt alongside falling margins; receivables or inventory growing much faster than sales; repeated share issuance; auditor change or qualified accounts; profit warnings in the last 12 months; director selling clusters |
| Concentration | Watchlist view shows conviction: top 10 ideas only, not 200 |

**Can't be automated:** reasoning across mental models. The red-flag filter is the part the app can automate.

---

### 3. Benjamin Graham

**Record:** Graham-Newman returned roughly 20% a year from 1936 to 1956. He taught Buffett and is regarded as the founder of value investing.

**In their own words:** *The Intelligent Investor* gives explicit numeric tests. Chapter 14 sets out the defensive investor's criteria, and "Mr. Market" and "margin of safety" (chapter 20) are his ideas.

**Core principles**
1. Margin of safety: pay well below what the business is worth.
2. Mr. Market is moody: use his prices, don't follow his mood.
3. Strict, numeric tests rather than stories.

**Investify rules: Graham's defensive checklist (adapted to each market's size)**
| Graham test | Check |
|---|---|
| Adequate size | Top 70% of the market by revenue |
| Strong financial condition | Current ratio ≥ 2 **and** long-term debt ≤ net current assets (industrials) |
| Earnings stability | Positive earnings in each of the past 10 years (or all available years) |
| Dividend record | Uninterrupted dividends for the longest available history (Graham asked for 20 years) |
| Earnings growth | 3-year average EPS up ≥ 33% over 10 years |
| Moderate P/E | P/E ≤ 15 on 3-year average earnings |
| Moderate price to assets | P/B ≤ 1.5, **or** P/E × P/B ≤ 22.5 |
| Deep value: "net-net" | Price < ⅔ of net current asset value (very rare; flagged as a special situation) |

Score = number of tests passed (0–7), plus the valuation discount.

**Can't be automated:** nothing major. Graham's rules are the most mechanical of the ten. Some don't suit banks, so financials get adjusted tests.

---

### 4. Peter Lynch

**Record:** Fidelity Magellan returned about 29% a year from 1977 to 1990, one of the best mutual-fund records ever.

**In their own words:** *One Up on Wall Street* sets out six stock categories and the PEG idea: "The P/E ratio of any company that's fairly priced will equal its growth rate."

**Core principles**
1. Know what you own; be able to explain it in two minutes.
2. Put every stock in one of six categories, because each needs a different test.
3. Growth at a reasonable price: P/E around or below the growth rate.
4. Clean balance sheet; insiders buying; the company buying back shares.
5. Warning signs: inventory growing faster than sales, "diworsification" (unrelated acquisitions), hot stocks in hot industries.

**Investify rules**
| Principle | Check |
|---|---|
| Six categories (auto-classified) | **Slow grower** (EPS growth < 5%) · **Stalwart** (5–12%) · **Fast grower** (> 15–20%) · **Cyclical** (high earnings volatility tied to the economy or commodities) · **Turnaround** (losses → profit, or recovering from a drawdown) · **Asset play** (price < book or hidden assets) |
| PEG | PEG = P/E ÷ EPS growth rate; < 1 is good, < 0.5 is excellent. Lynch's dividend-adjusted version: (growth + yield) ÷ P/E ≥ 2 is excellent |
| Balance sheet | Debt / equity low for the category |
| Insiders | Director buying in the last 90 days scores a bonus (UK PDMR notices, NGX insider dealings) |
| Warning | Inventory growth > sales growth + 10 points |

**Can't be automated:** "know what you own" (that part is you). The app gives you the two-minute summary to start from.

---

### 5. Joel Greenblatt

**Record:** Gotham Capital returned about 40% a year from 1985 to 2005 (as stated in his book). Afterwards he published a simplified, fully mechanical version.

**In their own words:** *The Little Book That Beats the Market* gives the exact formula.

**Core principles**
1. Buy good businesses (high return on capital)...
2. ...at bargain prices (high earnings yield)...
3. ...ranked together, mechanically, and held patiently.

**Investify rules: the Magic Formula, as written**
| Step | Rule |
|---|---|
| Universe | Exclude financials and utilities; apply a minimum market cap |
| Return on capital | EBIT ÷ (net working capital + net fixed assets) |
| Earnings yield | EBIT ÷ enterprise value |
| Rank | Rank all stocks on each measure; add the two ranks; lowest combined rank is best |
| Portfolio (his method) | Buy the top 20–30, a few at a time; hold each about 1 year; rebalance |

**Can't be automated:** nothing; it's fully mechanical. The hard part, as Greenblatt says, is sticking with it through bad years. The app shows the long-run backtest so you can.

---

### 6. Sir John Templeton

**Record:** The Templeton Growth Fund compounded at about 14.5% a year from 1954 to 1992. He pioneered global investing, including in markets others avoided (Japan in the 1960s).

**In their own words:** "Bull markets are born on pessimism, grown on skepticism, mature on optimism, and die on euphoria." · "The time of maximum pessimism is the best time to buy." · His "16 rules for investment success".

**Core principles**
1. Search *worldwide* for bargains. This is directly relevant to looking at NGX next to London.
2. Buy at maximum pessimism: when news and prices are worst but the business is intact.
3. Compare price to *long-term* earning power, not this year's profit.
4. Diversify across countries and sectors.

**Investify rules**
| Principle | Check |
|---|---|
| Global bargain | Cross-market valuation table: P/E, EV/EBIT and dividend yield for each market *and in common currency* (GBP/USD) |
| Maximum pessimism | Stock ≥ 30% below its 3-year high **and** news sentiment over 30 days in the bottom 10% **and** quality score above median: flagged "Templeton candidate" |
| Long-term earning power | P/E on 5-year average earnings (smooths cycles), compared with the stock's own 10-year history |
| Market-level pessimism | Each market's aggregate valuation percentile vs its own history (FTSE All-Share, ISEQ, NGX ASI) |

**Can't be automated:** telling whether pessimism is *wrong* rather than justified. The quality filter helps, but you decide.

---

### 7. Terry Smith (UK)

**Record:** Fundsmith Equity beat the MSCI World for most of its history after launching in 2010. It has lagged in recent years, which Smith discusses openly in his letters.

**In their own words:** "Buy good companies. Don't overpay. Do nothing." Each annual owner's letter publishes the portfolio's ROCE, gross margin, operating margin, cash conversion and interest cover, compared with the market.

**Core principles**
1. Good companies: high return on capital *in cash*, high gross margins (pricing power), low capital needs, no reliance on debt.
2. Avoid cyclicals, heavy-asset businesses, and companies needing leverage to make returns.
3. Don't overpay, measured by free-cash-flow yield.
4. Do nothing: very low turnover.

**Investify rules: the Fundsmith dashboard, applied to each stock**
| Metric (from his letters) | Check |
|---|---|
| ROCE | ≥ 20% (the top quality tier) |
| Gross margin | ≥ 50% scores highest (pricing power) |
| Operating margin | ≥ 20% |
| Cash conversion | Free cash flow ÷ net income ≥ 90% |
| Interest cover | ≥ 15×, or net cash |
| Valuation | Free-cash-flow yield compared with the stock's history and the market |
| Exclusions | Banks, cyclicals, commodity producers marked "not Smith-eligible" |

**Can't be automated:** almost nothing. This is the most numeric quality approach, and it suits UK-listed companies well.

---

### 8. Howard Marks

**Record:** Co-founder of Oaktree Capital, one of the world's largest distressed-debt and credit investors. His memos are required reading for many professionals, Buffett included.

**In their own words:** Oaktree memos (free on oaktreecapital.com). "You can't predict. You can prepare." · "Being too far ahead of your time is indistinguishable from being wrong." · "Second-level thinking."

**Core principles**
1. Risk means permanent loss, not price swings.
2. Markets swing like a pendulum between greed and fear; know where you are in the cycle.
3. Second-level thinking: what's already priced in? Consensus views make no money.
4. Price is what matters: no asset is so good it can't be a bad buy, and few are so bad they can't be a good one.

**Investify rules**
| Principle | Check |
|---|---|
| Cycle ("market temperature") | Per market: valuation percentile vs history + breadth (% of stocks above their 200-day average) + news sentiment trend + credit/rate conditions → a gauge from **Cold** to **Hot** |
| Pendulum adjustment | When the gauge is Hot, rankings put more weight on quality and safety; when it's Cold, value and contrarian lenses gain weight |
| Priced-in check | Price reaction to news compared with the news's direction (good news + falling price = expectations were higher; this comes from the event-impact study) |
| Permanent-loss risk | Altman Z-score, interest cover and refinancing needs feed the risk flags |

**Can't be automated:** the judgement on where the cycle is. The gauge is a prompt, not an answer.

---

### 9. Stanley Druckenmiller

**Record:** Duquesne Capital returned about 30% a year from 1981 to 2010 with no losing year. Ran Soros's Quantum Fund, including the 1992 sterling trade.

**In their own words:** In talks and interviews (2015 Lost Tree Club speech, Sohn conferences, Bloomberg) he has repeatedly said that liquidity and central banks drive markets far more than earnings, that you should look 18–24 months ahead, concentrate when the odds are with you, and cut quickly when wrong.

**Core principles**
1. Liquidity and central banks move whole markets.
2. Think about where things will be in 18–24 months, not today.
3. Bet big when conviction is high; protect capital first.
4. Respect the price trend: don't fight it without a reason.

**Investify rules**
| Principle | Check |
|---|---|
| Liquidity regime | Per market: policy-rate direction (Bank of England, ECB, Central Bank of Nigeria), real rates, currency trend (GBP, EUR, **NGN**) → **Easing / Neutral / Tightening** regime label |
| Regime effect | In tightening regimes, rankings penalise leverage and long-duration growth; in easing regimes, cyclicals and growth gain weight |
| Currency | NGX returns always shown in GBP/USD too. Naira devaluation is a Druckenmiller-style macro risk |
| Trend | Price vs 200-day average and 6–12-month momentum as a confirmation signal |
| Macro news | Central-bank decisions, CPI and FX moves are first-class news events with their own alerts |

**Can't be automated:** his judgement on position size and timing. The app supplies the macro dashboard he'd look at.

---

### 10. Jim Simons

**Record:** Renaissance Technologies' Medallion Fund returned about 66% a year before fees (about 39% after fees) from 1988 to 2018, the best known record of any fund.

**In their own words:** Renaissance keeps its methods secret. Simons talked about the *philosophy* in interviews (TED 2015, Numberphile, MIT): hire scientists, not finance people; let the data decide; use many small, weak signals together; never override the model on gut feel.

**Core principles**
1. Systematic: rules, not opinions.
2. Many small statistical edges combined, each tested on data.
3. Constant testing; drop signals that stop working.
4. No emotion: the model decides.

**Investify rules**
| Principle | Check |
|---|---|
| Systematic | Every lens in this document is a fixed, published rule, with no gut-feel overrides in the scores |
| Test everything | Backtests of every lens on each market's history; results shown in the app |
| Learn from data | Event-impact study: measures how prices *actually* reacted after each type of news, per market, and adjusts news weights accordingly |
| Signals | Momentum (12-month excluding the last month), short-term reversal, earnings-surprise drift after results |
| Retire weak signals | A signal whose backtest edge disappears is reported in the "data health" view |

**Can't be automated (by us):** Medallion itself. Its signals are secret, high-frequency and need infrastructure no free app has. We borrow the *method*: test everything, trust data.

---

## Pulling it together: what the app builds

### Common ground (almost all ten agree)
1. **Quality matters:** high, consistent returns on capital (Buffett, Munger, Smith, Greenblatt, Lynch).
2. **Price matters:** never overpay (all except Simons, who expresses it statistically).
3. **Avoid ruin:** low debt, cash generation, red flags (Graham, Munger, Marks, Smith).
4. **Be systematic, be patient:** rules beat emotion (Graham, Greenblatt, Simons, Smith).
5. **The crowd is often wrong at extremes:** be contrarian with discipline (Buffett, Templeton, Marks).
6. **Macro matters for whole markets:** rates, liquidity, currency (Druckenmiller, Marks). This matters especially for Nigeria.

### Lenses in the app

| Lens | Built from | What it finds |
|---|---|---|
| **Buffett–Munger** | 1, 2 | Wonderful businesses at fair prices, with the red-flag filter |
| **Graham Defensive** | 3 | Stocks passing Graham's 7 tests; net-nets flagged |
| **Lynch GARP** | 4 | Growth at a reasonable price, by stock category |
| **Magic Formula** | 5 | Greenblatt's ranking, exactly as published |
| **Templeton Contrarian** | 6 | Quality stocks at maximum pessimism, across countries |
| **Smith Quality** | 7 | Fundsmith-style compounders |
| **Momentum / Quant** | 10 | Trend and statistical signals, backtested |
| **Balanced** | all | A blend; the default view |

**News catalyst:** the Balanced score reserves 10% for recent company news. For each linked event, the rule-based direction (−1/0/+1) is multiplied by materiality (1–5), confidence (0–1) and `exp(−age in days / 5)`; the stock's sum is ranked against its market peers. When there is no linked news, the catalyst is neutral. Templeton's "maximum pessimism" flag also requires 30-day news sentiment in the bottom 10% of stocks with enough linked news; sparse news is shown as missing, not guessed.

**Phone alerts:** the weekday morning brief lists the current top five Balanced ranks. A new entrant to the Balanced top ten triggers one ranking-change digest per day. Significant linked news (materiality at least 4, or a profit warning/takeover) triggers a timely digest for any covered UK stock. After 16:30 London time, a fresh quote showing at least a 3% daily gain can enter one top-five price-mover digest per day. Price movement is shown as market activity, not treated as an investor-lens score or a buy signal.

### Market-wide tools
| Tool | Built from | What it shows |
|---|---|---|
| **Market temperature gauge** | 8 (Marks) | How hot or cold each market is: UK, Ireland, Nigeria |
| **Macro regime panel** | 9 (Druckenmiller) | Easing or tightening, currency trend, upcoming central-bank decisions |
| **Red-flag scanner** | 2 (Munger) | Stocks to avoid, and why |
| **Event-impact insights** | 10 (Simons) | What kinds of news really move prices in each market |

### Changes to the build plan from this research
- **New:** Graham's defensive checklist, Lynch's auto-classification into six categories, Smith's cash-conversion and gross-margin metrics, Munger's red-flag scanner, Templeton's "maximum pessimism" screen, Marks's market-temperature gauge, Druckenmiller's macro regime panel.
- **Lenses adjust to the regime:** the macro regime and market temperature shift the default lens weights (Marks + Druckenmiller).
- **Needs 10 years of financial history** for Graham's and Buffett's consistency tests. Where free sources only give 4–5 years, tests use what's available and say so on screen.

---

## Data each lens needs (and whether free sources have it)

| Data | UK | Ireland | Nigeria |
|---|---|---|---|
| Income statement, balance sheet, cash flow (4–5 years) | ✅ yfinance | ✅ yfinance / EDGAR | ⚠️ from company reports (AI extraction) |
| 10-year history (Graham, Buffett) | ⚠️ Companies House bulk accounts | ✅ EDGAR for US-listed Irish firms | ⚠️ annual reports archive |
| Prices and dividends history | ✅ | ✅ | ✅ NGX daily lists |
| Director dealings (Lynch, Munger) | ✅ RNS PDMR notices | ✅ Euronext/EDGAR Form 4 | ⚠️ NGX insider disclosures |
| Macro: rates, FX, CPI (Druckenmiller, Marks) | ✅ BoE, ONS | ✅ ECB, CSO | ✅ CBN, NBS |
| News sentiment (Templeton, Marks) | ✅ | ✅ | ✅ |

✅ good free coverage · ⚠️ partial; the app shows what's missing rather than guessing

---

*Not financial advice. These are research tools built from public statements of famous investors. Their records do not guarantee future results, and nothing here can.*
