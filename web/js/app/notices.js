// ---------- bell: records in a notice status (Hồ sơ đợi sửa ...) ----------
// Red number = records not opened yet (each record once per status); opening clears it.
// No polling: the server pushes "changed" (/web/notices/stream) when a status changes
// (sync / update), then the list is loaded once.
let bellAbort = null,
  bellRetry = null,
  bellLastChange = 0,
  bellItems = [];
function bellBadge(n) {
  $("bellCount").textContent = n > 99 ? "99+" : String(n);
  $("bellCount").classList.toggle("hidden", !n);
}
async function bellLoad() {
  if (!key) return;
  try {
    const d = await api("/web/notices");
    bellItems = d.items || [];
    bellLastChange = d.last_change_id || 0;
    bellBadge(d.unread || 0);
    if (!$("bellPanel").classList.contains("hidden")) bellRender();
  } catch (e) {}
}
// 10 per page, newest first (the server sends them newest first)
const BELL_PAGE_SIZE = 10;
let bellPage = 0;
// filter by house: the houses of the notices themselves, the choice kept across reloads
function bellFillHouse() {
  const sel = $("bellHouse"),
    cur = sel.value || ls.get("visa_web_bell_house");
  const houses = [...new Set(bellItems.map((r) => r.house).filter(Boolean))].sort();
  sel.innerHTML =
    '<option value="">Tất cả nhà</option>' +
    houses.map((h) => `<option value="${esc(h)}">Nhà ${esc(h)}</option>`).join("");
  sel.value = houses.includes(cur) ? cur : "";
}
function bellRender() {
  const list = $("bellList");
  bellFillHouse();
  const house = $("bellHouse").value;
  const items = house ? bellItems.filter((r) => r.house === house) : bellItems;
  const pages = Math.max(1, Math.ceil(items.length / BELL_PAGE_SIZE));
  bellPage = Math.min(Math.max(bellPage, 0), pages - 1);
  $("bellPager").classList.toggle("hidden", pages < 2);
  $("bellPrev").disabled = bellPage === 0;
  $("bellNext").disabled = bellPage >= pages - 1;
  $("bellPageInfo").textContent = `Trang ${bellPage + 1}/${pages} · ${items.length} thông báo`;
  if (!items.length) {
    list.innerHTML = '<div class="bell-empty">Không có thông báo.</div>';
    return;
  }
  list.innerHTML = items
    .slice(bellPage * BELL_PAGE_SIZE, (bellPage + 1) * BELL_PAGE_SIZE)
    .map((r) => {
      const when = r.at ? new Date(r.at).toLocaleString("vi-VN") : "";
      const label = (v) => esc(STATUS_LABEL[v] || v || "—");
      const pill = (v) => `<span class="bell-tag st-${esc(v || "unknown")}">${label(v)}</span>`;
      // "status": record in a notice status (Hồ sơ đợi sửa); "change": its status changed (sync)
      const tag =
        r.kind === "change"
          ? `<span class="hint">Đổi trạng thái:</span> ${pill(r.before)} → ${pill(r.status)}`
          : pill(r.status);
      return `<div class="bell-item${r.is_new ? " new" : ""}">
              ${tag}${r.is_new ? " · <b>mới</b>" : ""}<br />
              <b>${esc(r.full_name)}</b> · ${esc(r.passport_number)}
              <small>${esc(r.visa_type)} · nhà ${esc(r.house)}${isAdmin ? " · " + esc(staffName(r.staff_code)) : ""}${r.application_code ? " · " + esc(r.application_code) : ""}${when ? " · " + esc(when) : ""}</small>
            </div>`;
    })
    .join("");
}
async function bellOpen() {
  const panel = $("bellPanel");
  if (!panel.classList.contains("hidden")) {
    panel.classList.add("hidden");
    return;
  }
  await bellLoad();
  bellPage = 0;
  bellRender();
  todoShow(false); // one panel at a time: they sit at the same place
  panel.classList.remove("hidden");
  const ids = bellItems.filter((r) => r.is_new && r.kind === "status").map((r) => r.id);
  const hasNewChange = bellItems.some((r) => r.is_new && r.kind === "change");
  bellBadge(0);
  if (ids.length || hasNewChange) {
    try {
      await api("/web/notices/seen", { ids, last_change_id: bellLastChange });
      // records that became "new" while the panel was opening still count
      const left = await api("/web/notices");
      bellBadge(left.unread || 0);
    } catch (e) {}
  }
}
async function bellListen() {
  if (!key) return;
  const ctrl = new AbortController();
  bellAbort = ctrl;
  try {
    const res = await fetch("/web/notices/stream", {
      headers: { "X-Api-Key": key },
      signal: ctrl.signal,
    });
    if (res.status === 401) return logout();
    if (!res.ok || !res.body) throw new Error(res.status);
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      const parts = buf.split("\n\n");
      buf = parts.pop();
      if (parts.some((p) => p.startsWith("data:"))) {
        bellLoad();
        starLoad(); // stars.js: popup of starred records whose status changed
      }
    }
  } catch (e) {}
  // connection lost (server restart, network): connect again, unless logged out
  if (bellAbort === ctrl && key) bellRetry = setTimeout(bellListen, 10000);
}
function bellStart() {
  $("bell").classList.remove("hidden");
  bellStop(true);
  bellListen(); // the stream sends "changed" once on connect -> first load
}
function bellStop(keepShown) {
  clearTimeout(bellRetry);
  if (bellAbort) bellAbort.abort();
  bellAbort = null;
  if (keepShown) return;
  starReset();
  bellItems = [];
  bellBadge(0);
  $("bellPanel").classList.add("hidden");
  $("bell").classList.add("hidden");
}
$("bellBtn").onclick = bellOpen;
$("bellPrev").onclick = () => {
  bellPage--;
  bellRender();
  $("bellPanel").scrollTop = 0;
};
$("bellNext").onclick = () => {
  bellPage++;
  bellRender();
  $("bellPanel").scrollTop = 0;
};
$("bellHouse").onchange = () => {
  ls.set("visa_web_bell_house", $("bellHouse").value);
  bellPage = 0;
  bellRender();
  $("bellPanel").scrollTop = 0;
};
$("bellClose").onclick = () => $("bellPanel").classList.add("hidden");
document.addEventListener("click", (e) => {
  if (!$("bell").contains(e.target)) $("bellPanel").classList.add("hidden");
});
