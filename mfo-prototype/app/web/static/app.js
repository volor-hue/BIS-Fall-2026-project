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
