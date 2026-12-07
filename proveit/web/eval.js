"use strict";
// The eval page. Shows the dict `python -m proveit.eval` prints: from /api/eval locally, from window.PROVEIT_EVAL in
// the hosted copy.

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const pct = (a, b) => (b ? `${((100 * a) / b).toFixed(1)}%` : "–");

const ORDER = ["SUPPORTED", "CONTRADICTED", "TOO FEW ROUNDS", "TRUE BUT NOT A TELL", "STALE", "CAN'T OBSERVE",
  "DATA ERROR", "NO READING"];
const SOURCES = [["all", "All lines"], ["public", "Public lines"], ["constructed", "Constructed lines"]];

let res = null;
let source = "all";

function stampsIn(matrix) {
  const seen = new Set();
  Object.entries(matrix).forEach(([lab, row]) => { seen.add(lab); Object.keys(row).forEach((s) => seen.add(s)); });
  return ORDER.filter((s) => seen.has(s)).concat([...seen].filter((s) => !ORDER.includes(s)));
}

function matrixTable(matrix, cols, rows, cell) {
  let h = '<table class="m"><thead><tr><th>Hand label \\ stamp given</th>';
  h += cols.map((c) => `<th>${esc(c)}</th>`).join("") + "<th>labels</th></tr></thead><tbody>";
  rows.forEach((lab) => {
    const row = matrix[lab] || {};
    const total = Object.values(row).reduce((a, b) => a + b, 0);
    h += `<tr><td class="l">${esc(lab)}</td>`;
    h += cols.map((c) => {
      const n = cell(lab, c, row);
      const cls = !n ? "" : c === lab ? "diag" : "off";
      return `<td class="${cls}">${n || ""}</td>`;
    }).join("");
    h += `<td>${total}</td></tr>`;
  });
  return h + "</tbody></table>";
}

function scoreBlock(title, agree, labels, matrixHtml, note) {
  return `<div class="score"><h2>${title}</h2><div class="big">${agree} of ${labels}<small>stamps agree · ${pct(agree, labels)}</small></div>
    <p class="note">${note}</p>${matrixHtml}</div>`;
}

function reading(r) {
  if (!r) return "<i>none</i>";
  if (r.cant) return `CAN'T OBSERVE (${esc(r.cant)})`;
  const flat = [];
  const walk = (o, pre) => Object.entries(o).forEach(([k, v]) => {
    if (v && typeof v === "object" && !Array.isArray(v)) walk(v, `${pre}${k}.`);
    else flat.push(`${pre}${k}=${Array.isArray(v) ? v.join(",") : v}`);
  });
  walk(r, "");
  return esc(flat.join(" · "));
}

function missRows(misses, stampMisses) {
  const byId = {};
  stampMisses.forEach((m) => { (byId[m.id] = byId[m.id] || []).push(m); });
  let h = "";
  misses.forEach((m) => {
    const sm = byId[m.id] || [];
    delete byId[m.id];
    const n = Math.max(m.want.length, m.got.length);
    let rr = "";
    for (let i = 0; i < n; i++) {
      rr += `<div class="rd"><span>label</span> ${reading(m.want[i])}</div><div class="rd got"><span>parsed</span> ${reading(m.got[i])}</div>`;
    }
    const st = sm.length ? sm.map((s) => `#${s.reading} ${esc(s.label)} &rarr; <b>${esc(s.got)}</b>`).join("<br>") : "stamp agrees";
    h += `<tr><td class="l"><b>${esc(m.id)}</b><br><span class="note">${esc(m.source)}</span></td>
      <td class="l"><p class="quote">“${esc(m.text)}”</p>${rr}</td><td class="l">${st}</td></tr>`;
  });
  Object.values(byId).flat().forEach((s) => {
    h += `<tr><td class="l"><b>${esc(s.id)}</b><br><span class="note">${esc(s.source)}</span></td>
      <td class="l">read as labelled</td><td class="l">#${s.reading} ${esc(s.label)} &rarr; <b>${esc(s.got)}</b></td></tr>`;
  });
  return h;
}

function render() {
  const st = res.stamp[source], p = res.parse[source];
  const keep = (m) => source === "all" || m.source === source;
  const misses = res.misses.filter(keep), stampMisses = res.stamp_misses.filter(keep);
  const rows = stampsIn(res.stamp.all.matrix).filter((s) => res.stamp.all.matrix[s]);
  const cols = stampsIn(st.matrix);
  const mine = matrixTable(st.matrix, cols, rows, (lab, c, row) => row[c] || 0);
  const baseRows = Object.fromEntries(rows.map((lab) => [lab, { SUPPORTED: Object.values(st.matrix[lab] || {}).reduce((a, b) => a + b, 0) }]));
  const base = matrixTable(baseRows, ["SUPPORTED"], rows, (lab, c, row) => row[c] || 0);
  const hc = res.engine_vs_labels, cr = res.cold_run, cm = res.committed;

  let h = `<div class="tabs">${SOURCES.map(([k, label]) =>
    `<button class="${k === source ? "primary" : "ghost"}" data-src="${k}">${label} (${res.parse[k].lines})</button>`).join("")}</div>`;
  h += `<p class="devset">${esc(res.note)}</p>`;
  h += '<div class="scores">';
  h += scoreBlock("Prove It", st.agree, st.labels, mine,
    `Parser: ${p.lines_right || 0} of ${p.lines} lines read exactly as labelled (${pct(p.lines_right || 0, p.lines)}); ` +
    `${p.readings_matched || 0} of ${p.hand_readings} hand readings matched, ${p.parsed_readings} parsed.`);
  h += scoreBlock("Always SUPPORTED", st.baseline, st.labels, base,
    "The baseline: a checker that stamps every claim SUPPORTED, scored on the same hand labels.");
  h += "</div>";
  h += `<h2>Misses (${misses.length} lines read differently, ${stampMisses.length} stamps that disagree)</h2>
    <table class="m misses"><thead><tr><th>Line</th><th>Text, hand reading and parsed reading</th><th>Stamp: label &rarr; given</th></tr></thead>
    <tbody>${missRows(misses, stampMisses) || '<tr><td class="l" colspan="3">None.</td></tr>'}</tbody></table>`;
  h += `<h2>Where the labels come from</h2><ul class="facts">
    <li>Hand labels: <code>${esc(res.labels.made_by)}</code>, a counting script over the raw feeds that shares no code with the engine.</li>
    <li>Store against raw feeds on the hand readings: ${hc.identical} of ${hc.readings} identical (stamp, x and n).${
      hc.differ.map((d) => ` ${esc(d.id)}#${d.reading} differs.`).join("")}</li>
    <li>First committed: <code>eval/hunches.jsonl</code> ${esc(cm["eval/hunches.jsonl"] || "not in git")},
      <code>eval/labels.json</code> ${esc(cm["eval/labels.json"] || "not in git")},
      the parser <code>proveit/parse/</code> ${esc(cm["proveit/parse/"] || "not in git")}.</li>
    <li>Cold run: ${cr.lines} lines parsed in ${cr.parse_s} s and checked in ${cr.check_s} s (${cr.total_s} s), parse
      cache made ${esc(res.cache.made_at)}. This page: <code>${esc(res.made_by)}</code> at ${esc(res.run_at)}.</li></ul>`;
  $("eval").innerHTML = h;
  $("eval").querySelectorAll("[data-src]").forEach((b) => b.addEventListener("click", () => { source = b.dataset.src; render(); }));
}

async function init() {
  if (window.PROVEIT_EVAL) {
    res = window.PROVEIT_EVAL;
  } else {
    try {
      res = await (await fetch("api/eval")).json();
    } catch (e) {
      res = { error: "The app did not answer. Is it running?" };
    }
  }
  if (res.error) {
    $("eval").innerHTML = `<div class="banner">${esc(res.error)}</div>`;
    return;
  }
  render();
}

init();
