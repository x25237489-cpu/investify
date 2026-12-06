"use strict";

const state = { data: null, quotes: null, news: null, lens: "balanced", detailLens: null, search: "", sector: "", hideFlags: false };
const $ = (id) => document.getElementById(id);

const PCT = new Set(["roce", "roce_avg", "roe", "roe_avg", "gross_margin", "op_margin", "op_margin_stdev",
  "earnings_yield", "fcf_yield", "owner_earnings_yield", "dividend_yield", "revenue_cagr", "eps_cagr",
  "momentum_12_1", "momentum_6m", "drawdown_3y", "drawdown_52w", "return_on_capital_greenblatt",
  "cash_conversion", "share_count_change", "volatility_1y", "data_coverage"]);

const METRIC_GROUPS = [
  ["Valuation", [["pe", "P/E"], ["pe_3y_avg", "P/E (3-yr avg earnings)"], ["pb", "Price / book"],
    ["earnings_yield", "Earnings yield (EBIT/EV)"], ["fcf_yield", "Free-cash-flow yield"],
    ["owner_earnings_yield", "Owner-earnings yield"], ["dividend_yield", "Dividend yield"], ["peg", "PEG"]]],
  ["Quality", [["roce_avg", "ROCE (average)"], ["roe_avg", "ROE (average)"],
    ["return_on_capital_greenblatt", "Return on capital (Greenblatt)"], ["gross_margin", "Gross margin"],
    ["op_margin", "Operating margin"], ["cash_conversion", "Cash conversion"], ["piotroski", "Piotroski F-score (0-9)"]]],
  ["Safety", [["net_debt_to_ebitda", "Net debt / EBITDA"], ["interest_cover", "Interest cover"],
    ["current_ratio", "Current ratio"], ["altman_z", "Altman Z-score"], ["share_count_change", "Share count change"]]],
  ["Growth & trend", [["revenue_cagr", "Revenue growth / yr"], ["eps_cagr", "EPS growth / yr"],
    ["momentum_12_1", "12-month momentum"], ["momentum_6m", "6-month return"], ["drawdown_3y", "From 3-yr high"],
    ["volatility_1y", "Volatility (1 yr)"]]],
];

function fmt(key, v) {
  if (v === null || v === undefined || Number.isNaN(v)) return "–";
  if (typeof v === "boolean") return v ? "yes" : "no";
  if (PCT.has(key)) return (v * 100).toFixed(1) + "%";
  if (key === "interest_cover") return v >= 100 ? "no debt cost" : v.toFixed(1) + "×";
  if (key === "net_debt_to_ebitda" && v < 0) return "net cash";
  if (key === "market_cap" || key === "enterprise_value") return money(v);
  if (key === "piotroski" || key === "years_of_data") return String(Math.round(v));
  return Math.abs(v) >= 100 ? Math.round(v).toLocaleString() : v.toFixed(2);
}
function money(v) {
  if (v === null || v === undefined) return "–";
  const a = Math.abs(v);
  if (a >= 1e9) return "£" + (v / 1e9).toFixed(1) + "bn";
  if (a >= 1e6) return "£" + (v / 1e6).toFixed(0) + "m";
  return "£" + v.toFixed(2);
}
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function load() {
  try {
    const res = await fetch("data/uk.json", { cache: "no-cache" });
    if (!res.ok) throw new Error(res.status);
    state.data = await res.json();
  } catch (e) {
    $("status").textContent = "No data yet — the first nightly run hasn't finished. Check back soon.";
    return;
  }
  const params = new URLSearchParams(location.hash.slice(1));
  if (params.get("lens")) state.lens = params.get("lens");
  if (params.get("q")) { state.search = params.get("q"); $("search").value = state.search; }
  buildLenses();
  buildSectors();
  render();
  const d = state.data;
  const when = new Date(d.generated_at);
  $("meta").textContent = `Updated ${when.toLocaleString()} · ${d.market.index}: ${d.market.scored} of ` +
    `${d.market.listings} stocks scored · universe from ${d.market.universe_source}` +
    (d.market.failures.length ? ` · ${d.market.failures.length} failed to download` : "");
  if (params.get("stock")) openDetail(params.get("stock"));
  loadQuotes();
  loadNews();
  setInterval(() => { if (document.visibilityState === "visible") { loadQuotes(); loadNews(); } }, 60000);
}

function buildLenses() {
  $("lenses").innerHTML = state.data.lenses.map((l) =>
    `<button class="chip${l.key === state.lens ? " active" : ""}" role="tab" data-lens="${l.key}">${esc(l.name)}</button>`).join("");
  $("lenses").onclick = (e) => {
    const b = e.target.closest("[data-lens]");
    if (!b) return;
    state.lens = b.dataset.lens;
    document.querySelectorAll("#lenses .chip").forEach((c) => c.classList.toggle("active", c === b));
    history.replaceState(null, "", "#lens=" + state.lens);
    render();
  };
}

function buildSectors() {
  const sectors = [...new Set(state.data.stocks.map((s) => s.sector).filter(Boolean))].sort();
  $("sector").innerHTML = '<option value="">All sectors</option>' + sectors.map((s) => `<option>${esc(s)}</option>`).join("");
}

function lensInfo(key) { return state.data.lenses.find((l) => l.key === key); }

function render() {
  const L = lensInfo(state.lens);
  $("lens-desc").innerHTML = `<b>${esc(L.investor)}</b> — ${esc(L.summary)}`;
  const q = state.search.trim().toLowerCase();
  const ranked = (s) => s.lenses[state.lens] && s.lenses[state.lens].score !== null;
  // Browsing shows the lens ranking; searching finds ANY company we cover, ranked or not.
  let rows = q ? state.data.stocks.slice() : state.data.stocks.filter(ranked);
  const ineligible = state.data.stocks.filter((s) => !ranked(s)).length;
  if (q) rows = rows.filter((s) => s.name.toLowerCase().includes(q) || s.ticker.toLowerCase().includes(q) || (s.epic || "").toLowerCase().includes(q));
  if (state.sector) rows = rows.filter((s) => s.sector === state.sector);
  if (state.hideFlags) rows = rows.filter((s) => !s.flags.some((f) => f.severity === "high"));
  const rk = (s) => (ranked(s) ? s.lenses[state.lens].rank : 1e9);
  rows.sort((a, b) => rk(a) - rk(b) || a.name.localeCompare(b.name));

  $("status").textContent = q
    ? `${rows.length} match${rows.length === 1 ? "" : "es"} — tap one for the full breakdown`
    : `${rows.length} stocks ranked` + (ineligible ? ` · ${ineligible} not eligible for this lens (search to find them)` : "");
  if (!rows.length) {
    $("list").innerHTML = `<li class="empty">No ranked company matches “${esc(state.search)}”.<br>Investify scores the FTSE 350 today; Ireland and Nigeria are coming.<br><br>
      <button class="lookup" data-lookup="${esc(state.search)}">Look up “${esc(state.search)}” live on the London Stock Exchange →</button></li>`;
    return;
  }
  $("list").innerHTML = rows.slice(0, 400).map((s) => {
    const r = s.lenses[state.lens];
    const ok = ranked(s);
    const high = s.flags.filter((f) => f.severity === "high").length;
    const why = ok ? r.reasons.join(" · ") : `Not ranked by this lens: ${r ? r.why_not : "no data"}`;
    const recent = (state.news?.events || []).find((e) => e.tickers.includes(s.ticker) && Date.now() - Date.parse(e.published_at) < 86400000);
    const badge = recent ? `<span class="news-badge ${recent.direction > 0 ? "positive" : recent.direction < 0 ? "negative" : ""}">${esc(recent.event_type)}</span>` : "";
    return `<li class="row" tabindex="0" data-t="${esc(s.ticker)}">
      <div class="rank">${ok ? r.rank : "–"}</div>
      <div><div class="name">${esc(s.name)}${ok && r.tag ? `<span class="tag">${esc(r.tag)}</span>` : ""}${high ? `<span class="flag" title="red flags">⚑ ${high}</span>` : ""}${badge}</div>
        <div class="meta">${esc(s.epic || s.ticker)} · ${esc(s.sector || "")} · ${money(s.metrics.market_cap)}${quoteOf(s) ? ` · £${quoteOf(s).price.toFixed(2)} ${changeChip(quoteOf(s).change_pct)}` : ""}</div>
        ${why ? `<div class="why">${esc(why)}</div>` : ""}</div>
      <div class="score">${ok ? `<b>${Math.round(r.score)}</b><div class="bar"><i style="width:${Math.max(2, r.score)}%"></i></div>` : '<span class="meta">n/a</span>'}</div>
    </li>`;
  }).join("") + (q ? `<li class="empty"><button class="lookup" data-lookup="${esc(state.search)}">Not here? Look up “${esc(state.search)}” live on the LSE →</button></li>` : "");
}

function spark(points, baseline) {
  if (!points || points.length < 2) return "";
  const all = baseline ? points.concat([baseline]) : points;
  const w = 600, h = 70, min = Math.min(...all), max = Math.max(...all), span = max - min || 1;
  const y = (p) => (h - 4 - (p - min) / span * (h - 8)).toFixed(1);
  const d = points.map((p, i) => `${i ? "L" : "M"}${(i / (points.length - 1) * w).toFixed(1)},${y(p)}`).join("");
  const up = points[points.length - 1] >= (baseline ?? points[0]);
  const base = baseline ? `<line x1="0" x2="${w}" y1="${y(baseline)}" y2="${y(baseline)}" stroke="var(--muted)" stroke-dasharray="4 4" vector-effect="non-scaling-stroke"/>` : "";
  return `<svg class="spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-label="price chart">${base}
    <path d="${d}" fill="none" stroke="var(--${up ? "good" : "bad"})" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>`;
}

function openDetail(ticker) {
  const s = state.data.stocks.find((x) => x.ticker === ticker);
  if (!s) return;
  state.detailLens = state.detailLens && s.lenses[state.detailLens] ? state.detailLens : state.lens;
  drawDetail(s);
  history.replaceState(null, "", `#lens=${state.lens}&stock=${encodeURIComponent(ticker)}`);
  if (!$("detail").open) $("detail").showModal();
}

function drawDetail(s) {
  const m = s.metrics;
  const lensCards = state.data.lenses.map((l) => {
    const r = s.lenses[l.key];
    if (!r || r.score === null) return `<div class="lens-card na"><div class="ln">${esc(l.name)}</div><div class="ls">${esc(r ? r.why_not : "–")}</div></div>`;
    return `<div class="lens-card"><div class="ln">${esc(l.name)}</div><div class="ls">${Math.round(r.score)}</div><div class="lr">#${r.rank}${r.tag ? " · " + esc(r.tag) : ""}</div></div>`;
  }).join("");
  const dl = s.lenses[state.detailLens];
  const pick = state.data.lenses.filter((l) => s.lenses[l.key] && (s.lenses[l.key].checks.length || s.lenses[l.key].reasons.length))
    .map((l) => `<button class="chip${l.key === state.detailLens ? " active" : ""}" data-dlens="${l.key}">${esc(l.name)}</button>`).join("");
  const checks = dl ? dl.checks.map((c) => {
    const icon = c.pass === true ? '<span class="ok">✓</span>' : c.pass === false ? '<span class="no">✗</span>' : '<span class="na">–</span>';
    return `<li>${icon}<span>${esc(c.label)}</span><span class="v">${esc(c.value)}</span></li>`;
  }).join("") : "";
  const reasons = dl && dl.reasons.length ? `<ul class="checks">${dl.reasons.map((r) => `<li><span class="ok">★</span><span>${esc(r)}</span><span></span></li>`).join("")}</ul>` : "";
  const flags = s.flags.length
    ? `<ul class="checks flags">${s.flags.map((f) => `<li class="${f.severity}"><span>⚑</span><span>${esc(f.text)}</span><span class="v">${f.severity}</span></li>`).join("")}</ul>`
    : '<p class="notes">None found — no Munger red flags in the latest accounts.</p>';
  const groups = METRIC_GROUPS.map(([title, items]) =>
    `<h3>${title}</h3><div class="metrics">${items.map(([k, label]) => `<div><span>${label}</span><b>${fmt(k, m[k])}</b></div>`).join("")}</div>`).join("");
  const notes = s.notes.length ? `<h3>Data notes</h3><ul class="notes">${s.notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>` : "";

  const why = `${reasons}<ul class="checks">${checks}</ul>`;
  const existing = $("detail-body").dataset.t === s.ticker && $("d-why");
  if (existing) {  // only the lens checks changed: keep the live widgets loaded
    $("d-why").innerHTML = why;
    $("detail-body").querySelectorAll("[data-dlens]").forEach((b) => b.classList.toggle("active", b.dataset.dlens === state.detailLens));
    return;
  }
  const sym = tvSymbol(s);
  $("detail-body").dataset.t = s.ticker;
  $("detail-body").innerHTML = `
    <div class="d-head"><h2>${esc(s.name)}</h2>
      <div class="meta">${esc(s.epic || s.ticker)} · ${esc(s.index)} · ${esc(s.sector)}${s.industry ? " · " + esc(s.industry) : ""}</div></div>
    <div class="tabs" role="tablist">
      <a href="#d-scores">Scores</a><a href="#d-live">Live</a><a href="#d-fin">Financials</a><a href="#d-news">News</a>
    </div>
    <h3 id="d-live">Price today <span class="badge">updates every 15 min · ~15–30 min delayed</span></h3>
    <div id="d-quote" data-t="${esc(s.ticker)}">${quoteBlock(s)}</div>
    <h3>Past year</h3>${spark(s.price_history)}
    <p class="notes">Market cap ${money(m.market_cap)} · 12-month momentum ${fmt("momentum_12_1", m.momentum_12_1)} · ${fmt("drawdown_3y", m.drawdown_3y)} from 3-year high</p>
    <h3 id="d-scores">Scores by lens</h3><div class="lens-grid">${lensCards}</div>
    <h3>Why — checks by lens</h3><div class="lens-pick">${pick}</div>
    <div id="d-why">${why}</div>
    <h3>Red flags (Munger)</h3>${flags}
    ${groups}
    <h3 id="d-fin">Financials by year (GBP)</h3>${finTable(s)}
    <h3>Full financial statements (live)</h3><div class="tv" id="tv-fin"></div>
    <h3 id="d-news">News &amp; announcements</h3>
    <div id="d-news-list" class="news-list">${stockNews(s.ticker)}</div>
    <p class="notes">More sources</p>${newsLinks(s.epic || s.ticker.replace(/\.L$/, ""), s.name, s.ticker)}
    ${notes}
    <p class="notes" style="margin-top:18px">Scores use ${fmt("years_of_data", m.years_of_data)} years of accounts${m.report_currency && m.report_currency !== "GBP" ? `, reported in ${esc(m.report_currency)} and converted to GBP` : ""}. Live widgets by TradingView.</p>`;
  $("detail-body").querySelector(".lens-pick").onclick = (e) => {
    const b = e.target.closest("[data-dlens]");
    if (!b) return;
    state.detailLens = b.dataset.dlens;
    drawDetail(s);
  };
  $("detail-body").querySelector(".tabs").onclick = (e) => {
    const a = e.target.closest("a");
    if (!a) return;
    e.preventDefault();
    $(a.getAttribute("href").slice(1)).scrollIntoView({ behavior: "smooth", block: "start" });
  };
  loadLiveWidgets(sym);
}

// ---- live data: TradingView embeddable widgets (free, no key, allowed on any website) ----------
function tvSymbol(s) { return "LSE:" + (s.epic || s.ticker.replace(/\.L$/, "").replace(/-/g, ".")); }
const tvTheme = () => (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");

function tvWidget(id, name, config) {
  const host = $(id);
  if (!host) return;
  host.innerHTML = '<div class="tradingview-widget-container__widget"></div>';
  host.className += " tradingview-widget-container";
  const sc = document.createElement("script");
  sc.src = `https://s3.tradingview.com/external-embedding/embed-widget-${name}.js`;
  sc.async = true;
  sc.textContent = JSON.stringify({ colorTheme: tvTheme(), isTransparent: true, locale: "en", ...config });
  host.appendChild(sc);
}

// TradingView's free widgets show full LSE financial statements, but not LSE prices or news
// (the exchange doesn't license those for free embeds) — so prices come from our own quotes job.
function loadLiveWidgets(sym) {
  tvWidget("tv-fin", "financials", { symbol: sym, displayMode: "regular", width: "100%", height: 830 });
}

// ---- intraday quotes (quotes-uk.json, refreshed by GitHub Actions every 15 min) -------------
async function loadQuotes() {
  try {
    const r = await fetch("data/quotes-uk.json", { cache: "no-cache" });
    if (!r.ok) return;
    state.quotes = await r.json();
  } catch (e) { return; }
  if (state.data) render();
  const q = $("d-quote");
  if (q && $("detail").open) {
    const s = state.data.stocks.find((x) => x.ticker === q.dataset.t);
    if (s) q.innerHTML = quoteBlock(s);
  }
}

function quoteOf(s) { return state.quotes && state.quotes.quotes[s.ticker]; }

function changeChip(pct) {
  if (pct === null || pct === undefined) return "";
  const up = pct >= 0;
  return `<span class="chg ${up ? "up" : "down"}">${up ? "▲" : "▼"} ${(Math.abs(pct) * 100).toFixed(2)}%</span>`;
}

function quoteBlock(s) {
  const q = quoteOf(s);
  const m = s.metrics;
  if (!q) {
    return `<div class="price">${m.price ? "£" + m.price.toFixed(2) : "–"}</div>
      <p class="notes">Last close from the nightly update. Intraday prices appear here during market hours.</p>`;
  }
  const t = new Date(q.as_of);
  const when = t.toLocaleString([], { weekday: "short", hour: "2-digit", minute: "2-digit" });
  return `<div class="price">£${q.price.toFixed(2)} ${changeChip(q.change_pct)}</div>
    <div class="quote-meta">
      <span>Day range <b>£${(q.day_low ?? q.price).toFixed(2)} – £${(q.day_high ?? q.price).toFixed(2)}</b></span>
      <span>Prev close <b>${q.prev_close ? "£" + q.prev_close.toFixed(2) : "–"}</b></span>
      <span>Volume <b>${q.volume ? Math.round(q.volume).toLocaleString() : "–"}</b></span>
    </div>
    ${spark(q.intraday, q.prev_close)}
    <p class="notes">As of ${esc(when)} (London) · source Yahoo Finance, ~15 min delayed</p>`;
}

function newsLinks(epic, name, ticker) {
  const links = [
    [`https://www.investegate.co.uk/company/${encodeURIComponent(epic)}`, "Official announcements (RNS)", "Investegate"],
    [`https://news.google.com/search?q=${encodeURIComponent('"' + name + '"')}&hl=en-GB&gl=GB&ceid=GB:en`, "News coverage", "Google News"],
    [`https://uk.finance.yahoo.com/quote/${encodeURIComponent(ticker)}/news`, "Market news", "Yahoo Finance"],
  ];
  return `<div class="links">${links.map(([u, t, src]) =>
    `<a href="${u}" target="_blank" rel="noopener"><b>${t}</b><span>${src} ↗</span></a>`).join("")}</div>`;
}

// ---- public 30-day news feed -------------------------------------------------------------
function newsCard(e) {
  const when = new Date(e.published_at).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  return `<article class="news-card"><div class="meta"><span>${esc(when)}</span><span>${esc(e.source)}</span>
    <span>${esc(e.tickers.join(", "))}</span><span>Importance ${Number(e.materiality)}</span>
    <span class="news-badge ${e.direction > 0 ? "positive" : e.direction < 0 ? "negative" : ""}">${esc(e.event_type)}</span></div>
    <a href="${esc(e.url)}" target="_blank" rel="noopener noreferrer">${esc(e.title)}</a>
    <p>${esc(e.why)}</p></article>`;
}
function stockNews(ticker) {
  const events = (state.news?.events || []).filter((e) => e.tickers.includes(ticker)).slice(0, 20);
  return events.length ? events.map(newsCard).join("") : '<p class="notes">No linked news in the last 30 days.</p>';
}
function renderNews() {
  const events = state.news?.events || [];
  const today = new Date().toLocaleDateString("en-GB", { timeZone: "Europe/London" });
  const types = [...new Set(events.map((e) => e.event_type))].sort();
  const typeSelect = $("news-type"), selected = typeSelect.value;
  typeSelect.innerHTML = '<option value="">All types</option>' + types.map((t) => `<option value="${esc(t)}">${esc(t)}</option>`).join("");
  typeSelect.value = selected;
  const shown = events.filter((e) => new Date(e.published_at).toLocaleDateString("en-GB", { timeZone: "Europe/London" }) === today &&
    (!typeSelect.value || e.event_type === typeSelect.value) && e.materiality >= Number($("news-materiality").value));
  $("news-status").textContent = `${shown.length} linked event${shown.length === 1 ? "" : "s"} today`;
  $("news-list").innerHTML = shown.length ? shown.map(newsCard).join("") : '<p class="notes">No matching company news today. Check back after the next update.</p>';
}
async function loadNews() {
  try {
    const r = await fetch("data/news-uk.json", { cache: "no-cache" });
    if (!r.ok) return;
    state.news = await r.json();
  } catch (e) { return; }
  renderNews();
  if (state.data) render();
  if ($("detail").open) {
    const ticker = $("detail-body").dataset.t;
    if (ticker && $("d-news-list")) $("d-news-list").innerHTML = stockNews(ticker);
  }
}
$("rankings-tab").onclick = () => {
  $("rankings-view").hidden = false; $("news-view").hidden = true;
  $("rankings-tab").classList.add("active"); $("news-tab").classList.remove("active");
  $("rankings-tab").setAttribute("aria-selected", "true"); $("news-tab").setAttribute("aria-selected", "false");
};
$("news-tab").onclick = () => {
  $("rankings-view").hidden = true; $("news-view").hidden = false;
  $("news-tab").classList.add("active"); $("rankings-tab").classList.remove("active");
  $("news-tab").setAttribute("aria-selected", "true"); $("rankings-tab").setAttribute("aria-selected", "false");
  renderNews();
};
$("news-type").onchange = renderNews;
$("news-materiality").onchange = renderNews;

// ---- our own year-by-year financials -------------------------------------------------------
function finTable(s) {
  const h = s.history || {};
  const rows = [["revenue", "Revenue", "money"], ["net_income", "Underlying net income", "money"],
    ["free_cash_flow", "Free cash flow", "money"], ["eps", "EPS (£)", "num"],
    ["op_margin", "Operating margin", "pct"], ["roce", "ROCE", "pct"], ["roe", "ROE", "pct"]]
    .filter(([k]) => h[k] && Object.values(h[k]).some((v) => v !== null));
  if (!rows.length) return '<p class="notes">No yearly figures available.</p>';
  const years = [...new Set(rows.flatMap(([k]) => Object.keys(h[k])))].sort();
  const cell = (v, kind) => v === null || v === undefined ? "–"
    : kind === "money" ? money(v) : kind === "pct" ? (v * 100).toFixed(1) + "%" : v.toFixed(2);
  return `<div class="fin-wrap"><table class="fin"><thead><tr><th></th>${years.map((y) => `<th>${y}</th>`).join("")}</tr></thead>
    <tbody>${rows.map(([k, label, kind]) => `<tr><th>${label}</th>${years.map((y) => `<td>${cell(h[k][y], kind)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}

// ---- look up any LSE company, even outside our rankings --------------------------------------
function openLookup(query) {
  const code = query.trim().toUpperCase().replace(/\.L$/, "");
  const sym = "LSE:" + code;
  $("detail-body").dataset.t = "";
  $("detail-body").innerHTML = `
    <div class="d-head"><h2>${esc(code)}</h2>
      <div class="meta">Lookup · not in Investify's rankings (we score the FTSE 350), so there are no investor
      scores — but here are its financial statements and news.</div></div>
    <h3>Financial statements</h3><div class="tv" id="tv-fin"></div>
    <h3>News &amp; announcements</h3>${newsLinks(code, code, code + ".L")}
    <p class="notes">Lookups use the LSE ticker (e.g. BOO for boohoo). If the panel above is empty, the code wasn't found.</p>`;
  tvWidget("tv-fin", "financials", { symbol: sym, displayMode: "regular", width: "100%", height: 830 });
  if (!$("detail").open) $("detail").showModal();
}

$("list").addEventListener("click", (e) => {
  const lk = e.target.closest("[data-lookup]");
  if (lk) { openLookup(lk.dataset.lookup); return; }
  const r = e.target.closest(".row");
  if (r) openDetail(r.dataset.t);
});
$("list").addEventListener("keydown", (e) => { if (e.key === "Enter") { const r = e.target.closest(".row"); if (r) openDetail(r.dataset.t); } });
$("close").onclick = () => $("detail").close();
$("detail").addEventListener("close", () => { state.detailLens = null; history.replaceState(null, "", "#lens=" + state.lens); });
$("detail").addEventListener("click", (e) => { if (e.target === $("detail")) $("detail").close(); });
$("search").oninput = (e) => { state.search = e.target.value; render(); };
$("sector").onchange = (e) => { state.sector = e.target.value; render(); };
$("hide-flags").onchange = (e) => { state.hideFlags = e.target.checked; render(); };
load();
