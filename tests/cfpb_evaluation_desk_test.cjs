"use strict";
// Exercise the shipped review-desk asset against an in-memory invented v2 API. No network.
const assert = require("node:assert/strict"), fs = require("node:fs"), vm = require("node:vm"), path = require("node:path");
const source = fs.readFileSync(path.join(__dirname, "../projects/cfpb-triage/src/cfpb_triage/web/evaluation.js"), "utf8");
assert.ok(!/innerHTML|outerHTML|insertAdjacentHTML|document\.write/.test(source), "markup injection API used");
const tick = () => new Promise(resolve => setImmediate(resolve));
const settle = async () => { for (let i = 0; i < 8; i++) await tick(); };

const TAXONOMY = {pairs: {"Checking or savings account": ["Unauthorized transaction", "Fees"],
  "Credit card": ["Billing dispute"]}};
const ID = c => c.repeat(64);
function invented() {
  const transfer = "Invented example. Someone moved $900 out of my checking account without my permission " +
    "and the bank has not answered. I need this reviewed.";
  const recipe = "Invented example. Please send me a recipe for banana bread with walnuts.";
  const result = {scope: "in_scope", action: "review_required", reason: "risk_or_ambiguity",
    prediction: {product: "Checking or savings account", issue: "Unauthorized transaction", priority: "elevated",
      ambiguity: "clear", confidence: 0.8, evidence: [{start: 0, end: 1, text: "moved $900 out of my checking account"}]},
    attempts: [{route: "cheap", model: "invented", output: {scope: "in_scope", quotes: ["without my permission"]}}]};
  const unrelated = {scope: "out_of_scope", action: "review_required", reason: "scope_uncertain", prediction: null,
    attempts: [{route: "cheap", model: "invented", output: {scope: "out_of_scope", quotes: ["recipe for banana bread"]}}]};
  return [
    {case_id: ID("a"), arm: "assisted", label: "Transfer dispute", narrative: transfer, result,
      created_at: new Date(Date.now() - 2 * 3600e3).toISOString(), status: "ready", review_reason: "risk_or_ambiguity",
      measurement_basis: "invented"},
    {case_id: ID("b"), arm: "manual", label: "Manual transfer", narrative: transfer,
      result: {...result, prediction: {...result.prediction, product: "LEAKED"}},
      status: "waiting_for_candidate", review_reason: "risk_or_ambiguity", measurement_basis: "invented"},
    {case_id: ID("c"), arm: "assisted", label: "Recipe request", narrative: recipe, result: unrelated,
      status: "ready", measurement_basis: "human_attested"},  // only the agreed `reason` alias
  ];
}

function fakeServer() {
  const s = {cases: new Map(), replay: new Map(), commands: new Map(), calls: [], posts: [], fail: null,
    dropResponse: false, stall: null};
  const seed = map => { map.clear(); for (const c of invented()) map.set(c.case_id, {...c, version: 1,
    final_result: null, accepted_at: null, work_started: null, work_kind: null, active_seconds: 0}); };
  seed(s.cases); seed(s.replay);
  const json = (value, status = 200) => ({ok: status < 300, status, json: async () => JSON.parse(JSON.stringify(value))});
  const row = c => ({case_id: c.case_id, version: c.version, arm: c.arm, accepted_at: c.accepted_at,
    label: c.label, status: c.accepted_at ? "accepted" : c.status, review_reason: c.review_reason,
    created_at: c.created_at, measurement_basis: c.measurement_basis,
    // Agreed optional additions; deliberately also leaked on manual rows to prove the client ignores them.
    reason: c.result && c.result.reason, scope: c.result && c.result.scope,
    priority: c.result && c.result.prediction && c.result.prediction.priority});
  const snap = (c, replay) => ({case_id: c.case_id, version: c.version, arm: c.arm, label: c.label,
    measurement_basis: c.measurement_basis, work_kind: c.work_kind, complaint: {case_id: c.case_id, narrative: c.narrative},
    taxonomy: TAXONOMY, result: c.result, final_result: c.final_result, accepted_at: c.accepted_at,
    active_seconds: c.active_seconds, work_started: c.work_started,
    ...(replay && c.arm === "assisted" ? {source: "recorded_replay", source_note: "Recorded output, invented case. No new model call."} : {})});
  s.fetch = async (url, options = {}) => {
    s.calls.push(url);
    const gates = [].concat(s.stall || []), gate = gates.find(g => g.url === url && !g.used);
    if (gate) { gate.used = true; await gate.promise; }
    const body = options.body ? JSON.parse(options.body) : null;
    if (body) s.posts.push({url, body});
    if (url === "/api/session") return json({}, 403);
    if (url === "/api/login") return json({username: body.username, role: "reviewer", tenant_id: "demo"});
    if (url === "/api/logout") return json({signed_out: true});
    if (s.fail && s.fail.url === url) { const status = s.fail.status; s.fail = null; return json({}, status); }
    const m = url.match(/^\/api\/v2\/(evaluation|replay)(?:\/([^/]+)(\/work)?)?$/);
    if (!m) return json({}, 404);
    const map = m[1] === "replay" ? s.replay : s.cases;
    if (m[1] === "replay" && !m[2] && body) { seed(map); s.replaySession = true; }
    if (m[1] === "replay" && !s.replaySession) return json({}, 404);  // no session until a deliberate reset
    if (!m[2]) return json({cases: [...map.values()].map(row)});
    const c = map.get(decodeURIComponent(m[2])); if (!c) return json({}, m[1] === "replay" ? 404 : 403);
    if (!m[3]) return json(snap(c, m[1] === "replay"));
    const old = s.commands.get(body.command_id);
    if (old) return json({version: old});
    if (body.expected_version !== c.version || c.accepted_at) return json({}, 409);
    if (body.operation !== "visible") c.version++;
    if (body.operation === "start") { c.work_started = new Date().toISOString(); c.work_kind = body.work_kind; }
    if (["pause", "correct", "accept"].includes(body.operation)) {
      c.active_seconds += body.active_seconds; c.work_started = null; c.work_kind = null;
    }
    if (body.final) c.final_result = body.final;
    if (body.operation === "accept") c.accepted_at = new Date().toISOString();
    s.commands.set(body.command_id, c.version);
    if (s.dropResponse) { s.dropResponse = false; throw new Error("network dropped after commit"); }
    return json({version: c.version});
  };
  return s;
}

function node(id) {
  const n = {id, tagName: "", hidden: false, disabled: false, checked: false, value: "", className: "", attrs: {},
    children: [], dataset: {}, onclick: null,
    setAttribute(k, v) { this.attrs[k] = String(v); if (k === "value") this.value = String(v); },
    getAttribute(k) { return this.attrs[k]; },
    append(...items) { this.children.push(...items); if (this.tagName === "option" && !this.attrs.value) this.value = this.text(); },
    replaceChildren(...items) { this.children = [...items]; },
    text() { return this.children.map(c => typeof c.text === "function" ? c.text() : c.textContent).join(""); },
    reset() {}};
  let own = "";
  Object.defineProperty(n, "textContent", {get() { return n.children.length ? n.text() : own; },
    set(v) { own = String(v); n.children = []; }});
  return n;
}
function harness() {
  const nodes = new Map(), server = fakeServer(), store = new Map();
  const get = id => { if (!nodes.has(id)) nodes.set(id, node(id)); return nodes.get(id); };
  let clock = Date.now(), ids = 0;
  class FakeDate extends Date { static now() { return clock; } }
  const document = {cookie: "csrf=canary", currentScript: {dataset: {csrf: "csrf"}}, visibilityState: "visible",
    getElementById: get, createElement: tag => { const n = node(""); n.tagName = tag; return n; },
    createTextNode: t => ({textContent: t}), addEventListener() {}};
  const sessionStorage = {get length() { return store.size; }, key: i => [...store.keys()][i] ?? null,
    getItem: k => store.has(k) ? store.get(k) : null, setItem: (k, v) => store.set(k, String(v)), removeItem: k => store.delete(k)};
  const context = vm.createContext({console, Promise, JSON, Math, Number, String, Object, Array, Set, Map, Error,
    Date: FakeDate, encodeURIComponent, decodeURIComponent, setTimeout, requestAnimationFrame: cb => setImmediate(cb),
    setInterval: () => 0, performance: {now: () => clock}, sessionStorage, document,
    crypto: {randomUUID: () => "invented-command-" + (++ids)}, fetch: server.fetch});
  vm.runInContext(source, context);
  const api = vm.runInContext("({state, signIn, signOut, show, load, setMode, resetReplay, adopt, work, tick, activity})", context);
  return {get, api, server, store, document, advance: ms => { clock += ms; }, text: id => get(id).textContent};
}
const lastPost = (h, op) => [...h.server.posts].reverse().find(p => p.body.operation === op);
const select = (h, id, value) => { h.get(id).value = value; };

(async () => {
  // Queue summaries and manual blindness.
  let h = harness(); await settle();
  await h.api.signIn("reviewer", "invented password"); await settle();
  const rows = h.get("assignments").children.map(li => li.children[0].text());
  assert.match(rows[0], /Transfer dispute/); assert.match(rows[0], /aaaaaaaa · Assisted · Ready · 2 h old/);
  assert.match(rows[0], /Elevated risk or unclear context · Suggested priority: Elevated/);
  assert.match(rows[2], /Scope uncertain · Suggested: Unrelated request/);
  assert.match(rows[1], /Manual · Open/, "manual row must not expose candidate status");
  assert.doesNotMatch(rows[1], /Waiting for suggestion|Elevated|Suggested|LEAKED/);
  await h.api.show(ID("b")); await settle();
  assert.equal(h.get("suggestion").hidden, true); assert.equal(h.get("blind-note").hidden, false);
  assert.equal(h.get("suggestion-fields").children.length, 0); assert.equal(h.get("adopt").disabled, true);
  assert.ok(!h.get("narrative").children.some(c => c.tagName === "mark"), "manual narrative highlighted model evidence");
  h.api.adopt(); assert.equal(h.get("scope").value, ""); assert.doesNotMatch(JSON.stringify(h.api.state.drafts.get("live:" + ID("b"))), /LEAKED|elevated/);

  // Assisted: nothing prefilled, explicit adoption, visible changes and confirmations.
  await h.api.show(ID("a")); await settle();
  assert.equal(h.get("scope").value, ""); assert.equal(h.get("priority").value, "");
  assert.match(h.text("suggestion-fields"), /Needs human review.*Elevated risk/);
  assert.ok(h.get("narrative").children.filter(c => c.tagName === "mark").length >= 2, "evidence not highlighted");
  const visible = lastPost(h, "visible"); assert.equal(visible.body.expected_version, 1);
  h.api.adopt();
  assert.equal(h.get("scope").value, "in_scope"); assert.equal(h.get("priority").value, "elevated");
  assert.equal(h.get("confirm-risk").checked, false);
  assert.equal(h.text("priority-origin"), "From suggestion");
  select(h, "priority", "uncertain"); h.get("judgment").oninput();
  assert.match(h.text("priority-origin"), /Changed from suggestion \(was Elevated\)/);
  await h.api.work("start"); await settle();
  assert.equal(lastPost(h, "start").body.active_seconds, 0);
  assert.equal(h.get("priority").value, "uncertain", "refresh after start lost the edit");
  h.api.activity(); for (let i = 0; i < 30; i++) { h.advance(1000); h.api.tick(); }
  h.advance(30000); h.api.tick();  // a suspended page's single long gap is never counted as active
  const posts = h.server.posts.length;
  await h.api.work("accept"); await settle();
  assert.equal(h.server.posts.length, posts, "accept without confirmations was sent");
  assert.match(h.text("form-problem"), /Confirm that you reviewed/);
  h.get("confirm-risk").checked = true; h.get("confirm-evidence").checked = true; h.get("judgment").onchange();
  const first = h.api.work("accept"), second = h.api.work("accept"); await first; await second; await settle();
  const accepts = h.server.posts.filter(p => p.body.operation === "accept");
  assert.equal(accepts.length, 1, "duplicate click sent twice");
  assert.equal(accepts[0].body.final.classification.priority, "uncertain");
  assert.equal(accepts[0].body.final.quotes[0], "moved $900 out of my checking account");
  assert.equal(accepts[0].body.active_seconds, 30);
  assert.equal(h.get("accept").disabled, true); assert.equal(h.get("scope").disabled, true);

  // A slow work response never drags the reviewer back to the case they left.
  await h.api.show(ID("b")); await settle(); await h.api.work("start"); await settle();
  const slow = {}; slow.promise = new Promise(r => { slow.resolve = r; }); slow.url = "/api/v2/evaluation/" + ID("b") + "/work";
  const opening = {}; opening.promise = new Promise(r => { opening.resolve = r; }); opening.url = "/api/v2/evaluation/" + ID("c");
  h.server.stall = [slow, opening]; const pausing = h.api.work("pause"); await settle();
  const leaving = h.api.show(ID("c")); await settle(); slow.resolve(); await settle(); opening.resolve();
  await pausing; await leaving; await settle(); h.server.stall = null;
  assert.equal(h.api.state.current.case_id, ID("c"), "in-flight refresh replaced the case the reviewer opened");

  // Unrelated request: financial fields stay empty and disabled.
  await h.api.show(ID("c")); await settle(); h.api.adopt();
  assert.equal(h.get("scope").value, "out_of_scope"); assert.equal(h.get("product").disabled, true);
  h.advance(4000); await h.api.work("start"); await settle(); h.advance(500); h.api.tick();
  assert.equal(h.api.state.timers.get("live:" + ID("c")).activeMs, 500, "time before the start receipt was credited");
  h.api.activity(); for (let i = 0; i < 10; i++) { h.advance(1000); h.api.tick(); }
  h.get("confirm-risk").checked = true; h.get("confirm-evidence").checked = true; h.get("judgment").onchange();
  await h.api.work("accept"); await settle();
  const unrelated = lastPost(h, "accept").body;
  assert.equal(unrelated.final.classification, null); assert.deepEqual(unrelated.final.quotes, ["recipe for banana bread"]);

  // Drafts survive switching and refresh; timer excludes idle/hidden and auto-pauses.
  h = harness(); await settle(); await h.api.signIn("reviewer", "invented password"); await settle();
  await h.api.show(ID("b")); await settle();
  select(h, "scope", "in_scope"); select(h, "quote", "without my permission"); h.get("judgment").oninput();
  assert.match(h.text("quote-check"), /Found once/);
  await h.api.show(ID("a")); await settle(); await h.api.show(ID("b")); await settle();
  assert.equal(h.get("scope").value, "in_scope"); assert.equal(h.get("quote").value, "without my permission");
  await h.api.work("start"); await settle();
  h.api.activity(); for (let i = 0; i < 20; i++) { h.advance(1000); h.api.tick(); }   // 20 s active
  for (let i = 0; i < 60; i++) { h.advance(1000); h.api.tick(); }                      // idle threshold reached at 60 s
  h.document.visibilityState = "hidden"; for (let i = 0; i < 10; i++) { h.advance(1000); h.api.tick(); }
  h.document.visibilityState = "visible"; h.api.activity(); h.advance(1000); h.api.tick();
  const t = h.api.state.timers.get("live:" + ID("b"));
  assert.equal(Math.floor(t.activeMs / 1000), 60); assert.equal(Math.floor(t.hiddenMs / 1000), 10);
  assert.equal(Math.floor(t.idleMs / 1000), 21);  // reading time before the 60 s threshold still counts
  assert.equal(t.incomplete, false);
  assert.ok([...h.store.keys()].some(k => k.includes(ID("b"))), "timer not persisted");
  assert.ok(![...h.store.values()].some(v => /permission|narrative|quote/.test(v)), "private text in storage");
  h.get("adjust").value = "11"; await h.api.work("pause"); await settle();
  assert.equal(lastPost(h, "pause").body.active_seconds, 49);
  assert.equal(h.api.state.timers.size, 0);
  await h.api.work("start"); await settle(); h.advance(1000); h.api.tick();
  for (let i = 0; i < 400; i++) { h.advance(1000); h.api.tick(); } await settle();
  assert.equal(h.server.posts.filter(p => p.body.operation === "pause").length, 2, "auto-pause repeated");
  const auto = lastPost(h, "pause"); assert.notEqual(auto.body.command_id, h.server.posts.find(p => p.body.operation === "pause").body.command_id);
  assert.match(h.text("message"), /Paused automatically/);

  // Conflict keeps the draft; a lost response is retried with the same command id.
  await h.api.work("start"); await settle();
  h.server.cases.get(ID("b")).version += 5;
  await assert.rejects(h.api.work("pause"), /changed elsewhere/); await settle();
  assert.equal(h.get("quote").value, "without my permission");
  h.server.dropResponse = true;
  await assert.rejects(h.api.work("pause"), /dropped/);
  await h.api.work("pause"); await settle();
  const pauses = h.server.posts.filter(p => p.body.operation === "pause").slice(-2);
  assert.equal(pauses[0].body.command_id, pauses[1].body.command_id);

  // Logout clears private state; a late case response is discarded.
  const gate = {}; gate.promise = new Promise(r => { gate.resolve = r; }); gate.url = "/api/v2/evaluation/" + ID("a");
  h.server.stall = gate; const late = h.api.show(ID("a")); await settle();
  await h.api.signOut(); gate.resolve(); await late; await settle();
  assert.equal(h.get("case").hidden, true); assert.equal(h.get("narrative").children.length, 0);
  assert.equal(h.api.state.drafts.size, 0); assert.equal(h.store.size, 0); assert.equal(h.get("assignments").children.length, 0);

  // Recorded demo: separate prefix, provenance, invented filter and isolated reset.
  h = harness(); await settle(); await h.api.signIn("reviewer", "invented password"); await settle();
  await h.api.setMode("replay"); await settle();
  assert.ok(h.server.calls.includes("/api/v2/replay")); assert.equal(h.get("reset-replay").hidden, false);
  assert.match(h.text("message"), /Choose Start or reset recorded demo/); assert.equal(h.get("assignments").children.length, 0);
  assert.ok(!h.server.posts.some(p => p.url.startsWith("/api/v2/")), "entering the demo must not reset or write anything");
  await h.api.resetReplay(); await settle();
  h.get("invented-only").checked = true; h.get("invented-only").onchange();
  assert.equal(h.get("assignments").children.length, 2);
  await h.api.show(ID("a")); await settle();
  assert.match(h.text("provenance"), /No new model call/);
  h.api.adopt(); await h.api.work("start"); await settle();
  assert.ok(h.server.posts.some(p => p.url === "/api/v2/replay/" + ID("a") + "/work"));
  assert.ok(!h.server.posts.some(p => p.url.startsWith("/api/v2/evaluation/")), "replay work leaked into live study");
  await h.api.resetReplay(); await settle();
  assert.deepEqual(h.server.posts.find(p => p.url === "/api/v2/replay").body, {});
  assert.equal(h.get("case").hidden, true);
  h.server.replay.delete(ID("a")); h.get("assignments").children[0].children[0].onclick(); await settle();
  assert.match(h.text("message"), /recorded demo session has ended/); assert.equal(h.get("case").hidden, true);
  assert.ok(![...h.api.state.drafts.keys()].some(k => k.startsWith("replay:")));
  console.log("CFPB review desk asset: queue summaries, manual blindness, explicit adoption, confirmations, " +
    "drafts, idle/hidden/auto-pause timing, conflicts, idempotent retry, logout clearing and replay isolation passed; zero network calls");
})().catch(error => { console.error(error); process.exitCode = 1; });
