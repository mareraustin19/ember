// The question box: the window you were in, your question, and the answer as it
// arrives. Rust owns the picture, talks to Claude and sizes the window.
"use strict";

const { invoke } = window.__TAURI__.core;
const { listen } = window.__TAURI__.event;
const appWindow = window.__TAURI__.window.getCurrentWindow();

const $ = (id) => document.getElementById(id);
const panelEl = $("panel");
const textEl = $("text");
const sendEl = $("send");
const micEl = $("mic");
const logEl = $("log");
const footEl = $("foot");
const noteEl = $("note");
const copyEl = $("copy");
const handEls = { ziz: $("ziz"), claude: $("claude") };
const HANDOFF = { ziz: handoffToZiz, claude: handoffToClaude }; // format.js

const MAX_TEXT_PX = 88; // 4 lines, then it scrolls
const DICTATE_DELAY_MS = 120; // lets a window that just opened take the keyboard first

const turns = []; // finished ones, {q, a}
let live = null; // the turn being answered, {q, a, el}
let sending = false;
let shotKind = "none";

function close() {
  appWindow.close().catch(() => {});
}

function note(text) {
  noteEl.textContent = text || "";
  if (text) footEl.hidden = false;
}

function changed() {
  textEl.style.height = "auto";
  textEl.style.height = `${Math.min(textEl.scrollHeight, MAX_TEXT_PX)}px`;
  textEl.style.overflowY = textEl.scrollHeight > MAX_TEXT_PX ? "auto" : "hidden";
  const busy = !!live;
  sendEl.classList.toggle("stop", busy);
  sendEl.title = busy ? "Stop" : "Ask";
  sendEl.setAttribute("aria-label", sendEl.title);
  sendEl.disabled = !busy && (sending || !textEl.value.trim());
  copyEl.hidden = !turns.length;
  copyEl.disabled = busy;
  // You can hand something over without asking about it first.
  const something = turns.length > 0 || !!textEl.value.trim();
  for (const el of Object.values(handEls)) {
    el.hidden = !something;
    el.disabled = busy;
  }
  footEl.hidden = !(something || busy || noteEl.textContent || !logEl.hidden);
}

// ---- The window you were in ---------------------------------------------------

async function loadShot() {
  const s = await invoke("ask_shot").catch(() => ({ kind: "none" }));
  shotKind = s.kind;
  $("shot").hidden = s.kind === "none";
  $("thumb").hidden = s.kind !== "ready";
  $("shot-allow").hidden = s.kind !== "denied";
  if (s.kind === "ready") $("thumb").src = s.thumb;
  $("shot-label").textContent =
    s.kind === "ready"
      ? `Looking at ${s.app || "this window"}`
      : s.kind === "denied"
        ? "Ember can't see your windows yet"
        : "Looking...";
}

// ---- Asking ---------------------------------------------------------------------

function addTurn(q) {
  const el = document.createElement("section");
  const qEl = Object.assign(document.createElement("div"), { className: "q", textContent: q });
  const aEl = Object.assign(document.createElement("div"), { className: "a waiting", textContent: "Thinking" });
  el.append(qEl, aEl);
  logEl.append(el);
  logEl.hidden = footEl.hidden = false;
  live = { q, a: "", el: aEl };
  logEl.setAttribute("aria-busy", "true"); // screen readers wait for the whole answer
  qEl.scrollIntoView({ block: "start" });
}

/** Follows the end of the answer, unless you scrolled up to read. */
function keepUp(draw) {
  const atEnd = logEl.scrollHeight - logEl.scrollTop - logEl.clientHeight < 24;
  draw();
  if (atEnd) logEl.scrollTop = logEl.scrollHeight;
}

async function send() {
  if (live) return stop();
  const q = textEl.value.trim();
  if (sending || !q) return textEl.focus();
  sending = true;
  note("");
  // Cleared at once, so what you type while it is sent is kept.
  textEl.value = "";
  addTurn(q);
  changed();
  // The box may be faster than the picture: wait for it a moment.
  for (let i = 0; shotKind === "pending" && i < 30; i++) await new Promise((r) => setTimeout(r, 100));
  const wanted = shotKind !== "none";
  try {
    const seen = await invoke("ask_send", { text: q });
    if (wanted && !seen) note("Asked without a picture of your window");
    loadShot();
  } catch (e) {
    finish("error", String(e));
    // Nothing was sent: the question comes back, unless you typed a new one.
    if (!textEl.value) textEl.value = q;
  }
  sending = false;
  changed();
  textEl.focus();
}

function onEvent({ kind, text }) {
  if (!live) return;
  if (kind === "text") {
    live.a += text;
    live.el.classList.remove("waiting");
    keepUp(() => render(live.el, live.a));
  } else if (kind === "step") {
    // What came before a tool was not the answer yet.
    live.a = "";
    live.el.classList.add("waiting");
    live.el.textContent = text;
  } else finish(kind, text);
}

function finish(kind, text) {
  if (!live) return;
  const t = live;
  live = null;
  logEl.removeAttribute("aria-busy");
  t.el.classList.remove("waiting");
  t.el.classList.toggle("error", kind === "error");
  keepUp(() => render(t.el, text));
  if (kind === "done") turns.push({ q: t.q, a: text });
  changed();
}

async function stop() {
  finish("stopped", live.a || "Stopped.");
  // No new question until Claude has stopped, or that one would be stopped too.
  sending = true;
  changed();
  await invoke("ask_stop").catch(() => {});
  sending = false;
  changed();
  // Claude forgot the conversation, so the next question starts a new one.
  note("Stopped. The next question starts fresh.");
  textEl.focus();
}

async function dictate() {
  textEl.focus();
  await new Promise((r) => setTimeout(r, DICTATE_DELAY_MS));
  await invoke("start_dictation").catch(() => {});
}

/** Options from Rust: `dictate` starts dictation, `above` keeps the bottom edge in place. */
function open(options) {
  document.body.classList.toggle("above", !!options.above);
  loadShot();
  textEl.focus();
  if (options.dictate) dictate();
}

panelEl.addEventListener("submit", (e) => {
  e.preventDefault();
  send();
});
textEl.addEventListener("input", changed);
document.addEventListener("keydown", (e) => {
  if (e.isComposing || e.keyCode === 229) return; // an input method is busy with this key
  if (e.key === "Escape") close();
  if (e.key === "Enter" && !e.shiftKey && e.target === textEl) {
    e.preventDefault();
    if (e.metaKey || e.ctrlKey) handOff("ziz");
    else if (!live) send();
  }
});

// These keep the text field focused, so dictation types into it.
for (const b of [micEl, $("shot-drop")]) b.addEventListener("mousedown", (e) => e.preventDefault());
micEl.addEventListener("click", dictate);
$("close").addEventListener("click", close);
$("shot-drop").addEventListener("click", async () => {
  await invoke("ask_drop_shot").catch(() => {});
  loadShot();
});
$("shot-allow").addEventListener("click", () => {
  invoke("ask_allow_shots").catch(() => {});
  $("shot-label").textContent = "Turn on Ember in the list, then reopen Ember";
});
copyEl.addEventListener("click", async () => {
  try {
    await invoke("ask_copy", { text: turns[turns.length - 1].a });
    note("Copied");
  } catch (e) {
    note(String(e));
  }
});
async function handOff(to) {
  const text = HANDOFF[to](textEl.value.trim(), turns);
  if (live || !text) return;
  try {
    await invoke("ask_hand_off", { to, text });
    close();
  } catch (e) {
    note(String(e));
  }
}

for (const [to, el] of Object.entries(handEls)) el.addEventListener("click", () => handOff(to));

// Clicked somewhere else before asking anything: go away. An answer stays.
window.addEventListener("blur", () => {
  setTimeout(() => {
    if (!document.hasFocus() && !textEl.value.trim() && logEl.hidden && shotKind !== "denied") close();
  }, 150);
});

// The window is as tall as the box: Rust keeps the edge next to the pet in place.
let fitted = 0;
new ResizeObserver(() => {
  const h = Math.ceil(panelEl.getBoundingClientRect().height);
  if (h === fitted) return;
  fitted = h;
  invoke("ask_fit", { height: h }).catch(() => {});
}).observe(panelEl);

async function init() {
  changed();
  await listen("ask-event", (e) => onEvent(e.payload));
  await listen("ask-shot", loadShot);
  await listen("ask-open", (e) => open(e.payload || {}));
  open(window.__EMBER_ASK__ || {});
}

init();
