// ---------- Gắn sao: tab Quản trị, each user's own stars ----------
// ☆/★ in "Danh sách hồ sơ" stars a record for this user only. When a starred record's status
// changes, one popup lists every change not seen yet (Nhà, Hộ chiếu, from → to). No polling:
// the bell's stream (/web/notices/stream, notices.js) calls starLoad() on every status change.
// × / Đóng / Esc only hide the popup (⭐ top right opens it again); "Đã xem hết" clears it.
let starItems = [],
  starLastChange = 0,
  starPopped = 0; // newest change the popup opened by itself for: it opens again only for newer ones

function starBadge(n) {
  $("starCount").textContent = n > 99 ? "99+" : String(n);
  $("starCount").classList.toggle("hidden", !n);
}
function starRender() {
  const label = (v) => esc(STATUS_LABEL[v] || v || "—");
  const pill = (v) => `<span class="bell-tag st-${esc(v || "unknown")}">${label(v)}</span>`;
  $("starList").innerHTML = starItems.length
    ? "<tr><th>Nhà</th><th>Hộ chiếu</th><th>Trạng thái</th><th>Lúc</th></tr>" +
      starItems
        .map(
          (r) =>
            `<tr><td>${esc(r.house)}</td>` +
            `<td class="mono" title="${esc([r.full_name, r.visa_type, r.application_code].filter(Boolean).join(" · "))}">${esc(r.passport_number)}</td>` +
            `<td class="star-move">${pill(r.before)} → ${pill(r.status)}</td>` +
            `<td>${r.at ? esc(new Date(r.at).toLocaleString("vi-VN")) : ""}</td></tr>`,
        )
        .join("")
    : '<tr><td class="hint">Không có hồ sơ gắn sao nào mới đổi trạng thái.</td></tr>';
  $("starSeen").disabled = !starItems.length;
}
function starShow(on) {
  $("starDlg").classList.toggle("hidden", !on);
  $("starBtn").classList.toggle("on", on);
  if (on) {
    starRender();
    $("starClose").focus();
  }
}
async function starLoad() {
  if (!key) return;
  try {
    const d = await api("/web/stars/changes");
    starItems = d.items || [];
    starLastChange = d.last_change_id || 0;
  } catch (e) {
    return;
  }
  starBadge(starItems.length);
  if (starLastChange > starPopped) {
    starPopped = starLastChange;
    starShow(true); // new change(s): the one popup opens (or is redrawn) with all of them
  } else if (!$("starDlg").classList.contains("hidden")) starRender();
}
function starReset() {
  starItems = [];
  starLastChange = starPopped = 0;
  starBadge(0);
  starShow(false);
}

// ☆ / ★ in the records table (admin-sync.js draws the button with data-star = record id)
$("aRecords").addEventListener("click", async (e) => {
  const b = e.target.closest("button.star");
  if (!b) return;
  const on = !b.classList.contains("on");
  b.disabled = true;
  try {
    await api(`/web/stars/${encodeURIComponent(b.dataset.star)}`, { on });
    b.classList.toggle("on", on);
    b.textContent = on ? "★" : "☆";
    b.title = on ? "Bỏ gắn sao" : "Gắn sao: báo khi hồ sơ đổi trạng thái";
    b.setAttribute("aria-pressed", on);
    toast(on ? "Đã gắn sao: hồ sơ đổi trạng thái sẽ hiện thông báo" : "Đã bỏ gắn sao");
    if (!on && $("aStar").value) reloadRecords();
  } catch (err) {
    toast(err.message);
  } finally {
    b.disabled = false;
  }
});

$("starBtn").onclick = () => starShow($("starDlg").classList.contains("hidden"));
$("starX").onclick = $("starClose").onclick = () => starShow(false);
$("starDlg").addEventListener("click", (e) => {
  if (e.target === $("starDlg")) starShow(false);
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("starDlg").classList.contains("hidden") && $("dlg").classList.contains("hidden"))
    starShow(false);
});
$("starSeen").onclick = async () => {
  $("starSeen").disabled = true;
  try {
    await api("/web/stars/seen", { last_change_id: starLastChange });
    starShow(false);
    await starLoad(); // changes that came while the popup was open stay
  } catch (err) {
    toast(err.message);
    $("starSeen").disabled = false;
  }
};
$("aStar").addEventListener("change", () => {
  $("aStar").classList.toggle("set", !!$("aStar").value);
  aOffset = 0;
  reloadRecords();
});
