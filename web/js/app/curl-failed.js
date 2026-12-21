// ---------- failed curls (ADMIN, every user): runs whose /run failed, to run again and see why ----------
let failItems = [],
  failTimer = null,
  failOpen = null;
const failList = sideList(
  "fail",
  () =>
    "/web/curl-failed?" +
    new URLSearchParams({
      q: $("failQ").value.trim(),
      house: $("failHouse").value,
    }),
);
function onFailed(d) {
  failItems = d.items || [];
  $("failInfo").textContent =
    `${d.total || 0} curl chạy lỗi · giữ ${d.keep_days} ngày · mọi nhân viên`;
  renderFailed();
}
function loadFailed() {
  return isAdmin ? failList.load(onFailed) : undefined;
}
function renderFailed() {
  if (!failItems.length) {
    $("failList").innerHTML =
      '<div class="hint">Không có curl nào chạy lỗi.</div>';
    return;
  }
  $("failList").innerHTML = failItems
    .map((it) => {
      const open = failOpen === it.id;
      const steps = timingsTable(it.timings, false);
      return `<div class="hist${open ? " open" : ""}">
      <div class="hist-top"><b>${esc(it.passport_number || "(không có hộ chiếu)")}</b><span class="hint">${esc(histTime(it.created_at))}</span></div>
      <div class="hint">${esc([it.staff_code || it.username, it.visa_type, "nhà " + it.house, it.full_name].filter(Boolean).join(" · "))}${secsText(it.seconds) ? ` · <span class="hist-secs">⏱ ${secsText(it.seconds)}</span>` : ""}</div>
      <div class="fail-err" title="${esc(it.error)}">${esc(it.error || "Lỗi không rõ")}</div>
      <div class="hist-act">
        <button data-act="use" data-id="${it.id}">Dùng lại</button>
        <button class="secondary" data-act="toggle" data-id="${it.id}">${open ? "Thu gọn" : "Xem lỗi"}</button>
        <button class="secondary" data-act="zoom" data-id="${it.id}" title="Xem JSON trong cửa sổ lớn">⛶</button>
        <button class="secondary" data-act="del" data-id="${it.id}" title="Xoá khỏi danh sách curl lỗi">Xoá</button>
      </div>
      ${open && steps ? `<div class="tbl-wrap"><table class="data">${steps}</table></div>` : ""}
      ${open ? `<pre class="hjson">${esc(histJson(it.body))}</pre>` : ""}
    </div>`;
    })
    .join("");
}
$("failList").addEventListener("click", async (e) => {
  const b = e.target.closest("[data-act]");
  if (!b) return;
  e.preventDefault();
  const it = failItems.find((x) => String(x.id) === b.dataset.id);
  if (!it) return;
  const act = b.dataset.act;
  if (act === "toggle") {
    failOpen = failOpen === it.id ? null : it.id;
    renderFailed();
    return;
  }
  if (act === "zoom") {
    openJsonViewer(it);
    return;
  }
  const who = [
    it.passport_number,
    it.staff_code || it.username,
    it.visa_type,
    "nhà " + it.house,
  ]
    .filter(Boolean)
    .join(" · ");
  if (act === "del") {
    if (
      !(await ask({
        tone: "danger",
        title: "Xoá curl lỗi này?",
        message: "Chỉ xoá khỏi danh sách curl lỗi, hồ sơ không bị đổi.",
        details: [
          ["Curl", who],
          ["Lúc chạy", histTime(it.created_at)],
          ["Lỗi", it.error || "—"],
        ],
        okText: "Xoá",
        cancelText: "Huỷ",
      }))
    )
      return;
    b.disabled = true;
    try {
      const r = await fetch(
        `/web/curl-failed/${encodeURIComponent(it.id)}`,
        { method: "DELETE", headers: { "X-Api-Key": key } },
      );
      if (!r.ok && r.status !== 404)
        throw new Error(
          ((await r.json().catch(() => ({}))).detail || {}).error ||
            `Lỗi ${r.status}`,
        );
      toast("Đã xoá curl lỗi");
      if (failOpen === it.id) failOpen = null;
      loadFailed();
    } catch (err) {
      b.disabled = false;
      toast("Không xoá được: " + err.message);
    }
    return;
  }
  // use: same as the history (the curl being edited is kept as a draft)
  const text = buildCurl(it.port, it.body);
  const cur = $("curlText").value.trim();
  if (
    cur &&
    cur !== text.trim() &&
    !(await ask({
      icon: "↻",
      tone: "warn",
      title: "Ghi đè curl đang có?",
      message:
        'Curl đang soạn sẽ được lưu nháp. Bấm "↶ Lấy lại curl bị ghi đè" để quay lại bản đó.',
      details: [
        ["Dùng lại", who],
        ["Lúc chạy", histTime(it.created_at)],
      ],
      okText: "Ghi đè",
      cancelText: "Huỷ",
    }))
  )
    return;
  loadCurl(
    text,
    `Đã điền curl lỗi ${it.passport_number || ""} — sửa nếu cần rồi bấm Chạy`.trim(),
  );
});
$("failQ").addEventListener("input", () => {
  clearTimeout(failTimer);
  failTimer = setTimeout(() => {
    failList.page = 1;
    loadFailed();
  }, 300);
});
$("failHouse").addEventListener("change", () => {
  failList.page = 1;
  failOpen = null;
  loadFailed();
});
$("failPrev").onclick = () => {
  if (failList.go(-1, onFailed)) failOpen = null;
};
$("failNext").onclick = () => {
  if (failList.go(1, onFailed)) failOpen = null;
};
$("failReload").onclick = loadFailed;
// left column: request image for everyone, the failed curls below it for ADMIN only (render() sets isAdmin)
function showFailSide() {
  $("failBlock").classList.toggle("hidden", !isAdmin);
  $("leftToggle").textContent = isAdmin ? "‹ Ảnh yêu cầu · Curl lỗi" : "‹ Ảnh yêu cầu ban đầu";
  $("curlLayout").classList.add("with-fail");
  const main = $("curlCard").closest("main");
  if (main) main.classList.add("with-fail");
}

// "Áp dụng M" / "Áp dụng F": a record from the history gives its passport (as company_passport /
// school_passport: /run reuses that case's company / school files) and its fields to the JSON
// being edited; values are copied as they are.
const APPLY = {
  M: {
    passportKey: "company_passport",
    label: "M",
    what: "công ty / thư mời",
    fields: [
      "companyNameVi",
      "companyAddressUpperNoAccent",
      "companyPhone",
      "managerName",
      "inviteCompanyName",
      "inviteCompanyPhone",
      "company_address",
      "arrivalDate",
      "departureDate",
      "maxStayDays",
      "invitationEndDate",
      "provinceNamePinyin",
      "cityNamePinyin",
      "districtNamePinyin",
    ],
  },
  F: {
    passportKey: "school_passport",
    label: "F",
    what: "trường mời / học vấn",
    // school (fthumoi / xnh / xjw) + education read from the study decision (fqddh)
    fields: [
      "inviteSchoolName",
      "school_address",
      "arrivalDate",
      "departureDate",
      "provinceNamePinyin",
      "cityNamePinyin",
      "districtNamePinyin",
      "name_of_institute",
      "diploma_degree",
      "major",
    ],
  },
};
const visaOf = (it) =>
  String(it.visa_type || (it.body || {}).visa_type || "");
const isM = (it) => /^M/i.test(visaOf(it));
const isF = (it) => /^F/i.test(visaOf(it));
async function applyFrom(it, cfg) {
  if ($("curlEdit").classList.contains("hidden")) {
    toast(
      `Đọc curl cần sửa trước (bấm "Đọc curl"), rồi mới Áp dụng ${cfg.label}`,
    );
    return;
  }
  let body;
  try {
    body = readBody();
  } catch (e) {
    show($("curlMsg"), e.message, false);
    return;
  }
  const src = it.body || {};
  const take = { [cfg.passportKey]: src.passportNumber ?? "" };
  cfg.fields.forEach((k) => {
    if (k in src) take[k] = src[k];
  });
  const changed = Object.entries(take).filter(
    ([k, v]) => JSON.stringify(body[k]) !== JSON.stringify(v),
  );
  if (!changed.length) {
    toast("JSON bên trái đã có đúng các giá trị này");
    return;
  }
  const ok = await ask({
    icon: cfg.label,
    title: `Áp dụng thông tin ${cfg.label}?`,
    message:
      `Ghi ${changed.length} trường (${cfg.what}) từ hồ sơ ${src.passportNumber || ""} vào JSON đang sửa` +
      `${body.passportNumber ? ` (hộ chiếu ${body.passportNumber})` : ""}.`,
    details: changed.map(([k, v]) => [
      k,
      v === "" ? "(trống)" : String(v),
    ]),
    okText: "Áp dụng",
    cancelText: "Huỷ",
  });
  if (!ok) return;
  Object.assign(body, take);
  $("curlBody").value = groupedJson(body);
  $("curlBody").dispatchEvent(new Event("input"));
  toast(
    `Đã áp dụng ${changed.length} trường ${cfg.label} từ ${src.passportNumber || "lịch sử"}`,
  );
}

// Big JSON viewer for one history item.
let jvText = "";
function jvKey(e) {
  if (e.key === "Escape") {
    e.preventDefault();
    closeJsonViewer();
  }
}
function openJsonViewer(it) {
  jvText = histJson(it.body);
  $("jvTitle").textContent = [
    it.passport_number,
    it.visa_type,
    "nhà " + it.house,
    histTime(it.created_at),
  ]
    .filter(Boolean)
    .join(" · ");
  $("jvBody").textContent = jvText;
  $("jv").classList.remove("hidden");
  $("jvClose").focus();
  document.addEventListener("keydown", jvKey, true);
}
function closeJsonViewer() {
  $("jv").classList.add("hidden");
  document.removeEventListener("keydown", jvKey, true);
}
$("jvClose").onclick = closeJsonViewer;
$("jv").addEventListener("mousedown", (e) => {
  if (e.target === $("jv")) closeJsonViewer();
});
$("jvCopy").onclick = async () => {
  await copyText(jvText);
  toast("Đã sao chép JSON");
};
$("histReload").onclick = loadHistory;
$("tabCurl").addEventListener("click", () => {
  loadHistory();
  showFailSide();
  loadFailed();
});
showRedo();
