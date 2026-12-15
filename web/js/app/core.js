var fcOn = false; // true once `picked` exists (guard of runFileCheck)
const $ = (id) => document.getElementById(id);

// ---------- loading on what was just pressed ----------
// A request started right after a click / change / typing shows that it runs: the pressed
// button gets a spinner (and takes no more clicks until it ends) and a thin bar runs at the top
// of the page. Requests with nothing pressed just before (timers, the notices stream) and the polls in UI_BACKGROUND show nothing.
// Nothing shows for an answer faster than 150 ms, so quick ones do not flicker.
// data-no-loading on an element: pressing it never shows the loading.
const UI_TRIGGER_MS = 1500;
let uiTrigger = null,
  uiTriggerAt = 0,
  uiPending = 0;
function uiNoteTrigger(e) {
  const t = e.target;
  if (!t || !t.closest) return;
  const el =
    e.type === "click"
      ? t.closest('button, [role="button"], .tile, tr.click, input[type="checkbox"], input[type="radio"]')
      : t.closest("select, input, textarea");
  if (!el || el.closest("[data-no-loading]")) return;
  uiTrigger = el;
  uiTriggerAt = performance.now();
}
["click", "change", "input"].forEach((ev) => document.addEventListener(ev, uiNoteTrigger, true));
document.addEventListener(
  "keydown",
  (e) => e.key === "Enter" && uiNoteTrigger({ type: "change", target: e.target }),
  true,
);
function uiBusyStart() {
  if (!uiTrigger || performance.now() - uiTriggerAt > UI_TRIGGER_MS) return null;
  // a button inside a closed popup (the dialog's OK) cannot show it: only the top bar then
  const el = uiTrigger.isConnected && uiTrigger.getClientRects().length ? uiTrigger : null;
  uiPending++;
  if (el) el._uiBusy = (el._uiBusy || 0) + 1;
  const timer = setTimeout(() => {
    if (el && el._uiBusy) el.classList.add("ui-busy");
    if (uiPending) document.documentElement.classList.add("ui-loading");
  }, 150);
  let ended = false;
  return () => {
    if (ended) return;
    ended = true;
    clearTimeout(timer);
    if (el && !--el._uiBusy) el.classList.remove("ui-busy");
    if (!--uiPending) document.documentElement.classList.remove("ui-loading");
  };
}
// background requests: the notices stream and the polls of a run / job / bio ticket
const UI_BACKGROUND = /\/web\/(notices\/stream|run-progress|job\/|bio\/ticket\/|stars\/changes)/;
const uiFetch = window.fetch.bind(window);
window.fetch = (input, init) => {
  const url = typeof input === "string" ? input : (input && input.url) || "";
  const done = UI_BACKGROUND.test(url) ? null : uiBusyStart();
  const p = uiFetch(input, init);
  if (done) p.then(done, done);
  return p;
};

// foldable sections (.a-sec.fold): closed at each page load, a button in the head (or a click on the head) toggles
document.querySelectorAll(".a-sec.fold").forEach((sec) => {
  const head = sec.querySelector(":scope > .a-head");
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "secondary fold-btn";
  const paint = () => {
    const closed = sec.classList.contains("closed");
    btn.textContent = closed ? "Mở rộng ▾" : "Thu gọn ▴";
    btn.setAttribute("aria-expanded", String(!closed));
  };
  head.appendChild(btn);
  head.addEventListener("click", (e) => {
    if (e.target.closest("a, button:not(.fold-btn), input, select")) return;
    sec.classList.toggle("closed");
    paint();
  });
  paint();
});

// Số ngày / Số tháng / SĐT người khai: digits only (letters, spaces, dots, + are dropped as typed
// or pasted). Capture phase: runs before the summary listeners, so they read the cleaned value.
["days", "months", "payMobile"].forEach((id) =>
  $(id).addEventListener(
    "input",
    (e) => {
      const el = e.target,
        clean = el.value.replace(/\D/g, "");
      if (clean !== el.value) el.value = clean;
    },
    true,
  ),
);
// Values entered before (this browser), offered as choices in the field (<datalist>: typing
// "3" offers 30, 365 ...). SĐT người khai: the last 10 sent; Số ngày: the last 10 entered.
const RECENT = {
  phone: { key: "visa_web_phones", list: "payMobileRecent" },
  days: { key: "visa_web_days", list: "daysRecent" },
};
function recentValues(kind) {
  try {
    const a = JSON.parse(localStorage.getItem(RECENT[kind].key) || "[]");
    return Array.isArray(a) ? a.filter((x) => /^\d+$/.test(x)).slice(0, 10) : [];
  } catch (e) {
    return [];
  }
}
function fillRecent(kind) {
  const list = $(RECENT[kind].list);
  list.innerHTML = "";
  recentValues(kind).forEach((n) => {
    const o = document.createElement("option");
    o.value = n;
    list.appendChild(o);
  });
}
function rememberRecent(kind, value) {
  const n = String(value || "").replace(/\D/g, "");
  if (!n) return;
  const list = [n, ...recentValues(kind).filter((x) => x !== n)].slice(0, 10);
  try {
    localStorage.setItem(RECENT[kind].key, JSON.stringify(list));
  } catch (e) {}
  fillRecent(kind);
}
const rememberPhone = (value) => rememberRecent("phone", value);
fillRecent("phone");
fillRecent("days");
// Số ngày: kept once typed (on leaving the field) and when the form is sent
$("days").addEventListener("change", (e) => rememberRecent("days", e.target.value));
const ls = {
  get: (k) => {
    try {
      return localStorage.getItem(k) || "";
    } catch (e) {
      return "";
    }
  },
  set: (k, v) => {
    try {
      v ? localStorage.setItem(k, v) : localStorage.removeItem(k);
    } catch (e) {}
  },
};
let key = ls.get("visa_web_key");
let relationRequired = [];
let phoneRequired = [];
let STEPS = [];

// keepNotOk: return a 2xx answer with ok:false instead of throwing (e.g. /web/run: the
// /run result inside is shown as it is, with its own status code).
async function api(path, body, isForm, keepNotOk) {
  const opt = {
    method: body === undefined ? "GET" : "POST",
    headers: { "X-Api-Key": key },
  };
  if (body !== undefined) {
    if (isForm) opt.body = body;
    else {
      opt.headers["Content-Type"] = "application/json";
      opt.body = JSON.stringify(body);
    }
  }
  const res = await fetch(path, opt);
  let data = {};
  try {
    data = await res.json();
  } catch (e) {}
  const d = data.detail || data;
  if (res.status === 401 && path !== "/web/login") logout();
  if (!res.ok || (d.ok === false && !keepNotOk))
    throw new Error(d.error || d.message || `Lỗi ${res.status}`);
  return d;
}

function show(el, text, ok) {
  el.className = "msg " + (ok ? "ok" : "err");
  el.textContent = text;
}
function clear(el) {
  el.className = "";
  el.textContent = "";
}
function esc(s) {
  return String(s ?? "").replace(
    /[&<>"]/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c],
  );
}
function fill(sel, items) {
  sel.innerHTML = items
    .map(
      (x) =>
        `<option value="${esc(x.value ?? x)}">${esc(x.label ?? x)}</option>`,
    )
    .join("");
}
const mmss = (s) => {
  s = Math.max(0, s || 0);
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
};
const mb = (b) => (b / 1048576).toFixed(2) + " MB";
// Centered confirm dialog; resolves true (OK) / false (Huỷ, Esc, click outside).
// opts: {title, message, details: [[label, value]], okText, cancelText, tone: 'info'|'warn'|'danger', icon}
function ask(opts) {
  const o = {
    okText: "Đồng ý",
    cancelText: "Huỷ",
    tone: "info",
    ...opts,
  };
  const back = $("dlg"),
    box = $("dlgBox");
  box.className = "dlg " + o.tone;
  $("dlgIcon").textContent =
    o.icon || { info: "?", warn: "!", danger: "!" }[o.tone] || "?";
  $("dlgTitle").textContent = o.title || "";
  $("dlgBody").textContent = o.message || "";
  const rows = (o.details || []).filter(
    ([, v]) => v !== undefined && v !== null && v !== "",
  );
  $("dlgDetails").innerHTML = rows
    .map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`)
    .join("");
  $("dlgDetails").classList.toggle("hidden", !rows.length);
  $("dlgOk").textContent = o.okText;
  $("dlgCancel").textContent = o.cancelText;
  const before = document.activeElement;
  back.classList.remove("hidden");
  $("dlgOk").focus();
  return new Promise((resolve) => {
    const done = (v) => {
      back.classList.add("hidden");
      document.removeEventListener("keydown", onKey, true);
      $("dlgOk").onclick = $("dlgCancel").onclick = $("dlgX").onclick = back.onclick = null;
      try {
        before && before.focus();
      } catch (e) {}
      resolve(v);
    };
    const onKey = (e) => {
      if (e.key === "Escape") {
        e.preventDefault();
        done(false);
      } else if (
        e.key === "Enter" &&
        document.activeElement !== $("dlgCancel")
      ) {
        e.preventDefault();
        done(true);
      } else if (e.key === "Tab") {
        // keep the focus inside the dialog
        const f = [$("dlgCancel"), $("dlgOk")];
        const i = f.indexOf(document.activeElement);
        e.preventDefault();
        f[(i + (e.shiftKey ? f.length - 1 : 1)) % f.length].focus();
      }
    };
    document.addEventListener("keydown", onKey, true);
    $("dlgOk").onclick = () => done(true);
    $("dlgCancel").onclick = () => done(false);
    $("dlgX").onclick = () => done(false);
    back.onclick = (e) => {
      if (e.target === back) done(false);
    };
  });
}

let toastTimer = null;
function toast(text) {
  const el = $("toast");
  el.textContent = text;
  el.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), 5000);
}

function render(info) {
  $("login").classList.add("hidden");
  $("app").classList.remove("hidden");
  $("who").textContent = `${info.username} (${info.staff})`;
  fill($("house"), info.houses);
  fill($("rHouse"), [{ value: "", label: "Tự tìm" }, ...info.houses]);
  fill($("dHouse"), info.houses);
  fill($("tHouse"), info.houses);
  fill($("visa"), info.visa_codes);
  RELATIONS = info.relations || [];
  relationRequired = info.relation_required || [];
  phoneRequired = info.phone_required || [];
  STEPS = info.steps || [];
  onVisa();
  isAdmin = info.staff === "ADMIN";
  $("adminCard").classList.toggle("mine", !isAdmin);
  $("tabProfit").classList.toggle("hidden", !isAdmin);
  $("tabUsers").classList.toggle("hidden", !isAdmin);
  $("dHistBox").classList.toggle("hidden", !isAdmin);
  // logged in again after a logout on one of these tabs: their data was cleared
  if (["tabAdmin", "tabProfit", "tabUsers"].some((t) => $(t).classList.contains("on"))) $("tabStart").click();
  fill($("aVisa"), [{ value: "", label: "Tất cả" }, ...info.visa_codes]);
  adminInit();
  const last = ls.get("visa_web_job");
  if (last) watchJob(last);
  if ($("tabCommit").classList.contains("on")) commitLoad(); // logged in again on this tab
  checkAllTokens();
  bellStart();
  todoShow($("tabStart").classList.contains("on"));
  todoBadgeLoad();
}
