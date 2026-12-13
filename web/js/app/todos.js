// ---------- Nhắc việc: button left of the bell, panel on the right ----------
// Shown on the start tab; another tab hides it (the button opens it there too).
// Ticked = struck through today, the server deletes it from tomorrow on; not ticked = stays.
// ADMIN: "Xem / giao cho" = "" (own list), "*" (every user; adding pushes to all) or a username.
// Red number on 📝 = own reminders not done yet (pushed ones included).
let todoItems = [];
const todoWho = () => (isAdmin ? $("todoWho").value : "");
function todoShow(on) {
  $("todoPanel").classList.toggle("hidden", !on);
  $("todoBtn").classList.toggle("on", on);
  if (on) {
    $("bellPanel").classList.add("hidden"); // one panel at a time: they sit at the same place
    todoLoad();
  }
}
function todoFillWho(users) {
  const sel = $("todoWho"),
    cur = sel.value;
  sel.innerHTML =
    '<option value="">Của tôi</option><option value="*">Tất cả user</option>' +
    users.map((u) => `<option value="${esc(u)}">${esc(u)}</option>`).join("");
  sel.value = [...sel.options].some((o) => o.value === cur) ? cur : "";
}
async function todoLoad() {
  if (!key) return;
  const who = todoWho();
  try {
    const d = await api("/web/todos" + (who ? "?user=" + encodeURIComponent(who) : ""));
    todoItems = d.items || [];
    if (d.users) todoFillWho(d.users);
  } catch (e) {
    return toast(e.message);
  }
  $("todoWhoBox").classList.toggle("hidden", !isAdmin);
  $("todoInput").placeholder =
    who === "*" ? "Giao cho tất cả user… (Enter)" : who ? `Giao cho ${who}… (Enter)` : "Thêm việc cần nhớ… (Enter)";
  if (!who) todoBadge(todoItems.filter((t) => !t.done).length);
  todoRender();
}
async function todoBadgeLoad() {
  // the badge counts the own list, whatever list an ADMIN is looking at
  if (!key) return;
  try {
    todoBadge(((await api("/web/todos")).items || []).filter((t) => !t.done).length);
  } catch (e) {}
}
function todoBadge(n) {
  $("todoCount").textContent = n > 99 ? "99+" : String(n);
  $("todoCount").classList.toggle("hidden", !n);
}
function todoRender() {
  const list = $("todoList");
  if (!todoItems.length) {
    list.innerHTML = '<div class="bell-empty">Chưa có việc nào.</div>';
    return;
  }
  const all = todoWho() === "*";
  list.innerHTML = todoItems
    .map((t) => {
      const day = t.created_at ? new Date(t.created_at).toLocaleDateString("vi-VN") : "";
      const by = t.created_by ? ` · <b>${esc(t.created_by)} giao</b>` : "";
      const owner = all ? `<span class="todo-owner">${esc(t.username)}</span> ` : "";
      return `<div class="todo-item${t.done ? " done" : ""}" data-id="${t.id}">
              <input type="checkbox"${t.done ? " checked" : ""} title="${t.done ? "Bỏ tích" : "Xong (mai tự xoá)"}" />
              <div class="todo-text">${owner}<span class="todo-body">${esc(t.text)}</span>
                <small>Ghi ngày ${esc(day)}${by}${t.done ? " · xong, mai tự xoá" : ""}</small></div>
              <button class="todo-del" type="button" title="Xoá">×</button>
            </div>`;
    })
    .join("");
}
async function todoAdd() {
  const input = $("todoInput");
  const text = input.value.trim();
  if (!text) return input.focus();
  const to = todoWho();
  if (to === "*" && !(await ask({ title: "Giao cho tất cả user?", message: text, okText: "Giao" }))) return;
  $("todoAdd").disabled = true;
  try {
    const r = await api("/web/todos", { text, to });
    input.value = "";
    if (to) toast(to === "*" ? `Đã giao cho ${r.added} user` : `Đã giao cho ${to}`);
    await todoLoad();
  } catch (e) {
    toast(e.message);
  }
  $("todoAdd").disabled = false;
  input.focus();
}
$("todoList").addEventListener("click", async (e) => {
  const row = e.target.closest(".todo-item");
  if (!row) return;
  const id = row.dataset.id;
  try {
    if (e.target.matches('input[type="checkbox"]')) {
      row.classList.toggle("done", e.target.checked);
      await api(`/web/todos/${id}/done`, { done: e.target.checked });
    } else if (e.target.closest(".todo-del")) {
      await api(`/web/todos/${id}/delete`, {});
    } else return;
  } catch (err) {
    toast(err.message);
  }
  await todoLoad();
  if (todoWho()) todoBadgeLoad();
});
$("todoWho").addEventListener("change", todoLoad);
// reminders pushed by an ADMIN while the page is open: seen when the user comes back to the tab
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible" && key) todoBadgeLoad();
});
$("todoBtn").onclick = () => todoShow($("todoPanel").classList.contains("hidden"));
$("todoClose").onclick = () => todoShow(false);
$("todoAdd").onclick = todoAdd;
$("todoInput").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.isComposing) todoAdd();
});
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape" || $("todoPanel").classList.contains("hidden")) return;
  // a popup on top (dialogs, image viewer, folder detail, request image) takes Esc first
  const popupOpen =
    [...document.querySelectorAll(".dlg-backdrop")].some((d) => !d.classList.contains("hidden")) ||
    !$("imgView").classList.contains("hidden") ||
    !$("fcDetail").classList.contains("hidden") ||
    $("reqDock").classList.contains("open");
  if (!popupOpen || $("todoPanel").contains(document.activeElement)) todoShow(false);
});

function logout() {
  bellStop();
  todoShow(false);
  todoItems = [];
  todoBadge(0);
  $("todoWho").value = "";
  stopTokenPoll();
  $("tokenCard").classList.add("hidden");
  key = "";
  ls.set("visa_web_key", "");
  adminReset();
  r2DelReset();
  commitReset();
  stopWatch();
  clearReqView();
  $("app").classList.add("hidden");
  $("login").classList.remove("hidden");
}
