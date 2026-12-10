// ---------- form ----------
const DAYS_HINT = {
  L: "15 hoặc 30",
  M: "15/30/90, trống = 90",
  F: "15/30/90, trống = 15",
  X1: "> 180",
  X2: "1–180",
  Q1: "tuỳ chọn",
  Q2: "tuỳ chọn",
  S2: "tuỳ chọn",
};
function onVisa() {
  const v = $("visa").value;
  const needRel = relationRequired.includes(v) || v === "S2";
  $("daysHint").textContent = DAYS_HINT[v] || "";
  $("relationBox").style.display = needRel ? "" : "none";
  if (!needRel) pickRelation(null);
  // Every visa: the applicant's phone (optional) -> curl "phone". Q/S: required, also payMobile, plus the inviter's phone.
  const visit = phoneRequired.includes(v);
  $("inviterPhoneBox").style.display = visit ? "" : "none";
  $("payMobileLabel").textContent = visit
    ? "SĐT người được mời"
    : "SĐT người khai";
  $("payMobileHint").textContent = visit
    ? "bên Việt, bắt buộc"
    : "không bắt buộc";
}
$("visa").addEventListener("change", onVisa);

// ---------- start form summary: "Nhà HAI — Bạn đang làm hồ sơ du lịch (L) 15 ngày, …" ----------
const VISA_PURPOSE = {
  L: "du lịch",
  M: "thương mại",
  F: "giao lưu / thăm",
  Q1: "thăm thân dài hạn",
  Q2: "thăm thân ngắn hạn",
  S2: "thăm thân (người làm việc ở Trung)",
  X1: "du học dài hạn",
  X2: "du học ngắn hạn",
};
const DAYS_DEFAULT = { M: 90, F: 15 };
const ENTRIES_TEXT = { S: "1 lần", D: "2 lần", M: "nhiều lần" };
function renderStartSummary() {
  const box = $("startSum");
  if (!box) return;
  const v = $("visa").value;
  if (!v) {
    box.classList.add("hidden");
    return;
  }
  const val = (id) => $(id).value.trim();
  const house = $("house").value;
  let line = `Bạn đang làm hồ sơ <b>${esc(VISA_PURPOSE[v] || "visa")} (${esc(v)})</b>`;
  const days = val("days");
  if (days) line += ` <b>${esc(days)} ngày</b>`;
  else if (DAYS_DEFAULT[v]) line += ` ${DAYS_DEFAULT[v]} ngày (mặc định)`;
  if (val("months")) line += `, visa <b>${esc(val("months"))} tháng</b>`;
  if ($("entries").value) line += `, nhập cảnh <b>${ENTRIES_TEXT[$("entries").value]}</b>`;
  line += ".";
  const more = [];
  const visit = phoneRequired.includes(v);
  if (val("payMobile"))
    more.push(`${visit ? "SĐT người được mời" : "SĐT người khai"}: <b>${esc(val("payMobile"))}</b>`);
  if (visit && val("inviterPhone")) more.push(`SĐT người mời: <b>${esc(val("inviterPhone"))}</b>`);
  if ($("relationBox").style.display !== "none" && relationValue) {
    const r = RELATIONS.find((x) => x.value === relationValue);
    more.push(`Quan hệ: <b>${esc(r ? relText(r) : relationValue)}</b>`);
  }
  if (val("prefix")) more.push(`Thư mục: <b>${esc(val("prefix"))}</b>`);
  box.innerHTML =
    `${house ? `<span class="ss-who">Nhà ${esc(house)}</span> — ` : ""}${line}` +
    (more.length ? `<br />${more.join(" · ")}` : "");
  box.classList.remove("hidden");
}
// same summary for the Gửi popup: one plain sentence + one row per filled field
function startSummaryLine() {
  const t = ($("startSum").innerText || "").split("\n")[0].trim();
  return t || `Nhà ${$("house").value} — visa ${$("visa").value}.`;
}
function startSummaryRows() {
  const v = $("visa").value;
  const val = (id) => $(id).value.trim();
  const visit = phoneRequired.includes(v);
  const r = relationValue ? RELATIONS.find((x) => x.value === relationValue) : null;
  return [
    ["Nhà", $("house").value],
    ["Loại visa", `${v} — ${VISA_PURPOSE[v] || ""}`],
    ["Số ngày", val("days") || (DAYS_DEFAULT[v] ? `${DAYS_DEFAULT[v]} (mặc định)` : "")],
    ["Số tháng", val("months")],
    ["Nhập cảnh", ENTRIES_TEXT[$("entries").value] || ""],
    [visit ? "SĐT người được mời" : "SĐT người khai", val("payMobile")],
    ["SĐT người mời", visit ? val("inviterPhone") : ""],
    ["Quan hệ", relationValue ? (r ? relText(r) : relationValue) : ""],
    ["Thư mục R2", val("prefix")],
    [
      "File tải lên",
      !picked.length
        ? ""
        : uploadedTo === `${$("house").value}|${val("prefix")}`
          ? `${picked.length} file (đã tải lên rồi, không tải lại)`
          : `${picked.length} file`,
    ],
    ["Ảnh yêu cầu", reqBlob ? "có" : ""],
  ];
}
$("startCard").addEventListener("input", renderStartSummary);
$("startCard").addEventListener("change", renderStartSummary);

function renderGuide() {
  const v = $("visa").value;
  const g = guideFill($("guideBody"), v, $("house").value);
  $("guideTitle").textContent = g ? g.title : `Visa ${v} — chuẩn bị file`;
  $("guideAll").classList.toggle("hidden", !g);
  $("guideAll").textContent = "Mở hết";
  $("guidePage").href = guidePageUrl(v, $("house").value);
}
let exCur = null; // { key, name, what } of the open popup
async function openExamples(btn) {
  exCur = {
    key: btn.dataset.ex,
    name: btn.dataset.name,
    what: btn.dataset.what,
  };
  $("exTitle").textContent = `Ảnh ví dụ — ${exCur.name}.jpg`;
  $("exBody").innerHTML =
    `<p class="hint">${esc(exCur.what)}</p><p class="hint">Đang tải ảnh…</p>`;
  $("exDlg").classList.remove("hidden");
  $("exClose").focus();
  await loadExamples();
}
async function loadExamples() {
  const key = exCur.key;
  const ex = await guideExamples(key);
  if (
    $("exDlg").classList.contains("hidden") ||
    !exCur ||
    exCur.key !== key
  )
    return;
  const admin = isAdmin
    ? `<div class="exadmin"><button type="button" id="exAdd">＋ Thêm ảnh / PDF</button>
      <span class="hint">ADMIN: chọn 1 hoặc nhiều file từ máy: ảnh .jpg, .png, .webp (tối đa 8 MB) hoặc .pdf (tối đa 15 MB). Chỉ dùng file mẫu hoặc đã che thông tin.</span>
      <input type="file" id="exFile" accept="image/jpeg,image/png,image/webp,application/pdf,.pdf" multiple hidden></div>`
    : "";
  $("exBody").innerHTML =
    `<p class="hint">${esc(exCur.what)}</p>${admin}` +
    (ex.files.length
      ? `${ex.isDefault && isAdmin ? '<p class="hint">Đang hiện <b>ảnh mẫu có sẵn</b>. Thêm ảnh thật thì người dùng sẽ thấy ảnh thật thay cho ảnh mẫu (ảnh mẫu không xoá được).</p>' : ""}
       <p class="hint">Làm file của mình giống các ảnh dưới đây: đủ giấy, rõ chữ, không mất góc. Bấm vào ảnh / PDF để xem cỡ lớn.</p>
       ${guideExGrid(key, ex, isAdmin)}`
      : `<div class="exempty">Chưa có ảnh ví dụ cho <b>${esc(exCur.name)}.jpg</b>.${isAdmin ? "<br>Bấm <b>＋ Thêm ảnh / PDF</b> ở trên để tải file từ máy lên." : ""}</div>`);
}
$("exBody").addEventListener("click", async (e) => {
  if (e.target.id === "exAdd") {
    $("exFile").click();
    return;
  }
  const del = e.target.closest(".exdel");
  if (!del) return;
  if (
    !(await ask({
      title: "Xoá ảnh ví dụ?",
      message: "Người làm sẽ không còn thấy ảnh này.",
      okText: "Xoá",
      tone: "danger",
    }))
  )
    return;
  try {
    const r = await fetch(
      `/web/guide-examples/${encodeURIComponent(exCur.key)}/${encodeURIComponent(del.dataset.f)}`,
      { method: "DELETE", headers: { "X-Api-Key": key } },
    );
    if (!r.ok)
      throw new Error(
        ((await r.json().catch(() => ({}))).detail || {}).error ||
          `Lỗi ${r.status}`,
      );
    toast("Đã xoá ảnh");
  } catch (err) {
    toast("Không xoá được: " + err.message);
  }
  loadExamples();
});
$("exBody").addEventListener("change", async (e) => {
  if (e.target.id !== "exFile") return;
  const files = [...e.target.files];
  let ok = 0;
  for (const f of files) {
    const fd = new FormData();
    fd.append("file", f);
    try {
      await api(
        "/web/guide-examples/" + encodeURIComponent(exCur.key),
        fd,
        true,
      );
      ok++;
    } catch (err) {
      toast(`${f.name}: ${err.message}`);
    }
  }
  if (ok) toast(`Đã thêm ${ok} ảnh`);
  loadExamples();
});
function closeExamples() {
  $("exDlg").classList.add("hidden");
  $("exBody").innerHTML = "";
}
$("exClose").addEventListener("click", closeExamples);
$("exDlg").addEventListener("click", (e) => {
  if (e.target === $("exDlg")) closeExamples();
});
$("guideBody").addEventListener("click", (e) => {
  const ex = e.target.closest(".exbtn");
  if (ex) {
    e.preventDefault();
    openExamples(ex);
    return;
  }
  const b = e.target.closest(".seg button");
  if (b) guidePick(b, $("guideBody"), renderGuide);
});
function openGuide() {
  $("guideBody").innerHTML = "";
  renderGuide();
  $("guide").classList.remove("hidden");
  $("guideClose").focus();
}
function closeGuide() {
  $("guide").classList.add("hidden");
  $("guideBtn").focus();
}
$("guideBtn").onclick = openGuide;
// top bar link: open the guide page on the visa / house chosen in the form
$("guideTop").addEventListener("click", () => {
  $("guideTop").href = guidePageUrl($("visa").value, $("house").value);
});
$("guideClose").onclick = closeGuide;
$("guide").addEventListener("click", (e) => {
  if (e.target === $("guide")) closeGuide();
});
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape" || !$("dlg").classList.contains("hidden"))
    return; // the confirm dialog handles its own Esc
  if (!$("exDlg").classList.contains("hidden"))
    closeExamples(); // child popup first
  else if (!$("guide").classList.contains("hidden")) closeGuide();
});
$("guideAll").onclick = () => {
  $("guideAll").textContent = guideToggleAll($("guideBody"));
};

// ---------- relation combobox: type to filter ("chong" -> "Chồng — chồng mời vợ") ----------
let RELATIONS = [];
let relationValue = "";
let comboItems = [],
  comboActive = 0;
const plain = (s) =>
  String(s || "")
    .toLowerCase()
    .replace(/đ/g, "d")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/\s+/g, " ")
    .trim();
const relText = (r) => `${r.label} — ${r.example}`;

function pickRelation(r) {
  relationValue = r ? r.value : "";
  $("relation").value = r ? relText(r) : "";
  $("relationPicked").textContent = r ? `Gửi trong curl: ${r.value}` : "";
  $("relationList").classList.add("hidden");
  runFileCheck();
}

function openCombo() {
  const visa = $("visa").value;
  const q = plain($("relation").value);
  const scored = RELATIONS.map((r, i) => {
    // Chỉ so với tên quan hệ chính (Vợ, Bố vợ…), không so với câu ví dụ: gõ "vo" không ra "Chồng — chồng mời vợ".
    // Mỗi từ gõ phải là đầu của một từ trong tên: "vo" khớp "Vợ", "Bố vợ"; "cuoi" khớp "Vợ sắp cưới".
    const lab = plain(r.label);
    const words = lab.split(" ");
    if (
      q &&
      !q.split(" ").every((w) => words.some((x) => x.startsWith(w)))
    )
      return null;
    const top = (r.first_for || []).includes(visa) ? 0 : 1; // S2: "sắp cưới" lên đầu
    const starts =
      !q || lab.startsWith(q) || plain(r.value).startsWith(q) ? 0 : 1;
    return { r, key: [top, starts, i] };
  })
    .filter(Boolean)
    .sort(
      (a, b) =>
        a.key[0] - b.key[0] || a.key[1] - b.key[1] || a.key[2] - b.key[2],
    );
  comboItems = scored.map((x) => x.r);
  comboActive = 0;
  $("relationList").innerHTML = comboItems.length
    ? comboItems
        .map(
          (r, i) =>
            `<li data-i="${i}" class="${i === 0 ? "active" : ""}">${esc(r.label)} <span class="ex">— ${esc(r.example)}</span></li>`,
        )
        .join("")
    : '<li class="empty">Không có quan hệ phù hợp</li>';
  $("relationList").classList.remove("hidden");
}

$("relation").addEventListener("focus", () => {
  $("relation").select();
  openCombo();
});
$("relation").addEventListener("input", () => {
  relationValue = "";
  $("relationPicked").textContent = "";
  runFileCheck();
  openCombo();
});
$("relation").addEventListener("keydown", (e) => {
  const list = $("relationList");
  if (
    list.classList.contains("hidden") &&
    ["ArrowDown", "ArrowUp"].includes(e.key)
  )
    openCombo();
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault();
    if (!comboItems.length) return;
    comboActive =
      (comboActive +
        (e.key === "ArrowDown" ? 1 : -1) +
        comboItems.length) %
      comboItems.length;
    [...list.children].forEach((li, i) =>
      li.classList.toggle("active", i === comboActive),
    );
    list.children[comboActive]?.scrollIntoView({ block: "nearest" });
  } else if (e.key === "Enter") {
    e.preventDefault();
    if (comboItems[comboActive]) pickRelation(comboItems[comboActive]);
  } else if (e.key === "Escape") {
    list.classList.add("hidden");
  }
});
$("relationList").addEventListener("mousedown", (e) => {
  const li = e.target.closest("li[data-i]");
  if (li) {
    e.preventDefault();
    pickRelation(comboItems[Number(li.dataset.i)]);
  }
});
$("relation").addEventListener("blur", () => {
  setTimeout(() => {
    $("relationList").classList.add("hidden");
    if (
      !relationValue &&
      $("relation").value.trim() &&
      comboItems.length === 1
    )
      pickRelation(comboItems[0]);
  }, 120);
});
