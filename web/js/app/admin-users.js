// ---------- tab "Người dùng" (ADMIN): add an account, change its code / password, lock, new key ----------
// One form for both: empty = add; "Sửa" on a row fills it (name locked, password optional).
let usersList = [],
  uEditing = "",
  uSeq = 0;
const myName = () => ($("who").textContent || "").split(" (")[0];
function usersReset() {
  uSeq++;
  usersList = [];
  $("uTable").innerHTML = "";
  $("uCount").textContent = "";
  $("uStaffList").innerHTML = "";
  uEdit("");
  clear($("uMsg"));
}
function uEdit(name) {
  uEditing = name;
  const u = usersList.find((x) => x.username === name);
  $("uName").value = u ? u.username : "";
  $("uName").readOnly = !!u;
  $("uStaff").value = u ? u.staff_code : "";
  $("uPass").value = $("uPass2").value = "";
  $("uPass").placeholder = u ? "để trống = giữ mật khẩu cũ" : "ít nhất 6 ký tự";
  $("uFormTitle").textContent = u ? `Sửa người dùng: ${u.username}` : "Thêm người dùng";
  $("uSave").textContent = u ? "Lưu thay đổi" : "Thêm người dùng";
  $("uCancel").classList.toggle("hidden", !u);
  document.querySelectorAll("#uTable tr[data-u]").forEach((tr) => tr.classList.toggle("editing", tr.dataset.u === name));
  if (u) $("uStaff").focus();
}
function usersRender() {
  const me = myName();
  const when = (iso) => (iso ? new Date(iso).toLocaleString("vi-VN") : "");
  const head =
    "<thead><tr><th>Tên đăng nhập</th><th>Mã nhân viên</th><th>Trạng thái</th><th data-desc>Tạo lúc</th><th data-desc>Sửa lúc</th><th data-nosort></th></tr></thead>";
  const body = usersList
    .map(
      (u) => `<tr data-u="${esc(u.username)}" class="${u.active ? "" : "off"}${u.username === uEditing ? " editing" : ""}">
              <td class="name">${esc(u.username)}${u.username === me ? ' <span class="hint">(bạn)</span>' : ""}</td>
              <td class="mono">${esc(u.staff_code)}</td>
              <td><span class="badge ${u.active ? "done" : "error"}">${u.active ? "Đang dùng" : "Đã khoá"}</span></td>
              <td data-v="${esc(u.created_at)}">${esc(when(u.created_at))}</td>
              <td data-v="${esc(u.updated_at)}">${esc(when(u.updated_at))}</td>
              <td class="acts">
                <button type="button" class="secondary mini" data-act="edit">Sửa</button>
                ${u.username === me ? "" : `<button type="button" class="secondary mini" data-act="${u.active ? "lock" : "unlock"}">${u.active ? "Khoá" : "Mở khoá"}</button>`}
                <button type="button" class="secondary mini" data-act="key" title="Đăng xuất người này khỏi mọi máy">Cấp key mới</button>
              </td></tr>`,
    )
    .join("");
  $("uTable").innerHTML = head + `<tbody>${body || '<tr><td colspan="6" class="hint">Chưa có tài khoản</td></tr>'}</tbody>`;
  sortTable("uTable");
  const active = usersList.filter((u) => u.active).length;
  $("uCount").textContent = `${usersList.length} tài khoản · ${active} đang dùng`;
  $("uStaffList").innerHTML = [...new Set(["ADMIN", ...usersList.map((u) => u.staff_code)])]
    .map((c) => `<option value="${esc(c)}"></option>`)
    .join("");
}
async function usersLoad() {
  const my = ++uSeq;
  try {
    const d = await api("/web/admin/users");
    if (my !== uSeq) return; // logged out meanwhile
    usersList = d.items || [];
    usersRender();
  } catch (e) {
    if (my === uSeq) show($("uMsg"), e.message, false);
  }
}
async function usersSave() {
  const name = $("uName").value.trim().toLowerCase();
  const staff = $("uStaff").value.trim().toUpperCase();
  const pass = $("uPass").value;
  clear($("uMsg"));
  if (!name || !staff) return show($("uMsg"), "Nhập tên đăng nhập và mã nhân viên", false);
  if ((!uEditing || pass) && pass.length < 6) return show($("uMsg"), "Mật khẩu phải từ 6 ký tự", false);
  if (pass !== $("uPass2").value) return show($("uMsg"), "Hai lần nhập mật khẩu không giống nhau", false);
  const old = usersList.find((u) => u.username === uEditing);
  if (old && staff === old.staff_code && !pass) return show($("uMsg"), "Chưa có gì thay đổi", false);
  $("uSave").disabled = true;
  try {
    let r;
    if (uEditing) {
      const body = { staff_code: staff };
      if (pass) body.password = pass;
      r = await api(`/web/admin/users/${encodeURIComponent(uEditing)}`, body);
    } else {
      r = await api("/web/admin/users", { username: name, staff_code: staff, password: pass });
    }
    if (r.self_logged_out) return logout();
    toast(uEditing ? `Đã lưu ${name}${pass ? " (đã đăng xuất khỏi các máy)" : ""}` : `Đã thêm ${name} (${staff})`);
    uEdit("");
    await usersLoad();
  } catch (e) {
    show($("uMsg"), e.message, false);
  } finally {
    $("uSave").disabled = false;
  }
}
$("uSave").onclick = usersSave;
$("uForm").addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    e.preventDefault();
    usersSave();
  }
});
$("uCancel").onclick = () => {
  uEdit("");
  clear($("uMsg"));
};
$("uTable").addEventListener("click", async (e) => {
  const b = e.target.closest("button[data-act]");
  if (!b) return;
  const name = b.closest("tr").dataset.u;
  const act = b.dataset.act;
  clear($("uMsg"));
  if (act === "edit") return uEdit(name);
  const asks = {
    lock: { title: `Khoá tài khoản ${name}?`, message: "Người này bị đăng xuất và không đăng nhập được nữa cho tới khi mở khoá.", okText: "Khoá", tone: "danger" },
    unlock: { title: `Mở khoá ${name}?`, message: "Người này đăng nhập lại được bằng mật khẩu cũ.", okText: "Mở khoá" },
    key: { title: `Cấp key mới cho ${name}?`, message: "Người này bị đăng xuất khỏi mọi máy và phải đăng nhập lại.", okText: "Cấp key mới", tone: "warn" },
  };
  if (!(await ask(asks[act]))) return;
  b.disabled = true;
  try {
    const body = act === "key" ? { reset_key: true } : { active: act === "unlock" };
    const r = await api(`/web/admin/users/${encodeURIComponent(name)}`, body);
    if (r.self_logged_out) return logout();
    toast({ lock: `Đã khoá ${name}`, unlock: `Đã mở khoá ${name}`, key: `Đã cấp key mới cho ${name}` }[act]);
    await usersLoad();
  } catch (err) {
    show($("uMsg"), err.message, false);
    b.disabled = false;
  }
});
