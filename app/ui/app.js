/* Offlinic UI. Plain JS, no dependencies, no network beyond the local API (relative URLs).
 * Security contract (docs/API.md): token only in memory, sent as X-Offlinic-Token; message data is
 * NEVER inserted with innerHTML – only textContent / createElement. Static icons are built with
 * createElementNS from the fixed path list below. */
"use strict";

// ------------------------------------------------------------------ constants
const PRIOS = ["notfall", "hoch", "mittel", "niedrig"];
const PRIO_LABEL = {notfall: "NOTFALL", hoch: "Hoch", mittel: "Mittel", niedrig: "Niedrig"};
const CAT_CLASS = {Termin: "termin", Rezept: "rezept", Befund: "befund", "Überweisung": "ueberweisung", Kasse: "kasse",
  KV: "kv", Praxisorga: "praxisorga", Pharma: "pharma", Spam: "spam", unklar: "unklar"};
const CAT_COLOR = {Termin: "--cat-termin-fg", Rezept: "--cat-rezept-fg", Befund: "--cat-befund-fg",
  "Überweisung": "--cat-ueberweisung-fg", Kasse: "--cat-kasse-fg", KV: "--cat-kv-fg", Praxisorga: "--cat-praxisorga-fg",
  Pharma: "--cat-pharma-fg", Spam: "--cat-spam-fg", unklar: "--text-subtle"};
const WOCHENTAG = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];
const ICONS = {
  alert: [["circle", {cx: 12, cy: 12, r: 9}], ["path", {d: "M12 7.5v5.5"}], ["path", {d: "M12 16.5h.01"}]],
  chat: [["path", {d: "M5 5h14a2 2 0 0 1 2 2v8.5a2 2 0 0 1-2 2h-7.5L7 21v-3.5H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z"}]],
  check: [["path", {d: "M5 12.5l4.5 4.5L19 7.5"}]],
  cockpit: [["path", {d: "M4 20h16"}], ["path", {d: "M7 16.5v-5"}], ["path", {d: "M12 16.5V7"}], ["path", {d: "M17 16.5v-3"}]],
  lock: [["rect", {x: 5, y: 10.5, width: 14, height: 10, rx: 2.5}], ["path", {d: "M8.5 10.5V8a3.5 3.5 0 0 1 7 0v2.5"}]],
  mail: [["rect", {x: 3, y: 5, width: 18, height: 14, rx: 2.5}], ["path", {d: "M4 7.5l8 5.5 8-5.5"}]],
  play: [["path", {d: "M8 5.8v12.4a.8.8 0 0 0 1.2.7l10-6.2a.8.8 0 0 0 0-1.4l-10-6.2A.8.8 0 0 0 8 5.8z"}]],
  search: [["circle", {cx: 11, cy: 11, r: 6.5}], ["path", {d: "M16 16l4.5 4.5"}]],
  voicemail: [["circle", {cx: 6.5, cy: 12, r: 3.5}], ["circle", {cx: 17.5, cy: 12, r: 3.5}], ["path", {d: "M6.5 15.5h11"}]],
};
const SVGNS = "http://www.w3.org/2000/svg";

// ------------------------------------------------------------------ state
const S = {
  token: null, status: null, view: "heute", heute: null, selectedId: null, detail: null,
  results: {base: null, tuned: null}, shown: "tuned", pollTimer: null, statusTimer: null,
  listIds: [], audioUrl: null, recorder: null, chunks: [], recStart: 0, recTimer: null,
  recBlob: null, addMode: "voice",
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
  const t = $("toast"); t.textContent = msg; t.hidden = false;
  clearTimeout(toast._t); toast._t = setTimeout(() => { t.hidden = true; }, ms);
}

// ------------------------------------------------------------------ formatting
function fmtWhen(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (isNaN(d)) return iso;
  const today = new Date();
  const hm = d.toLocaleTimeString("de-DE", {hour: "2-digit", minute: "2-digit"});
  if (d.toDateString() === today.toDateString()) return hm;
  return `${WOCHENTAG[d.getDay()]} ${d.getDate()}.${d.getMonth() + 1}., ${hm}`;
}
function fmtDate(iso) {
  if (!iso) return "";
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  const dt = new Date(y, m - 1, d);
  return `${WOCHENTAG[dt.getDay()]} ${d}.${m}.${y}`;
}
function isDue(iso) {
  if (!iso) return false;
  const t = new Date(); t.setHours(0, 0, 0, 0);
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d) <= new Date(t.getTime() + 86400000);
}
const prioOf = (m) => m.final_prioritaet || m.prioritaet || "mittel";
function prioChip(p) { return h("span", {class: `ofl-chip ofl-chip--${PRIOS.includes(p) ? p : "mittel"}`, text: PRIO_LABEL[p] || p}); }
function catChip(k) { return h("span", {class: `ofl-cat ofl-cat--${CAT_CLASS[k] || "unklar"}`, text: k || "unklar"}); }
const ms = (v) => (v === null || v === undefined ? "–" : v >= 1000 ? (v / 1000).toFixed(1) + " s" : Math.round(v) + " ms");

// ------------------------------------------------------------------ API
async function api(path, opts = {}) {
  const headers = {...(opts.headers || {})};
  if (S.token) headers["X-Offlinic-Token"] = S.token;
  if (opts.json) headers["Content-Type"] = "application/json";
  const r = await fetch(path, {method: opts.method || (opts.json || opts.body ? "POST" : "GET"), headers,
    body: opts.json ? JSON.stringify(opts.json) : opts.body});
  if (opts.raw) { if (r.status === 401) showPin(); if (!r.ok) throw new Error("HTTP " + r.status); return r; }
  let data = {};
  try { data = await r.json(); } catch (e) { /* non-JSON error page */ }
  if (r.status === 401 && !path.startsWith("/api/login") && !path.startsWith("/api/pin")) { showPin(); }
  if (!r.ok) throw new Error(data.fehler || `Fehler ${r.status}`);
  return data;
}

// ------------------------------------------------------------------ login + boot
async function start() {
  hydrateStatic();
  try {
    S.status = await api("/api/status");
  } catch (e) {
    $("booting").hidden = false; $("booting-text").textContent = "Server nicht erreichbar: " + e.message; return;
  }
  showPin();
}
function showPin() {
  S.token = null;
  stopPolling();
  $("app").hidden = true; $("booting").hidden = true; $("pin").hidden = false;
  const first = S.status && S.status.pin_gesetzt === false;
  $("pin-title").textContent = first ? "PIN festlegen" : "PIN eingeben";
  $("pin-hint").textContent = first ? "Erster Start: Legen Sie eine Praxis-PIN mit 4–8 Ziffern fest." : "Bitte geben Sie die Praxis-PIN ein.";
  $("pin-submit").textContent = first ? "PIN speichern" : "Anmelden";
  $("pin-input").value = ""; $("pin-error").textContent = "";
  setTimeout(() => $("pin-input").focus(), 50);
}
$("pin-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const pin = $("pin-input").value.trim();
  const first = S.status && S.status.pin_gesetzt === false;
  try {
    const r = await api(first ? "/api/pin" : "/api/login", {json: {pin}});
    S.token = r.token;
    S.status.pin_gesetzt = true;
    $("pin").hidden = true;
    await waitReady();
  } catch (e) {
    $("pin-error").textContent = e.message; $("pin-input").select();
  }
});
async function waitReady() {
  $("booting").hidden = false;
  for (;;) {
    try { S.status = await api("/api/status"); } catch (e) { $("booting-text").textContent = e.message; }
    if (S.status && S.status.modelle && S.status.modelle.bereit) break;
    $("booting-text").textContent = "Modelle werden geladen … (lokal, ohne Internet)";
    await new Promise((r) => setTimeout(r, 1000));
  }
  $("booting").hidden = true; $("app").hidden = false;
  const mod = S.status.modelle || {};
  $("badge-mock").hidden = !mod.mock_aktiv;
  $("badge-basis").hidden = !(mod.tuned && mod.tuned.ist_basismodell);
  setView(S.view);
  startPolling();
}
$("btn-logout").addEventListener("click", async () => { try { await api("/api/logout", {method: "POST"}); } catch (e) {} showPin(); });
$("btn-theme").addEventListener("click", () => {
  const order = ["light", "dark", "contrast"];
  const cur = window.offlinicTheme.get();
  const next = order[(order.indexOf(cur) + 1) % order.length];
  window.offlinicTheme.set(next);
  toast({light: "Hell (Sprechstunde)", dark: "Dunkel (Nachtdienst)", contrast: "Hoher Kontrast"}[next]);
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

// ------------------------------------------------------------------ HEUTE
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
  $("heute-datum").textContent = d.datum ? fmtDate(d.datum) : "Heute";
  const z = d.zaehler || {};
  $("count-offen").textContent = z.offen ? String(z.offen) : "";
  $("counters").replaceChildren(
    ...PRIOS.map((p) => h("div", {class: "counter" + (p === "notfall" && z.notfall ? " counter--notfall" : ""), title: PRIO_LABEL[p]},
      h("b", {text: String(z[p] ?? 0)}), h("span", {text: PRIO_LABEL[p]}))),
    h("div", {class: "counter"}, h("b", {text: String(z.erledigt_heute ?? 0)}), h("span", {text: "erledigt"})));

  const showDone = $("show-done").checked;
  const msgs = (d.nachrichten || []).filter((m) => showDone || m.status !== "erledigt");
  const notf = msgs.filter((m) => prioOf(m) === "notfall" && m.status !== "erledigt");
  // At most 3 banners so the list stays visible; the rows themselves are red too.
  const more = notf.length - 3;
  $("banners").replaceChildren(...notf.slice(0, 3).map(banner),
    more > 0 ? h("p", {class: "more-notfall", text: more === 1 ? "+ 1 weiterer Notfall in der Liste unten" : `+ ${more} weitere Notfälle in der Liste unten`}) : null);
  $("hint112").hidden = notf.length === 0;
  $("queue-info").textContent = d.warteschlange ? `⏳ ${d.warteschlange} Nachricht(en) werden gerade transkribiert/sortiert …` : "";
  S.listIds = msgs.map((m) => m.id);
  $("list-heute").replaceChildren(...msgs.map((m) => row(m)));
  $("empty-heute").hidden = msgs.length > 0;
  if (S.selectedId === null && msgs.length) openMessage(msgs[0].id);
}
function banner(m) {
  const who = m.absender || "Unbekannt";
  const el = h("div", {class: "ofl-banner", role: "alert", tabindex: "0", onclick: () => openMessage(m.id),
      onkeydown: (e) => { if (e.key === "Enter") openMessage(m.id); }},
    icon("alert"),
    h("span", {}, h("span", {class: "ofl-banner__title", text: `NOTFALL – Rückruf sofort: ${who}`}),
      h("span", {class: "ofl-banner__text", text: [m.grund, m.zusammenfassung].filter(Boolean).join(" · ")})),
    h("button", {class: "ofl-btn ofl-btn--sm", text: "Öffnen", onclick: (e) => { e.stopPropagation(); openMessage(m.id); }}));
  return el;
}
function row(m, snippet) {
  const p = prioOf(m);
  const done = m.status === "erledigt";
  const cb = h("input", {type: "checkbox", "aria-label": "erledigt", onclick: (e) => e.stopPropagation(),
    onchange: (e) => setDone(m.id, e.target.checked)});
  cb.checked = done;
  const meta = h("div", {class: "ofl-row__meta"}, prioChip(p), catChip(m.kategorie),
    m.aktion ? h("span", {class: "ofl-row__action", text: "→ " + m.aktion}) : null,
    m.frist ? h("span", {class: "frist" + (isDue(m.frist) ? " frist--due" : ""), text: "Frist " + fmtDate(m.frist)}) : null);
  const main = h("div", {class: "ofl-row__main"},
    h("div", {class: "ofl-row__top"}, h("span", {class: "ofl-row__from", text: m.absender || "Unbekannt"}),
      h("span", {class: "ofl-row__time", text: fmtWhen(m.eingang)})),
    m.betreff ? h("span", {class: "ofl-row__subject", text: m.betreff}) : null,
    h("span", {class: "ofl-row__summary", text: m.zusammenfassung || "(keine Zusammenfassung)"}),
    snippet ? snippetEl(snippet) : null,
    m.grund ? h("span", {class: "grund", text: m.grund}) : null,
    meta);
  const el = h("div", {class: `ofl-row${p === "notfall" ? " ofl-row--notfall" : ""}${done ? " is-done" : ""}${m.id === S.selectedId ? " is-selected" : ""}`,
      role: "listitem", tabindex: "0", "data-id": m.id, onclick: () => openMessage(m.id),
      onkeydown: (e) => { if (e.key === "Enter") openMessage(m.id); }},
    h("span", {class: "ofl-row__channel", title: m.kanal === "voicemail" ? "Sprachnachricht" : "E-Mail"},
      icon(m.kanal === "voicemail" ? "voicemail" : "mail")),
    main,
    h("div", {class: "ofl-row__side"}, h("label", {class: "ofl-check", onclick: (e) => e.stopPropagation()}, cb)));
  return el;
}
function snippetEl(s) {
  // "… Rezept für «Ramipril» 5 mg …" -> text nodes + <mark>, never innerHTML.
  const out = h("span", {class: "snippet"});
  String(s).split(/(«[^»]*»)/).forEach((part) => {
    if (part.startsWith("«") && part.endsWith("»")) out.append(h("mark", {text: part.slice(1, -1)}));
    else if (part) out.append(document.createTextNode(part));
  });
  return out;
}
$("show-done").addEventListener("change", renderHeute);

async function setDone(id, done) {
  try {
    await api(`/api/nachricht/${id}/${done ? "erledigt" : "offen"}`, {method: "POST"});
    toast(done ? "Als erledigt markiert" : "Wieder offen");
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
    renderDetail();
    runCompare(false);
  } catch (e) { toast(e.message); }
}
function renderDetail() {
  const m = S.detail; if (!m) return;
  $("detail-empty").hidden = true; $("detail-body").hidden = false;
  $("d-channel").replaceChildren(icon(m.kanal === "voicemail" ? "voicemail" : "mail", 22));
  $("d-from").textContent = m.absender || "Unbekannt";
  $("d-when").textContent = `${m.kanal === "voicemail" ? "Sprachnachricht" : "E-Mail"} · ${fmtWhen(m.eingang)}` +
    (m.transkript_ms ? ` · transkribiert in ${ms(m.transkript_ms)}` : "");
  $("d-done").checked = m.status === "erledigt";
  const hoch = m.sicherheitsnetz && m.sicherheitsnetz.hochgestuft;
  $("d-grund").textContent = [hoch ? "Vom Sicherheitsnetz hochgestuft – das Modell allein hat es nicht erkannt." : null, m.grund].filter(Boolean).join(" · ");
  renderFacts();
  // text / transcript
  $("d-text-label").textContent = m.kanal === "voicemail" ? "Transkript (Whisper, lokal)" : "E-Mail";
  $("d-subject").textContent = m.betreff || "";
  $("d-text").textContent = m.text || "(leer)";
  // audio
  if (S.audioUrl) { URL.revokeObjectURL(S.audioUrl); S.audioUrl = null; }
  $("d-audio").hidden = true; $("d-audio").removeAttribute("src");
  $("d-audio-block").hidden = !(m.kanal === "voicemail" && m.audio_url);
  $("d-play").hidden = false;
  $("d-audio-info").textContent = m.audio_dauer_s ? `${Math.round(m.audio_dauer_s)} s` : "";
  // chat
  $("d-chat-log").replaceChildren();
  $("d-chat-suggest").replaceChildren(...["Was genau möchte die Person?", "Welche Medikamente werden genannt?",
    "Formuliere eine kurze Rückruf-Notiz."].map((q) => h("button", {type: "button", class: "suggest", text: q, onclick: () => askChat(q)})));
  renderCompare();
}
function renderFacts() {
  const m = S.detail;
  const r = S.results[S.shown] || {};
  const raw = r.prioritaet || "mittel";
  const final = S.shown === "tuned" ? (r.final_prioritaet || raw) : raw;
  const facts = $("d-facts");
  facts.replaceChildren(
    h("dt", {text: "Priorität"}), h("dd", {}, prioChip(final),
      S.shown === "tuned" && final !== raw ? h("span", {class: "ofl-caption muted", text: `(Modell: ${PRIO_LABEL[raw] || raw}, Sicherheitsnetz hat hochgestuft)`}) : null),
    h("dt", {text: "Kategorie"}), h("dd", {}, catChip(r.kategorie)),
    h("dt", {text: "Aktion"}), h("dd", {text: r.aktion || "–"}),
    h("dt", {text: "Frist"}), h("dd", {text: r.frist ? fmtDate(r.frist) : "–"}));
  facts.classList.remove("is-flash"); void facts.offsetWidth; facts.classList.add("is-flash");
  // The red box follows the model currently shown, so the toggle visibly flips Mittel <-> NOTFALL.
  $("d-notfall").hidden = final !== "notfall";
  $("d-summary").textContent = r.zusammenfassung || (S.results[S.shown] ? "(keine Zusammenfassung)" : "Wird berechnet …");
  document.querySelectorAll(".model-switch .ofl-seg button").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.model === S.shown)));
  const tunedIsBase = Boolean(S.status && S.status.modelle && S.status.modelle.tuned && S.status.modelle.tuned.ist_basismodell);
  const label = S.shown === "tuned" ? (tunedIsBase ? "noch Basisgewichte (Feinabstimmung nicht installiert)" : "feinabgestimmt mit distil labs") : "Qwen3 ohne Feinabstimmung";
  $("d-model-info").textContent = r.latenz_ms ? `${label} · ${ms(r.latenz_ms)}` : label;
  if (m && S.shown === "base" && !S.results.base) $("d-model-info").textContent = "Basismodell rechnet …";
}
document.querySelectorAll(".model-switch .ofl-seg button").forEach((b) => b.addEventListener("click", () => {
  S.shown = b.dataset.model; renderFacts();
  if (S.shown === "base" && !S.results.base) runCompare(false);
}));

async function runCompare(both) {
  const m = S.detail; if (!m) return;
  const id = m.id;
  const which = both ? ["base", "tuned"] : (S.results.base ? [] : ["base"]);
  if (!which.length) return renderCompare();
  $("d-compare").disabled = true;
  $("d-compare-note").textContent = "Modelle rechnen lokal …";
  try {
    // sequential: both models share one Metal device; parallel requests would only queue
    for (const model of which) {
      const r = await api(`/api/classify?model=${model}`, {json: {id}});
      if (!S.detail || S.detail.id !== id) return;
      S.results[model] = r;
      renderCompare(); renderFacts();
    }
    $("d-compare-note").textContent = "";
  } catch (e) {
    $("d-compare-note").textContent = "Vergleich fehlgeschlagen: " + e.message;
  } finally { $("d-compare").disabled = false; }
}
$("d-compare").addEventListener("click", () => runCompare(true));

function renderCompare() {
  const b = S.results.base, t = S.results.tuned;
  const rows = [["Priorität", "prioritaet"], ["Kategorie", "kategorie"], ["Aktion", "aktion"], ["Frist", "frist"],
    ["Zusammenfassung", "zusammenfassung"], ["Ausgabe", "parse_status"], ["Rechenzeit", "latenz_ms"]];
  const cell = (r, key, side) => {
    if (!r) return h("td", {class: "muted", text: side === "base" ? "rechnet …" : "–"});
    let v = r[key];
    let node;
    if (key === "prioritaet") node = prioChip(v || "mittel");
    else if (key === "kategorie") node = catChip(v);
    else if (key === "latenz_ms") node = ms(v);
    else if (key === "frist") node = v ? fmtDate(v) : "–";
    else if (key === "parse_status") node = {valid: "gültiges JSON", repaired: "repariert", fallback: "unbrauchbar"}[v] || v || "–";
    else node = v || "–";
    const differs = b && t && ["prioritaet", "kategorie", "frist"].includes(key) && (b[key] || null) !== (t[key] || null);
    return h("td", {class: differs ? (side === "base" ? "diff-base" : "diff-tuned") : ""}, node);
  };
  $("d-compare-table").replaceChildren(
    h("thead", {}, h("tr", {}, h("th", {text: ""}), h("th", {text: "Basismodell"}), h("th", {text: "Unser Modell"}))),
    h("tbody", {}, ...rows.map(([label, key]) => h("tr", {}, h("td", {text: label}), cell(b, key, "base"), cell(t, key, "tuned")))));
  const net = t && t.sicherheitsnetz;
  const notes = [];
  if (b && t && (b.prioritaet !== t.prioritaet || b.kategorie !== t.kategorie)) notes.push("Rot/Grün markiert: hier unterscheiden sich die Modelle.");
  if (net && net.treffer && net.treffer.length) notes.push(`Sicherheitsnetz (Regeln, immer aktiv): ${net.treffer.join(", ")}${net.hochgestuft ? " → auf NOTFALL hochgestuft" : ""}.`);
  if (notes.length) $("d-compare-note").textContent = notes.join(" ");
  const raw = $("d-raw");
  raw.hidden = !(b && b.roh) && !(t && t.roh);
  $("d-raw-base").textContent = b && b.roh ? "Basismodell:\n" + b.roh : "";
  $("d-raw-tuned").textContent = t && t.roh ? "Unser Modell:\n" + t.roh : "";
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
  } catch (e) { toast("Audio nicht verfügbar: " + e.message); }
});

// chat
$("d-chat-form").addEventListener("submit", (e) => { e.preventDefault(); const q = $("d-chat-input").value.trim(); if (q) askChat(q); });
async function askChat(q) {
  const m = S.detail; if (!m) return;
  $("d-chat-input").value = "";
  const log = $("d-chat-log");
  log.append(h("div", {class: "bubble bubble--q", text: q}));
  const wait = h("div", {class: "bubble bubble--a muted", text: "… denkt lokal nach"});
  log.append(wait);
  try {
    const r = await api("/api/chat", {json: {id: m.id, frage: q.slice(0, 500)}});
    wait.replaceWith(h("div", {class: "bubble bubble--a"}, r.antwort || "(keine Antwort)",
      h("small", {text: `${r.modell || "lokales Modell"} · ${ms(r.latenz_ms)} · offline`})));
  } catch (e) { wait.textContent = "Fehler: " + e.message; }
}

// ------------------------------------------------------------------ SUCHE
let searchTimer = null;
$("search-input").addEventListener("input", () => { clearTimeout(searchTimer); searchTimer = setTimeout(doSearch, 250); });
$("search-form").addEventListener("submit", (e) => { e.preventDefault(); doSearch(); });
async function doSearch() {
  const q = $("search-input").value.trim();
  if (!q) { $("list-suche").replaceChildren(); $("search-info").textContent = "Volltextsuche über alle Nachrichten (lokal, SQLite FTS5)."; return; }
  try {
    const t0 = performance.now();
    const r = await api(`/api/suche?q=${encodeURIComponent(q)}&limit=50`);
    const n = (r.treffer || []).length;
    $("search-info").textContent = `${n} Treffer in ${Math.round(performance.now() - t0)} ms – lokal durchsucht.`;
    $("list-suche").replaceChildren(...(r.treffer || []).map((m) => row(m, m.ausschnitt)));
  } catch (e) { $("search-info").textContent = e.message; }
}

// ------------------------------------------------------------------ COCKPIT
async function loadCockpit() {
  try {
    const c = await api("/api/cockpit");
    renderCockpit(c);
  } catch (e) { toast(e.message); }
}
function renderCockpit(c) {
  const num = (v) => Number(v || 0);
  const kan = Object.fromEntries((c.kanaele || []).map((k) => [k.kanal, num(k.anzahl)]));
  const total = Object.values(kan).reduce((a, b) => a + b, 0);
  const metric = (label, value, sub) => h("div", {class: "metric"}, h("p", {class: "ofl-overline muted", text: label}),
    h("p", {class: "ofl-metric", text: value}), sub ? h("p", {class: "ofl-caption muted", text: sub}) : null);
  $("cockpit-metrics").replaceChildren(
    metric("Notfälle heute", String(num(c.notfaelle_heute))),
    metric("Nachrichten (14 Tage)", String(total), `${kan.mail || 0} E-Mails · ${kan.voicemail || 0} Sprachnachrichten`),
    metric("Ø Zeit bis erledigt", c.mittlere_zeit_bis_erledigt_min ? `${Math.round(num(c.mittlere_zeit_bis_erledigt_min))} min` : "–"),
    metric("Daten in der Cloud", "0", "alles lokal (chDB, SQLite)"));
  $("cockpit-quelle").textContent = c.quelle || "";

  // stacked bars per day and category
  const rows = (c.pro_tag_kategorie || []).map((r) => ({tag: r.tag, k: r.kategorie, n: num(r.anzahl)}));
  const days = [...new Set(rows.map((r) => r.tag))].sort();
  const cats = Object.keys(CAT_CLASS).filter((k) => rows.some((r) => r.k === k));
  const perDay = days.map((d) => rows.filter((r) => r.tag === d).reduce((a, r) => a + r.n, 0));
  const max = Math.max(1, ...perDay);
  const W = 1200, H = 200, pad = 24, bw = days.length ? (W - pad) / days.length : 0;
  const svg = svgEl("svg", {viewBox: `0 0 ${W} ${H + 20}`, role: "img", "aria-label": "Nachrichten pro Tag nach Kategorie"});
  days.forEach((d, i) => {
    let y = H;
    for (const k of cats) {
      const n = rows.filter((r) => r.tag === d && r.k === k).reduce((a, r) => a + r.n, 0);
      if (!n) continue;
      const hgt = (n / max) * (H - 10);
      y -= hgt;
      const rect = svgEl("rect", {x: pad + i * bw + 2, y, width: Math.max(1, bw - 4), height: hgt, rx: 2});
      rect.style.fill = `var(${CAT_COLOR[k]})`;
      rect.append(svgEl("title", {}, `${fmtDate(d)} – ${k}: ${n}`));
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
  const sv2 = svgEl("svg", {viewBox: "0 0 340 150", role: "img", "aria-label": "Eingang nach Uhrzeit"});
  const bw2 = 320 / 24;
  hrs.forEach((r) => {
    const hgt = (r.n / hmax) * 120;
    const rect = svgEl("rect", {x: 10 + r.s * bw2 + 1, y: 125 - hgt, width: bw2 - 2, height: hgt, rx: 2});
    rect.style.fill = "var(--primary)";
    rect.append(svgEl("title", {}, `${r.s}–${r.s + 1} Uhr: ${r.n} Nachrichten, ${r.nf} Notfälle`));
    sv2.append(rect);
    if (r.nf) { const nf = svgEl("rect", {x: 10 + r.s * bw2 + 1, y: 125 - (r.nf / hmax) * 120, width: bw2 - 2, height: (r.nf / hmax) * 120}); nf.style.fill = "var(--prio-notfall)"; sv2.append(nf); }
  });
  for (const s of [0, 6, 12, 18]) sv2.append(svgEl("text", {x: 10 + s * bw2, y: 142}, `${s} Uhr`));
  $("chart-stunden").replaceChildren(sv2);

  table($("table-zeit"), ["Priorität", "Median", "Mittel", "n"], (c.zeit_bis_erledigt || [])
    .sort((a, b) => PRIOS.indexOf(a.prioritaet) - PRIOS.indexOf(b.prioritaet))
    .map((r) => [prioChip(r.prioritaet), `${Math.round(num(r.median_min))} min`, `${Math.round(num(r.mittel_min))} min`, String(num(r.n))]));
  const lat = c.latenz || [];
  table($("table-latenz"), ["Modell", "Kanal", "p50", "p95", "n"], lat.length ? lat.map((r) => [r.modell, r.kanal === "voicemail" ? "Sprachnachricht" : "E-Mail",
    ms(num(r.p50_ms)), ms(num(r.p95_ms)), String(num(r.n))]) : [["Noch keine echten Klassifizierungen", "", "", "", ""]]);
  table($("table-laeufe"), ["Lauf", "Zeilen"], (c.laeufe || []).map((r) => [r.name, String(num(r.zeilen))]));
  const sql = c.abfragen || {};
  $("cockpit-sql").replaceChildren(...Object.entries(sql).flatMap(([k, q]) => [h("h3", {text: k}), h("pre", {text: q})]));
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
  $("rec-time").textContent = "0:00"; $("rec-state").textContent = "Bereit";
  $("rec-file").value = ""; $("add-error").textContent = ""; $("add-job").hidden = true;
  for (const id of ["mail-from", "mail-subject", "mail-text"]) $(id).value = "";
  updateSend();
}
function updateSend() {
  const ok = S.addMode === "voice" ? Boolean(S.recBlob || $("rec-file").files.length) : Boolean($("mail-text").value.trim());
  $("add-send").disabled = !ok || Boolean(S.recorder);
}
["rec-file", "mail-text"].forEach((id) => $(id).addEventListener("input", updateSend));
$("rec-file").addEventListener("change", () => { S.recBlob = null; $("rec-state").textContent = $("rec-file").files.length ? "Datei gewählt" : "Bereit"; updateSend(); });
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
      stream.getTracks().forEach((t) => t.stop());
      if (rec._discard) return;
      S.recBlob = new Blob(S.chunks, {type: rec.mimeType || "audio/webm"});
      $("rec-state").textContent = `Aufnahme bereit (${Math.round(S.recBlob.size / 1024)} KB)`;
      $("rec-file").value = "";
      updateSend();
    };
    rec.start(250);
    S.recorder = rec; S.recStart = Date.now();
    $("rec-toggle").classList.add("is-recording"); $("rec-toggle").setAttribute("aria-label", "Aufnahme beenden");
    $("rec-state").textContent = "Aufnahme läuft … zum Beenden erneut klicken";
    S.recTimer = setInterval(() => {
      const s = Math.floor((Date.now() - S.recStart) / 1000);
      $("rec-time").textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
      if (s >= 300) stopRecording(false);
    }, 250);
    updateSend();
  } catch (e) {
    $("add-error").textContent = "Mikrofon nicht verfügbar: " + e.message + " – alternativ eine Audiodatei wählen.";
  }
});
function stopRecording(discard) {
  clearInterval(S.recTimer);
  if (S.recorder) { S.recorder._discard = discard; try { S.recorder.stop(); } catch (e) {} }
  S.recorder = null;
  $("rec-toggle").classList.remove("is-recording"); $("rec-toggle").setAttribute("aria-label", "Aufnahme starten");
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
  const label = {wartend: "In der Warteschlange …", transkribiert: "Transkribiert – wird sortiert …", fertig: "Fertig", fehler: "Fehler"};
  const t0 = Date.now();
  for (;;) {
    $("add-job-text").textContent = `${label[job.status] || job.status} (${Math.round((Date.now() - t0) / 1000)} s)` +
      (job.transkript ? ` – „${job.transkript.slice(0, 80)}${job.transkript.length > 80 ? "…" : ""}“` : "");
    if (job.status === "fertig") break;
    if (job.status === "fehler") throw new Error(job.fehler || "Verarbeitung fehlgeschlagen");
    await new Promise((r) => setTimeout(r, 700));
    job = await api(`/api/job/${job.job_id}`);
  }
  dlg.close();
  toast(`Einsortiert in ${Math.round((Date.now() - t0) / 100) / 10} s – lokal, offline`);
  setView("heute");
  await loadHeute();
  if (job.nachricht_id) openMessage(job.nachricht_id);
}

// ------------------------------------------------------------------ keyboard
document.addEventListener("keydown", (e) => {
  if ($("app").hidden || dlg.open) return;
  const typing = ["INPUT", "TEXTAREA"].includes(document.activeElement.tagName);
  if (typing) { if (e.key === "Escape") document.activeElement.blur(); return; }
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const ids = S.view === "heute" ? S.listIds : [...document.querySelectorAll("#list-suche .ofl-row")].map((r) => Number(r.dataset.id));
  const i = ids.indexOf(S.selectedId);
  if (e.key === "j" || e.key === "ArrowDown") { if (ids.length) openMessage(ids[Math.min(ids.length - 1, i + 1)]); e.preventDefault(); }
  else if (e.key === "k" || e.key === "ArrowUp") { if (ids.length) openMessage(ids[Math.max(0, i - 1)]); e.preventDefault(); }
  else if (e.key === "e" && S.detail) setDone(S.detail.id, S.detail.status !== "erledigt");
  else if (e.key === "/") { setView("suche"); e.preventDefault(); }
  else if (e.key === "r") openAdd("voice");
  else if (e.key === "1") setView("heute");
  else if (e.key === "2") setView("suche");
  else if (e.key === "3") setView("cockpit");
  else if (e.key === "b" && S.detail) { S.shown = S.shown === "base" ? "tuned" : "base"; renderFacts(); if (!S.results.base) runCompare(false); }
});

start();
