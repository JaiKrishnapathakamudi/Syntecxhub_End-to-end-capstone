/* ============================================================
   Retail Sales Command Deck v2 — advanced app logic
   ORDERS keys: id, d=order date, sd=ship date, cn=customer, r=region,
   st=state, ct=city, sg=segment, c=category, sc=sub-category,
   pn=product name, s=sales, p=profit, q=quantity, disc=discount, sm=ship mode
   Globals expected: ORDERS, SUMMARY, CLEANING_STATS (from data.js)
   ============================================================ */

const fmtUSD = (v) => "$" + Math.round(v).toLocaleString("en-US");
const fmtUSDk = (v) => "$" + (v / 1000).toFixed(0) + "K";
const fmtPct = (v, d = 1) => (v * 100).toFixed(d) + "%";
const fmtSigned = (v, fmt) => (v > 0 ? "+" : "") + fmt(v);

const state = {
  categories: new Set(),
  regions: new Set(),
  segments: new Set(),
  dateFrom: null,
  dateTo: null,
  sortKey: "sales",
  sortDir: "desc",
  compare: false,
  tableTab: "summary",     // "summary" | "detail"
  detailPage: 1,
  detailPageSize: 15,
  detailSearch: "",
  detailSortKey: "s",
  detailSortDir: "desc",
  theme: "light",
};

const ALL_CATEGORIES = [...new Set(ORDERS.map(o => o.c))].sort();
const ALL_REGIONS = [...new Set(ORDERS.map(o => o.r))].sort();
const ALL_SEGMENTS = [...new Set(ORDERS.map(o => o.sg))].sort();
const ALL_DATES_SORTED = ORDERS.map(o => o.d).sort();
const DATASET_MIN = ALL_DATES_SORTED[0];
const DATASET_MAX = ALL_DATES_SORTED[ALL_DATES_SORTED.length - 1];

let charts = {};

// ---------------------------------------------------------------- utilities

function sum(arr, key) { return arr.reduce((a, o) => a + o[key], 0); }
function daysBetween(a, b) { return Math.round((new Date(b) - new Date(a)) / 86400000); }

function groupSum(rows, keyFn) {
  const m = new Map();
  rows.forEach(o => {
    const k = keyFn(o);
    if (!m.has(k)) m.set(k, { sales: 0, profit: 0, orders: 0, discSum: 0 });
    const e = m.get(k);
    e.sales += o.s; e.profit += o.p; e.orders += 1; e.discSum += o.disc;
  });
  return m;
}

function monthKey(dateStr) { return dateStr.slice(0, 7); }

function animateNumber(el, from, to, fmt, ms = 550) {
  const start = performance.now();
  function step(now) {
    const t = Math.min(1, (now - start) / ms);
    const eased = 1 - Math.pow(1 - t, 3);
    el.textContent = fmt(from + (to - from) * eased);
    if (t < 1) requestAnimationFrame(step);
  }
  requestAnimationFrame(step);
}

// linear regression y = a + bx, returns {a, b, r}
function linreg(points) {
  const n = points.length;
  if (n < 2) return null;
  let sx = 0, sy = 0, sxy = 0, sxx = 0, syy = 0;
  points.forEach(([x, y]) => { sx += x; sy += y; sxy += x * y; sxx += x * x; syy += y * y; });
  const b = (n * sxy - sx * sy) / (n * sxx - sx * sx);
  const a = (sy - b * sx) / n;
  const r = (n * sxy - sx * sy) / Math.sqrt((n * sxx - sx * sx) * (n * syy - sy * sy));
  return { a, b, r };
}

function sampleArray(arr, n) {
  if (arr.length <= n) return arr.slice();
  const copy = arr.slice();
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy.slice(0, n);
}

function downloadCSV(rows, filename) {
  if (!rows.length) return;
  const headers = ["Order ID","Order Date","Ship Date","Customer","Region","State","City",
    "Segment","Category","Sub-Category","Product","Sales","Profit","Quantity","Discount","Ship Mode"];
  const lines = [headers.join(",")];
  rows.forEach(o => {
    const vals = [o.id, o.d, o.sd, o.cn, o.r, o.st, o.ct, o.sg, o.c, o.sc, o.pn, o.s, o.p, o.q, o.disc, o.sm];
    lines.push(vals.map(v => {
      const s = String(v ?? "");
      return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
    }).join(","));
  });
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = filename;
  document.body.appendChild(a); a.click(); document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// ---------------------------------------------------------------- filtering

function getFiltered(fromOverride, toOverride) {
  const from = fromOverride !== undefined ? fromOverride : state.dateFrom;
  const to = toOverride !== undefined ? toOverride : state.dateTo;
  return ORDERS.filter(o => {
    if (state.categories.size && !state.categories.has(o.c)) return false;
    if (state.regions.size && !state.regions.has(o.r)) return false;
    if (state.segments.size && !state.segments.has(o.sg)) return false;
    if (from && o.d < from) return false;
    if (to && o.d > to) return false;
    return true;
  });
}

// previous period of equal length immediately preceding the current window
function getPreviousPeriodRows(rows) {
  const from = state.dateFrom || DATASET_MIN;
  const to = state.dateTo || DATASET_MAX;
  const spanDays = Math.max(1, daysBetween(from, to));
  const prevTo = new Date(from); prevTo.setDate(prevTo.getDate() - 1);
  const prevFrom = new Date(prevTo); prevFrom.setDate(prevFrom.getDate() - spanDays);
  const prevToStr = prevTo.toISOString().slice(0, 10);
  const prevFromStr = prevFrom.toISOString().slice(0, 10);
  return getFiltered(prevFromStr, prevToStr);
}

// ---------------------------------------------------------------- chips / filters UI

function buildChips(containerId, values, activeSet) {
  const el = document.getElementById(containerId);
  el.innerHTML = "";
  values.forEach(v => {
    const chip = document.createElement("div");
    chip.className = "chip" + (activeSet.has(v) ? " active" : "");
    chip.textContent = v;
    chip.onclick = () => {
      if (activeSet.has(v)) activeSet.delete(v); else activeSet.add(v);
      render();
    };
    el.appendChild(chip);
  });
}

function toggleFilter(setObj, value) {
  if (setObj.has(value)) setObj.delete(value); else { setObj.clear(); setObj.add(value); }
}

// ---------------------------------------------------------------- KPIs + gauge + comparison

function renderKPIs(rows) {
  const totalSales = sum(rows, "s");
  const totalProfit = sum(rows, "p");
  const margin = totalSales ? totalProfit / totalSales : 0;
  const avgDiscount = rows.length ? sum(rows, "disc") / rows.length : 0;
  const orderCount = rows.length;

  const targets = {
    "kpi-sales": [totalSales, fmtUSD],
    "kpi-profit": [totalProfit, fmtUSD],
    "kpi-margin": [margin * 100, (v) => v.toFixed(1) + "%"],
    "kpi-orders": [orderCount, (v) => Math.round(v).toLocaleString("en-US")],
    "kpi-discount": [avgDiscount * 100, (v) => v.toFixed(1) + "%"],
  };
  Object.entries(targets).forEach(([id, [val, fmt]]) => {
    const el = document.getElementById(id);
    const prev = parseFloat(el.dataset.raw || "0");
    animateNumber(el, prev, val, fmt);
    el.dataset.raw = val;
  });

  const pct = Math.max(0, Math.min(1, margin / 0.30));
  document.getElementById("gauge-fill").style.width = (pct * 100).toFixed(1) + "%";
  document.getElementById("gauge-target").style.left = ((SUMMARY.margin / 0.30) * 100).toFixed(1) + "%";

  renderDeltas(rows, totalSales, totalProfit, margin, orderCount, avgDiscount);
}

function renderDeltas(rows, totalSales, totalProfit, margin, orderCount, avgDiscount) {
  const wrap = document.getElementById("kpi-deltas");
  if (!state.compare) { wrap.style.display = "none"; return; }
  wrap.style.display = "grid";

  const prevRows = getPreviousPeriodRows(rows);
  const span = daysBetween(state.dateFrom || DATASET_MIN, state.dateTo || DATASET_MAX) + 1;

  if (!prevRows.length) {
    document.querySelectorAll(".kpi-delta").forEach(el => {
      el.className = "kpi-delta neutral";
      el.textContent = "No prior-period data in dataset";
    });
    document.getElementById("compare-caption").textContent =
      "Narrow the date range to a shorter window to compare against the period right before it";
    return;
  }

  const pSales = sum(prevRows, "s");
  const pProfit = sum(prevRows, "p");
  const pMargin = pSales ? pProfit / pSales : 0;
  const pOrders = prevRows.length;
  const pDiscount = prevRows.length ? sum(prevRows, "disc") / prevRows.length : 0;

  const deltaPairs = [
    ["delta-sales", totalSales, pSales],
    ["delta-profit", totalProfit, pProfit],
    ["delta-margin", margin, pMargin],
    ["delta-orders", orderCount, pOrders],
    ["delta-discount", avgDiscount, pDiscount],
  ];
  deltaPairs.forEach(([id, cur, prev]) => {
    const el = document.getElementById(id);
    if (!prev) { el.textContent = "vs. prior period: n/a"; el.className = "kpi-delta neutral"; return; }
    const change = (cur - prev) / Math.abs(prev);
    const cls = change > 0.001 ? "up" : change < -0.001 ? "down" : "neutral";
    const arrow = change > 0.001 ? "▲" : change < -0.001 ? "▼" : "—";
    el.className = "kpi-delta " + cls;
    el.textContent = `${arrow} ${fmtSigned(change, (v) => fmtPct(v, 1))} vs. prior period`;
  });

  document.getElementById("compare-caption").textContent =
    `Comparing to the preceding ${span}-day period (${prevRows.length.toLocaleString()} orders)`;
}

// ---------------------------------------------------------------- charts

function renderTrendChart(rows) {
  const m = groupSum(rows, o => monthKey(o.d));
  const months = [...m.keys()].sort();
  const sales = months.map(k => m.get(k).sales);
  const profit = months.map(k => m.get(k).profit);
  const gridColor = getCSSVar("--grid");

  const ctx = document.getElementById("chart-trend").getContext("2d");
  if (charts.trend) charts.trend.destroy();
  charts.trend = new Chart(ctx, {
    type: "line",
    data: {
      labels: months,
      datasets: [
        { label: "Sales", data: sales, borderColor: "#e0a640", backgroundColor: "rgba(224,166,64,0.12)",
          fill: true, tension: 0.35, pointRadius: 0, borderWidth: 2.5 },
        { label: "Profit", data: profit, borderColor: "#2fa88f", backgroundColor: "rgba(47,168,143,0.10)",
          fill: true, tension: 0.35, pointRadius: 0, borderWidth: 2, yAxisID: "y" },
      ]
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: { legend: { position: "bottom", labels: { boxWidth: 10, usePointStyle: true, font: { size: 11 }, color: getCSSVar("--ink") } },
        tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${fmtUSD(c.parsed.y)}` } } },
      scales: {
        x: { grid: { display: false }, ticks: { maxTicksLimit: 10, font: { size: 10 }, color: getCSSVar("--slate") } },
        y: { ticks: { callback: fmtUSDk, font: { size: 10 }, color: getCSSVar("--slate") }, grid: { color: gridColor } },
      }
    }
  });
}

function renderCategoryChart(rows) {
  const m = groupSum(rows, o => o.c);
  const cats = [...m.keys()].sort((a, b) => m.get(b).sales - m.get(a).sales);
  const sales = cats.map(k => m.get(k).sales);
  const margin = cats.map(k => m.get(k).profit / m.get(k).sales);
  const gridColor = getCSSVar("--grid");

  const ctx = document.getElementById("chart-category").getContext("2d");
  if (charts.category) charts.category.destroy();
  charts.category = new Chart(ctx, {
    data: {
      labels: cats,
      datasets: [
        { type: "bar", label: "Sales", data: sales,
          backgroundColor: cats.map(c => state.categories.has(c) || !state.categories.size ? "#101626" : "#c9cdd6"),
          borderRadius: 6, yAxisID: "y", maxBarThickness: 46 },
        { type: "line", label: "Profit Margin", data: margin, borderColor: "#e0a640", backgroundColor: "#e0a640",
          yAxisID: "y1", tension: 0.3, pointRadius: 4, pointBackgroundColor: "#e0a640", borderWidth: 2 },
      ]
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      onClick: (evt, els) => {
        if (!els.length) return;
        const idx = els[0].index;
        toggleFilter(state.categories, cats[idx]);
        setTimeout(render, 0);
      },
      onHover: (evt, els) => { evt.native.target.style.cursor = els.length ? "pointer" : "default"; },
      plugins: { legend: { position: "bottom", labels: { boxWidth: 10, usePointStyle: true, font: { size: 11 }, color: getCSSVar("--ink") } },
        tooltip: { callbacks: { label: (c) => c.dataset.label === "Profit Margin" ? `Margin: ${fmtPct(c.parsed.y)}` : `Sales: ${fmtUSD(c.parsed.y)}` } } },
      scales: {
        x: { grid: { display: false }, ticks: { font: { size: 11 }, color: getCSSVar("--slate") } },
        y: { position: "left", ticks: { callback: fmtUSDk, font: { size: 10 }, color: getCSSVar("--slate") }, grid: { color: gridColor } },
        y1: { position: "right", ticks: { callback: (v) => fmtPct(v), font: { size: 10 }, color: getCSSVar("--slate") }, grid: { display: false }, suggestedMin: 0, suggestedMax: 0.25 },
      }
    }
  });
}

function renderRegionSegmentChart(rows) {
  const regions = ALL_REGIONS.filter(r => rows.some(o => o.r === r));
  const regionsShown = regions.length ? regions : ALL_REGIONS;
  const segs = ALL_SEGMENTS;
  const colors = { "Consumer": "#e0a640", "Corporate": "#101626", "Home Office": "#2fa88f" };
  const gridColor = getCSSVar("--grid");
  const datasets = segs.map(sg => ({
    label: sg,
    backgroundColor: colors[sg] || "#6b7688",
    data: regionsShown.map(r => sum(rows.filter(o => o.r === r && o.sg === sg), "s")),
    borderRadius: 4,
    maxBarThickness: 40,
  }));

  const ctx = document.getElementById("chart-region").getContext("2d");
  if (charts.region) charts.region.destroy();
  charts.region = new Chart(ctx, {
    type: "bar",
    data: { labels: regionsShown, datasets },
    options: {
      responsive: true, maintainAspectRatio: false,
      onClick: (evt, els) => {
        if (!els.length) return;
        const idx = els[0].index;
        toggleFilter(state.regions, regionsShown[idx]);
        setTimeout(render, 0);
      },
      onHover: (evt, els) => { evt.native.target.style.cursor = els.length ? "pointer" : "default"; },
      plugins: { legend: { position: "bottom", labels: { boxWidth: 10, usePointStyle: true, font: { size: 11 }, color: getCSSVar("--ink") } },
        tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${fmtUSD(c.parsed.y)}` } } },
      scales: {
        x: { stacked: true, grid: { display: false }, ticks: { font: { size: 11 }, color: getCSSVar("--slate") } },
        y: { stacked: true, ticks: { callback: fmtUSDk, font: { size: 10 }, color: getCSSVar("--slate") }, grid: { color: gridColor } },
      }
    }
  });
}

function renderParetoChart(rows) {
  const m = groupSum(rows, o => o.sc);
  const subs = [...m.keys()].sort((a, b) => m.get(b).sales - m.get(a).sales);
  const sales = subs.map(k => m.get(k).sales);
  const total = sales.reduce((a, b) => a + b, 0) || 1;
  let running = 0;
  const cumPct = sales.map(v => { running += v; return running / total; });
  const gridColor = getCSSVar("--grid");

  const ctx = document.getElementById("chart-pareto").getContext("2d");
  if (charts.pareto) charts.pareto.destroy();
  charts.pareto = new Chart(ctx, {
    data: {
      labels: subs,
      datasets: [
        { type: "bar", label: "Sales", data: sales, backgroundColor: "#e0a640", borderRadius: 4, yAxisID: "y", maxBarThickness: 30 },
        { type: "line", label: "Cumulative %", data: cumPct, borderColor: getCSSVar("--ink"), backgroundColor: getCSSVar("--ink"),
          yAxisID: "y1", pointRadius: 2, borderWidth: 2, tension: 0.15 },
      ]
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: { legend: { position: "bottom", labels: { boxWidth: 10, usePointStyle: true, font: { size: 11 }, color: getCSSVar("--ink") } },
        tooltip: { callbacks: { label: (c) => c.dataset.label === "Cumulative %" ? `Cumulative: ${fmtPct(c.parsed.y)}` : `Sales: ${fmtUSD(c.parsed.y)}` } } },
      scales: {
        x: { grid: { display: false }, ticks: { font: { size: 9.5 }, maxRotation: 55, minRotation: 45, color: getCSSVar("--slate") } },
        y: { position: "left", ticks: { callback: fmtUSDk, font: { size: 10 }, color: getCSSVar("--slate") }, grid: { color: gridColor } },
        y1: { position: "right", min: 0, max: 1, ticks: { callback: (v) => fmtPct(v), font: { size: 10 }, color: getCSSVar("--slate") }, grid: { display: false } },
      }
    }
  });
}

function renderScatterChart(rows) {
  const sample = sampleArray(rows, 1200);
  const colorMap = { "Furniture": "#e0596b", "Office Supplies": "#e0a640", "Technology": "#2fa88f" };
  const gridColor = getCSSVar("--grid");
  const datasets = ALL_CATEGORIES.map(cat => ({
    label: cat,
    data: sample.filter(o => o.c === cat).map(o => ({ x: o.disc, y: o.p / o.s })),
    backgroundColor: (colorMap[cat] || "#6b7688") + "99",
    pointRadius: 3,
  }));

  const reg = linreg(rows.map(o => [o.disc, o.p / o.s]));
  if (reg) {
    const xs = [0, 0.5];
    datasets.push({
      type: "line", label: "Trend (all filtered orders)",
      data: xs.map(x => ({ x, y: reg.a + reg.b * x })),
      borderColor: getCSSVar("--ink"), borderWidth: 2, borderDash: [6, 3],
      pointRadius: 0, fill: false,
    });
  }

  document.getElementById("scatter-r").textContent = reg ? `r = ${reg.r.toFixed(2)}` : "r = n/a";

  const ctx = document.getElementById("chart-scatter").getContext("2d");
  if (charts.scatter) charts.scatter.destroy();
  charts.scatter = new Chart(ctx, {
    type: "scatter",
    data: { datasets },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: { legend: { position: "bottom", labels: { boxWidth: 10, usePointStyle: true, font: { size: 10.5 }, color: getCSSVar("--ink") } },
        tooltip: { callbacks: { label: (c) => c.dataset.label.startsWith("Trend") ? "Linear trend" : `Discount ${fmtPct(c.parsed.x)}, Margin ${fmtPct(c.parsed.y)}` } } },
      scales: {
        x: { title: { display: true, text: "Discount", font: { size: 11 }, color: getCSSVar("--slate") }, ticks: { callback: (v) => fmtPct(v), font: { size: 10 }, color: getCSSVar("--slate") }, grid: { color: gridColor } },
        y: { title: { display: true, text: "Profit Margin", font: { size: 11 }, color: getCSSVar("--slate") }, ticks: { callback: (v) => fmtPct(v), font: { size: 10 }, color: getCSSVar("--slate") }, grid: { color: gridColor } },
      }
    }
  });
}

function getCSSVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#000";
}

// ---------------------------------------------------------------- dynamic insights

function renderInsights(rows) {
  if (!rows.length) {
    document.getElementById("insight-1-metric").textContent = "—";
    document.getElementById("insight-2-metric").textContent = "—";
    document.getElementById("insight-3-metric").textContent = "—";
    return;
  }
  // Insight 1: discount/margin relationship
  const withMargin = rows.map(o => ({ ...o, m: o.p / o.s }));
  const highDisc = withMargin.filter(o => o.disc >= 0.30);
  const lowDisc = withMargin.filter(o => o.disc < 0.30);
  const highMargin = highDisc.length ? sum(highDisc, "m") / highDisc.length : NaN;
  const lowMargin = lowDisc.length ? sum(lowDisc, "m") / lowDisc.length : NaN;
  const lossShare = withMargin.filter(o => o.m < 0).length / withMargin.length;
  document.getElementById("insight-1-metric").textContent =
    isNaN(highMargin) ? `${fmtPct(lossShare)} of orders sold at a loss` :
    `${fmtPct(lowMargin)} margin below 30% discount → ${fmtPct(highMargin)} above · ${fmtPct(lossShare)} of orders are losses`;

  // Insight 2: sub-category revenue concentration (top 3 share)
  const subM = groupSum(rows, o => o.sc);
  const subSorted = [...subM.entries()].sort((a, b) => b[1].sales - a[1].sales);
  const totalSales = sum(rows, "s") || 1;
  const top3Share = subSorted.slice(0, 3).reduce((a, [, v]) => a + v.sales, 0) / totalSales;
  const top3Names = subSorted.slice(0, 3).map(([k]) => k).join(", ");
  document.getElementById("insight-2-metric").textContent =
    subSorted.length ? `${top3Names} = ${fmtPct(top3Share)} of revenue in this view` : "—";

  // Insight 3: category margin leader
  const catM = groupSum(rows, o => o.c);
  const catMargins = [...catM.entries()].map(([k, v]) => [k, v.sales ? v.profit / v.sales : 0]);
  catMargins.sort((a, b) => b[1] - a[1]);
  if (catMargins.length) {
    const [topCat, topMargin] = catMargins[0];
    const rest = catMargins.slice(1).map(([k, m]) => `${k} ${fmtPct(m)}`).join(" · ");
    document.getElementById("insight-3-metric").textContent =
      `${topCat} leads at ${fmtPct(topMargin)}${rest ? " vs. " + rest : ""}`;
  }
}

// ---------------------------------------------------------------- top movers

function renderTopMovers(rows) {
  const m = groupSum(rows, o => o.c + "|||" + o.sc);
  const data = [...m.entries()].map(([k, v]) => {
    const [c, sc] = k.split("|||");
    return { label: `${sc}`, cat: c, margin: v.sales ? v.profit / v.sales : 0, sales: v.sales };
  }).filter(d => d.sales > 0);

  data.sort((a, b) => b.margin - a.margin);
  const top = data.slice(0, 4);
  const bottom = data.slice(-4).reverse();

  const renderList = (containerId, items, positive) => {
    const el = document.getElementById(containerId);
    if (!items.length) { el.innerHTML = `<div class="empty-note">No data in current filter.</div>`; return; }
    const maxAbs = Math.max(...items.map(i => Math.abs(i.margin)), 0.01);
    el.innerHTML = items.map(i => `
      <div class="mover-row">
        <div class="mover-label">${i.label}<span class="mover-cat">${i.cat}</span></div>
        <div class="bar-track"><div class="bar-fill ${positive ? "pos" : "neg"}" style="width:${Math.min(100, Math.abs(i.margin) / maxAbs * 100)}%"></div></div>
        <div class="mover-val ${i.margin < 0 ? "neg-text" : ""}">${fmtPct(i.margin)}</div>
      </div>
    `).join("");
  };
  renderList("top-movers-up", top, true);
  renderList("top-movers-down", bottom, false);
}

// ---------------------------------------------------------------- data quality panel (static, from CLEANING_STATS)

function renderDataQuality() {
  const s = CLEANING_STATS;
  document.getElementById("dq-raw-rows").textContent = s.raw_rows.toLocaleString("en-US");
  document.getElementById("dq-clean-rows").textContent = s.cleaned_rows.toLocaleString("en-US");
  document.getElementById("dq-dupes").textContent = s.duplicate_order_ids_removed.toLocaleString("en-US");
  document.getElementById("dq-dropped").textContent = s.rows_dropped_missing_sales_profit.toLocaleString("en-US");
  document.getElementById("dq-negfix").textContent = s.negative_sales_corrected.toLocaleString("en-US");
  document.getElementById("dq-outliers").textContent = s.outliers_capped.toLocaleString("en-US");

  const list = document.getElementById("dq-missing-list");
  const entries = Object.entries(s.missing_by_column);
  list.innerHTML = entries.map(([col, n]) => `
    <div class="dq-missing-row">
      <span>${col}</span>
      <span class="mono">${n} rows</span>
    </div>
  `).join("");
}

// ---------------------------------------------------------------- summary table (by category/sub-category)

function renderSummaryTable(rows) {
  const m = groupSum(rows, o => o.c + "|||" + o.sc);
  let data = [...m.entries()].map(([k, v]) => {
    const [c, sc] = k.split("|||");
    return { category: c, subcategory: sc, sales: v.sales, profit: v.profit,
      margin: v.sales ? v.profit / v.sales : 0, orders: v.orders,
      avgDiscount: v.orders ? v.discSum / v.orders : 0 };
  });

  data.sort((a, b) => {
    const dir = state.sortDir === "asc" ? 1 : -1;
    const ka = a[state.sortKey], kb = b[state.sortKey];
    if (typeof ka === "string") return ka.localeCompare(kb) * dir;
    return (ka - kb) * dir;
  });

  const maxSales = Math.max(...data.map(d => d.sales), 1);
  const tbody = document.getElementById("table-body");
  if (!data.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="empty-note">No orders match the current filters.</td></tr>`;
    return;
  }
  tbody.innerHTML = data.map(d => `
    <tr>
      <td>${d.category}</td>
      <td>${d.subcategory}</td>
      <td class="num">
        <div class="bar-cell">
          <div class="bar-track"><div class="bar-fill" style="width:${(d.sales / maxSales * 100).toFixed(1)}%"></div></div>
          <span>${fmtUSD(d.sales)}</span>
        </div>
      </td>
      <td class="num">${fmtUSD(d.profit)}</td>
      <td class="num" style="color:${d.margin < 0.10 ? 'var(--coral)' : d.margin > 0.18 ? 'var(--teal)' : 'inherit'}">${fmtPct(d.margin)}</td>
      <td class="num">${d.orders.toLocaleString("en-US")}</td>
    </tr>
  `).join("");
}

function updateSortArrows() {
  document.querySelectorAll("#summary-table th[data-key]").forEach(th => {
    const arrow = th.querySelector(".arrow");
    arrow.textContent = th.dataset.key === state.sortKey ? (state.sortDir === "asc" ? "▲" : "▼") : "";
  });
}

// ---------------------------------------------------------------- order-detail table (search + sort + paginate)

function renderDetailTable(rows) {
  let data = rows;
  const q = state.detailSearch.trim().toLowerCase();
  if (q) {
    data = data.filter(o =>
      o.id.toLowerCase().includes(q) || o.cn.toLowerCase().includes(q) ||
      o.pn.toLowerCase().includes(q) || o.c.toLowerCase().includes(q) ||
      o.sc.toLowerCase().includes(q) || o.r.toLowerCase().includes(q) || o.st.toLowerCase().includes(q)
    );
  }

  data = data.slice().sort((a, b) => {
    const dir = state.detailSortDir === "asc" ? 1 : -1;
    const ka = a[state.detailSortKey], kb = b[state.detailSortKey];
    if (typeof ka === "string") return ka.localeCompare(kb) * dir;
    return (ka - kb) * dir;
  });

  const total = data.length;
  const pageSize = state.detailPageSize;
  const maxPage = Math.max(1, Math.ceil(total / pageSize));
  if (state.detailPage > maxPage) state.detailPage = maxPage;
  const startIdx = (state.detailPage - 1) * pageSize;
  const pageRows = data.slice(startIdx, startIdx + pageSize);

  const tbody = document.getElementById("detail-table-body");
  if (!pageRows.length) {
    tbody.innerHTML = `<tr><td colspan="9" class="empty-note">No orders match your search/filters.</td></tr>`;
  } else {
    tbody.innerHTML = pageRows.map(o => `
      <tr>
        <td class="mono">${o.id}</td>
        <td>${o.d}</td>
        <td>${o.cn}</td>
        <td>${o.c}<span class="sub-hint">${o.sc}</span></td>
        <td>${o.r}<span class="sub-hint">${o.st}</span></td>
        <td>${o.sg}</td>
        <td class="num">${fmtUSD(o.s)}</td>
        <td class="num" style="color:${o.p < 0 ? 'var(--coral)' : 'inherit'}">${fmtUSD(o.p)}</td>
        <td class="num">${fmtPct(o.disc, 0)}</td>
      </tr>
    `).join("");
  }

  document.getElementById("detail-page-info").textContent =
    total ? `${(startIdx + 1).toLocaleString()}–${Math.min(startIdx + pageSize, total).toLocaleString()} of ${total.toLocaleString()}` : "0 results";
  document.getElementById("detail-prev").disabled = state.detailPage <= 1;
  document.getElementById("detail-next").disabled = state.detailPage >= maxPage;

  document.querySelectorAll("#detail-table th[data-dkey]").forEach(th => {
    const arrow = th.querySelector(".arrow");
    arrow.textContent = th.dataset.dkey === state.detailSortKey ? (state.detailSortDir === "asc" ? "▲" : "▼") : "";
  });
}

// ---------------------------------------------------------------- render orchestration

function render() {
  const rows = getFiltered();
  document.getElementById("filter-count").textContent = `${rows.length.toLocaleString("en-US")} of ${ORDERS.length.toLocaleString("en-US")}`;

  renderKPIs(rows);
  renderTrendChart(rows);
  renderCategoryChart(rows);
  renderRegionSegmentChart(rows);
  renderParetoChart(rows);
  renderScatterChart(rows);
  renderInsights(rows);
  renderTopMovers(rows);

  if (state.tableTab === "summary") {
    renderSummaryTable(rows);
    updateSortArrows();
  } else {
    renderDetailTable(rows);
  }

  refreshChipStates();
  document.getElementById("export-count").textContent = rows.length.toLocaleString("en-US");
}

function refreshChipStates() {
  document.querySelectorAll("#chip-categories .chip").forEach(c => c.classList.toggle("active", state.categories.has(c.textContent)));
  document.querySelectorAll("#chip-regions .chip").forEach(c => c.classList.toggle("active", state.regions.has(c.textContent)));
  document.querySelectorAll("#chip-segments .chip").forEach(c => c.classList.toggle("active", state.segments.has(c.textContent)));
}

// ---------------------------------------------------------------- init

function init() {
  buildChips("chip-categories", ALL_CATEGORIES, state.categories);
  buildChips("chip-regions", ALL_REGIONS, state.regions);
  buildChips("chip-segments", ALL_SEGMENTS, state.segments);

  ["date-from", "date-to"].forEach(id => {
    document.getElementById(id).min = DATASET_MIN;
    document.getElementById(id).max = DATASET_MAX;
  });
  document.getElementById("date-from").value = DATASET_MIN;
  document.getElementById("date-to").value = DATASET_MAX;

  document.getElementById("date-from").addEventListener("change", (e) => { state.dateFrom = e.target.value || null; render(); });
  document.getElementById("date-to").addEventListener("change", (e) => { state.dateTo = e.target.value || null; render(); });

  document.getElementById("reset-filters").addEventListener("click", () => {
    state.categories.clear(); state.regions.clear(); state.segments.clear();
    document.getElementById("date-from").value = DATASET_MIN;
    document.getElementById("date-to").value = DATASET_MAX;
    state.dateFrom = null; state.dateTo = null;
    render();
  });

  document.getElementById("compare-toggle").addEventListener("change", (e) => {
    state.compare = e.target.checked;
    render();
  });

  document.querySelectorAll("#summary-table th[data-key]").forEach(th => {
    th.addEventListener("click", () => {
      const key = th.dataset.key;
      state.sortDir = state.sortKey === key ? (state.sortDir === "asc" ? "desc" : "asc") : "desc";
      state.sortKey = key;
      render();
    });
  });

  document.querySelectorAll("#detail-table th[data-dkey]").forEach(th => {
    th.addEventListener("click", () => {
      const key = th.dataset.dkey;
      state.detailSortDir = state.detailSortKey === key ? (state.detailSortDir === "asc" ? "desc" : "asc") : "desc";
      state.detailSortKey = key;
      state.detailPage = 1;
      render();
    });
  });

  document.getElementById("tab-summary").addEventListener("click", () => setTableTab("summary"));
  document.getElementById("tab-detail").addEventListener("click", () => setTableTab("detail"));

  document.getElementById("detail-search").addEventListener("input", (e) => {
    state.detailSearch = e.target.value;
    state.detailPage = 1;
    renderDetailTable(getFiltered());
  });
  document.getElementById("detail-prev").addEventListener("click", () => {
    if (state.detailPage > 1) { state.detailPage--; renderDetailTable(getFiltered()); }
  });
  document.getElementById("detail-next").addEventListener("click", () => {
    state.detailPage++; renderDetailTable(getFiltered());
  });

  document.getElementById("export-btn").addEventListener("click", () => {
    downloadCSV(getFiltered(), "retail_sales_filtered_export.csv");
  });

  document.getElementById("theme-toggle").addEventListener("click", () => {
    state.theme = state.theme === "light" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", state.theme);
    document.getElementById("theme-toggle").textContent = state.theme === "light" ? "🌙 Dark" : "☀️ Light";
    render(); // re-render charts to pick up new CSS var colors
  });

  document.getElementById("data-window").textContent = `${SUMMARY.date_min} → ${SUMMARY.date_max}`;
  document.getElementById("row-count").textContent = SUMMARY.row_count.toLocaleString("en-US");

  renderDataQuality();
  render();
}

function setTableTab(tab) {
  state.tableTab = tab;
  document.getElementById("tab-summary").classList.toggle("active", tab === "summary");
  document.getElementById("tab-detail").classList.toggle("active", tab === "detail");
  document.getElementById("panel-summary-table").style.display = tab === "summary" ? "" : "none";
  document.getElementById("panel-detail-table").style.display = tab === "detail" ? "" : "none";
  if (tab === "summary") { renderSummaryTable(getFiltered()); updateSortArrows(); }
  else { renderDetailTable(getFiltered()); }
}

document.addEventListener("DOMContentLoaded", init);
