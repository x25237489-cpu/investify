"use strict";

const state = { data: null, lens: "balanced", detailLens: null, search: "", sector: "", hideFlags: false };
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
  buildLenses();
  buildSectors();
  render();
  const d = state.data;
  const when = new Date(d.generated_at);
  $("meta").textContent = `Updated ${when.toLocaleString()} · ${d.market.index}: ${d.market.scored} of ` +
    `${d.market.listings} stocks scored · universe from ${d.market.universe_source}` +
    (d.market.failures.length ? ` · ${d.market.failures.length} failed to download` : "");
  if (params.get("stock")) openDetail(params.get("stock"));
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
  let rows = state.data.stocks.filter((s) => s.lenses[state.lens] && s.lenses[state.lens].score !== null);
  const ineligible = state.data.stocks.length - rows.length;
  if (q) rows = rows.filter((s) => s.name.toLowerCase().includes(q) || s.ticker.toLowerCase().includes(q) || (s.epic || "").toLowerCase().includes(q));
  if (state.sector) rows = rows.filter((s) => s.sector === state.sector);
  if (state.hideFlags) rows = rows.filter((s) => !s.flags.some((f) => f.severity === "high"));
  rows.sort((a, b) => a.lenses[state.lens].rank - b.lenses[state.lens].rank || b.lenses[state.lens].score - a.lenses[state.lens].score);

  $("status").textContent = `${rows.length} stocks ranked` + (ineligible ? ` · ${ineligible} not eligible for this lens` : "");
  if (!rows.length) { $("list").innerHTML = '<li class="empty">Nothing matches.</li>'; return; }
  $("list").innerHTML = rows.slice(0, 400).map((s) => {
    const r = s.lenses[state.lens];
    const high = s.flags.filter((f) => f.severity === "high").length;
    return `<li class="row" tabindex="0" data-t="${esc(s.ticker)}">
      <div class="rank">${r.rank}</div>
      <div><div class="name">${esc(s.name)}${r.tag ? `<span class="tag">${esc(r.tag)}</span>` : ""}${high ? `<span class="flag" title="red flags">⚑ ${high}</span>` : ""}</div>
        <div class="meta">${esc(s.epic || s.ticker)} · ${esc(s.sector || "")} · ${money(s.metrics.market_cap)}</div>
        ${r.reasons.length ? `<div class="why">${esc(r.reasons.join(" · "))}</div>` : ""}</div>
      <div class="score"><b>${Math.round(r.score)}</b><div class="bar"><i style="width:${Math.max(2, r.score)}%"></i></div></div>
    </li>`;
  }).join("");
}

function spark(points) {
  if (!points || points.length < 2) return "";
  const w = 600, h = 70, min = Math.min(...points), max = Math.max(...points), span = max - min || 1;
  const d = points.map((p, i) => `${i ? "L" : "M"}${(i / (points.length - 1) * w).toFixed(1)},${(h - 4 - (p - min) / span * (h - 8)).toFixed(1)}`).join("");
  const up = points[points.length - 1] >= points[0];
  return `<svg class="spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-label="1-year price">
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

  $("detail-body").innerHTML = `
    <div class="d-head"><h2>${esc(s.name)}</h2>
      <div class="meta">${esc(s.epic || s.ticker)} · ${esc(s.index)} · ${esc(s.sector)}${s.industry ? " · " + esc(s.industry) : ""}</div></div>
    <div class="price">${m.price ? "£" + m.price.toFixed(2) : "–"} <span class="meta">· cap ${money(m.market_cap)}</span></div>
    ${spark(s.price_history)}
    <h3>Scores by lens</h3><div class="lens-grid">${lensCards}</div>
    <h3>Why — checks by lens</h3><div class="lens-pick">${pick}</div>
    ${reasons}<ul class="checks">${checks}</ul>
    <h3>Red flags (Munger)</h3>${flags}
    ${groups}${notes}
    <p class="notes" style="margin-top:18px">Based on ${fmt("years_of_data", m.years_of_data)} years of accounts${m.report_currency && m.report_currency !== "GBP" ? `, reported in ${esc(m.report_currency)} and converted to GBP` : ""}.</p>`;
  $("detail-body").querySelector(".lens-pick").onclick = (e) => {
    const b = e.target.closest("[data-dlens]");
    if (!b) return;
    state.detailLens = b.dataset.dlens;
    drawDetail(s);
  };
}

$("list").addEventListener("click", (e) => { const r = e.target.closest(".row"); if (r) openDetail(r.dataset.t); });
$("list").addEventListener("keydown", (e) => { if (e.key === "Enter") { const r = e.target.closest(".row"); if (r) openDetail(r.dataset.t); } });
$("close").onclick = () => $("detail").close();
$("detail").addEventListener("close", () => { state.detailLens = null; history.replaceState(null, "", "#lens=" + state.lens); });
$("detail").addEventListener("click", (e) => { if (e.target === $("detail")) $("detail").close(); });
$("search").oninput = (e) => { state.search = e.target.value; render(); };
$("sector").onchange = (e) => { state.sector = e.target.value; render(); };
$("hide-flags").onchange = (e) => { state.hideFlags = e.target.checked; render(); };
load();
