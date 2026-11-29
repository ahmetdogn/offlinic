/* Offlinic UI. Plain JS, no dependencies, no network beyond the local API (relative URLs).
 * Security contract (docs/API.md): token only in memory, sent as X-Offlinic-Token; message data is
 * NEVER inserted with innerHTML – only textContent / createElement. Static icons are built with
 * createElementNS from the fixed path list below. UI text: i18n.js (default English). */
"use strict";

const I = window.OFL_I18N;
const t = I.t;

/** Look up `prefix + text` in the UI language; text without a translation stays as is. */
function trKey(prefix, x) { const k = prefix + x; const v = t(k); return v === k ? x : v; }
const flagText = (list) => list.map((f) => trKey("flag.", f)).join(", ");
/** The model's action is German (fixed examples in shared/prompt_format.py); show known ones in the UI language. */
const aktionText = (a) => (a ? trKey("act.", a) : a);
/** The server's reason (`grund`) is German; show it in the UI language. Unknown text stays as is. */
function grundText(g) {
  if (!g) return g;
  let m;
  if ((m = g.match(/^Sicherheitsnetz: (.*)$/))) return t("grund.net", {x: flagText(m[1].split(", "))});
  if ((m = g.match(/^KI: möglicher Notfall(?: \((.*)\))?$/))) return t("grund.ai") + (m[1] ? ` (${flagText(m[1].split(", "))})` : "");
  if (g === "KI: heute bearbeiten") return t("grund.today");
  return g;
}

// ------------------------------------------------------------------ constants
const PRIOS = ["notfall", "hoch", "mittel", "niedrig"];
const CAT_CLASS = {Termin: "termin", Rezept: "rezept", Befund: "befund", "Überweisung": "ueberweisung", Kasse: "kasse",
  KV: "kv", Praxisorga: "praxisorga", Pharma: "pharma", Spam: "spam", unklar: "unklar"};
const CAT_COLOR = {Termin: "--cat-termin-fg", Rezept: "--cat-rezept-fg", Befund: "--cat-befund-fg",
  "Überweisung": "--cat-ueberweisung-fg", Kasse: "--cat-kasse-fg", KV: "--cat-kv-fg", Praxisorga: "--cat-praxisorga-fg",
  Pharma: "--cat-pharma-fg", Spam: "--cat-spam-fg", unklar: "--text-subtle"};
const ICONS = {
  alert: [["circle", {cx: 12, cy: 12, r: 9}], ["path", {d: "M12 7.5v5.5"}], ["path", {d: "M12 16.5h.01"}]],
  chat: [["path", {d: "M5 5h14a2 2 0 0 1 2 2v8.5a2 2 0 0 1-2 2h-7.5L7 21v-3.5H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z"}]],
  check: [["path", {d: "M5 12.5l4.5 4.5L19 7.5"}]],
  clip: [["path", {d: "M20 11.5l-7.8 7.8a5 5 0 0 1-7.1-7.1l8.5-8.5a3.3 3.3 0 0 1 4.7 4.7l-8.5 8.5a1.7 1.7 0 0 1-2.4-2.4l7.8-7.8"}]],
  cockpit: [["path", {d: "M4 20h16"}], ["path", {d: "M7 16.5v-5"}], ["path", {d: "M12 16.5V7"}], ["path", {d: "M17 16.5v-3"}]],
  lock: [["rect", {x: 5, y: 10.5, width: 14, height: 10, rx: 2.5}], ["path", {d: "M8.5 10.5V8a3.5 3.5 0 0 1 7 0v2.5"}]],
  mail: [["rect", {x: 3, y: 5, width: 18, height: 14, rx: 2.5}], ["path", {d: "M4 7.5l8 5.5 8-5.5"}]],
  phone: [["path", {d: "M6.6 3.5h2.6l1.4 4-1.9 1.5a11 11 0 0 0 6.3 6.3l1.5-1.9 4 1.4v2.6a2 2 0 0 1-2.2 2A16.5 16.5 0 0 1 4.6 5.7a2 2 0 0 1 2-2.2z"}]],
  play: [["path", {d: "M8 5.8v12.4a.8.8 0 0 0 1.2.7l10-6.2a.8.8 0 0 0 0-1.4l-10-6.2A.8.8 0 0 0 8 5.8z"}]],
  search: [["circle", {cx: 11, cy: 11, r: 6.5}], ["path", {d: "M16 16l4.5 4.5"}]],
  voicemail: [["circle", {cx: 6.5, cy: 12, r: 3.5}], ["circle", {cx: 17.5, cy: 12, r: 3.5}], ["path", {d: "M6.5 15.5h11"}]],
};
const SVGNS = "http://www.w3.org/2000/svg";

// ------------------------------------------------------------------ state
const S = {
  token: null, status: null, view: "heute", heute: null, selectedId: null, detail: null,
  results: {base: null, tuned: null}, shown: "tuned", pollTimer: null, cockpit: null,
  listIds: [], audioUrl: null, recorder: null, chunks: [], recStart: 0, recTimer: null,
  recBlob: null, addMode: "voice",
  // translation: cache "<id>:<lang>" -> {betreff, text, note}; view "orig" | "trans"
  tr: {cache: new Map(), view: "orig", target: null, busy: false, noEndpoint: false},
  attachEn: new Set(), attachOpen: new Set(),   // "<id>:<index>" of PDF texts shown in English / expanded
};

// ------------------------------------------------------------------ DOM helpers (safe)
const $ = (id) => document.getElementById(id);
function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "text") el.textContent = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return el;
}
function icon(name, size) {
  const svg = document.createElementNS(SVGNS, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("class", "ofl-icon");
  svg.setAttribute("aria-hidden", "true");
  if (size) { svg.style.width = size + "px"; svg.style.height = size + "px"; }
  for (const [tag, at] of ICONS[name] || []) {
    const n = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(at)) n.setAttribute(k, v);
    svg.append(n);
  }
  return svg;
}
function logo() {
  // Static brand lockup (paths from assets/logo/offlinic-lockup.svg), colours follow the theme.
  const svg = document.createElementNS(SVGNS, "svg");
  svg.setAttribute("viewBox", "0 0 254 64");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", "Offlinic");
  svg.setAttribute("dir", "ltr");
  const q = [
    ["ink", "M29 26.5L29 7.1A2.5 2.5 0 0 0 25.96 4.66A28 28 0 0 0 4.66 25.96A2.5 2.5 0 0 0 7.1 29L26.5 29A2.5 2.5 0 0 0 29 26.5Z"],
    ["ink", "M26.5 35L7.1 35A2.5 2.5 0 0 0 4.66 38.04A28 28 0 0 0 25.96 59.34A2.5 2.5 0 0 0 29 56.9L29 37.5A2.5 2.5 0 0 0 26.5 35Z"],
    ["ink", "M35 37.5L35 56.9A2.5 2.5 0 0 0 38.04 59.34A28 28 0 0 0 59.34 38.04A2.5 2.5 0 0 0 56.9 35L37.5 35A2.5 2.5 0 0 0 35 37.5Z"],
    ["spark", "M37.5 29L56.9 29A2.5 2.5 0 0 0 59.34 25.96A28 28 0 0 0 38.04 4.66A2.5 2.5 0 0 0 35 7.1L35 26.5A2.5 2.5 0 0 0 37.5 29Z"],
  ];
  for (const [c, d] of q) { const p = document.createElementNS(SVGNS, "path"); p.setAttribute("d", d); p.setAttribute("class", "ofl-logo__" + c); svg.append(p); }
  const g = document.createElementNS(SVGNS, "g");
  g.setAttribute("transform", "translate(80 0)");
  const word = document.createElementNS(SVGNS, "g");
  word.setAttribute("class", "ofl-logo__word");
  for (const d of ["M14 31.5a10.5 10.5 0 1 0 0.01 0", "M38 56V21a7 7 0 0 1 7-7", "M54 56V21a7 7 0 0 1 7-7h2", "M35 31.5H62", "M75 14V56",
    "M88 31.5V56", "M101 31.5V56", "M101 42a10.5 10.5 0 0 1 21 0V56", "M135 31.5V56", "M165.42 34.58A10.5 10.5 0 1 0 165.42 49.42"]) {
    const p = document.createElementNS(SVGNS, "path"); p.setAttribute("d", d); word.append(p);
  }
  g.append(word);
  for (const [cx, cls] of [[88, "ink"], [135, "spark"]]) {
    const c = document.createElementNS(SVGNS, "circle");
    c.setAttribute("cx", cx); c.setAttribute("cy", 17); c.setAttribute("r", 4.4); c.setAttribute("class", "ofl-logo__" + cls);
    g.append(c);
  }
  svg.append(g);
  return svg;
}
function loader() {
  const svg = document.createElementNS(SVGNS, "svg");
  svg.setAttribute("viewBox", "0 0 64 64");
  svg.setAttribute("class", "ofl-loader");
  svg.setAttribute("aria-hidden", "true");
  const ds = ["M29 26.5L29 7.1A2.5 2.5 0 0 0 25.96 4.66A28 28 0 0 0 4.66 25.96A2.5 2.5 0 0 0 7.1 29L26.5 29A2.5 2.5 0 0 0 29 26.5Z",
    "M37.5 29L56.9 29A2.5 2.5 0 0 0 59.34 25.96A28 28 0 0 0 38.04 4.66A2.5 2.5 0 0 0 35 7.1L35 26.5A2.5 2.5 0 0 0 37.5 29Z",
    "M35 37.5L35 56.9A2.5 2.5 0 0 0 38.04 59.34A28 28 0 0 0 59.34 38.04A2.5 2.5 0 0 0 56.9 35L37.5 35A2.5 2.5 0 0 0 35 37.5Z",
    "M26.5 35L7.1 35A2.5 2.5 0 0 0 4.66 38.04A28 28 0 0 0 25.96 59.34A2.5 2.5 0 0 0 29 56.9L29 37.5A2.5 2.5 0 0 0 26.5 35Z"];
  ds.forEach((d, i) => { const p = document.createElementNS(SVGNS, "path"); p.setAttribute("d", d); p.setAttribute("class", "ofl-loader__q" + (i + 1)); svg.append(p); });
  return svg;
}
function hydrateStatic(root = document) {
  root.querySelectorAll("[data-icon]").forEach((el) => el.replaceChildren(icon(el.dataset.icon)));
  root.querySelectorAll("[data-logo]").forEach((el) => el.replaceChildren(logo()));
  root.querySelectorAll("[data-loader]").forEach((el) => el.replaceChildren(loader()));
}
function toast(msg, ms = 3500) {
  const el = $("toast"); el.textContent = msg; el.hidden = false;
  clearTimeout(toast._t); toast._t = setTimeout(() => { el.hidden = true; }, ms);
}

// ------------------------------------------------------------------ formatting (locale follows UI language)
function fmtWhen(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (isNaN(d)) return iso;
  const loc = I.locale();
  const hm = d.toLocaleTimeString(loc, {hour: "2-digit", minute: "2-digit"});
  if (d.toDateString() === new Date().toDateString()) return hm;
  return `${d.toLocaleDateString(loc, {weekday: "short", day: "numeric", month: "numeric"})}, ${hm}`;
}
function fmtDate(iso) {
  if (!iso) return "";
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString(I.locale(), {weekday: "short", day: "numeric", month: "numeric", year: "numeric"});
}
function isDue(iso) {
  if (!iso) return false;
  const today = new Date(); today.setHours(0, 0, 0, 0);
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d) <= new Date(today.getTime() + 86400000);
}
const prioOf = (m) => m.final_prioritaet || m.prioritaet || "mittel";
const prioLabel = (p) => t("prio." + p);
function prioChip(p) { return h("span", {class: `ofl-chip ofl-chip--${PRIOS.includes(p) ? p : "mittel"}`, text: prioLabel(p)}); }
function catChip(k) {
  const key = k || "unklar";
  return h("span", {class: `ofl-cat ofl-cat--${CAT_CLASS[key] || "unklar"}`, text: t("cat." + key), title: key});
}
const ms = (v) => (v === null || v === undefined ? "–" : v >= 1000 ? (v / 1000).toFixed(1) + " s" : Math.round(v) + " ms");

// ------------------------------------------------------------------ language switch
function fillLangSelects() {
  document.querySelectorAll("[data-lang-select]").forEach((sel) => {
    sel.replaceChildren(...Object.entries(I.LANGS).map(([code, l]) => h("option", {value: code, text: l.name})));
    sel.value = I.get();
  });
  const tgt = $("tr-target");
  tgt.replaceChildren(...Object.entries(I.TARGETS).map(([code, name]) => h("option", {value: code, text: name})));
  tgt.value = S.tr.target || defaultTarget();
}
document.querySelectorAll("[data-lang-select]").forEach((sel) => sel.addEventListener("change", () => {
  I.set(sel.value);
  fillLangSelects();
  rerenderAll();
}));
// Messages are German, so translating into German is pointless: default to the UI language, else English.
function defaultTarget() { const l = I.get(); return l !== "de" && I.TARGETS[l] ? l : "en"; }
function rerenderAll() {
  if (!$("pin").hidden) showPin(true);
  if (S.heute) renderHeute();
  if (S.detail) { renderDetail(); }
  if (S.view === "cockpit" && S.cockpit) renderCockpit(S.cockpit);
  if (S.view === "suche" && $("search-input").value.trim()) doSearch();
}

// ------------------------------------------------------------------ API
async function api(path, opts = {}) {
  const headers = {...(opts.headers || {})};
  if (S.token) headers["X-Offlinic-Token"] = S.token;
  if (opts.json) headers["Content-Type"] = "application/json";
  const r = await fetch(path, {method: opts.method || (opts.json || opts.body ? "POST" : "GET"), headers,
    body: opts.json ? JSON.stringify(opts.json) : opts.body});
  if (opts.raw) { if (r.status === 401) { S.tfa = null; showPin(); } if (!r.ok) throw new Error("HTTP " + r.status); return r; }
  let data = {};
  try { data = await r.json(); } catch (e) { /* non-JSON error page */ }
  if (r.status === 401 && !path.startsWith("/api/login") && !path.startsWith("/api/pin") && !path.startsWith("/api/2fa")) { S.tfa = null; showPin(); }
  if (!r.ok) { const err = new Error(data.fehler || `HTTP ${r.status}`); err.status = r.status; throw err; }
  return data;
}

// ------------------------------------------------------------------ login + boot
async function start() {
  I.apply();
  hydrateStatic();
  fillLangSelects();
  try {
    S.status = await api("/api/status");
  } catch (e) {
    $("booting").hidden = false; $("booting-text").textContent = t("boot.unreachable", {e: e.message}); return;
  }
  showPin();
}
function showPin(keepInput) {
  if (!keepInput) { S.token = null; stopPolling(); }
  $("app").hidden = true; $("booting").hidden = true; $("pin").hidden = false;
  const first = S.status && S.status.pin_gesetzt === false;
  const code = !!(S.tfa && S.tfa.ticket);  // second step of a 2FA login
  $("pin-input").hidden = code; $("pin-input").required = !code;
  $("code-input").hidden = !code; $("code-input").required = code; $("code-links").hidden = !code;
  $("code-rec").hidden = !(code && S.tfa.rec && S.tfa.mode !== "rec");
  // "Forgot PIN?": only when a PIN exists and this Mac offers Touch ID / Mac-password confirmation
  $("pin-forgot").hidden = first || code || S.pinReset || !(S.status && S.status.pin_reset);
  $("pin-reset-back").hidden = !S.pinReset;
  if (code) {
    const rec = S.tfa.mode === "rec";  // recovery code: letters + dash, not the 6-digit app code
    $("code-input").inputMode = rec ? "text" : "numeric";
    $("code-input").maxLength = rec ? 12 : 10;
    if (rec) $("code-input").removeAttribute("pattern"); else $("code-input").setAttribute("pattern", "[0-9]{4,10}");
    $("code-input").setAttribute("aria-label", t(rec ? "tfa.rec.code" : "tfa.code"));
    $("pin-title").textContent = t(rec ? "tfa.login.titleRec" : "tfa.login.title");
    $("pin-hint").textContent = t(rec ? "tfa.login.hintRec" : "tfa.login.hint");
    $("pin-submit").textContent = t("tfa.confirm");
    if (!keepInput) { $("code-input").value = ""; setTimeout(() => $("code-input").focus(), 50); }
    return;
  }
  if (S.pinReset) {
    $("pin-title").textContent = t("pin.reset.title");
    $("pin-hint").textContent = t("pin.reset.hint");
    $("pin-submit").textContent = t("pin.reset.submit");
    if (!keepInput) { $("pin-input").value = ""; $("pin-error").textContent = ""; setTimeout(() => $("pin-input").focus(), 50); }
    return;
  }
  $("pin-title").textContent = t(first ? "pin.title.set" : "pin.title.enter");
  $("pin-hint").textContent = t(first ? "pin.hint.set" : "pin.hint.enter");
  $("pin-submit").textContent = t(first ? "pin.submit.set" : "pin.submit.enter");
  if (!keepInput) { $("pin-input").value = ""; $("pin-error").textContent = ""; setTimeout(() => $("pin-input").focus(), 50); }
}
async function loggedIn(token) {
  S.token = token; S.tfa = null;
  S.status.pin_gesetzt = true;
  $("pin").hidden = true;
  await waitReady();
}
$("pin-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  if (S.tfa && S.tfa.ticket) {  // step 2: authenticator code or one-time recovery code (both offline)
    const code = $("code-input").value.trim();
    try {
      const path = S.tfa.mode === "rec" ? "/api/login/2fa/wiederherstellung" : "/api/login/2fa";
      const r = await api(path, {json: {ticket: S.tfa.ticket, code}});
      $("pin-error").textContent = "";
      await loggedIn(r.token);
      if (r.wiederherstellungscodes_knapp) {  // few or no recovery codes left: say so right after login
        const n = r.wiederherstellungscodes_uebrig;
        toast(t(n === 0 ? "tfa.rec.none" : "tfa.rec.low", {n}), 10000);
      }
    } catch (e) {
      $("pin-error").textContent = e.message;
      if (/PIN/.test(e.message)) { S.tfa = null; showPin(); $("pin-error").textContent = e.message; }
      else $("code-input").select();
    }
    return;
  }
  const pin = $("pin-input").value.trim();
  if (S.pinReset) {  // new PIN, confirmed by macOS (Touch ID or Mac password), offline
    $("pin-submit").disabled = true; $("pin-error").textContent = "";
    $("pin-hint").textContent = t("pin.reset.wait");
    try {
      await api("/api/pin/reset", {json: {pin}});
      S.pinReset = false; showPin();
      $("pin-hint").textContent = t("pin.reset.done");
    } catch (e) {
      $("pin-hint").textContent = t("pin.reset.hint");
      $("pin-error").textContent = e.message; $("pin-input").select();
    } finally { $("pin-submit").disabled = false; }
    return;
  }
  const first = S.status && S.status.pin_gesetzt === false;
  try {
    const enroll = (new URLSearchParams(location.hash.replace(/^#/, ""))).get("enroll") || "";
    const r = await api(first ? "/api/pin" : "/api/login", {json: first ? {pin, enroll} : {pin}});
    if (r.zweiter_faktor) {
      S.tfa = {ticket: r.ticket, rec: r.wiederherstellung, mode: "app"};
      $("pin-error").textContent = "";
      showPin();
      return;
    }
    await loggedIn(r.token);
    if (first) await openTfa(true);  // first start: offer 2FA right after the PIN (skippable)
  } catch (e) {
    $("pin-error").textContent = e.message; $("pin-input").select();
  }
});
$("code-rec").addEventListener("click", () => {
  S.tfa.mode = "rec";
  $("pin-error").textContent = "";
  showPin();
});
$("code-back").addEventListener("click", () => { S.tfa = null; showPin(); });
$("pin-forgot").addEventListener("click", () => { S.pinReset = true; S.tfa = null; showPin(); });
$("pin-reset-back").addEventListener("click", () => { S.pinReset = false; showPin(); });

// ------------------------------------------------------------------ two-factor settings dialog
async function tfaRefresh() {
  $("tfa-error").textContent = "";
  let st;
  try { st = await api("/api/2fa"); } catch (e) { $("tfa-error").textContent = e.message; return; }
  S.tfaInfo = st;
  $("tfa-badge").textContent = t(st.aktiv ? "tfa.on" : "tfa.offState");
  $("tfa-badge").className = "badge " + (st.aktiv ? "badge--ok" : "badge--warn");
  $("tfa-rec-state").textContent = !st.aktiv ? "" : st.wiederherstellungscodes_knapp
    ? t(st.wiederherstellungscodes_uebrig === 0 ? "tfa.rec.none" : "tfa.rec.low", {n: st.wiederherstellungscodes_uebrig})
    : t("tfa.rec.left", {n: st.wiederherstellungscodes_uebrig});
  $("tfa-rec-state").classList.toggle("tfa__warn", !!(st.aktiv && st.wiederherstellungscodes_knapp));
  $("tfa-entry-now").textContent = st.app_eintrag ? t("tfa.entry.now", {name: st.app_eintrag}) : "";
  $("tfa-app").hidden = st.aktiv; $("tfa-off").hidden = !st.aktiv;
  // Switched off earlier: turning on again reuses the entry already in the phone app (no new scan).
  $("tfa-new-wrap").hidden = !st.behaltener_app_eintrag; $("tfa-new").checked = false;
  $("tfa-rec").hidden = !st.aktiv || !$("tfa-rec-block").hidden;
}
// onboarding = true right after the first PIN was set: same dialog, framed as a setup step with "Later".
async function openTfa(onboarding) {
  const dlg = $("dlg-2fa");
  tfaClearSecret(); hideRecoveryCodes();
  for (const id of ["tfa-pin", "tfa-app-code", "tfa-off-pin", "tfa-off-code", "tfa-rec-pin", "tfa-rec-totp"]) $(id).value = "";
  $("tfa-onboard").hidden = !onboarding;
  $("tfa-close").textContent = t(onboarding ? "tfa.later" : "add.close");
  if (typeof dlg.showModal === "function") dlg.showModal(); else dlg.setAttribute("open", "");
  await tfaRefresh();
}
$("btn-2fa").addEventListener("click", () => openTfa(false));
$("tfa-close").addEventListener("click", () => $("dlg-2fa").close());

// ------------------------------------------------------------------ Apple Mail accounts
// Mail fetches; its rule saves only mail from the accounts ticked here (GET/POST /api/mailkonten).
let mkJustInstalled = false;
async function mkLoad() {
  $("mk-error").textContent = ""; $("mk-saved").textContent = "";
  const d = await api("/api/mailkonten");
  // Right after the install button, keep the next step (add the rule in Mail) visible until the dialog closes.
  $("mk-noscript").hidden = d.regel_skript && !mkJustInstalled;
  $("mk-badge").textContent = t("mk.count", {n: d.verbunden.length});
  const list = $("mk-list");
  list.replaceChildren();
  for (const k of d.konten) {
    const box = document.createElement("input");
    box.type = "checkbox"; box.value = k.id; box.checked = k.verbunden;
    const name = document.createElement("strong"); name.textContent = k.name;
    const addr = document.createElement("span"); addr.className = "ofl-caption muted mk__addr";
    addr.textContent = k.adressen.join(", ");
    const text = document.createElement("span"); text.append(name, addr);
    const label = document.createElement("label"); label.append(box, text);
    const li = document.createElement("li"); li.append(label);
    list.append(li);
  }
  // Mail closed or no permission: keep the saved selection, say why the list is empty.
  $("mk-empty").hidden = d.konten.length > 0;
  $("mk-empty").textContent = d.fehler ? t("mk.unavailable", {why: d.fehler}) : t("mk.none");
  $("mk-save").disabled = d.konten.length === 0;
}
async function mkDo(fn) {
  $("mk-error").textContent = "";
  try { await fn(); } catch (e) { $("mk-error").textContent = e.message; }
}
$("btn-mail").addEventListener("click", () => {
  const dlg = $("dlg-mail");
  mkJustInstalled = false;
  $("mk-noscript-msg").hidden = false; $("mk-install").hidden = false; $("mk-install-state").textContent = "";
  if (typeof dlg.showModal === "function") dlg.showModal(); else dlg.setAttribute("open", "");
  mkDo(mkLoad);
});
$("mk-reload").addEventListener("click", () => mkDo(mkLoad));
// Installs the rule's action script (POST /api/mailkonten/regel); the rule itself is added in Mail.
$("mk-install").addEventListener("click", () => mkDo(async () => {
  const btn = $("mk-install"), state = $("mk-install-state");
  btn.disabled = true; state.textContent = t("mk.noscript.running");
  try {
    await api("/api/mailkonten/regel", {method: "POST"});
    mkJustInstalled = true;
    $("mk-noscript-msg").hidden = true; btn.hidden = true;
    state.textContent = t("mk.noscript.done");
  } catch (e) { state.textContent = ""; throw e; } finally { btn.disabled = false; }
}));
$("mk-save").addEventListener("click", () => mkDo(async () => {
  const ids = [...$("mk-list").querySelectorAll("input:checked")].map((b) => b.value);
  const r = await api("/api/mailkonten", {json: {ids}});
  $("mk-badge").textContent = t("mk.count", {n: r.verbunden.length});
  $("mk-saved").textContent = t("mk.saved");
}));
// Mail rules only fire for new mail: this pulls in what is already in the ticked inboxes (30 days).
$("mk-import").addEventListener("click", () => mkDo(async () => {
  const btn = $("mk-import"), state = $("mk-import-state");
  btn.disabled = true; state.textContent = t("mk.import.running");
  try {
    const r = await api("/api/mailkonten/import", {method: "POST"});
    state.textContent = r.konten === 0 ? t("mk.import.noAccounts")
      : t("mk.import.done", {n: r.importiert, s: r.bereits}) + (r.gekappt ? " " + t("mk.import.more") : "");
  } catch (e) { state.textContent = ""; throw e; } finally { btn.disabled = false; }
}));
$("mk-close").addEventListener("click", () => $("dlg-mail").close());
// The QR code and the manual text ARE the TOTP secret (docs/API.md): remove them from the page whenever
// the dialog closes (button, Escape, activation), not just hide them.
function tfaClearSecret() {
  $("tfa-qr-block").hidden = true; $("tfa-qr").removeAttribute("src"); $("tfa-secret").textContent = "";
  $("tfa-entry").textContent = ""; $("tfa-app-code").value = "";
}
$("dlg-2fa").addEventListener("close", () => { tfaClearSecret(); hideRecoveryCodes(); });
async function tfaDo(fn) {
  $("tfa-error").textContent = "";
  try { await fn(); } catch (e) { $("tfa-error").textContent = e.message; }
}
// Recovery codes are shown exactly once (after turning 2FA on, or after "New codes").
function showRecoveryCodes(codes) {
  const list = $("tfa-rec-list");
  list.replaceChildren(...codes.map((c) => h("li", {text: c})));
  $("tfa-rec-block").hidden = false; $("tfa-rec").hidden = true;
  $("tfa-rec-saved").focus();
}
function hideRecoveryCodes() { $("tfa-rec-list").replaceChildren(); $("tfa-rec-block").hidden = true; }
$("tfa-rec-print").addEventListener("click", () => {
  document.body.classList.add("print-codes");
  window.print();
  document.body.classList.remove("print-codes");
});
$("tfa-rec-saved").addEventListener("click", () => tfaDo(async () => {
  hideRecoveryCodes();
  if (!$("tfa-onboard").hidden) { $("dlg-2fa").close(); return; }  // onboarding done
  await tfaRefresh();
}));
$("tfa-rec-new").addEventListener("click", () => tfaDo(async () => {
  const r = await api("/api/2fa/wiederherstellungscodes", {json: {pin: $("tfa-rec-pin").value.trim(), code: $("tfa-rec-totp").value.trim()}});
  $("tfa-rec-pin").value = ""; $("tfa-rec-totp").value = "";
  toast(t("tfa.rec.newDone"));
  showRecoveryCodes(r.wiederherstellungscodes);
}));
$("tfa-app-begin").addEventListener("click", () => tfaDo(async () => {
  const r = await api("/api/2fa/einrichten", {json: {pin: $("tfa-pin").value.trim(), neu: $("tfa-new").checked}});
  $("tfa-pin").value = "";
  // Server-generated SVG (segno, local). Shown via a data: URL in <img>, never inserted as markup.
  $("tfa-qr").hidden = !r.qr_svg;
  if (r.qr_svg) $("tfa-qr").src = "data:image/svg+xml;base64," + btoa(r.qr_svg);
  $("tfa-secret").textContent = r.secret;
  // Authenticator apps add a new entry per scan and never replace one, and Offlinic cannot delete
  // any (offline). A kept secret means the entry is already in the app: say so, so nobody scans again.
  $("tfa-entry").textContent = t(r.eintrag_vorhanden ? "tfa.entry.kept" : "tfa.entry", {name: r.app_eintrag});
  $("tfa-qr-block").hidden = false; $("tfa-app-code").focus();
}));
$("tfa-app-activate").addEventListener("click", () => tfaDo(async () => {
  const r = await api("/api/2fa/aktivieren", {json: {code: $("tfa-app-code").value.trim()}});
  tfaClearSecret();
  toast(r.alter_app_eintrag ? t("tfa.app.on") + " " + t("tfa.entry.dead", {name: r.alter_app_eintrag}) : t("tfa.app.on"),
        r.alter_app_eintrag ? 12000 : 6000);
  await tfaRefresh();
  showRecoveryCodes(r.wiederherstellungscodes);  // onboarding closes after "I have saved them"
}));
$("tfa-off-btn").addEventListener("click", () => tfaDo(async () => {
  const r = await api("/api/2fa/deaktivieren", {json: {pin: $("tfa-off-pin").value.trim(), code: $("tfa-off-code").value.trim()}});
  $("tfa-off-pin").value = ""; $("tfa-off-code").value = "";
  // The secret is kept: the entry stays valid in the phone app and works again when 2FA is turned on.
  toast(r.app_eintrag_behalten ? t("tfa.off.done") + " " + t("tfa.entry.keep", {name: r.app_eintrag_behalten}) : t("tfa.off.done"), 12000);
  await tfaRefresh();
}));
async function waitReady() {
  $("booting").hidden = false;
  for (;;) {
    try { S.status = await api("/api/status"); } catch (e) { $("booting-text").textContent = e.message; }
    if (S.status && S.status.modelle && S.status.modelle.bereit) break;
    $("booting-text").textContent = t("boot.loading");
    await new Promise((r) => setTimeout(r, 1000));
  }
  $("booting").hidden = true; $("app").hidden = false;
  const mod = S.status.modelle || {};
  $("badge-mock").hidden = !mod.mock_aktiv;
  $("badge-basis").hidden = !(mod.tuned && mod.tuned.ist_basismodell);
  setView(S.view);
  startPolling();
}
$("btn-logout").addEventListener("click", async () => { try { await api("/api/logout", {method: "POST"}); } catch (e) { /* ignore */ } S.tfa = null; showPin(); });
$("btn-theme").addEventListener("click", () => {
  const order = ["light", "dark", "contrast"];
  const next = order[(order.indexOf(window.offlinicTheme.get()) + 1) % order.length];
  window.offlinicTheme.set(next);
  toast(t("theme." + next));
});

// ------------------------------------------------------------------ views
function setView(v) {
  S.view = v;
  for (const b of document.querySelectorAll(".tab")) b.setAttribute("aria-current", b.dataset.view === v ? "page" : "false");
  for (const name of ["heute", "suche", "cockpit"]) $("view-" + name).hidden = name !== v;
  $("detail").hidden = v === "cockpit";
  document.querySelector(".layout").style.gridTemplateColumns = v === "cockpit" ? "1fr" : "";
  if (v === "heute") loadHeute();
  if (v === "suche") setTimeout(() => $("search-input").focus(), 30);
  if (v === "cockpit") loadCockpit();
}
document.querySelectorAll(".tab").forEach((b) => b.addEventListener("click", () => setView(b.dataset.view)));
function startPolling() {
  stopPolling();
  S.pollTimer = setInterval(() => { if (S.view === "heute" && !document.hidden) loadHeute(true); }, 2000);
}
function stopPolling() { clearInterval(S.pollTimer); S.pollTimer = null; }

// ------------------------------------------------------------------ TODAY
// Refresh: pull mail that reached the ticked Apple Mail accounts but is not in Offlinic yet (the rule
// normally does this by itself), then reload the list. Mail closed or no account ticked: list only.
$("btn-refresh").addEventListener("click", async () => {
  const btn = $("btn-refresh");
  btn.disabled = true;
  try {
    let msg = t("today.refreshed0");
    try {
      const r = await api("/api/mailkonten/import", {method: "POST"});
      if (r.importiert) msg = t("today.refreshedN", {n: r.importiert});
    } catch (e) { if (e.status === 503) msg = t("today.refreshNoMail"); else throw e; }
    await loadHeute();
    toast(msg);
  } catch (e) { toast(e.message); } finally { btn.disabled = false; }
});
async function loadHeute(quiet = false) {
  try {
    const data = await api("/api/heute");
    const sig = JSON.stringify([data.nachrichten.map((m) => [m.id, m.status, prioOf(m)]), data.warteschlange]);
    if (quiet && sig === loadHeute._sig) return;
    loadHeute._sig = sig;
    S.heute = data;
    renderHeute();
  } catch (e) { if (!quiet) toast(e.message); }
}
function renderHeute() {
  const d = S.heute; if (!d) return;
  $("heute-datum").textContent = d.datum ? fmtDate(d.datum) : t("today.fallback");
  const z = d.zaehler || {};
  $("count-offen").textContent = z.offen ? String(z.offen) : "";
  $("counters").replaceChildren(
    ...PRIOS.map((p) => h("div", {class: "counter" + (p === "notfall" && z.notfall ? " counter--notfall" : "")},
      h("b", {text: String(z[p] ?? 0)}), h("span", {text: prioLabel(p)}))),
    h("div", {class: "counter"}, h("b", {text: String(z.erledigt_heute ?? 0)}), h("span", {text: t("counter.done")})));

  const showDone = $("show-done").checked;
  const msgs = (d.nachrichten || []).filter((m) => showDone || m.status !== "erledigt");
  const notf = msgs.filter((m) => prioOf(m) === "notfall" && m.status !== "erledigt");
  // At most 3 banners so the list stays visible; the rows themselves are red too.
  const more = notf.length - 3;
  // replaceChildren() would render a null argument as the text "null": pass only real nodes.
  $("banners").replaceChildren(...notf.slice(0, 3).map(banner),
    ...(more > 0 ? [h("p", {class: "more-notfall", text: more === 1 ? t("today.more1") : t("today.moreN", {n: more})})] : []));
  $("hint112").hidden = notf.length === 0;
  $("queue-info").textContent = d.warteschlange ? t("today.queue", {n: d.warteschlange}) : "";
  S.listIds = msgs.map((m) => m.id);
  // Done messages sort below all open ones; with "Show completed" a divider marks where they start.
  const nodes = [];
  let divided = false;
  for (const m of msgs) {
    if (showDone && m.status === "erledigt" && !divided) {
      const n = msgs.filter((x) => x.status === "erledigt").length;
      nodes.push(h("div", {class: "done-divider", id: "done-divider", text: `✓ ${t("counter.done")} (${n})`}));
      divided = true;
    }
    nodes.push(row(m));
  }
  $("list-heute").replaceChildren(...nodes);
  $("empty-heute").hidden = msgs.length > 0;
  if (S.selectedId === null && msgs.length) openMessage(msgs[0].id);
}
function banner(m) {
  const n = (m.nummern || [])[0];  // first call-back number (caller before numbers in the text)
  return h("div", {class: "ofl-banner", role: "alert", tabindex: "0", onclick: () => openMessage(m.id),
      onkeydown: (e) => { if (e.key === "Enter" && e.target === e.currentTarget) openMessage(m.id); }},
    icon("alert"),
    h("span", {}, h("span", {class: "ofl-banner__title", text: t("banner.title", {who: m.absender || t("row.unknown")})}),
      h("span", {class: "ofl-banner__text", dir: "auto", text: [grundText(m.grund), m.zusammenfassung].filter(Boolean).join(" · ")})),
    h("span", {class: "ofl-banner__actions"},
      n ? h("button", {class: "ofl-btn ofl-btn--sm ofl-banner__call", title: t("detail.callTip"),
        onclick: (e) => { e.stopPropagation(); callBack(m.id, n, e.currentTarget); }},
        icon("phone"), h("span", {dir: "ltr", text: t("detail.call", {n: n.anzeige})})) : null,
      h("button", {class: "ofl-btn ofl-btn--sm", text: t("banner.open"), onclick: (e) => { e.stopPropagation(); openMessage(m.id); }})));
}
function row(m, snippet) {
  const p = prioOf(m);
  const done = m.status === "erledigt";
  const cb = h("input", {type: "checkbox", "aria-label": t("row.done"), onclick: (e) => e.stopPropagation(),
    onchange: (e) => setDone(m.id, e.target.checked)});
  cb.checked = done;
  const meta = h("div", {class: "ofl-row__meta"}, prioChip(p), catChip(m.kategorie),
    m.aktion ? h("span", {class: "ofl-row__action", dir: "auto", text: "→ " + aktionText(m.aktion)}) : null,
    m.frist ? h("span", {class: "frist" + (isDue(m.frist) ? " frist--due" : ""), text: t("row.deadline", {d: fmtDate(m.frist)})}) : null,
    attachChip(m.anhaenge));
  const main = h("div", {class: "ofl-row__main"},
    h("div", {class: "ofl-row__top"}, h("span", {class: "ofl-row__from", dir: "auto", text: m.absender || t("row.unknown")}),
      h("span", {class: "ofl-row__time", text: fmtWhen(m.eingang)})),
    m.betreff ? h("span", {class: "ofl-row__subject", dir: "auto", text: m.betreff}) : null,
    h("span", {class: "ofl-row__summary", dir: "auto", text: m.zusammenfassung || t("row.noSummary")}),
    snippet ? snippetEl(snippet) : null,
    m.grund ? h("span", {class: "grund", dir: "auto", text: grundText(m.grund)}) : null,
    meta);
  return h("div", {class: `ofl-row${p === "notfall" ? " ofl-row--notfall" : ""}${done ? " is-done" : ""}${m.id === S.selectedId ? " is-selected" : ""}`,
      role: "listitem", tabindex: "0", "data-id": m.id, onclick: () => openMessage(m.id),
      onkeydown: (e) => { if (e.key === "Enter") openMessage(m.id); }},
    h("span", {class: "ofl-row__channel", title: t(m.kanal === "voicemail" ? "row.voicemail" : "row.mail")},
      icon(m.kanal === "voicemail" ? "voicemail" : "mail")),
    main,
    h("div", {class: "ofl-row__side"}, h("label", {class: "ofl-check", onclick: (e) => e.stopPropagation()}, cb)));
}
function attachChip(list) {
  const n = (list || []).length; if (!n) return null;
  const label = t("row.attach", {n});
  return h("span", {class: "attach-chip", title: label, "aria-label": label}, icon("clip", 14), String(n));
}
function fmtBytes(b) { return b >= 1048576 ? `${(b / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round((b || 0) / 1024))} KB`; }
// PDF text (read locally at ingest). Shown: the translation when the message view is translated,
// else the original, with an "English" switch when a non-English PDF was translated at ingest.
function renderAttachments() {
  const m = S.detail;
  const list = (m && m.anhaenge) || [];
  $("d-anhaenge").hidden = list.length === 0;
  const tr = m && S.tr.view === "trans" ? S.tr.cache.get(`${m.id}:${$("tr-target").value}`) : null;
  const trByIndex = new Map(((tr && tr.anhaenge) || []).map((x) => [x.index, x]));
  $("d-anhaenge-list").replaceChildren(...list.map((a, i) => {
    const head = h("div", {class: "attach-head"}, icon("clip", 14),
      h("span", {class: "attach-name", dir: "auto", text: a.name}),
      h("span", {class: "muted", text: fmtBytes(a.bytes)}));
    if (a.text === undefined) return h("li", {}, head);  // not a PDF: listed by name only
    if (!a.text) return h("li", {}, head, h("span", {class: "ofl-caption muted", text: t("attach.noText")}));
    const key = `${m.id}:${i}`;
    const trA = trByIndex.get(i);
    const trDone = trA && (trA.backend === "llama.cpp" || trA.backend === "ingest");  // not mock / already in that language
    const canEn = Boolean(a.text_en) && !trA;
    const showEn = canEn && S.attachEn.has(key);
    const body = trA ? trA.text : (showEn ? a.text_en : a.text);
    const cut = trA ? trA.gekuerzt : (showEn ? a.text_en_gekuerzt : a.gekuerzt);
    const label = [t("attach.text", {p: a.seiten || "?"}), (a.sprache && a.sprache !== "?") ? a.sprache.toUpperCase() : null,
      trDone ? `${t("attach.tr")} → ${String($("tr-target").value).toUpperCase()}` : (showEn ? `${t("attach.tr")} → EN` : null),
      cut ? t("attach.cut") : null].filter(Boolean).join(" · ");
    const det = h("details", {class: "attach-text"}, h("summary", {text: label}),
      canEn ? h("button", {type: "button", class: "ofl-btn ofl-btn--ghost ofl-btn--sm", text: t(showEn ? "attach.orig" : "attach.en"),
        onclick: () => { S.attachEn.has(key) ? S.attachEn.delete(key) : S.attachEn.add(key); S.attachOpen.add(key); renderAttachments(); }}) : null,
      h("p", {class: "ofl-body message-text", dir: "auto", text: body}));
    if (S.attachOpen.has(key)) det.open = true;
    det.addEventListener("toggle", () => { det.open ? S.attachOpen.add(key) : S.attachOpen.delete(key); });
    return h("li", {}, head, det);
  }));
}
function snippetEl(s) {
  // "… Rezept für «Ramipril» 5 mg …" -> text nodes + <mark>, never innerHTML.
  const out = h("span", {class: "snippet", dir: "auto"});
  String(s).split(/(«[^»]*»)/).forEach((part) => {
    if (part.startsWith("«") && part.endsWith("»")) out.append(h("mark", {text: part.slice(1, -1)}));
    else if (part) out.append(document.createTextNode(part));
  });
  return out;
}
$("show-done").addEventListener("change", () => {
  renderHeute();
  // the completed messages are at the end of the list: bring them into view
  const div = $("done-divider");
  if ($("show-done").checked && div) div.scrollIntoView({behavior: "smooth", block: "start"});
});

async function setDone(id, done) {
  try {
    await api(`/api/nachricht/${id}/${done ? "erledigt" : "offen"}`, {method: "POST"});
    toast(t(done ? "toast.done" : "toast.open"));
    if (S.detail && S.detail.id === id) { S.detail.status = done ? "erledigt" : "offen"; $("d-done").checked = done; }
    loadHeute();
  } catch (e) { toast(e.message); }
}

// ------------------------------------------------------------------ DETAIL
async function openMessage(id) {
  S.selectedId = id;
  document.querySelectorAll(".ofl-row").forEach((r) => r.classList.toggle("is-selected", Number(r.dataset.id) === id));
  try {
    const m = await api(`/api/nachricht/${id}`);
    if (S.selectedId !== id) return;
    S.detail = m;
    S.results = {base: null, tuned: {kategorie: m.kategorie, prioritaet: m.prioritaet, aktion: m.aktion, frist: m.frist,
      zusammenfassung: m.zusammenfassung, final_prioritaet: m.final_prioritaet, sicherheitsnetz: m.sicherheitsnetz,
      parse_status: m.parse_status, latenz_ms: m.latenz_ms, modell: m.modell || "tuned"}};
    S.shown = "tuned";
    S.tr.view = "orig";
    if (S.audioUrl) { URL.revokeObjectURL(S.audioUrl); S.audioUrl = null; }
    $("d-audio").hidden = true; $("d-audio").removeAttribute("src"); $("d-play").hidden = false;
    $("d-chat-log").replaceChildren();
    renderDetail();
    runCompare(false);
  } catch (e) { toast(e.message); }
}
function renderDetail() {
  const m = S.detail; if (!m) return;
  $("detail-empty").hidden = true; $("detail-body").hidden = false;
  $("d-channel").replaceChildren(icon(m.kanal === "voicemail" ? "voicemail" : "mail", 22));
  $("d-from").textContent = m.absender || t("row.unknown");
  $("d-from").setAttribute("dir", "auto");
  $("d-when").textContent = `${t(m.kanal === "voicemail" ? "row.voicemail" : "row.mail")} · ${fmtWhen(m.eingang)}` +
    (m.transkript_ms ? ` · Whisper ${ms(m.transkript_ms)}` : "") +
    (m.sprache && m.sprache !== "de" ? ` · ${m.sprache.toUpperCase()}` : "");
  S.showOrig = false;
  $("d-done").checked = m.status === "erledigt";
  const raised = m.sicherheitsnetz && m.sicherheitsnetz.hochgestuft;
  $("d-grund").textContent = [raised ? t("detail.raised") : null, grundText(m.grund)].filter(Boolean).join(" · ");
  renderCalls();
  renderFacts();
  $("d-text-label").textContent = m.kanal === "voicemail" ? `${t("detail.text.vm")} · ${t("detail.vm.hint")}` : t("detail.text.mail");
  renderText();
  $("d-audio-block").hidden = !(m.kanal === "voicemail" && m.audio_url);
  $("d-audio-info").textContent = m.audio_dauer_s ? `${Math.round(m.audio_dauer_s)} s` : "";
  $("d-chat-suggest").replaceChildren(...["chat.s1", "chat.s2", "chat.s3"].map((k) =>
    h("button", {type: "button", class: "suggest", text: t(k), onclick: () => askChat(t(k))})));
  renderCompare();
}
// Call back: numbers the server found in this message (caller first). The server dials only those.
function renderCalls() {
  const m = S.detail, nums = (m && m.nummern) || [];
  const urgent = m && prioOf(m) === "notfall";
  $("d-calls").hidden = !nums.length;
  $("d-calls").replaceChildren(h("span", {class: "ofl-caption muted", text: t("detail.callLabel")}),
    ...nums.map((n, i) => h("button", {type: "button", title: t("detail.callTip"),
      class: `ofl-btn ofl-btn--sm ${i ? "ofl-btn--secondary" : urgent ? "ofl-btn--danger" : "ofl-btn--primary"}`,
      onclick: (e) => callBack(m.id, n, e.currentTarget)},
      icon("phone"), h("span", {dir: "ltr", text: t("detail.call", {n: n.anzeige})}))));
}
async function callBack(id, n, btn) {
  if (btn) btn.disabled = true;
  try {
    await api(`/api/nachricht/${id}/anrufen`, {json: {nummer: n.wahl}});
    toast(t("detail.callStarted", {n: n.anzeige}));
  } catch (e) { toast(t("detail.callErr", {n: n.anzeige, e: e.message})); }
  finally { if (btn) btn.disabled = false; }
}
function renderFacts() {
  const m = S.detail;
  const r = S.results[S.shown] || {};
  const raw = r.prioritaet || "mittel";
  // The safety-net-adjusted final_prioritaet is authoritative for every model view; the raw value is informational only.
  const final = r.final_prioritaet || raw;
  const facts = $("d-facts");
  facts.replaceChildren(
    h("dt", {text: t("fact.prio")}), h("dd", {}, prioChip(final),
      final !== raw ? h("span", {class: "ofl-caption muted", text: t("detail.raisedNote", {p: prioLabel(raw)})}) : null),
    h("dt", {text: t("fact.cat")}), h("dd", {}, catChip(r.kategorie)),
    h("dt", {text: t("fact.action")}), h("dd", {dir: "auto", text: aktionText(r.aktion) || "–"}),
    h("dt", {text: t("fact.deadline")}), h("dd", {text: r.frist ? fmtDate(r.frist) : "–"}));
  facts.classList.remove("is-flash"); void facts.offsetWidth; facts.classList.add("is-flash");
  // The red box follows the safety-adjusted final priority of the model shown, never the raw priority.
  $("d-notfall").hidden = final !== "notfall";
  $("d-summary").setAttribute("dir", "auto");
  $("d-summary").textContent = r.zusammenfassung || (S.results[S.shown] ? t("row.noSummary") : t("detail.computing"));
  document.querySelectorAll(".model-switch .ofl-seg button").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.model === S.shown)));
  const tunedIsBase = Boolean(S.status && S.status.modelle && S.status.modelle.tuned && S.status.modelle.tuned.ist_basismodell);
  const label = S.shown === "tuned" ? t(tunedIsBase ? "detail.info.tunedBase" : "detail.info.tuned") : t("detail.info.base");
  $("d-model-info").textContent = r.latenz_ms ? `${label} · ${ms(r.latenz_ms)}` : label;
  if (m && S.shown === "base" && !S.results.base) $("d-model-info").textContent = t("detail.info.baseRunning");
}
document.querySelectorAll(".model-switch .ofl-seg button").forEach((b) => b.addEventListener("click", () => {
  S.shown = b.dataset.model; renderFacts();
  if (S.shown === "base" && !S.results.base) runCompare(false);
}));

// ------------------------------------------------------------------ TRANSLATE (per message, local LLM)
// Contract (backend, B): POST /api/translate {"id": 17, "sprache": "en"}
//   -> {"sprache": "en", "betreff": "...", "text": "...", "latenz_ms": 1234, "modell": "chat-4b.gguf"}
// Until that endpoint exists (404/405) we fall back to /api/chat with a translation instruction
// (shorter output, labelled as such in the UI).
function renderText() {
  const m = S.detail; if (!m) return;
  const key = `${m.id}:${$("tr-target").value}`;
  const tr = S.tr.cache.get(key);
  const showTr = S.tr.view === "trans" && tr;
  $("tr-toggle").hidden = !tr;
  document.querySelectorAll("#tr-toggle button").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.tr === (showTr ? "trans" : "orig"))));
  for (const id of ["d-subject", "d-text"]) $(id).setAttribute("dir", "auto");
  $("d-subject").textContent = showTr ? (tr.betreff || "") : (m.betreff || "");
  $("d-text").textContent = showTr ? (tr.text || t("detail.text.empty")) : (m.text || t("detail.text.empty"));
  const foreign = Boolean(m.text_original && m.sprache && m.sprache !== "de");
  let ob = document.getElementById("orig-toggle");
  if (!ob) { ob = h("button", {id: "orig-toggle", type: "button", class: "ofl-btn ofl-btn--ghost", onclick: () => { S.showOrig = !S.showOrig; renderText(); }}); $("d-text-label").after(ob); }
  ob.hidden = !foreign;
  if (foreign) {
    const lang = m.sprache.toUpperCase();
    ob.textContent = S.showOrig ? `Deutsch, maschinell übersetzt` : `Original (${lang})`;
    if (S.showOrig && !showTr) $("d-text").textContent = m.text_original;
    if (S.showOrig) $("d-text").setAttribute("dir", "auto");
  }
  $("tr-note").textContent = showTr ? tr.note : "";
  $("tr-run").disabled = S.tr.busy;
  renderAttachments();  // PDF texts follow the original/translated view
}
async function translateCurrent() {
  const m = S.detail; if (!m) return;
  const lang = $("tr-target").value;
  const key = `${m.id}:${lang}`;
  if (S.tr.cache.has(key)) { S.tr.view = "trans"; renderText(); return; }
  S.tr.busy = true; $("tr-note").textContent = t("tr.running"); $("tr-run").disabled = true;
  try {
    let res;
    if (!S.tr.noEndpoint) {
      try {
        const r = await api("/api/translate", {json: {id: m.id, sprache: lang}});
        res = {betreff: r.betreff || "", text: r.text || "", anhaenge: r.anhaenge || [],
          note: t("tr.done", {model: r.modell || t("chat.local"), ms: ms(r.latenz_ms)})};
      } catch (e) {
        if (e.status === 404 || e.status === 405) S.tr.noEndpoint = true; else throw e;
      }
    }
    if (!res) {
      const frage = `Übersetze die gesamte Nachricht (Betreff und Text) vollständig in diese Sprache: ${I.TARGETS[lang]} (${lang}). `
        + "Gib nur die Übersetzung aus, ohne Kommentar.";
      const r = await api("/api/chat", {json: {id: m.id, frage, sprache: lang}});
      res = {betreff: "", text: r.antwort || "", note: `${t("tr.fallback")} · ${ms(r.latenz_ms)}`};
    }
    if (S.detail && S.detail.id === m.id) {
      S.tr.cache.set(key, res);
      S.tr.view = "trans";
    }
  } catch (e) {
    $("tr-note").textContent = t("tr.failed", {e: e.message});
    S.tr.busy = false; $("tr-run").disabled = false;
    return;
  }
  S.tr.busy = false;
  renderText();
}
$("tr-run").addEventListener("click", translateCurrent);
$("tr-target").addEventListener("change", () => {
  S.tr.target = $("tr-target").value;
  if (S.tr.view === "trans") translateCurrent(); else renderText();
});
document.querySelectorAll("#tr-toggle button").forEach((b) => b.addEventListener("click", () => {
  S.tr.view = b.dataset.tr; renderText();
}));

// ------------------------------------------------------------------ model comparison
async function runCompare(both) {
  const m = S.detail; if (!m) return;
  const id = m.id;
  const which = both ? ["base", "tuned"] : (S.results.base ? [] : ["base"]);
  if (!which.length) return renderCompare();
  $("d-compare").disabled = true;
  $("d-compare-note").textContent = t("cmp.computing");
  try {
    // sequential: both models share one Metal device; parallel requests would only queue
    for (const model of which) {
      const r = await api(`/api/classify?model=${model}`, {json: {id}});
      if (!S.detail || S.detail.id !== id) return;
      S.results[model] = r;
      renderCompare(); renderFacts();
    }
  } catch (e) {
    $("d-compare-note").textContent = t("cmp.failed", {e: e.message});
  } finally { $("d-compare").disabled = false; }
}
$("d-compare").addEventListener("click", () => runCompare(true));

function renderCompare() {
  const b = S.results.base, tu = S.results.tuned;
  const rows = [["fact.prio", "prioritaet"], ["fact.cat", "kategorie"], ["fact.action", "aktion"], ["fact.deadline", "frist"],
    ["cmp.summary", "zusammenfassung"], ["cmp.output", "parse_status"], ["cmp.time", "latenz_ms"]];
  const cell = (r, key, side) => {
    if (!r) return h("td", {class: "muted", text: side === "base" ? t("cmp.running") : "–"});
    const v = r[key];
    let node;
    if (key === "prioritaet") node = prioChip(v || "mittel");
    else if (key === "kategorie") node = catChip(v);
    else if (key === "latenz_ms") node = ms(v);
    else if (key === "frist") node = v ? fmtDate(v) : "–";
    else if (key === "aktion") node = aktionText(v) || "–";
    else if (key === "parse_status") node = {valid: t("cmp.valid"), repaired: t("cmp.repaired"), fallback: t("cmp.fallback")}[v] || v || "–";
    else node = v || "–";
    const differs = b && tu && ["prioritaet", "kategorie", "frist"].includes(key) && (b[key] || null) !== (tu[key] || null);
    return h("td", {class: differs ? "diff" : "", dir: "auto"}, node);
  };
  $("d-compare-table").replaceChildren(
    h("thead", {}, h("tr", {}, h("th", {text: ""}), h("th", {text: t("model.base")}), h("th", {text: t("model.ours")}))),
    h("tbody", {}, ...rows.map(([label, key]) => h("tr", {}, h("td", {text: t(label)}), cell(b, key, "base"), cell(tu, key, "tuned")))));
  const net = tu && tu.sicherheitsnetz;
  const notes = [];
  if (b && tu && (b.prioritaet !== tu.prioritaet || b.kategorie !== tu.kategorie)) notes.push(t("cmp.diff"));
  if (net && net.treffer && net.treffer.length) notes.push(t("cmp.net", {hits: flagText(net.treffer)}) + (net.hochgestuft ? t("cmp.netRaised") : ""));
  $("d-compare-note").textContent = notes.join(" ");
  $("d-raw").hidden = !(b && b.roh) && !(tu && tu.roh);
  $("d-raw-base").textContent = b && b.roh ? `${t("model.base")}:\n${b.roh}` : "";
  $("d-raw-tuned").textContent = tu && tu.roh ? `${t("model.ours")}:\n${tu.roh}` : "";
}

$("d-done").addEventListener("change", (e) => S.detail && setDone(S.detail.id, e.target.checked));
$("d-play").addEventListener("click", async () => {
  const m = S.detail; if (!m || !m.audio_url) return;
  try {
    // <audio src> cannot send the token header: fetch the blob, then play from a blob: URL.
    const r = await api(m.audio_url, {raw: true});
    const blob = await r.blob();
    if (S.audioUrl) URL.revokeObjectURL(S.audioUrl);
    S.audioUrl = URL.createObjectURL(blob);
    const a = $("d-audio"); a.src = S.audioUrl; a.hidden = false; $("d-play").hidden = true;
    await a.play();
  } catch (e) { toast(t("detail.audioErr", {e: e.message})); }
});

// chat
$("d-chat-form").addEventListener("submit", (e) => { e.preventDefault(); const q = $("d-chat-input").value.trim(); if (q) askChat(q); });
async function askChat(q) {
  const m = S.detail; if (!m) return;
  $("d-chat-input").value = "";
  const log = $("d-chat-log");
  log.append(h("div", {class: "bubble bubble--q", dir: "auto", text: q}));
  const wait = h("div", {class: "bubble bubble--a muted", text: t("chat.thinking")});
  log.append(wait);
  try {
    const r = await api("/api/chat", {json: {id: m.id, frage: q.slice(0, 500), sprache: I.get()}});
    wait.replaceWith(h("div", {class: "bubble bubble--a", dir: "auto"}, r.antwort || t("chat.none"),
      h("small", {text: `${r.modell || t("chat.local")} · ${ms(r.latenz_ms)} · offline`})));
  } catch (e) { wait.textContent = t("chat.err", {e: e.message}); }
}

// ------------------------------------------------------------------ SEARCH
let searchTimer = null;
$("search-input").addEventListener("input", () => { clearTimeout(searchTimer); searchTimer = setTimeout(doSearch, 250); });
$("search-form").addEventListener("submit", (e) => { e.preventDefault(); doSearch(); });
async function doSearch() {
  const q = $("search-input").value.trim();
  if (!q) { $("list-suche").replaceChildren(); $("search-info").textContent = t("search.info"); return; }
  try {
    const t0 = performance.now();
    const r = await api(`/api/suche?q=${encodeURIComponent(q)}&limit=50`);
    $("search-info").textContent = t("search.hits", {n: (r.treffer || []).length, ms: Math.round(performance.now() - t0)});
    $("list-suche").replaceChildren(...(r.treffer || []).map((m) => row(m, m.ausschnitt)));
  } catch (e) { $("search-info").textContent = e.message; }
}

// ------------------------------------------------------------------ COCKPIT
async function loadCockpit() {
  try { S.cockpit = await api("/api/cockpit"); renderCockpit(S.cockpit); } catch (e) { toast(e.message); }
}
function renderCockpit(c) {
  const num = (v) => Number(v || 0);
  const kan = Object.fromEntries((c.kanaele || []).map((k) => [k.kanal, num(k.anzahl)]));
  const total = Object.values(kan).reduce((a, b) => a + b, 0);
  const metric = (label, value, sub) => h("div", {class: "metric"}, h("p", {class: "ofl-overline muted", text: label}),
    h("p", {class: "ofl-metric", text: value}), sub ? h("p", {class: "ofl-caption muted", text: sub}) : null);
  $("cockpit-metrics").replaceChildren(
    metric(t("cockpit.m.emergencies"), String(num(c.notfaelle_heute))),
    metric(t("cockpit.m.messages"), String(total), t("cockpit.m.messagesSub", {mail: kan.mail || 0, vm: kan.voicemail || 0})),
    metric(t("cockpit.m.avgDone"), c.mittlere_zeit_bis_erledigt_min ? `${Math.round(num(c.mittlere_zeit_bis_erledigt_min))} min` : "–"),
    metric(t("cockpit.m.cloud"), "0", t("cockpit.m.cloudSub")));
  $("cockpit-quelle").textContent = c.quelle || "";
  const her = c.herkunft || {};
  $("cockpit-demo").hidden = !her.demo;
  $("cockpit-demo").textContent = her.demo ? t("cockpit.demoNote", {demo: num(her.demo), real: num(her.echt || 0)}) : "";

  // stacked bars per day and category
  const rows = (c.pro_tag_kategorie || []).map((r) => ({tag: r.tag, k: r.kategorie, n: num(r.anzahl)}));
  const days = [...new Set(rows.map((r) => r.tag))].sort();
  const cats = Object.keys(CAT_CLASS).filter((k) => rows.some((r) => r.k === k));
  const perDay = days.map((d) => rows.filter((r) => r.tag === d).reduce((a, r) => a + r.n, 0));
  const max = Math.max(1, ...perDay);
  const W = 1200, H = 200, pad = 24, bw = days.length ? (W - pad) / days.length : 0;
  const svg = svgEl("svg", {viewBox: `0 0 ${W} ${H + 20}`, role: "img", "aria-label": t("cockpit.perDay"), dir: "ltr"});
  days.forEach((d, i) => {
    let y = H;
    for (const k of cats) {
      const n = rows.filter((r) => r.tag === d && r.k === k).reduce((a, r) => a + r.n, 0);
      if (!n) continue;
      const hgt = (n / max) * (H - 10);
      y -= hgt;
      const rect = svgEl("rect", {x: pad + i * bw + 2, y, width: Math.max(1, bw - 4), height: hgt, rx: 2});
      rect.style.fill = `var(${CAT_COLOR[k].replace('--cat-', '--chart-').replace(/-fg$/, '')}, var(${CAT_COLOR[k]}))`;
      rect.append(svgEl("title", {}, t("cockpit.tipDay", {d: fmtDate(d), k: t("cat." + k), n})));
      svg.append(rect);
    }
    if (i % 2 === 0 || days.length < 10) svg.append(svgEl("text", {x: pad + i * bw + bw / 2, y: H + 14, "text-anchor": "middle"}, d.slice(8, 10) + "." + d.slice(5, 7) + "."));
  });
  svg.append(svgEl("text", {x: 0, y: 10}, String(max)));
  $("chart-tage").replaceChildren(svg);
  $("legend-tage").replaceChildren(...cats.map(catChip));

  // per hour
  const hrs = (c.pro_stunde || []).map((r) => ({s: num(r.stunde), n: num(r.anzahl), nf: num(r.notfaelle)}));
  const hmax = Math.max(1, ...hrs.map((r) => r.n));
  const sv2 = svgEl("svg", {viewBox: "0 0 340 150", role: "img", "aria-label": t("cockpit.perHour"), dir: "ltr"});
  const bw2 = 320 / 24;
  hrs.forEach((r) => {
    const hgt = (r.n / hmax) * 120;
    const rect = svgEl("rect", {x: 10 + r.s * bw2 + 1, y: 125 - hgt, width: bw2 - 2, height: hgt, rx: 2});
    rect.style.fill = "var(--primary)";
    rect.append(svgEl("title", {}, t("cockpit.tipHour", {h: r.s, h2: r.s + 1, n: r.n, nf: r.nf})));
    sv2.append(rect);
    if (r.nf) {
      const nf = svgEl("rect", {x: 10 + r.s * bw2 + 1, y: 125 - (r.nf / hmax) * 120, width: bw2 - 2, height: (r.nf / hmax) * 120});
      nf.style.fill = "var(--prio-notfall)"; sv2.append(nf);
    }
  });
  for (const s of [0, 6, 12, 18]) sv2.append(svgEl("text", {x: 10 + s * bw2, y: 142}, t("cockpit.hour", {h: s})));
  $("chart-stunden").replaceChildren(sv2);

  table($("table-zeit"), [t("cockpit.h.prio"), t("cockpit.h.median"), t("cockpit.h.mean"), "n"], (c.zeit_bis_erledigt || [])
    .slice().sort((a, b) => PRIOS.indexOf(a.prioritaet) - PRIOS.indexOf(b.prioritaet))
    .map((r) => [prioChip(r.prioritaet), `${Math.round(num(r.median_min))} min`, `${Math.round(num(r.mittel_min))} min`, String(num(r.n))]));
  const lat = c.latenz || [];
  table($("table-latenz"), [t("cockpit.h.model"), t("cockpit.h.channel"), "p50", "p95", "n"], lat.length ? lat.map((r) => [r.modell,
    t(r.kanal === "voicemail" ? "row.voicemail" : "row.mail"), ms(num(r.p50_ms)), ms(num(r.p95_ms)), String(num(r.n))])
    : [[t("cockpit.noReal"), "", "", "", ""]]);
  table($("table-laeufe"), [t("cockpit.h.run"), t("cockpit.h.rows")], (c.laeufe || []).map((r) => [r.name, String(num(r.zeilen))]));
  $("cockpit-sql").replaceChildren(...Object.entries(c.abfragen || {}).flatMap(([k, q]) => [h("h3", {text: k}), h("pre", {dir: "ltr", text: q})]));
}
function svgEl(tag, attrs = {}, text) {
  const el = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  if (text !== undefined) el.textContent = text;
  return el;
}
function table(el, head, rows) {
  el.replaceChildren(h("thead", {}, h("tr", {}, ...head.map((x) => h("th", {text: x})))),
    h("tbody", {}, ...rows.map((r) => h("tr", {}, ...r.map((v, i) => h("td", {class: i > 1 ? "num" : ""}, v))))));
}

// ------------------------------------------------------------------ ADD: record voicemail / add mail
const dlg = $("dlg-add");
$("btn-record").addEventListener("click", () => openAdd("voice"));
function openAdd(mode) {
  resetAdd(); setAddMode(mode);
  if (typeof dlg.showModal === "function") dlg.showModal(); else dlg.setAttribute("open", "");
}
function setAddMode(mode) {
  S.addMode = mode;
  document.querySelectorAll("[data-add]").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.add === mode)));
  $("add-voice").hidden = mode !== "voice"; $("add-mail").hidden = mode !== "mail";
  updateSend();
}
document.querySelectorAll("[data-add]").forEach((b) => b.addEventListener("click", () => setAddMode(b.dataset.add)));
function resetAdd() {
  stopRecording(true);
  S.recBlob = null; S.chunks = [];
  $("rec-time").textContent = "0:00"; $("rec-state").textContent = t("add.ready");
  $("rec-file").value = ""; $("add-error").textContent = ""; $("add-job").hidden = true;
  for (const id of ["mail-from", "mail-subject", "mail-text"]) $(id).value = "";
  updateSend();
}
function updateSend() {
  const ok = S.addMode === "voice" ? Boolean(S.recBlob || $("rec-file").files.length) : Boolean($("mail-text").value.trim());
  $("add-send").disabled = !ok || Boolean(S.recorder);
}
["rec-file", "mail-text"].forEach((id) => $(id).addEventListener("input", updateSend));
$("rec-file").addEventListener("change", () => {
  S.recBlob = null; $("rec-state").textContent = t($("rec-file").files.length ? "add.fileChosen" : "add.ready"); updateSend();
});
$("add-cancel").addEventListener("click", () => { stopRecording(true); dlg.close(); });
dlg.addEventListener("close", () => stopRecording(true));

$("rec-toggle").addEventListener("click", async () => {
  if (S.recorder) { stopRecording(false); return; }
  $("add-error").textContent = "";
  try {
    const stream = await navigator.mediaDevices.getUserMedia({audio: true});
    const rec = new MediaRecorder(stream);
    S.chunks = [];
    rec.ondataavailable = (e) => { if (e.data.size) S.chunks.push(e.data); };
    rec.onstop = () => {
      stream.getTracks().forEach((tr) => tr.stop());
      if (rec._discard) return;
      S.recBlob = new Blob(S.chunks, {type: rec.mimeType || "audio/webm"});
      $("rec-state").textContent = t("add.recReady", {kb: Math.round(S.recBlob.size / 1024)});
      $("rec-file").value = "";
      updateSend();
    };
    rec.start(250);
    S.recorder = rec; S.recStart = Date.now();
    $("rec-toggle").classList.add("is-recording"); $("rec-toggle").setAttribute("aria-label", t("add.stop"));
    $("rec-state").textContent = t("add.recording");
    S.recTimer = setInterval(() => {
      const s = Math.floor((Date.now() - S.recStart) / 1000);
      $("rec-time").textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
      if (s >= 300) stopRecording(false);
    }, 250);
    updateSend();
  } catch (e) {
    $("add-error").textContent = t("add.micErr", {e: e.message});
  }
});
function stopRecording(discard) {
  clearInterval(S.recTimer);
  if (S.recorder) { S.recorder._discard = discard; try { S.recorder.stop(); } catch (e) { /* already stopped */ } }
  S.recorder = null;
  $("rec-toggle").classList.remove("is-recording"); $("rec-toggle").setAttribute("aria-label", t("add.start"));
  updateSend();
}

$("add-send").addEventListener("click", async () => {
  $("add-error").textContent = "";
  $("add-send").disabled = true;
  try {
    let job;
    if (S.addMode === "voice") {
      const fd = new FormData();
      const file = $("rec-file").files[0];
      if (file) fd.append("datei", file, file.name);
      else fd.append("datei", S.recBlob, "aufnahme." + ((S.recBlob.type || "").includes("mp4") ? "m4a" : "webm"));
      const from = $("rec-from").value.trim();
      if (from) fd.append("absender", from);
      job = await api("/api/voicemail", {method: "POST", body: fd});
    } else {
      job = await api("/api/mail", {json: {kanal: "mail", absender: $("mail-from").value.trim() || "unbekannt@example.de",
        betreff: $("mail-subject").value.trim() || null, text: $("mail-text").value, eingang: new Date().toISOString().slice(0, 19)}});
    }
    await followJob(job);
  } catch (e) { $("add-error").textContent = e.message; updateSend(); }
});
async function followJob(job) {
  $("add-job").hidden = false;
  const t0 = Date.now();
  for (;;) {
    $("add-job-text").textContent = `${t("job." + job.status)} (${Math.round((Date.now() - t0) / 1000)} s)` +
      (job.transkript ? ` – „${job.transkript.slice(0, 80)}${job.transkript.length > 80 ? "…" : ""}“` : "");
    if (job.status === "fertig") break;
    if (job.status === "fehler") throw new Error(job.fehler || t("job.failed"));
    await new Promise((r) => setTimeout(r, 700));
    job = await api(`/api/job/${job.job_id}`);
  }
  dlg.close();
  toast(t("job.toast", {s: Math.round((Date.now() - t0) / 100) / 10}));
  setView("heute");
  await loadHeute();
  if (job.nachricht_id) openMessage(job.nachricht_id);
}

// ------------------------------------------------------------------ keyboard
document.addEventListener("keydown", (e) => {
  if ($("app").hidden || dlg.open) return;
  const typing = ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName);
  if (typing) { if (e.key === "Escape") document.activeElement.blur(); return; }
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const ids = S.view === "heute" ? S.listIds : [...document.querySelectorAll("#list-suche .ofl-row")].map((r) => Number(r.dataset.id));
  const i = ids.indexOf(S.selectedId);
  if (e.key === "j" || e.key === "ArrowDown") { if (ids.length) openMessage(ids[Math.min(ids.length - 1, i + 1)]); e.preventDefault(); }
  else if (e.key === "k" || e.key === "ArrowUp") { if (ids.length) openMessage(ids[Math.max(0, i - 1)]); e.preventDefault(); }
  else if (e.key === "e" && S.detail) setDone(S.detail.id, S.detail.status !== "erledigt");
  else if (e.key === "/") { setView("suche"); e.preventDefault(); }
  else if (e.key === "r") openAdd("voice");
  else if (e.key === "t" && S.detail) translateCurrent();
  else if (e.key === "1") setView("heute");
  else if (e.key === "2") setView("suche");
  else if (e.key === "3") setView("cockpit");
  else if (e.key === "b" && S.detail) { S.shown = S.shown === "base" ? "tuned" : "base"; renderFacts(); if (!S.results.base) runCompare(false); }
});

start();
