"use strict";
// Review desk for the v2 evaluation and recorded-replay endpoints.
// Boundaries kept here: the manual arm never renders or adopts a candidate, the decision
// form never starts from a model value, active time is measured locally (visible, recently
// used tab only) and capped by the server interval, and all text is set with textContent.
const $ = id => document.getElementById(id);
const csrfName = (document.currentScript && document.currentScript.dataset.csrf) || "";
const IDLE_SECONDS = 60, AUTO_PAUSE_SECONDS = 300, MAX_TICK_MS = 5000;
const TIMER_PREFIX = "cfpb-desk-timer:";
const FIELDS = ["scope", "product", "issue", "priority", "ambiguity", "quote"];
const SCOPE = {in_scope: "Financial complaint", out_of_scope: "Unrelated request",
  insufficient: "Need more information", unsupported_request: "Unsupported account action or advice",
  taxonomy_gap: "Financial topic outside the supplied categories"};
const ACTION = {classified: "Classified automatically", scope_response: "Unrelated-request response",
  review_required: "Needs human review"};
const REASON = {supported: "Supported by the pinned policy", scope_response: "Clearly unrelated request",
  risk_or_ambiguity: "Elevated risk or unclear context", below_threshold: "Confidence below the review threshold",
  operational_failure: "Model attempt failed", scope_uncertain: "Scope uncertain"};
const FAILURE = {timeout: "timed out", rate_limited: "was rate limited", invalid_response: "returned an invalid response",
  budget_exhausted: "had no budget left", permission_denied: "was denied", unavailable: "was unavailable",
  replay_mismatch: "did not match its recording", scorer_error: "could not be checked"};
const STATUS = {waiting_for_candidate: "Waiting for suggestion", candidate_failed: "Suggestion failed",
  ready: "Ready", in_progress: "In progress", correction_saved: "Correction saved", accepted: "Accepted"};
// A manual row may only show states that exist with or without a candidate.
const MANUAL_STATUS = new Set(["ready", "in_progress", "correction_saved", "accepted"]);
const PRIORITY = {routine: "Routine", elevated: "Elevated", uncertain: "Uncertain"};
const CONTEXT = {clear: "Clear", ambiguous: "Needs clarification"};

const state = {epoch: 0, view: 0, mode: "live", user: null, rows: [], current: null, busy: false,
  drafts: new Map(), timers: new Map(), lastActivity: Date.now(), pending: null};

function now() { return typeof performance !== "undefined" ? performance.now() : Date.now(); }
function prefix(mode = state.mode) { return mode === "replay" ? "/api/v2/replay" : "/api/v2/evaluation"; }
function keyOf(snap = state.current, mode = state.mode) { return snap ? mode + ":" + snap.case_id : ""; }
function shortId(id) { return String(id || "").slice(0, 8); }
function text(value, map, fallback = "Not established") {
  if (value === null || value === undefined || value === "") return fallback;
  return (map && map[value]) || String(value).replaceAll("_", " ");
}
function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs || {})) {
    if (name === "className") node.className = value;
    else if (name === "onclick") node.onclick = value;
    else node.setAttribute(name, value);
  }
  for (const child of children) node.append(typeof child === "string" ? document.createTextNode(child) : child);
  return node;
}

class HttpError extends Error {
  constructor(status) {
    super(status === 409 ? "This case changed elsewhere." : "Request failed (" + status + ").");
    this.status = status;
  }
}
async function api(path, body) {
  const token = document.cookie.split("; ").find(x => x.startsWith(csrfName + "="));
  const response = await fetch(path, {method: body ? "POST" : "GET", credentials: "same-origin", headers: {
    "Content-Type": "application/json", "X-CSRF-Token": token ? token.slice(csrfName.length + 1) : ""
  }, body: body ? JSON.stringify(body) : undefined});
  if (!response.ok) throw new HttpError(response.status);
  return response.json();
}
function say(message) { $("message").textContent = message; }
async function safely(action) {
  try { await action(); }
  catch (error) {
    if (error instanceof HttpError && (error.status === 401 || error.status === 403) && state.user) {
      clearPrivate(); say("Your session ended. Sign in again."); return;
    }
    if (error instanceof HttpError && error.status === 404 && state.mode === "replay") {
      // A reset, restart or eviction replaces every demo case id.
      clearCase(); state.rows = []; renderQueue();
      say("This recorded demo session has ended. Choose Start or reset recorded demo."); return;
    }
    say(error.message);
  }
}

// ---- Session -----------------------------------------------------------------------------
async function signIn(username, password) {
  const epoch = ++state.epoch;
  clearCase();
  let user;
  try { user = await api("/api/login", {username, password}); }
  catch (error) { throw new Error("Sign-in failed. Check your username and password."); }
  if (epoch !== state.epoch) return;
  state.user = user; $("login").hidden = true; $("desk").hidden = false;
  $("who").textContent = "Signed in as " + user.username;
  say("Signed in."); await load();
}
async function signOut() {
  const wasUser = state.user;
  clearPrivate();
  if (wasUser) { try { await api("/api/logout", {}); } catch (error) { /* local state already cleared */ } }
  say("Signed out. Local drafts and timers were cleared.");
}
function clearCase() {
  state.view++; state.current = null; state.pending = null; state.target = null;
  $("case").hidden = true;
  for (const id of ["narrative", "suggestion-fields", "case-title", "case-meta", "provenance", "legend",
    "clock", "clock-note", "form-problem", "quote-check"]) $(id).replaceChildren();
  for (const id of FIELDS) { $(id).value = ""; }
  $("product").replaceChildren(); $("issue").replaceChildren();
  $("confirm-risk").checked = false; $("confirm-evidence").checked = false; $("adjust").value = "0";
  $("suggestion").hidden = true; $("blind-note").hidden = true; $("provenance").hidden = true;
}
function clearPrivate() {
  state.epoch++; state.user = null; state.rows = [];
  state.drafts.clear(); state.timers.clear(); clearStoredTimers();
  clearCase(); $("assignments").replaceChildren(); $("who").textContent = "";
  $("desk").hidden = true; $("login").hidden = false;
}

// ---- Queue -------------------------------------------------------------------------------
function configureMode(mode) {
  state.mode = mode;
  $("mode-live").setAttribute("aria-pressed", String(mode === "live"));
  $("mode-replay").setAttribute("aria-pressed", String(mode === "replay"));
  $("reset-replay").hidden = mode !== "replay";
  $("mode-note").textContent = mode === "replay"
    ? "Recorded demo: authored invented cases with saved model outputs. Nothing here calls a model, and " +
      "a reset clears only your demo work."
    : "Your assigned study cases. Decisions here are recorded in the study.";
}
async function setMode(mode) {
  if (mode !== "live" && mode !== "replay") return;
  if (state.current) saveDraft();
  state.epoch++; state.rows = []; clearCase(); configureMode(mode);
  renderQueue(); if (state.user) await load();
}
async function load() {
  const epoch = state.epoch, mode = state.mode;
  let data;
  try { data = await api(prefix(mode)); }
  catch (error) {
    // No replay session exists until the reviewer deliberately starts one.
    if (mode === "replay" && error instanceof HttpError && error.status === 404 && epoch === state.epoch) {
      state.rows = []; renderQueue(); say("Choose Start or reset recorded demo to begin."); return;
    }
    throw error;
  }
  if (epoch !== state.epoch || mode !== state.mode) return;
  state.rows = Array.isArray(data.cases) ? data.cases : []; renderQueue();
}
async function resetReplay() {
  if (state.mode !== "replay" || state.busy) return;
  const epoch = state.epoch;
  state.busy = true; renderControls();
  try {
    const data = await api(prefix("replay"), {});
    if (epoch !== state.epoch) return;
    for (const key of [...state.drafts.keys()]) if (key.startsWith("replay:")) state.drafts.delete(key);
    for (const key of [...state.timers.keys()]) if (key.startsWith("replay:")) state.timers.delete(key);
    clearStoredTimers("replay:"); clearCase();
    state.rows = Array.isArray(data.cases) ? data.cases : []; renderQueue();
    say("Recorded demo reset. Only your demo work was cleared.");
  } finally { state.busy = false; renderControls(); }
}
function age(created) {
  const at = Date.parse(created || "");
  if (!Number.isFinite(at)) return "";
  const minutes = Math.max(0, Math.round((Date.now() - at) / 60000));
  if (minutes < 60) return minutes + " min old";
  if (minutes < 2880) return Math.round(minutes / 60) + " h old";
  return Math.round(minutes / 1440) + " d old";
}
function rowStatus(row) {
  if (row.arm === "manual") {
    if (MANUAL_STATUS.has(row.status)) return STATUS[row.status];
    return row.accepted_at ? STATUS.accepted : "Open";
  }
  return row.status ? text(row.status, STATUS) : (row.accepted_at ? STATUS.accepted : "Open");
}
function visibleRows() {
  if (!$("invented-only").checked) return state.rows;
  return state.rows.filter(row => row.measurement_basis === "invented");
}
function renderQueue() {
  const rows = visibleRows();
  $("assignments").replaceChildren();
  $("queue-empty").hidden = rows.length > 0;
  for (const row of rows) {
    const parts = [shortId(row.case_id), row.arm === "manual" ? "Manual" : "Assisted", rowStatus(row)];
    const old = age(row.created_at); if (old) parts.push(old);
    // Candidate-derived summaries (reason, scope, priority) are never read for a manual assignment.
    if (row.arm === "assisted") {
      const reason = row.review_reason || row.reason;
      if (reason) parts.push(text(reason, REASON));
      if (row.scope && row.scope !== "in_scope") parts.push("Suggested: " + text(row.scope, SCOPE));
      if (row.priority) parts.push("Suggested priority: " + text(row.priority, PRIORITY));
    }
    if (row.measurement_basis === "invented") parts.push("Invented");
    const button = el("button", {type: "button", className: "case-row",
      onclick: () => safely(() => show(row.case_id))},
    el("span", {className: "row-title"}, row.label ? String(row.label) : "Case " + shortId(row.case_id)),
    el("span", {className: "row-meta"}, parts.join(" · ")));
    if (state.current && state.current.case_id === row.case_id) button.setAttribute("aria-current", "true");
    $("assignments").append(el("li", {}, button));
  }
}

// ---- Case --------------------------------------------------------------------------------
function frame() { return new Promise(resolve => (typeof requestAnimationFrame === "function"
  ? requestAnimationFrame(() => resolve()) : setTimeout(resolve, 0))); }
async function show(id, {announce = true} = {}) {
  if (state.current && state.current.case_id !== id) saveDraft();
  const view = ++state.view, epoch = state.epoch, mode = state.mode;
  state.target = id;  // The reviewer's latest navigation wins over any refresh still in flight.
  const snap = await api(prefix(mode) + "/" + encodeURIComponent(id));
  if (view !== state.view || epoch !== state.epoch) return;
  state.current = snap; render();
  if (announce) say("Opened " + (snap.label || "case " + shortId(id)) + ".");
  if (!snap.accepted_at) {
    await frame();
    if (view !== state.view || epoch !== state.epoch) return;
    try {
      const receipt = await api(prefix(mode) + "/" + encodeURIComponent(id) + "/work", {
        command_id: crypto.randomUUID(), expected_version: snap.version, operation: "visible"});
      if (view === state.view && epoch === state.epoch && state.current === snap) snap.version = receipt.version;
    } catch (error) {
      if (error instanceof HttpError && (error.status === 401 || error.status === 403)) throw error;
      // Visibility is telemetry only; failure must not block review.
    }
  }
}
function suggestionValues(snap) {
  const result = snap && snap.arm === "assisted" ? snap.result : null;
  if (!result || !result.scope) return null;
  const prediction = result.prediction || null;
  const last = (result.attempts || [])[result.attempts.length - 1] || {};
  const quotes = [...((prediction && prediction.evidence) || []).map(e => e.text),
    ...((last.output && last.output.quotes) || [])];
  const inScope = result.scope === "in_scope" && prediction;
  return {scope: result.scope, product: inScope ? prediction.product || "" : "",
    issue: inScope ? prediction.issue || "" : "", priority: inScope ? prediction.priority : "",
    ambiguity: inScope ? prediction.ambiguity : "", quote: quotes[0] || ""};
}
function draftFromFinal(final) {
  if (!final) return null;
  const c = final.classification;
  return {scope: final.scope || "", product: c ? c.product || "" : "", issue: c ? c.issue || "" : "",
    priority: c ? c.priority : "", ambiguity: c ? c.ambiguity : "", quote: (final.quotes || [])[0] || "",
    confirmRisk: false, confirmEvidence: false, adopted: null, fromSaved: true};
}
function emptyDraft() {
  return {scope: "", product: "", issue: "", priority: "", ambiguity: "", quote: "",
    confirmRisk: false, confirmEvidence: false, adopted: null};
}
function saveDraft() {
  if (!state.current || state.current.accepted_at) return;
  const draft = state.drafts.get(keyOf()) || emptyDraft();
  for (const field of FIELDS) draft[field] = $(field).value;
  draft.confirmRisk = $("confirm-risk").checked; draft.confirmEvidence = $("confirm-evidence").checked;
  state.drafts.set(keyOf(), draft);
}
function options(select, values, placeholder) {
  select.replaceChildren(el("option", {value: ""}, placeholder));
  for (const value of values) select.append(el("option", {value}, value));
}
function issues() {
  const pairs = (state.current && state.current.taxonomy && state.current.taxonomy.pairs) || {};
  const keep = $("issue").value;
  options($("issue"), pairs[$("product").value] || [], "Choose issue");
  $("issue").value = (pairs[$("product").value] || []).includes(keep) ? keep : "";
}
function render() {
  const snap = state.current, key = keyOf();
  $("case").hidden = false;
  $("case-title").textContent = snap.label ? String(snap.label) : "Case " + shortId(snap.case_id);
  const meta = ["ID " + shortId(snap.case_id), snap.arm === "manual" ? "Manual review" : "Assisted review",
    "Measurement: " + text(snap.measurement_basis, null, "unknown"),
    "Recorded active time " + clockText(Number(snap.active_seconds) || 0)];
  if (snap.accepted_at) meta.push("Final triage accepted");
  $("case-meta").textContent = meta.join(" · ");
  const source = snap.arm === "assisted" ? (snap.source_note || (snap.source === "recorded_replay"
    ? "Recorded model output. No new model call." : "")) : "";
  $("provenance").hidden = !source; $("provenance").textContent = source;
  renderSuggestion(snap);
  const pairs = (snap.taxonomy && snap.taxonomy.pairs) || {};
  options($("product"), Object.keys(pairs), "Choose product");
  const draft = state.drafts.get(key) || draftFromFinal(snap.final_result) || emptyDraft();
  state.drafts.set(key, draft);
  applyDraft(draft);
  syncTimer(snap);
  if (snap.work_started && snap.work_kind) $("work-kind").value = snap.work_kind;
  else if (!snap.work_started) $("work-kind").value = snap.final_result ? "correction" : "review";
  renderControls(); renderOrigins(); renderNarrative(); renderClock();
}
function applyDraft(draft) {
  $("scope").value = draft.scope; $("product").value = draft.product; issues();
  $("issue").value = draft.issue; $("priority").value = draft.priority; $("ambiguity").value = draft.ambiguity;
  $("quote").value = draft.quote;
  $("confirm-risk").checked = !!draft.confirmRisk; $("confirm-evidence").checked = !!draft.confirmEvidence;
}
function renderSuggestion(snap) {
  const list = $("suggestion-fields"); list.replaceChildren();
  const manual = snap.arm !== "assisted";
  $("blind-note").hidden = !manual; $("suggestion").hidden = manual;
  if (manual) return;  // Never inspect or render snap.result for the blinded arm.
  const result = snap.result;
  const add = (term, value) => list.append(el("dt", {}, term), el("dd", {}, value));
  if (!result) { add("Status", "Waiting for the suggestion. You can review without it."); return; }
  add("Outcome", text(result.action, ACTION));
  add("Why", text(result.reason, REASON));
  add("Scope", text(result.scope, SCOPE));
  const p = result.prediction;
  if (p) {
    add("Product", text(p.product)); add("Issue", text(p.issue));
    add("Priority", text(p.priority, PRIORITY)); add("Context", text(p.ambiguity, CONTEXT));
  }
  const values = suggestionValues(snap);
  for (const quote of new Set(values ? [values.quote, ...quotesOf(snap)].filter(Boolean) : []))
    add("Supporting words", "“" + quote + "”" + (count(snap.complaint.narrative, quote) === 1 ? "" : " (not found exactly once)"));
  for (const attempt of result.attempts || [])
    if (attempt.failure) add("Attempt", "The model attempt " + text(attempt.failure, FAILURE) + ". There is no suggestion to use.");
}
function quotesOf(snap) {
  if (!snap || snap.arm !== "assisted" || !snap.result) return [];
  const result = snap.result, last = (result.attempts || [])[(result.attempts || []).length - 1] || {};
  return [...new Set([...((result.prediction && result.prediction.evidence) || []).map(e => e.text),
    ...((last.output && last.output.quotes) || [])])];
}
function count(haystack, needle) {
  if (!needle) return 0;
  let n = 0, at = haystack.indexOf(needle);
  while (at >= 0 && n < 2) { n++; at = haystack.indexOf(needle, at + 1); }
  return n;
}
function renderNarrative() {
  const snap = state.current; if (!snap) return;
  const narrative = String((snap.complaint && snap.complaint.narrative) || "");
  const marks = [];
  for (const quote of quotesOf(snap)) {
    if (count(narrative, quote) === 1) marks.push({start: narrative.indexOf(quote), end: narrative.indexOf(quote) + quote.length, kind: "model"});
  }
  const own = $("quote").value;
  if (own && count(narrative, own) === 1) marks.push({start: narrative.indexOf(own), end: narrative.indexOf(own) + own.length, kind: "own"});
  // Split at every boundary so overlapping highlights render as nested classes.
  const cuts = [...new Set([0, narrative.length, ...marks.flatMap(m => [m.start, m.end])])].sort((a, b) => a - b);
  const box = $("narrative"); box.replaceChildren();
  for (let i = 0; i < cuts.length - 1; i++) {
    const piece = narrative.slice(cuts[i], cuts[i + 1]);
    const kinds = marks.filter(m => m.start <= cuts[i] && m.end >= cuts[i + 1]).map(m => m.kind);
    box.append(kinds.length ? el("mark", {className: kinds.map(k => "mark-" + k).join(" ")}, piece) : document.createTextNode(piece));
  }
  const legend = [];
  if (marks.some(m => m.kind === "model")) legend.push("Shaded: words the suggestion cited");
  if (marks.some(m => m.kind === "own")) legend.push("Underlined: your quote");
  $("legend").textContent = legend.join(" · ");
  const check = $("quote-check");
  const n = count(narrative, own);
  check.textContent = !own ? "" : n === 1 ? "Found once in the narrative." : n === 0
    ? "Not found. Copy the words exactly." : "Appears more than once. Add surrounding words.";
}
function renderOrigins() {
  const draft = state.current && state.drafts.get(keyOf());
  for (const field of FIELDS.filter(f => f !== "quote")) {
    const origin = $(field + "-origin");
    if (!draft || !draft.adopted) { origin.textContent = draft && draft.fromSaved ? "From your saved correction" : ""; continue; }
    const was = draft.adopted[field];
    origin.textContent = $(field).value === was ? "From suggestion"
      : "Changed from suggestion" + (was ? " (was " + text(was, {...SCOPE, ...PRIORITY, ...CONTEXT}) + ")" : "");
  }
  const inScope = $("scope").value === "in_scope";
  for (const field of ["product", "issue", "priority", "ambiguity"]) {
    $(field).disabled = !inScope || !!(state.current && state.current.accepted_at);
  }
}
function adopt() {
  const snap = state.current;
  if (!snap || snap.arm !== "assisted" || snap.accepted_at) return;
  const values = suggestionValues(snap);
  if (!values) { say("There is no usable suggestion for this case."); return; }
  const draft = {...values, confirmRisk: false, confirmEvidence: false, adopted: {...values}};
  state.drafts.set(keyOf(), draft); applyDraft(draft); renderOrigins(); renderNarrative();
  say("Suggestion copied into your decision. Review the priority and the quote before accepting.");
}

// ---- Decision ----------------------------------------------------------------------------
function judgment(requireConfirmations) {
  const snap = state.current, scope = $("scope").value, quote = $("quote").value;
  const narrative = String(snap.complaint.narrative || "");
  if (!SCOPE[scope]) return {problem: "Choose a scope."};
  if (quote && count(narrative, quote) !== 1) return {problem: "The quote must appear exactly once in the narrative."};
  if (scope !== "insufficient" && !quote) return {problem: "Add a short exact quote that supports this scope."};
  let classification = null;
  if (scope === "in_scope") {
    const product = $("product").value, issue = $("issue").value;
    const priority = $("priority").value, ambiguity = $("ambiguity").value;
    if (!product || !issue) return {problem: "Choose a product and an issue."};
    if (!PRIORITY[priority]) return {problem: "Choose a priority."};
    if (!CONTEXT[ambiguity]) return {problem: "Choose whether the context is clear."};
    classification = {schema_version: 1, product, issue, priority, ambiguity, confidence: 0.0, quotes: [quote]};
  }
  if (requireConfirmations && (!$("confirm-risk").checked || !$("confirm-evidence").checked))
    return {problem: "Confirm that you reviewed the priority and the supporting quote."};
  return {final: {scope, confidence: 0.0, quotes: quote ? [quote] : [], classification}};
}
function timer(snap = state.current) { return snap ? state.timers.get(keyOf(snap)) : null; }
function syncTimer(snap) {
  const key = keyOf(snap);
  if (!snap.work_started || snap.accepted_at) { state.timers.delete(key); removeStoredTimer(key); return; }
  const existing = state.timers.get(key);
  if (existing && existing.started === snap.work_started) return;
  const stored = readStoredTimer(key, snap.work_started);
  const fresh = stored || {started: snap.work_started, activeMs: 0, idleMs: 0, hiddenMs: 0,
    inactiveMs: 0, incomplete: state.justStarted !== key};
  // Count only from now: time before this page saw the open interval is never credited, so the
  // reported seconds stay inside the server's interval.
  fresh.lastTick = now();
  state.timers.set(key, fresh);
  state.justStarted = null;
  state.lastActivity = Date.now();
}
function secondsToSend() {
  const t = timer(); if (!t) return 0;
  const measured = Math.floor(t.activeMs / 1000);
  const adjust = Math.max(0, Math.floor(Number($("adjust").value) || 0));
  return Math.max(0, measured - Math.min(adjust, measured));
}
async function work(operation, {automatic = false} = {}) {
  const snap = state.current;
  if (!snap) throw new Error("Choose a case first.");
  if (state.busy) return;
  $("form-problem").textContent = "";
  const payload = {expected_version: snap.version, operation, work_kind: $("work-kind").value,
    active_seconds: operation === "start" ? 0.0 : secondsToSend(), final: null};
  if (operation === "correct" || operation === "accept") {
    const checked = judgment(operation === "accept");
    if (checked.problem) { $("form-problem").textContent = checked.problem; return; }
    payload.final = checked.final;
  }
  // A retry of an identical command reuses its id, so a lost response cannot apply twice.
  const fingerprint = JSON.stringify([keyOf(snap), payload]);
  const commandId = state.pending && state.pending.fingerprint === fingerprint
    ? state.pending.commandId : crypto.randomUUID();
  state.pending = {fingerprint, commandId};
  const epoch = state.epoch, mode = state.mode, key = keyOf(snap), id = snap.case_id;
  state.busy = true; renderControls();
  try {
    await api(prefix(mode) + "/" + encodeURIComponent(id) + "/work", {command_id: commandId, ...payload});
  } catch (error) {
    if (error instanceof HttpError && error.status === 409 && epoch === state.epoch) {
      state.pending = null; state.busy = false;
      if (state.target === id) await show(id, {announce: false});
      throw new Error("This case changed elsewhere. It was reloaded and your unsaved decision was kept.");
    }
    throw error;
  } finally { if (epoch === state.epoch) { state.busy = false; renderControls(); } }
  if (epoch !== state.epoch) return;
  state.pending = null;
  if (operation !== "start") { state.timers.delete(key); removeStoredTimer(key); $("adjust").value = "0"; }
  if (operation === "start") state.justStarted = key;
  if (operation === "accept") state.drafts.delete(key);
  else if (operation === "correct") { const d = state.drafts.get(key); if (d) { d.confirmRisk = false; d.confirmEvidence = false; } }
  if (state.target === id) await show(id, {announce: false});
  say({start: "Active work started.", pause: automatic ? "Paused automatically after " +
    Math.round(AUTO_PAUSE_SECONDS / 60) + " minutes without activity." : "Paused.",
  correct: "Correction saved and work paused. Start again before accepting.",
  accept: "Final triage accepted."}[operation]);
  await load();
}
function renderControls() {
  const snap = state.current, done = !snap || !!snap.accepted_at, started = !!(snap && snap.work_started);
  const busy = state.busy;
  $("start").disabled = busy || done || started;
  $("start").textContent = snap && Number(snap.active_seconds) > 0 ? "Resume active work" : "Start active work";
  $("pause").disabled = busy || done || !started;
  $("work-kind").disabled = busy || done || started;
  $("adjust").disabled = done || !started;
  $("correct").disabled = busy || done || !started;
  $("accept").disabled = busy || done || !started;
  for (const id of ["scope", "quote", "confirm-risk", "confirm-evidence"]) $(id).disabled = done;
  $("adopt").disabled = busy || done || !suggestionValues(snap);
  $("reset-replay").disabled = busy;
  if (snap) renderOrigins();
}

// ---- Active time -------------------------------------------------------------------------
function clockText(seconds) {
  const s = Math.max(0, Math.floor(seconds));
  return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
}
function renderClock() {
  const t = timer();
  if (!t) { $("clock").textContent = state.current && !state.current.accepted_at ? "Not started" : ""; $("clock-note").textContent = ""; return; }
  $("clock").textContent = "Active " + clockText(t.activeMs / 1000) + " · idle excluded " +
    clockText(t.idleMs / 1000) + " · hidden excluded " + clockText(t.hiddenMs / 1000);
  const notes = [];
  if (t.incomplete) notes.push("This interval began before the page loaded. Earlier time in it was not measured.");
  if (t.inactiveMs > 0) notes.push("Timer paused while idle or hidden. Use the page to resume.");
  $("clock-note").textContent = notes.join(" ");
}
function tick() {
  const at = now(), snap = state.current, t = timer();
  if (!snap || !t || snap.accepted_at) return;
  const delta = Math.max(0, at - (t.lastTick ?? at)); t.lastTick = at;
  if (state.busy) return;
  const visible = typeof document.visibilityState !== "string" || document.visibilityState === "visible";
  const idle = (Date.now() - state.lastActivity) / 1000 >= IDLE_SECONDS;
  if (delta > MAX_TICK_MS || !visible) { t.hiddenMs += delta; t.inactiveMs += delta; }
  else if (idle) { t.idleMs += delta; t.inactiveMs += delta; }
  else { t.activeMs += delta; t.inactiveMs = 0; }
  storeTimer(keyOf(snap), t); renderClock();
  if (t.inactiveMs >= AUTO_PAUSE_SECONDS * 1000 && !(t.autoPauseTried > at - 30000)) {
    t.autoPauseTried = at; safely(() => work("pause", {automatic: true}));
  }
}
function activity() {
  state.lastActivity = Date.now();
  const t = timer(); if (t && t.inactiveMs) { t.inactiveMs = 0; renderClock(); }
}
function storage() { try { return typeof sessionStorage !== "undefined" ? sessionStorage : null; } catch (e) { return null; } }
// Only numbers and the case id are stored: no narrative, quote or decision leaves memory.
function storeTimer(key, t) {
  const s = storage(); if (!s) return;
  try { s.setItem(TIMER_PREFIX + key, JSON.stringify({started: t.started, activeMs: t.activeMs,
    idleMs: t.idleMs, hiddenMs: t.hiddenMs, incomplete: t.incomplete})); } catch (e) { /* storage full */ }
}
function readStoredTimer(key, started) {
  const s = storage(); if (!s) return null;
  try {
    const value = JSON.parse(s.getItem(TIMER_PREFIX + key) || "null");
    if (!value || value.started !== started) return null;
    return {started, activeMs: +value.activeMs || 0, idleMs: +value.idleMs || 0, hiddenMs: +value.hiddenMs || 0,
      inactiveMs: 0, incomplete: !!value.incomplete};
  } catch (e) { return null; }
}
function removeStoredTimer(key) { const s = storage(); if (s) s.removeItem(TIMER_PREFIX + key); }
function clearStoredTimers(mode = "") {
  const s = storage(); if (!s) return;
  const doomed = [];
  for (let i = 0; i < s.length; i++) { const k = s.key(i); if (k && k.startsWith(TIMER_PREFIX + mode)) doomed.push(k); }
  for (const k of doomed) s.removeItem(k);
}

// ---- Wiring ------------------------------------------------------------------------------
$("idle-limit").textContent = String(IDLE_SECONDS);
$("login").onsubmit = event => { event.preventDefault(); safely(async () => {
  const fields = new FormData(event.target);
  const username = String(fields.get("username") || ""), password = String(fields.get("password") || "");
  event.target.reset(); await signIn(username, password);
}); };
$("logout").onclick = () => safely(signOut);
$("load").onclick = () => safely(load);
$("mode-live").onclick = () => safely(() => setMode("live"));
$("mode-replay").onclick = () => safely(() => setMode("replay"));
$("reset-replay").onclick = () => safely(resetReplay);
$("invented-only").onchange = renderQueue;
$("adopt").onclick = adopt;
$("product").onchange = () => { issues(); saveDraft(); renderOrigins(); };
$("judgment").oninput = () => { saveDraft(); renderOrigins(); renderNarrative(); };
$("judgment").onchange = () => { saveDraft(); renderOrigins(); };
$("adjust").oninput = () => {
  const t = timer(), max = t ? Math.floor(t.activeMs / 1000) : 0;
  if (Number($("adjust").value) > max) $("adjust").value = String(max);
  if (Number($("adjust").value) < 0) $("adjust").value = "0";
};
for (const operation of ["start", "pause", "correct"]) $(operation).onclick = () => safely(() => work(operation));
$("judgment").onsubmit = event => { event.preventDefault(); safely(() => work("accept")); };
if (typeof document.addEventListener === "function") {
  for (const kind of ["keydown", "pointerdown", "pointermove", "wheel", "scroll", "focusin", "input"])
    document.addEventListener(kind, activity, {passive: true, capture: true});
  document.addEventListener("visibilitychange", () => { const t = timer(); if (t) { t.hiddenMs += Math.max(0, now() - t.lastTick); t.lastTick = now(); } });
}
setInterval(tick, 1000);
configureMode("live");
(async () => {
  try {
    const epoch = state.epoch, user = await api("/api/session");
    if (epoch !== state.epoch || state.user) return;
    state.user = user; $("login").hidden = true; $("desk").hidden = false;
    $("who").textContent = "Signed in as " + user.username; await load();
  } catch (error) { /* not signed in */ }
})();
