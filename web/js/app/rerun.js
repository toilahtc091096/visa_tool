// ---------- rerun ----------
let rerunFound = null; // {house, prefix} from the last successful Kiểm tra
async function rerun(confirmIt) {
  const body =
    confirmIt && rerunFound
      ? {
          house: rerunFound.house,
          source_prefix: rerunFound.prefix,
          passport_number: $("rPassport").value,
          confirm: true,
        }
      : {
          house: $("rHouse").value,
          source_prefix: $("rPrefix").value,
          passport_number: $("rPassport").value,
          confirm: confirmIt,
        };
  const btn = confirmIt ? $("doBtn") : $("checkBtn");
  btn.disabled = true;
  const fmt = (s) => (s ? `${s.files} file, ${mb(s.bytes)}` : "không có");
  try {
    const r = await api("/web/rerun", body);
    rerunFound = confirmIt ? null : { house: r.house, prefix: r.prefix };
    show(
      $("rerunMsg"),
      (confirmIt
        ? "ĐÃ THỰC HIỆN. Giờ có thể khởi chạy lại hồ sơ.\n"
        : "Kiểm tra (chưa thay đổi gì):\n") +
        `Nhà: ${r.house} · Thư mục: ${r.prefix}\n` +
        `Khôi phục từ: ${r.archive || "(thư mục gốc vẫn còn)"} → ${fmt(r.restore)}\n` +
        `Xoá kết quả lần trước: ${r.delete_output?.prefix} → ${fmt(r.delete_output)}`,
      true,
    );
    $("doBtn").disabled = confirmIt;
    if (confirmIt) {
      $("prefix").value = r.prefix.replace(/\/$/, "");
      $("house").value = r.house;
    }
  } catch (e) {
    show($("rerunMsg"), e.message, false);
    $("doBtn").disabled = true;
  }
  if (!confirmIt) btn.disabled = false;
}
$("checkBtn").onclick = () => rerun(false);
$("doBtn").onclick = () => rerun(true);
["rHouse", "rPrefix", "rPassport"].forEach((id) =>
  $(id).addEventListener("input", () => {
    $("doBtn").disabled = true;
    rerunFound = null;
  }),
);
$("rHouse").addEventListener("change", () => {
  $("doBtn").disabled = true;
  rerunFound = null;
});
$("rPassport").addEventListener("keydown", (e) => {
  if (e.key === "Enter") $("checkBtn").click();
});
