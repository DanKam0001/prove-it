"use strict";
// The verdict sheet. Talks to the local app (/api/...). The hosted copy starts from window.PROVEIT_STATIC (the proof
// run's example cards) and sends pastes to the live checker on the PC that holds the data, when it answers.

const STATIC = window.PROVEIT_STATIC || null;
let LIVE = false;
const OFFLINE = "The live checker is off right now: it runs on the builder's PC, because the GRID data may not " +
  "leave it. Below is the frozen proof run of the example notes.";
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const f3 = (v) => (v == null ? "–" : v.toFixed(3));

const EXAMPLE = [
  "# G2 Esports",
  "- They are strong on defense.",
  "- They are strong on Ascent.",
  "- They go B after winning the pistol on attack.",
  "- They win most pistol rounds against Cloud9.",
  "- They love to fake A before hitting B.",
  "- Their Sova recons early on attack.",
].join("\n");

// The self-scout (proveit/proof.py SELF_DOC): lines a rival might write about Cloud9, read as what they get right.
const SELF = [
  "# Cloud9",
  "- Their Breach uses Fault Line early on attack.",
  "- Their Sova recons early on defense.",
  "- They are strong on attack.",
  "- They go B on attack.",
  "- They always have an Operator on defense.",
  "- They save after losing the pistol.",
  "- They win the pistol on defense.",
  "- They fake A then hit B on Lotus.",
].join("\n");

let cards = [];
let current = null;
let shown = null; // the last sheet drawn, [res, note], so the self-view switch can redraw it
let fields = STATIC ? STATIC.fields : null;

function stampClass(s) {
  return {
    "SUPPORTED": "s-supported", "CONTRADICTED": "s-contradicted", "TOO FEW ROUNDS": "s-toofew",
    "CAN'T OBSERVE": "s-cant", "TRUE BUT NOT A TELL": "s-tell", "STALE": "s-stale",
  }[s] || "s-error";
}

// The coach's call, in plan order: what to plan for first, what the notes got wrong second, the rest after.
const CALL_ORDER = ["PLAN FOR IT", "WRONG", "CHANGED LATELY", "EVERY TEAM DOES IT", "CAN'T TELL YET", "CHECK THE VOD"];
const CALL_CLASS = {
  "PLAN FOR IT": "c-plan", "WRONG": "c-wrong", "CHANGED LATELY": "c-changed", "EVERY TEAM DOES IT": "c-every",
  "CAN'T TELL YET": "c-tell", "CHECK THE VOD": "c-vod",
};
const callOf = (c) => c.call || c.stamp;
// "Notes about my own team": the same calls and numbers, each action worded as what a rival can read about you.
const selfView = () => Boolean($("self-view") && $("self-view").checked);
const actionOf = (c) => (selfView() && c.self_prepare) || c.prepare;
const callRank = (c) => { const i = CALL_ORDER.indexOf(callOf(c)); return i < 0 ? CALL_ORDER.length : i; };

function bar(c) {
  if (c.lo == null && c.rate == null) return "";
  const pct = (v) => `${(Math.max(0, Math.min(1, v)) * 100).toFixed(2)}%`;
  let h = '<div class="bar" aria-hidden="true"><div class="track"></div>';
  if (c.lo != null) h += `<div class="ci" style="left:${pct(c.lo)};width:${pct(c.hi - c.lo)}"></div>`;
  if (c.target != null) h += `<div class="tgt" style="left:${pct(c.target)}"></div>`;
  if (c.base != null) h += `<div class="base" style="left:${pct(c.base)}"></div>`;
  return h + "</div>";
}

function numbers(c) {
  if (c.stamp === "CAN'T OBSERVE") {
    return `<div class="numbers"><div class="big">no rate</div><div class="nums">${esc(c.reason)}</div></div>`;
  }
  if (c.stamp === "DATA ERROR") {
    return `<div class="numbers"><div class="big">no rate</div><div class="nums">data error</div></div>`;
  }
  const unit = c.unit === "pool" ? "pool maps" : c.unit === "map" ? "maps" : "rounds";
  let h = `<div class="numbers"><div class="big">${c.x} of ${c.n}<small>${unit}</small></div>`;
  if (c.lo != null) {
    h += `<div class="nums">rate <b>${f3(c.rate)}</b> · 90% <b>${f3(c.lo)}–${f3(c.hi)}</b></div>`;
  } else if (c.n) {
    h += `<div class="nums">rate <b>${f3(c.rate)}</b> · too few for an interval</div>`;
  }
  h += `<div class="nums">league <b>${f3(c.base)}</b> (${c.base_x} of ${c.base_n})`;
  if (c.target != null) h += ` · claim ${esc(c.asserts)}`;
  h += "</div>";
  if (c.recent && c.recent.n) {
    h += `<div class="nums">since ${esc(c.recent.since)}: ${c.recent.x} of ${c.recent.n}</div>`;
  }
  return h + bar(c) + "</div>";
}

function cardHtml(c) {
  const call = callOf(c);
  const evidence = c.stamp && c.stamp !== call ? `<span class="evidence">evidence: <b>${esc(c.stamp)}</b></span>` : "";
  let mid = `<p class="quote">“${esc(c.line)}”</p>`;
  if (actionOf(c)) mid += `<p class="action">${esc(actionOf(c))}</p>`;
  if (c.scope) mid += `<p class="scope">${esc(c.headline || "")} · ${esc(c.scope)}</p>`;
  if (c.why) mid += `<p class="reason">${esc(c.why)}</p>`;
  if (c.stamp === "CAN'T OBSERVE") mid += `<p class="reason">${esc(c.what || "")}: ${esc(c.reason)}.</p>`;
  if (c.stamp === "DATA ERROR") mid += `<p class="reason">${esc(c.message)}</p>`;
  return `<div class="stampcol"><span class="call ${CALL_CLASS[call] || "c-error"}">${esc(call)}</span>${evidence}</div>
    <div>${mid}</div>${numbers(c)}`;
}

function teamOf(list) {
  const n = {};
  list.forEach((c) => { const t = c.team || (c.reading && c.reading.team); if (t) n[t] = (n[t] || 0) + 1; });
  return Object.keys(n).sort((a, b) => n[b] - n[a])[0] || "";
}

function planText(list) {
  const team = teamOf(list);
  const NL = "\n";
  const what = selfView() ? `Self-scout${team ? ` of ${team}` : ""}: what a rival's notes get right` :
    `Game plan${team ? ` vs ${team}` : ""}`;
  let t = `${what} (Prove It, ${list.length} line${list.length === 1 ? "" : "s"} checked)` + NL;
  CALL_ORDER.concat(["DATA ERROR"]).forEach((call) => {
    const these = list.filter((c) => callOf(c) === call);
    if (!these.length) return;
    t += NL + call + NL + these.map((c) => `- "${c.line}"` + NL + `  ${actionOf(c) || c.message || ""}`).join(NL) + NL;
  });
  return t;
}

function planHead(list) {
  const team = teamOf(list);
  const counts = CALL_ORDER.map((call) => [call, list.filter((c) => callOf(c) === call).length]).filter(([, n]) => n);
  const pills = counts.map(([call, n]) => `<span class="pill ${CALL_CLASS[call]}"><b>${n}</b> ${esc(call)}</span>`).join("");
  const title = selfView() ? `Self-scout: what a rival's notes on ${esc(team || "you")} get right` :
    `Game plan${team ? ` vs ${esc(team)}` : ""}`;
  const sub = selfView() ? '<p class="selfnote">Read each call as the rival\'s: PLAN FOR IT is a habit they can ' +
    "plan for, WRONG is a note on you the rounds disprove, CAN'T TELL YET is too few rounds for them to read.</p>" : "";
  return `<div class="planhead"><div><h2>${title}</h2>${sub}` +
    `<div class="pills">${pills}</div></div><button id="copyplan" class="ghost" type="button">Copy plan</button></div>`;
}

function renderSheet(res, note) {
  const sheet = $("sheet");
  shown = [res, note];
  if (res.empty || res.error) {
    sheet.innerHTML = `<div class="banner">${esc(res.message || res.error)}</div>`;
    return;
  }
  cards = res.cards;
  if (!cards.length) {
    sheet.innerHTML = '<div class="banner">No claims found in that text.</div>';
    return;
  }
  // plan order, stable within a call, so the detail view's index follows the sheet
  cards = cards.map((c, i) => [c, i]).sort((a, b) => callRank(a[0]) - callRank(b[0]) || a[1] - b[1]).map(([c]) => c);
  sheet.innerHTML = (note ? `<div class="banner">${esc(note)}</div>` : "") + planHead(cards);
  cards.forEach((c, i) => {
    const b = document.createElement("button");
    b.className = "card";
    b.innerHTML = cardHtml(c);
    b.addEventListener("click", () => openDetail(i));
    sheet.appendChild(b);
  });
  $("copyplan").addEventListener("click", copyPlan);
  const key = document.createElement("div");
  key.className = "keyline";
  key.innerHTML = 'Bars: <i class="k-ci"></i>90% interval of the team <i class="k-tgt"></i>rate the claim asserts <i class="k-base"></i>league base rate';
  sheet.appendChild(key);
}

async function copyPlan() {
  const text = planText(cards);
  try {
    await navigator.clipboard.writeText(text);
    $("copyplan").textContent = "Plan copied";
  } catch (e) {
    $("copyplan").textContent = "Copy failed";
  }
  setTimeout(() => { if ($("copyplan")) $("copyplan").textContent = "Copy plan"; }, 1600);
}

function timeout(ms) {
  const c = new AbortController();
  setTimeout(() => c.abort(), ms);
  return c.signal;
}

async function api(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body), signal: timeout(STATIC ? 20000 : 120000) });
  return r.json();
}

// The hosted copy without a live answer: the proof run's example cards, with why they are shown.
function showFrozen(note) {
  const me = Boolean(STATIC.self) && $("doc").value.trim() === STATIC.self.doc.trim();
  renderSheet({ cards: me ? STATIC.self.cards : STATIC.cards }, note);
  $("timer").textContent = (me ? STATIC.self.timer : STATIC.timer) || "";
}

// The self-scout: a rival's notes on Cloud9, worded as what they get right about you. The hosted copy shows the proof
// run's cards for it (the same numbers the live checker gives), so it works with the PC off too.
function scoutSelf() {
  $("doc").value = STATIC ? STATIC.self.doc : SELF;
  $("self-view").checked = true;
  $("act-note").hidden = true;
  if (STATIC) showFrozen("");
  else check();
}

async function check() {
  const text = $("doc").value;
  if (STATIC && !LIVE) { showFrozen(OFFLINE); return; }
  $("check").disabled = true;
  $("timer").textContent = "checking…";
  const t0 = performance.now();
  try {
    const res = await api("api/check", { text });
    if (STATIC && res.error) { showFrozen(res.error); return; }
    renderSheet(res);
    const n = (res.cards || []).length;
    $("timer").textContent = res.empty ? "" :
      `Checked ${n} claim${n === 1 ? "" : "s"} in ${Math.round(performance.now() - t0)} ms (server ${res.ms} ms)` +
      (STATIC ? " · live, on the full store" : "");
  } catch (e) {
    if (STATIC) showFrozen(OFFLINE);
    else {
      renderSheet({ error: "DATA ERROR: the app did not answer. Is it running?" });
      $("timer").textContent = "";
    }
  } finally {
    $("check").disabled = false;
  }
}

// ------------------------------------------------------------ detail: strip, chips, SQL

function strip(c) {
  const el = $("strip");
  const rows = c.rounds || [];
  el.classList.toggle("dense", rows.length > 240);
  const unit = c.unit === "pool" ? "pool maps" : c.unit === "map" ? "maps" : "rounds";
  const counted = c.rounds_cut ? `the latest ${rows.length} of ${c.rounds_cut} ${unit} counted (the hosted copy shows ` +
    `${rows.length})` : `${rows.length} ${unit} counted`;
  $("strip-title").innerHTML = c.n != null && c.stamp !== "CAN'T OBSERVE"
    ? `${counted} <span class="strip-key"><i class="hit"></i>claim held <i></i>did not</span>`
    : "No rounds: nothing to count";
  el.innerHTML = rows.map((r) => {
    if (c.unit === "pool") {
      const record = `${r.maps_won}-${r.maps_lost}`;
      const title = [r.map, r.league, record].join(", ");
      return `<div class="tile${r.hit ? " hit" : ""}" title="${esc(title)}"><b>${esc(r.map)}</b>${esc(r.league)}<br>${esc(record)}</div>`;
    }
    // The hosted copy carries only map, round, site, buy and outcome, so the opponent, series and date are optional.
    const t = [r.map, r.round_num != null && `r${r.round_num}`, r.site, r.buy, r.won ? "won" : "lost",
      r.opponent && `vs ${r.opponent}`, r.series_id && `(${r.series_id})`].filter(Boolean).join(" ");
    const head = c.unit === "map" ? `${esc(r.map)}` : `${esc((r.map || "").slice(0, 3))} r${r.round_num}`;
    const body = c.unit === "map" ? `${esc(r.played_on || "")}` : `${esc(r.site || "–")} · ${esc(r.buy || "")}`;
    return `<div class="tile${r.hit ? " hit" : ""}" title="${esc(t)}"><b>${head}</b>${body}<br>${r.won ? "W" : "L"}</div>`;
  }).join("");
}

// ------------------------------------------------------------ detail: minimap (local app only)

let mapSeq = 0;

// The hosted copy carries no position: for utility and Operator claims it shows the binned chart (charts.py).
function heatChart(c) {
  const el = $("minimap"), title = $("map-title"), ch = c.chart;
  el.hidden = title.hidden = !ch;
  el.innerHTML = "";
  if (!ch) return;
  title.innerHTML = `Where <span class="hint">it happened, in shaded cells (darker = more)</span>`;
  el.innerHTML = `<figure class="mm hm">${ch.svg}<figcaption><b>${esc(ch.map)}</b> ${ch.rounds} rounds counted ` +
    `there</figcaption></figure><p class="note">${esc(ch.note)} Drawn from the store's own positions on the PC ` +
    "that holds the data; only the shaded cells leave it. Not the in-game minimap: no walls, doors or heights.</p>";
}

async function minimap(c) {
  const el = $("minimap"), title = $("map-title"), seq = ++mapSeq;
  if (STATIC) { heatChart(c); return; }
  const show = c.n != null && c.stamp !== "CAN'T OBSERVE" && c.stamp !== "DATA ERROR";
  el.hidden = title.hidden = !show;
  el.innerHTML = "";
  if (!show) return;
  title.textContent = "Where: drawing…";
  let m;
  try {
    m = await api("api/minimap", { id: c.id, line: c.line, reading: c.reading, sql: c.edited ? c.sql : null });
  } catch (e) {
    m = { why: "DATA ERROR: the app did not answer.", maps: [] };
  }
  if (seq !== mapSeq) return; // another card was opened while this one was drawing
  if (!(m.maps || []).length) {
    title.textContent = "Where";
    el.innerHTML = `<p class="note">${esc(m.why)}</p>`;
    return;
  }
  title.innerHTML = `Where <span class="hint">${esc(m.what)}: ${m.placed} of ${m.n} rounds placed</span>` +
    ' <span class="strip-key"><i class="hit"></i>claim held <i></i>did not</span>';
  el.innerHTML = m.maps.map(mapSvg).join("") +
    '<p class="note">A schematic drawn from the store\'s own kill and cast positions, attackers\' spawn at the ' +
    "bottom. Not the in-game minimap: no walls, doors or heights.</p>";
}

function mapSvg(m) {
  const dots = m.points.map(([x, y, h]) => `<circle cx="${x}" cy="${y}" r="2.4"${h ? ' class="hit"' : ""}/>`).join("");
  const sites = m.sites.map(([k, x, y]) => `<text x="${x}" y="${y}" class="site">${esc(k)}</text>`).join("");
  const spawns = Object.entries(m.spawns).map(([s, [x, y]]) =>
    `<text x="${x}" y="${y}" class="spawn">${s === "attack" ? "ATK" : "DEF"}</text>`).join("");
  return `<figure class="mm"><svg viewBox="0 0 ${m.w} ${m.h}" role="img" aria-label="${esc(m.map)}">` +
    `<path class="floor" d="${m.path}"/>${sites}${spawns}${dots}</svg>` +
    `<figcaption><b>${esc(m.map)}</b> ${m.placed} of ${m.rounds} rounds</figcaption></figure>`;
}

const CHIP_DEFS = [
  ["team", "team", "text"], ["opponent", "vs", "text"], ["side", "side", "side"], ["map", "map", "map"],
  ["half", "half", "half"], ["round_type", "round", "round_type"], ["after", "after", "after"],
  ["buy", "buy", "buy"], ["opp_buy", "opp buy", "buy"], ["planted", "with plant", "bool"],
  ["recent", "last 90 days", "bool"], ["unit", "counts", "unit"],
];

function options(kind) {
  const fr = fields.reading, fm = fields.measure;
  return {
    side: ["", ...fr.side], map: ["", ...fr.map], half: ["", "1", "2"], round_type: ["", ...fr.round_type],
    after: ["", ...fr.after], buy: ["", "eco", "semi-eco", "semi-buy", "semi-eco,semi-buy", "full"],
    bool: ["", "true"], unit: ["round", "map", "pool"], kind: Object.keys(fm.kind), weapon: fm.weapon,
    window: fm.window, role: fm.role, op: fields.claim.op, q: Object.keys(fields.claim.q), agent: ["", ...fm.agent],
  }[kind];
}

function chip(label, key, value, kind) {
  const ro = STATIC ? " disabled" : "";
  if (kind === "text" || kind === "number" || kind === "list") {
    const type = kind === "number" ? ' type="number" step="0.01" min="0" max="1"' : "";
    return `<label class="chip"><span>${label}</span><input data-key="${key}" data-kind="${kind}"${type} value="${esc(value ?? "")}"${ro}></label>`;
  }
  const opts = options(kind).map((o) => `<option${String(o) === String(value ?? "") ? " selected" : ""}>${esc(o)}</option>`).join("");
  return `<label class="chip"><span>${label}</span><select data-key="${key}" data-kind="${kind}"${ro}>${opts}</select></label>`;
}

function chips(c) {
  const r = c.reading;
  if (!fields || r.observable === false) {
    let h = r.observable === false ? `<span class="note">${esc(r.what)}: ${esc(r.reason)}</span>` : "";
    if (c.detector && !STATIC) h += ' <button id="task" type="button">Write detector task</button>';
    $("chips").innerHTML = h;
    if ($("task")) $("task").addEventListener("click", detectorTask);
    return;
  }
  const val = (k) => (Array.isArray(r[k]) ? r[k].join(",") : r[k] === true ? "true" : r[k]);
  let h = CHIP_DEFS.map(([k, label, kind]) => chip(label, k, val(k), kind)).join("");
  const m = r.measure;
  h += chip("measure", "measure.kind", m.kind, "kind");
  if ("site" in m) h += chip("site", "measure.site", m.site, "text");
  if ("weapon" in m) h += chip("weapon", "measure.weapon", m.weapon, "weapon");
  if ("window" in m) h += chip("plant", "measure.window", m.window, "window");
  if ("buy" in m) h += chip("buy", "measure.buy", m.buy.join(","), "buy");
  if ("all" in m) h += chip("agents", "measure.all", m.all.join(","), "list");
  if (m.kind === "cast" || m.kind === "has_weapon") h += chip("agent", "measure.agent", m.agent, "agent");
  if (m.kind === "cast") {
    h += chip("abilities", "measure.abilities", (m.abilities || []).join(","), "list");
    h += chip("before s", "measure.to_s", m.to_s, "text");
    h += chip("after plant", "measure.after_plant", m.after_plant ? "true" : "", "bool");
  }
  if ("role" in m) {
    h += chip("role", "measure.role", m.role, "role");
    h += chip("min", "measure.min", m.min, "text") + chip("max", "measure.max", m.max, "text");
  }
  h += chip("claim", "claim.op", r.claim.op, "op");
  if ("q" in r.claim) h += chip("word", "claim.q", r.claim.q, "q");
  if ("value" in r.claim) h += chip("rate", "claim.value", r.claim.value, "number");
  $("chips").innerHTML = h;
  $("chips").querySelectorAll("select, input").forEach((el) => el.addEventListener("change", () => chipChanged(el)));
}

function setPath(obj, path, raw, kind) {
  const keys = path.split(".");
  const last = keys.pop();
  const tgt = keys.reduce((o, k) => o[k], obj);
  let v = raw;
  if (raw === "") v = null;
  else if (kind === "bool") v = true;
  else if (kind === "half") v = Number(raw);
  else if (kind === "buy" || kind === "list") v = raw.split(",").map((s) => s.trim()).filter(Boolean);
  else if (kind === "number") v = Number(raw);
  else if (/^(min|max|to_s)$/.test(last)) v = raw === "" ? null : Number(raw);
  if (v === null) delete tgt[last]; else tgt[last] = v;
}

async function chipChanged(el) {
  const c = cards[current];
  const reading = JSON.parse(JSON.stringify(c.reading));
  setPath(reading, el.dataset.key, el.value, el.dataset.kind);
  if (el.dataset.key === "measure.kind") reading.measure = { kind: el.value, ...defaultsFor(el.value) };
  if (el.dataset.key === "claim.op") reading.claim = claimFor(el.value, reading.claim);
  await rerun({ id: c.id, line: c.line, reading });
}

function defaultsFor(kind) {
  return { site: { site: "A" }, fk_weapon: { weapon: "operator" }, has_weapon: { weapon: "operator" },
    plant_time: { window: "fast" }, buy: { buy: ["eco"] }, opp_buy: { buy: ["eco"] }, agents: { all: ["viper"] },
    role_count: { role: "duelist", min: 2 }, cast: { abilities: ["recon-bolt"], agent: "sova", to_s: 20 } }[kind] || {};
}

function claimFor(op, old) {
  if (op === "about") return { op, value: old.value ?? 0.5 };
  if (op === "at_least" || op === "at_most") return { op, q: old.q || (op === "at_most" ? "rarely" : "usually") };
  return { op };
}

async function rerun(body) {
  $("sqlnote").textContent = "running…";
  const t0 = performance.now();
  const c = await api("api/card", body);
  cards[current] = c;
  showDetail(c);
  $("sqlnote").textContent = `re-ran in ${Math.round(performance.now() - t0)} ms`;
  const btn = $("sheet").querySelectorAll(".card")[current];
  if (btn) btn.innerHTML = cardHtml(c);
}

function showDetail(c) {
  $("detail-title").textContent = c.id;
  $("detail-card").innerHTML = `<div class="card">${cardHtml(c)}</div>`;
  $("sql").value = c.sql || "";
  $("sql").readOnly = !!STATIC;
  chips(c);
  strip(c);
  minimap(c);
}

function openDetail(i) {
  current = i;
  document.querySelector("main").classList.add("show-detail");
  $("sqlnote").textContent = "";
  showDetail(cards[i]);
}

function closeDetail() {
  document.querySelector("main").classList.remove("show-detail");
}

async function datagrip() {
  const c = cards[current];
  const res = await api("api/datagrip", { id: c.id, line: c.line, sql: $("sql").value, team: c.team || c.reading.team || "" });
  $("sqlnote").textContent = res.launched ? `opened ${res.path} in DataGrip` : (res.message || res.path);
}

async function detectorTask() {
  const c = cards[current];
  const res = await api("api/task", { id: c.id, line: c.line, what: c.what || "", reason: c.reason || "", team: c.team || "" });
  $("sqlnote").textContent = res.ok ? `wrote ${res.path}: the detector this claim is waiting for` : "could not write the task";
}

async function copySql() {
  try {
    await navigator.clipboard.writeText($("sql").value);
    $("sqlnote").textContent = "SQL copied";
  } catch (e) {
    $("sql").select();
    $("sqlnote").textContent = "select-all done: press Ctrl+C";
  }
}

async function init() {
  $("back").addEventListener("click", closeDetail);
  $("copysql").addEventListener("click", copySql);
  $("doc").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) check(); });
  showForward();
  $("self-view").addEventListener("change", () => { if (shown && cards.length) renderSheet(...shown); });
  if (STATIC) {
    $("doc").value = STATIC.doc;
    ["rerun", "datagrip"].forEach((id) => { $(id).disabled = true; $(id).hidden = true; });
    renderSheet({ cards: STATIC.cards });
    $("timer").textContent = STATIC.timer || "";
    $("check").addEventListener("click", check);
    $("example").addEventListener("click", () => {
      $("doc").value = STATIC.doc; $("self-view").checked = false; $("act-note").hidden = true; showFrozen("");
    });
    if (STATIC.self) $("self-scout").addEventListener("click", scoutSelf);
    else $("self-scout").hidden = true;
    goLive();
    if (location.hash === "#self" && STATIC.self) scoutSelf();
    return;
  }
  $("check").addEventListener("click", check);
  $("example").addEventListener("click", () => {
    $("doc").value = EXAMPLE; $("self-view").checked = false; $("act-note").hidden = true; check();
  });
  $("self-scout").addEventListener("click", scoutSelf);
  $("rerun").addEventListener("click", () => {
    const c = cards[current];
    rerun({ id: c.id, line: c.line, reading: c.reading, sql: $("sql").value });
  });
  $("datagrip").addEventListener("click", datagrip);
  try {
    const r = await fetch("api/fields");
    fields = await r.json();
  } catch (e) { fields = null; }
  if (location.hash === "#example") { $("doc").value = EXAMPLE; check(); }
  if (location.hash === "#self") scoutSelf();
  secondAct();
}

// The forward test's result under the tagline: from the build on the hosted copy, from the last proof run locally.
async function showForward() {
  let line = STATIC ? STATIC.forward : null;
  if (!STATIC) {
    try { line = (await (await fetch("api/forward")).json()).line; } catch (e) { line = null; }
  }
  if (line) { $("forward").textContent = line; $("forward").hidden = false; }
}

// ------------------------------------------------------------ the hosted copy: is the live checker on?

async function goLive() {
  const note = $("readonly");
  $("doc").readOnly = true;
  $("check").disabled = true;
  note.textContent = "Looking for the live checker…";
  note.hidden = false;
  let h = null;
  try {
    h = await (await fetch("api/health", { signal: timeout(8000) })).json();
  } catch (e) { h = null; }
  $("check").disabled = false;
  if (h && h.live && h.store) {
    LIVE = true;
    $("doc").readOnly = false;
    note.textContent = "Live: paste your own notes and press Check my plan. They are checked on the PC that holds " +
      "the GRID data (it never leaves that PC) and the text is not kept. Chips and SQL edits need a local copy.";
    secondAct();
    if (location.hash === "#paste") { $("doc").value = ""; $("doc").focus(); }
  } else {
    note.textContent = OFFLINE + " Run Prove It locally to paste your own notes.";
  }
}

// ------------------------------------------------------------ the frozen LLM report

async function secondAct() {
  let a;
  try {
    a = await (await fetch("api/second-act")).json();
  } catch (e) {
    return;
  }
  if (!a.available) return;
  const note = `Written by ${a.model} on ${a.generated_on} from ${a.prompt_file}, frozen, and pasted as it was written.`;
  $("second-act").hidden = false;
  $("second-act").addEventListener("click", () => {
    $("doc").value = a.report;
    $("act-note").textContent = note;
    $("act-note").hidden = false;
    check();
  });
  $("doc").addEventListener("input", () => { $("act-note").hidden = true; }); // edited: no longer as written
  if (location.hash === "#second-act") $("second-act").click();
}

init();
