// app/web/static/app.js
// Shared helpers for every page built on base.html. Rules: docs/FRONTEND.md.
//   esc(value)            makes text safe before it goes into HTML (protects from XSS) - ALWAYS use it
//   money(x)              312450.5 -> "312 450,5 ₸" (the same as the |money filter in Jinja)
//   t(key, {name: ...})   a text in the current language (window.I18N from base.html)
//   statusKind(status)    "Paid" -> "ok", "Overdue" -> "bad", ...  (same as the status macro)
//   statusChip(status)    the coloured status pill as HTML
//   show(el, yes)         show / hide an element (the "hidden" class)
"use strict";

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
}

function money(x) {
  return Number(x).toLocaleString("ru-RU", {maximumFractionDigits: 2}) + " ₸";
}

function t(key, values) {
  const texts = window.I18N || {};
  let text = texts[key] ?? key;
  for (const [name, value] of Object.entries(values || {})) text = text.split(`{${name}}`).join(String(value));
  return text;
}

// One place that decides the colour of every status of the system.
const STATUS_KIND = {
  "Paid": "ok", "Approved": "ok", "PASS": "ok",
  "Pending": "warn", "Pending Admin Review": "warn", "MANUAL_REVIEW": "warn",
  "Overdue": "bad", "Rejected": "bad", "FAIL": "bad",
  "new": "info", "in_progress": "warn", "closed": "ok",
};
function statusKind(status) {
  return STATUS_KIND[status] || "neutral";
}
function statusChip(status) {
  const label = (window.I18N || {})["status." + status] ?? status;   // unknown status: shown as is
  return `<span class="chip chip-${statusKind(status)}">${esc(label)}</span>`;
}

function show(element, yes = true) {
  element.classList.toggle("hidden", !yes);
}

// ---- theme (base.html sets data-theme before CSS; this only wires the sun/moon button) ----
const THEME_KEY = "tulpar-theme";
function applyTheme(theme, persist) {
  document.documentElement.setAttribute("data-theme", theme);
  document.documentElement.style.colorScheme = theme;
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute("content", theme === "dark" ? "#0E1C2B" : "#14B8C4");
  const button = document.getElementById("theme-toggle");
  if (button) {
    const dark = theme === "dark";
    button.setAttribute("aria-pressed", dark ? "true" : "false");
    button.setAttribute("aria-label", dark ? t("theme.to_light") : t("theme.to_dark"));
  }
  if (persist) {
    try { localStorage.setItem(THEME_KEY, theme); } catch (err) { /* private mode */ }
  }
  // Charts use CSS variables, so they recolor with the tokens. Pages can still listen.
  document.dispatchEvent(new CustomEvent("tulpar-theme", {detail: theme}));
}
function initTheme() {
  const button = document.getElementById("theme-toggle");
  const theme = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
  applyTheme(theme, false);
  if (button) {
    button.addEventListener("click", () => {
      const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(next, true);
    });
  }
}

// ---- empty states: a small Tulpar horse (inline SVG, brand tokens, both themes) ----
function emptyArt(kind) {
  const coin = kind === "coins"
    ? `<circle cx="146" cy="36" r="11" fill="var(--color-gold)"/><circle cx="146" cy="36" r="5.5" fill="none" stroke="var(--color-ink)" stroke-width="1.6"/><circle cx="132" cy="48" r="8" fill="var(--color-gold-strong)"/>`
    : "";
  const paper = kind === "inbox"
    ? `<rect x="126" y="28" width="30" height="24" rx="4" fill="var(--color-surface)" stroke="var(--color-accent)" stroke-width="1.6"/><path d="M132 36h18M132 42h12" stroke="var(--color-muted)" stroke-width="1.6" stroke-linecap="round"/>`
    : "";
  return `<svg class="empty-art" viewBox="0 0 168 120" aria-hidden="true" focusable="false">
    <rect x="8" y="14" width="152" height="94" rx="20" fill="var(--color-accent-soft)"/>
    <path d="M22 36h28M22 46h18" stroke="var(--color-brand)" stroke-width="3" stroke-linecap="round"/>
    <path d="M26 56h20" stroke="var(--color-gold)" stroke-width="3" stroke-linecap="round"/>
    <path d="M84 72c14-22 40-30 56-18-22 5-34 20-32 34 16-12 32-10 40 2-20 0-34 10-42 24" fill="var(--color-gold)"/>
    <ellipse cx="76" cy="86" rx="30" ry="15" fill="var(--color-brand)"/>
    <path d="M98 78c8-8 20-24 14-38-14 12-16 24-12 36" fill="var(--color-accent)"/>
    <circle cx="116" cy="42" r="8.5" fill="var(--color-accent)"/>
    <path d="M110 36l6-11 8 9z" fill="var(--color-accent-strong)"/>
    <circle cx="118.5" cy="40.5" r="1.7" fill="var(--color-ink)"/>
    <path d="M54 98v12M68 100v10M86 100v10M100 96v14" stroke="var(--color-accent-strong)" stroke-width="3.2" stroke-linecap="round"/>
    ${coin}${paper}
  </svg>`;
}
function emptyState(options) {
  const state = typeof options === "string" ? {title: t(options)} : (options || {});
  const extra = state.extra ? " " + state.extra : "";
  return `<div class="empty-state${extra}">${emptyArt(state.art || "horse")}
    ${state.title ? `<p class="empty-title">${esc(state.title)}</p>` : ""}
    ${state.text ? `<p class="empty-text">${esc(state.text)}</p>` : ""}
    ${state.action || ""}</div>`;
}
function emptyRow(cols, options) {
  return `<tr class="empty-row"><td colspan="${cols}">${emptyState(options)}</td></tr>`;
}
function setRows(tbodyId, html, emptyOptions) {
  const body = document.getElementById(tbodyId);
  const table = body && body.closest("table");
  if (!body) return;
  body.innerHTML = html || emptyRow(99, emptyOptions);
  if (table) table.classList.toggle("is-empty", !html);
}

// ---- repayment progress: role=progressbar + "2 из 12 · 17%" ----
let repaySeq = 0;
function repayProgress(paid, total) {
  const done = Number(paid) || 0;
  const all = Number(total) || 0;
  const pct = all ? Math.round(done / all * 100) : 0;
  const label = t("progress.paid_of", {paid: done, total: all, pct});
  const id = "repay-label-" + (++repaySeq);
  return `<div class="repay" role="progressbar" aria-valuenow="${done}" aria-valuemin="0" aria-valuemax="${all}" aria-valuetext="${esc(label)}" aria-labelledby="${id}">
    <div class="repay-track" aria-hidden="true"><div class="repay-fill${pct >= 100 ? " is-done" : ""}" style="width:${pct}%"></div></div>
    <span class="repay-label" id="${id}">${esc(label)}</span></div>`;
}

// ---- inline SVG charts (no library). Colors are theme tokens, so a theme switch recolors them. ----
const CHART_TONES = {ok: 1, warn: 1, bad: 1, info: 1, accent: 1, gold: 1, brand: 1, muted: 1, line: 1};
function chartTone(tone) {
  return CHART_TONES[tone] ? tone : "accent";
}
function donutChart(segments, options) {
  const opts = options || {};
  const total = segments.reduce((sum, item) => sum + (Number(item.value) || 0), 0);
  if (!total) return "";
  const radius = 42;
  const circle = 2 * Math.PI * radius;
  const active = segments.filter(item => Number(item.value) > 0);
  const gap = active.length > 1 ? Math.min(8, circle * 0.02) : 0;
  let offset = 0;
  const arcs = active.map(item => {
    const length = Math.max(1, circle * (Number(item.value) || 0) / total - gap);
    const arc = `<circle cx="60" cy="60" r="${radius}" fill="none" stroke="var(--color-${chartTone(item.tone)})" stroke-width="13" stroke-dasharray="${length.toFixed(2)} ${(circle - length).toFixed(2)}" stroke-dashoffset="${(-offset).toFixed(2)}" transform="rotate(-90 60 60)"/>`;
    offset += length + gap;
    return arc;
  }).join("");
  const legend = segments.map(item => {
    const share = Math.round((Number(item.value) || 0) / total * 100);
    const text = item.text != null ? item.text : share + "%";
    return `<li><span class="chart-dot" style="--tone:var(--color-${chartTone(item.tone)})"></span><span>${esc(item.label)}</span><b class="tabular-nums">${esc(text)}</b></li>`;
  }).join("");
  const sub = opts.sub ? `<text class="chart-sub" x="60" y="74" text-anchor="middle">${esc(opts.sub)}</text>` : "";
  return `<div class="chart"><svg class="chart-donut" viewBox="0 0 120 120" role="img" aria-label="${esc(opts.aria || "")}">${arcs}<text class="chart-center" x="60" y="${opts.sub ? 58 : 64}" text-anchor="middle">${esc(opts.center || "")}</text>${sub}</svg><ul class="chart-legend">${legend}</ul></div>`;
}
function columnsChart(items, ariaLabel) {
  const count = items.length;
  if (!count) return "";
  const max = Math.max(...items.map(item => Number(item.value) || 0), 1);
  const rotate = count > 4 && items.some(item => String(item.label || "").length > 3);
  const height = rotate ? 210 : 176;
  const padTop = 22;
  const padBottom = rotate ? 58 : 28;
  const padX = 8;
  const width = Math.max(280, count * 46);
  const inner = height - padTop - padBottom;
  const slot = (width - padX * 2) / count;
  const barWidth = Math.min(26, slot * 0.58);
  const parts = [0.5, 1].map(part => {
    const y = padTop + inner * (1 - part);
    return `<line x1="${padX}" x2="${width - padX}" y1="${y.toFixed(1)}" y2="${y.toFixed(1)}" stroke="var(--color-line)" stroke-dasharray="3 4"/>`;
  });
  items.forEach((item, index) => {
    const value = Number(item.value) || 0;
    const barHeight = value > 0 ? Math.max(4, inner * value / max) : 0;
    const x = padX + index * slot + (slot - barWidth) / 2;
    const y = padTop + inner - barHeight;
    const center = x + barWidth / 2;
    parts.push(`<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barWidth.toFixed(1)}" height="${barHeight.toFixed(1)}" rx="5" fill="var(--color-${chartTone(item.tone)})"><title>${esc(item.title || item.label || "")}</title></rect>`);
    if (item.top) {
      parts.push(`<text class="chart-top" x="${center.toFixed(1)}" y="${Math.max(12, y - 5).toFixed(1)}" text-anchor="middle">${esc(item.top)}</text>`);
    }
    if (item.showLabel !== false) {
      const labelY = height - 8;
      parts.push(rotate
        ? `<text class="chart-tick" x="${center.toFixed(1)}" y="${labelY}" text-anchor="end" transform="rotate(-40 ${center.toFixed(1)} ${labelY})">${esc(item.label || "")}</text>`
        : `<text class="chart-tick" x="${center.toFixed(1)}" y="${labelY}" text-anchor="middle">${esc(item.label || "")}</text>`);
    }
  });
  return `<svg class="chart-columns" viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(ariaLabel || "")}" preserveAspectRatio="xMidYMid meet">${parts.join("")}</svg>`;
}
function loanBars(loans) {
  return `<div class="hbar">${loans.map(loan => {
    const done = Number(loan.paid_count) || 0;
    const all = Number(loan.payments_count) || 0;
    const pct = all ? Math.round(done / all * 100) : 0;
    const label = t("progress.paid_of", {paid: done, total: all, pct});
    const name = t("chart.loan", {id: loan.loan_id});
    return `<div class="hbar-row"><div class="hbar-meta"><span>${esc(name)}</span><span>${esc(label)}</span></div>
      <div class="hbar-track" role="img" aria-label="${esc(name + ", " + label)}"><span class="hbar-fill${pct >= 100 ? " is-done" : ""}" style="width:${pct}%"></span></div></div>`;
  }).join("")}</div>`;
}
function compactMoney(value) {
  const number = Number(value) || 0;
  const abs = Math.abs(number);
  if (abs >= 1000000) return (number / 1000000).toLocaleString("ru-RU", {maximumFractionDigits: 1}) + "M";
  if (abs >= 1000) return (number / 1000).toLocaleString("ru-RU", {maximumFractionDigits: 0}) + "k";
  return money(number);
}

initTheme();
