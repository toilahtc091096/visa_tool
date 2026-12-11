// ---------- Xoá thư mục R2 (any user): Kiểm tra -> Xoá; ADMIN also sees the delete history ----------
// "Xoá thư mục" is enabled only after a Kiểm tra that found files, for exactly what was checked;
// the server checks again (the house instance refuses a missing / empty folder).
let r2DelFound = null, // {house, prefix, passport_number, files, bytes} of the last good Kiểm tra
  r2DelTimer = null,
  r2DelSeq = 0;

function r2DelForm() {
  return {
    house: $("dHouse").value,
    source_prefix: $("dPrefix").value,
    passport_number: $("dPassport").value,
  };
}
function r2DelChanged() {
  r2DelFound = null;
  $("dDo").disabled = true;
}
async function r2DelCheck() {
  const b = $("dCheck");
  b.disabled = true;
  r2DelChanged();
  try {
    const r = await api("/web/r2-delete/check", r2DelForm());
    r2DelFound = r;
    show(
      $("dMsg"),
      `Có thư mục (chưa xoá gì):\nNhà: ${r.house} · Thư mục: ${r.prefix}\n${r.files} file, ${mb(r.bytes)}\n` +
        `Số hộ chiếu ghi lịch sử: ${r.passport_number || "(không có)"}`,
      true,
    );
    $("dDo").disabled = false;
  } catch (e) {
    show($("dMsg"), e.message, false);
  }
  b.disabled = false;
}
async function r2DelDo() {
  const f = r2DelFound;
  if (!f) return;
  const ok = await ask({
    tone: "danger",
    title: "Xoá hẳn thư mục này?",
    message: "Xoá xong không khôi phục được.",
    details: [
      ["Nhà", f.house],
      ["Thư mục", f.prefix],
      ["Số file", `${f.files} file, ${mb(f.bytes)}`],
      ["Số hộ chiếu", f.passport_number || "(không có)"],
    ],
    okText: "Xoá",
  });
  if (!ok || f !== r2DelFound) return;
  $("dDo").disabled = true;
  try {
    const r = await api("/web/r2-delete", {
      house: f.house,
      source_prefix: f.prefix,
      passport_number: f.passport_number,
    });
    r2DelFound = null;
    show($("dMsg"), `ĐÃ XOÁ: nhà ${r.house} · ${r.prefix} · ${r.files} file, ${mb(r.bytes)}`, true);
    toast("Đã xoá thư mục");
    if (isAdmin) r2DelHistory();
  } catch (e) {
    show($("dMsg"), e.message, false);
    $("dDo").disabled = !r2DelFound;
  }
}
async function r2DelHistory() {
  const my = ++r2DelSeq;
  try {
    const d = await api("/web/admin/r2-deletes?" + new URLSearchParams({ q: $("dHistQ").value.trim() }));
    if (my !== r2DelSeq) return;
    $("dHist").innerHTML =
      "<tr><th>Lúc</th><th>Số hộ chiếu</th><th>Nhà</th><th>Thư mục</th><th>Người xoá</th><th>Số file</th></tr>" +
      (d.items.length
        ? d.items
            .map(
              (r) =>
                `<tr><td>${r.deleted_at ? esc(new Date(r.deleted_at).toLocaleString("vi-VN")) : ""}</td>` +
                `<td class="mono">${esc(r.passport_number || "—")}</td><td>${esc(r.house)}</td>` +
                `<td class="mono">${esc(r.prefix)}</td>` +
                `<td>${esc(r.username)}${r.staff_code ? ` <span class="hint">(${esc(r.staff_code)})</span>` : ""}</td>` +
                `<td>${esc(r.files)} · ${esc(mb(r.bytes))}</td></tr>`,
            )
            .join("")
        : '<tr><td colspan="6" class="hint">Chưa có lần xoá nào</td></tr>');
  } catch (e) {
    if (my === r2DelSeq) show($("dMsg"), e.message, false);
  }
}
function r2DelReset() {
  clearTimeout(r2DelTimer);
  r2DelSeq++;
  r2DelChanged();
  ["dPrefix", "dPassport", "dHistQ"].forEach((id) => ($(id).value = ""));
  $("dHist").innerHTML = "";
  clear($("dMsg"));
}

$("dCheck").onclick = r2DelCheck;
$("dDo").onclick = r2DelDo;
["dPrefix", "dPassport"].forEach((id) => {
  $(id).addEventListener("input", r2DelChanged);
  $(id).addEventListener("keydown", (e) => {
    if (e.key === "Enter") $("dCheck").click();
  });
});
$("dHouse").addEventListener("change", r2DelChanged);
$("dHistQ").addEventListener("input", () => {
  clearTimeout(r2DelTimer);
  r2DelTimer = setTimeout(r2DelHistory, 350);
});
