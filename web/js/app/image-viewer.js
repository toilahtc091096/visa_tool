// ---------- big image viewer (right half, no backdrop: compare with the JSON on the left) ----------
const iv = { scale: 1, rot: 0, fit: true };
function ivLayout() {
  const img = $("ivImg"),
    body = $("ivBody");
  const w = img.naturalWidth,
    h = img.naturalHeight;
  if (!w || !h) return;
  const side = iv.rot % 180 !== 0; // 90° / 270°: width and height swap
  const bw = side ? h : w,
    bh = side ? w : h;
  if (iv.fit)
    iv.scale = Math.min(
      (body.clientWidth - 16) / bw,
      (body.clientHeight - 16) / bh,
    );
  iv.scale = Math.min(8, Math.max(0.05, iv.scale));
  img.style.width = `${w * iv.scale}px`;
  img.style.height = `${h * iv.scale}px`;
  img.style.transform = `translate(-50%, -50%) rotate(${iv.rot}deg)`;
  $("ivWrap").style.width = `${bw * iv.scale}px`;
  $("ivWrap").style.height = `${bh * iv.scale}px`;
  $("ivZoom").textContent = `${Math.round(iv.scale * 100)}%`;
}
function ivZoom(factor) {
  const body = $("ivBody");
  // keep the point in the middle of the view in the middle after zooming
  const cx =
    (body.scrollLeft + body.clientWidth / 2) /
    Math.max(1, body.scrollWidth);
  const cy =
    (body.scrollTop + body.clientHeight / 2) /
    Math.max(1, body.scrollHeight);
  iv.fit = false;
  iv.scale *= factor;
  ivLayout();
  body.scrollLeft = cx * body.scrollWidth - body.clientWidth / 2;
  body.scrollTop = cy * body.scrollHeight - body.clientHeight / 2;
}
// side 'left': the request image (its column is on the left); default right half (case images)
// save: { house, passport, kind, date, label } when the image is one file on R2 -> "Cập nhật" writes it back
function openImgView(url, title, side, save) {
  Object.assign(iv, { scale: 1, rot: 0, fit: true, save: save || null });
  $("ivSave").classList.toggle("hidden", !save);
  $("imgView").classList.toggle("left", side === "left");
  $("imgView").classList.toggle("half", side === "half");
  $("ivTitle").textContent = title;
  $("ivImg").onload = ivLayout;
  $("ivImg").src = url;
  $("imgView").classList.remove("hidden");
  ivMakeRoom();
  ivLayout();
}
// The viewer is fixed over one side of the page: make the page leave that much room, so the
// form / JSON beside it stays readable (compare with the passport, nothing covered).
// Curl tab with the case-image column beside the form: the viewer instead lies over the
// history column and the right 2/3 of the image column (its first third stays clickable);
// the form keeps its place and size.
function ivMakeRoom() {
  const v = $("imgView"),
    b = document.body;
  b.classList.remove("iv-room-right", "iv-room-left");
  v.style.left = v.style.width = "";
  if (v.classList.contains("hidden") || window.innerWidth <= 900) return;
  const left = v.classList.contains("left");
  const imgs = $("curlImages");
  if (!left && !v.classList.contains("half") && window.innerWidth > 1300 &&
      document.querySelector("main.wide.curl") && imgs && !imgs.classList.contains("hidden")) {
    const c = imgs.getBoundingClientRect();
    if (c.width) {
      const x = Math.min(Math.round(c.left + c.width / 3), window.innerWidth - 12 - 460); // at least 460px wide (history closed)
      v.style.left = `${x}px`;
      v.style.width = "auto";
      return;
    }
  }
  const r = v.getBoundingClientRect();
  b.style.setProperty("--iv-room", `${Math.round(left ? r.right : window.innerWidth - r.left) + 12}px`);
  b.classList.add(left ? "iv-room-left" : "iv-room-right");
}
window.addEventListener("resize", ivMakeRoom);
function closeImgView() {
  $("imgView").classList.add("hidden");
  ivMakeRoom();
  $("ivImg").removeAttribute("src");
  iv.save = null;
}
$("ivIn").onclick = () => ivZoom(1.25);
$("ivOut").onclick = () => ivZoom(0.8);
$("ivFit").onclick = () => {
  iv.fit = true;
  ivLayout();
};
$("ivRot").onclick = () => {
  iv.rot = (iv.rot + 90) % 360;
  ivLayout();
};
$("ivClose").onclick = closeImgView;
// "Cập nhật": the image as shown (with its rotation) overwrites its file on R2 (any case image
// that is one file), through the same /web/case-image as "Thay ảnh" (server re-encodes it to the key's format).
$("ivSave").onclick = async () => {
  const save = iv.save,
    img = $("ivImg");
  if (!save || !img.naturalWidth) return;
  const { house, passport, kind, date, label } = save;
  const ok = await ask({
    tone: "warn",
    title: `Cập nhật ${label} trên R2?`,
    message:
      `File ${label} trên R2 sẽ bị ghi đè bằng ảnh đang xem` +
      (iv.rot ? ` (xoay ${iv.rot}°)` : "") +
      " (không lấy lại được ảnh cũ)." +
      (kind === "passport"
        ? " Lần bấm Chạy tiếp theo, hệ thống đọc lại hộ chiếu từ ảnh này."
        : ""),
    details: [
      ["Nhà", house],
      ["Hộ chiếu", passport],
      ["Ảnh", label],
    ],
    okText: "Ghi đè",
    cancelText: "Huỷ",
  });
  if (!ok) return;
  const b = $("ivSave");
  b.disabled = true;
  b.textContent = "Đang lưu…";
  try {
    const w = img.naturalWidth,
      h = img.naturalHeight,
      side = iv.rot % 180 !== 0;
    const cv = document.createElement("canvas");
    cv.width = side ? h : w;
    cv.height = side ? w : h;
    const g = cv.getContext("2d");
    g.translate(cv.width / 2, cv.height / 2);
    g.rotate((iv.rot * Math.PI) / 180);
    g.drawImage(img, -w / 2, -h / 2);
    let blob = await new Promise((res) => cv.toBlob(res, "image/png"));
    if (!blob || blob.size > 14 * 1048576)
      blob = await new Promise((res) =>
        cv.toBlob(res, "image/jpeg", 0.97),
      );
    if (!blob) throw new Error("không tạo được ảnh");
    const fd = new FormData();
    fd.append("house", house);
    fd.append("passport", passport);
    fd.append("kind", kind);
    fd.append("date", date || "");
    fd.append(
      "file",
      blob,
      `${passport}.${blob.type === "image/png" ? "png" : "jpg"}`,
    );
    const r = await api("/web/case-image", fd, true);
    toast(`Đã cập nhật ${label} · ${passport} trên R2 (${r.key})`);
    if (caseImgCur && caseImgCur.passport === passport)
      await showCaseImages(
        house,
        passport,
        caseImgCur.date,
        caseImgCur.visa,
      ); // also closes the viewer: its blob URL is replaced
  } catch (e) {
    toast("Không cập nhật được ảnh: " + e.message);
  }
  b.disabled = false;
  b.textContent = "💾 Cập nhật";
};
window.addEventListener("resize", () => {
  if (!$("imgView").classList.contains("hidden") && iv.fit) ivLayout();
});
$("ivBody").addEventListener(
  "wheel",
  (e) => {
    if (!e.ctrlKey) return;
    e.preventDefault();
    ivZoom(e.deltaY < 0 ? 1.15 : 1 / 1.15);
  },
  { passive: false },
);
// drag to move a zoomed image
$("ivBody").addEventListener("mousedown", (e) => {
  if (e.button !== 0) return;
  const body = $("ivBody"),
    x = e.clientX,
    y = e.clientY,
    sl = body.scrollLeft,
    st = body.scrollTop;
  e.preventDefault();
  body.classList.add("drag");
  const move = (m) => {
    body.scrollLeft = sl - (m.clientX - x);
    body.scrollTop = st - (m.clientY - y);
  };
  const up = () => {
    body.classList.remove("drag");
    window.removeEventListener("mousemove", move);
    window.removeEventListener("mouseup", up);
  };
  window.addEventListener("mousemove", move);
  window.addEventListener("mouseup", up);
});
document.addEventListener("keydown", (e) => {
  if (
    $("imgView").classList.contains("hidden") ||
    !$("dlg").classList.contains("hidden")
  )
    return;
  if (e.key === "Escape") {
    closeImgView();
    return;
  }
  if (
    /^(INPUT|TEXTAREA|SELECT)$/.test(
      document.activeElement?.tagName || "",
    )
  )
    return; // typing in the JSON
  if (e.key === "+" || e.key === "=") ivZoom(1.25);
  else if (e.key === "-") ivZoom(0.8);
  else if (e.key === "0") {
    iv.fit = true;
    ivLayout();
  } else if (e.key === "r" || e.key === "R") {
    iv.rot = (iv.rot + 90) % 360;
    ivLayout();
  }
});

// "Thay ảnh": overwrite a wrong passport image on R2 (same file, same format); the next Chạy reads it again.
$("imgReplace").onclick = () => {
  if (caseImgCur) $("imgReplaceFile").click();
};
$("imgReplaceFile").addEventListener("change", async () => {
  const input = $("imgReplaceFile"),
    file = input.files[0];
  input.value = "";
  if (!file || !caseImgCur) return;
  const { house, passport } = caseImgCur;
  const ok = await ask({
    tone: "warn",
    title: "Ghi đè ảnh hộ chiếu?",
    message:
      "Ảnh hộ chiếu hiện tại trên R2 sẽ bị thay bằng ảnh bạn chọn (không lấy lại được ảnh cũ). " +
      "Lần bấm Chạy tiếp theo, hệ thống đọc lại hộ chiếu từ ảnh mới.",
    details: [
      ["Nhà", house],
      ["Hộ chiếu", passport],
      ["Ảnh mới", `${file.name} · ${mb(file.size)}`],
    ],
    okText: "Ghi đè",
    cancelText: "Huỷ",
  });
  if (!ok) return;
  const b = $("imgReplace");
  b.disabled = true;
  b.textContent = "Đang tải lên…";
  try {
    const fd = new FormData();
    fd.append("house", house);
    fd.append("passport", passport);
    fd.append("kind", "passport");
    fd.append("file", file);
    const r = await api("/web/case-image", fd, true);
    toast(
      `Đã ${r.replaced ? "ghi đè" : "tải lên"} ảnh hộ chiếu ${passport} (${r.key})`,
    );
    if (caseImgCur && caseImgCur.passport === passport)
      await showCaseImages(
        house,
        passport,
        caseImgCur.date,
        caseImgCur.visa,
      );
  } catch (e) {
    toast("Không thay được ảnh: " + e.message);
  }
  b.disabled = false;
  b.textContent = "⟳ Thay ảnh";
});

// Phases of /run (flows/run_flow.py, result.timings), in run order.
const PHASE_LABEL = {
  validate: "Kiểm tra dữ liệu",
  token_ocr: "Token + đọc hộ chiếu (OCR)",
  draft_person: "Tìm bản nháp, chuẩn bị thông tin",
  person_apply: "Lưu thông tin cá nhân + đơn",
  family_work_education: "Gia đình, công việc, học vấn",
  travel_docs: "Lịch trình + tạo giấy tờ",
  upload_files: "Tải file lên",
  total: "Tổng",
};

const PHASE_ORDER = [
  "validate",
  "token_ocr",
  "draft_person",
  "person_apply",
  "family_work_education",
  "travel_docs",
  "upload_files",
];
// ctx.step inside a phase (flows/flow_step/*): what the phase is doing right now
const STEP_LABEL = {
  validate: "kiểm tra dữ liệu",
  "check token": "kiểm tra token",
  "get ocr": "đọc hộ chiếu",
  get_draft: "tìm bản nháp",
  get_current_draft_personal_information: "đọc thông tin bản nháp",
  get_old_list: "tìm hồ sơ cũ",
  save_personal_information_first: "lưu thông tin cá nhân",
  save_personal_information: "lưu thông tin cá nhân",
  save_type_of_visa: "lưu loại visa",
  save_family_info: "lưu gia đình",
  save_work_info: "lưu công việc",
  save_education_info: "lưu học vấn",
  save_travel_info: "lưu lịch trình",
  save_previous_travel_info: "lưu chuyến đi trước",
  save_other_info: "lưu thông tin khác",
  generate_documents: "tạo giấy tờ (PDF)",
  save_signature: "lưu chữ ký",
  "Step 9 Upload File": "tải file lên",
  save_visa_registration_to_db: "lưu vào DB",
};

// Live table while /run is going: ✔ done phases with their time, ▶ the running one (and its step), the rest greyed.
// p = GET /web/run-progress; `extra` = seconds since that answer (the clock keeps going between polls).
function renderLive(p, extra) {
  const box = $("curlTimes");
  const done = Object.fromEntries(p.done || []);
  const elapsed = Number(p.elapsed || 0) + extra;
  const secs = (s) => `${Number(s || 0).toFixed(1)} s`;
  const phases = [
    ...PHASE_ORDER,
    ...Object.keys(done).filter((k) => !PHASE_ORDER.includes(k)),
  ];
  const rows = phases.map((k) => {
    const label =
      esc(PHASE_LABEL[k] || k) +
      ` <span class="hint mono">${esc(k)}</span>`;
    if (k in done) {
      const pct =
        elapsed > 0 ? Math.min(100, (100 * done[k]) / elapsed) : 0;
      return (
        `<tr class="okrow"><td class="mark">✔</td><td>${label}</td><td class="num">${secs(done[k])}</td>` +
        `<td class="num">${pct.toFixed(0)}%</td><td class="barcell"><div class="tbar" style="width:${pct.toFixed(1)}%"></div></td></tr>`
      );
    }
    if (k === p.phase) {
      const s = Number(p.phase_elapsed || 0) + extra;
      const pct = elapsed > 0 ? Math.min(100, (100 * s) / elapsed) : 0;
      const sub = STEP_LABEL[p.step] || p.step;
      return (
        `<tr class="cur"><td class="mark">▶</td><td>${label}${sub ? ` <span class="substep" title="${esc(sub)}">· đang ${esc(sub)}</span>` : ""}</td>` +
        `<td class="num">${secs(s)}</td><td class="num">${pct.toFixed(0)}%</td>` +
        `<td class="barcell"><div class="tbar run" style="width:${Math.max(pct, 3).toFixed(1)}%"></div></td></tr>`
      );
    }
    return `<tr class="wait"><td class="mark">·</td><td>${label}</td><td class="num"></td><td class="num"></td><td></td></tr>`;
  });
  $("curlTimesTbl").innerHTML =
    '<tr><th></th><th>Bước</th><th class="num">Thời gian</th><th class="num">%</th><th></th></tr>' +
    rows.join("") +
    `<tr class="total"><td></td><td>Đã chạy</td><td class="num">${secs(elapsed)}</td><td></td><td></td></tr>`;
  $("curlTimesTitle").textContent = "Đang chạy — từng bước";
  box.classList.remove("hidden");
}

// Poll /web/run-progress every second until stop(); errors are ignored (the run itself decides the result).
function watchRun(port, runId) {
  let last = null,
    at = 0,
    busy = false,
    stopped = false;
  const draw = () => {
    if (!stopped && last && last.found)
      renderLive(last, (Date.now() - at) / 1000);
  };
  const poll = async () => {
    if (busy || stopped) return;
    busy = true;
    try {
      const p = await api(
        "/web/run-progress?" +
          new URLSearchParams({ port, run_id: runId }),
        undefined,
        false,
        true,
      );
      if (!stopped && p.found && p.status === "running") {
        last = p;
        at = Date.now();
        draw();
      }
    } catch (e) {
      /* keep the last picture */
    }
    busy = false;
  };
  const t1 = setInterval(poll, 1000),
    t2 = setInterval(draw, 250);
  poll();
  return () => {
    stopped = true;
    clearInterval(t1);
    clearInterval(t2);
  };
}
const newRunId = () =>
  "r" + Date.now().toString(36) + Math.random().toString(36).slice(2, 10);

// timings = {phase: seconds}; a failed run stops in its last phase (before "total").
function renderTimings(timings, ok) {
  const box = $("curlTimes");
  $("curlTimesTitle").textContent = "Thời gian từng bước";
  const html = timingsTable(timings, ok);
  if (!html) {
    box.classList.add("hidden");
    return;
  }
  $("curlTimesTbl").innerHTML = html;
  box.classList.remove("hidden");
}
// Rows of the "time of each step" table ('' when there is nothing to show); also used in the history cards.
function timingsTable(timings, ok) {
  const phases = Object.entries(timings || {}).filter(
    ([k]) => k !== "total",
  );
  if (!phases.length) return "";
  const total = Number(
    timings.total ?? phases.reduce((a, [, s]) => a + Number(s || 0), 0),
  );
  const failed = ok ? "" : phases[phases.length - 1][0];
  const secs = (s) => `${Number(s || 0).toFixed(2)} s`;
  const row = ([k, s], cls = "") => {
    const pct =
      total > 0
        ? Math.max(0, Math.min(100, (Number(s || 0) / total) * 100))
        : 0;
    return (
      `<tr class="${cls}"><td>${esc(PHASE_LABEL[k] || k)}${k === failed ? " — lỗi ở đây" : ""}` +
      ` <span class="hint mono">${esc(k)}</span></td><td class="num">${secs(s)}</td>` +
      `<td class="num">${pct.toFixed(0)}%</td><td class="barcell"><div class="tbar" style="width:${pct.toFixed(1)}%"></div></td></tr>`
    );
  };
  return (
    '<tr><th>Bước</th><th class="num">Thời gian</th><th class="num">%</th><th></th></tr>' +
    phases.map((p) => row(p, p[0] === failed ? "fail" : "")).join("") +
    `<tr class="total"><td>Tổng</td><td class="num">${secs(total)}</td><td class="num">100%</td><td></td></tr>`
  );
}

// "Chạy /run?" popup: what this curl is, in one sentence + the filled fields (empty ones left out)
function curlSummary(body) {
  const vt = String(body.visa_type || "").trim().toUpperCase();
  const code =
    Object.keys(VISA_PURPOSE)
      .sort((a, b) => b.length - a.length)
      .find((k) => vt.startsWith(k)) || vt.slice(0, 1);
  const days = String(body.visa_duration || "").trim() || vt.slice(code.length).replace(/\D/g, "");
  let line = `hồ sơ ${VISA_PURPOSE[code] || "visa"} (${vt || "?"})`;
  if (days) line += ` ${days} ngày`;
  const months = body.apply_visa_validity;
  if (months !== undefined && months !== null && String(months).trim() !== "")
    line += `, visa ${months} tháng`;
  if (body.entries_type) line += `, nhập cảnh ${ENTRIES_TEXT[body.entries_type] || body.entries_type}`;
  line += ".";
  const s = (k) => String(body[k] ?? "").trim();
  const visit = /^[QS]/.test(code);
  const rows = [
    ["Ngày đi – về", s("arrivalDate") || s("departureDate") ? `${s("arrivalDate") || "?"} → ${s("departureDate") || "?"}` : ""],
    [visit ? "SĐT người được mời" : "SĐT người khai", s("phone") || s("payMobile")],
    ["Người mời", s("inviterName")],
    ["SĐT người mời", s("inviterPhone")],
    ["Quan hệ", s("inviterRelation") || s("relation")],
    ["Công ty mời", s("inviteCompanyName")],
    ["Trường mời", s("inviteSchoolName")],
  ];
  return { line, rows };
}

$("runBtn").onclick = async () => {
  const b = $("runBtn");
  clear($("curlMsg"));
  $("curlResult").classList.add("hidden");
  $("curlTimes").classList.add("hidden");
  let body;
  try {
    body = readBody();
  } catch (e) {
    show($("curlMsg"), e.message, false);
    return;
  }
  if (!curlPort) {
    show($("curlMsg"), 'Bấm "Đọc curl" trước', false);
    return;
  }
  const sum = curlSummary(body);
  const issues = curlFormIssues();
  const issueRows =
    issues && (issues.err || issues.warn)
      ? [["Cần xem lại", [issues.err && `⛔ ${issues.err} ô sẽ làm chạy lỗi`, issues.warn && `⚠ ${issues.warn} ô cảnh báo`].filter(Boolean).join(" · ") + " (xem ở Dạng form)"]]
      : [];
  const runOk = await ask({
    icon: "▶",
    title: "Chạy /run?",
    message: `Nhà ${PORT_HOUSE[curlPort]} — ${sum.line} Hồ sơ sẽ được tạo / cập nhật trên trang visa, mất khoảng 1–2 phút.`,
    details: [
      ...issueRows,
      ["Nhà", `${PORT_HOUSE[curlPort]} (cổng ${curlPort})`],
      ["Hộ chiếu", body.passportNumber],
      ["Loại visa", body.visa_type],
      ...sum.rows,
      [
        "first_applyid",
        body.first_applyid ? body.first_applyid : "trống — tạo hồ sơ mới",
      ],
    ],
    okText: "Chạy",
    cancelText: "Huỷ",
  });
  if (!runOk) return;
  b.disabled = true;
  const t0 = Date.now();
  const tick = setInterval(() => {
    b.textContent = `Đang chạy… ${mmss((Date.now() - t0) / 1000)}`;
  }, 500);
  const runId = newRunId();
  const stopWatchRun = watchRun(curlPort, runId);
  try {
    const r = await api(
      "/web/run",
      { port: curlPort, body, run_id: runId },
      false,
      true,
    );
    stopWatchRun();
    const res = r.response || {};
    const lines = [
      `${r.ok ? "Xong" : "Lỗi"} (HTTP ${r.status_code}) sau ${mmss((Date.now() - t0) / 1000)}`,
    ];
    if (!r.ok) {
      if (res.step) lines.push(`Bước: ${res.step}`);
      if (res.error || res.message)
        lines.push(
          `Lỗi: ${res.error || res.message}${res.status_code ? ` (mã ${res.status_code})` : ""}`,
        );
    }
    // problems that did not stop the run (e.g. the token could not read the drafts -> no old information)
    const warns = Array.isArray(res.warnings) ? res.warnings : [];
    for (const w of warns)
      lines.push(`⚠ ${w.step ? `[${w.step}] ` : ""}${w.message || w}`);
    const tokenIssue =
      !r.ok && TOKEN_ERR.test(JSON.stringify(res).slice(0, 4000));
    if (tokenIssue)
      lines.push(
        `Có thể token nhà ${r.house} đã hết hạn → bấm "🔑 Lấy token" (đã mở sẵn ở trên), lấy xong bấm Chạy lại.`,
      );
    else if (warns.length)
      lines.push(
        `Muốn chắc chắn: bấm "🔑 Lấy token" nhà ${r.house} (đã mở sẵn ở trên), lấy xong bấm Chạy lại. Không thì kiểm tra thông tin trên web visa là đủ.`,
      );
    show($("curlMsg"), lines.join("\n"), r.ok);
    if (r.ok && warns.length) $("curlMsg").className = "msg warn";
    if (tokenIssue || warns.length) openTokenCard(r.house);
    renderTimings(res.timings, r.ok);
    // images were loaded at "Đọc curl": only reload when the run is for another house / passport
    const runPassport = String(body.passportNumber || "").trim();
    if (
      !caseImgCur ||
      caseImgCur.house !== r.house ||
      caseImgCur.passport !== runPassport
    )
      showCaseImages(
        r.house,
        runPassport,
        body.old_issueDate,
        body.visa_type,
      );
    $("curlResult").textContent = JSON.stringify(r.response, null, 2);
    $("curlResult").classList.remove("hidden");
    if (r.ok) loadHistory();
    else if (isAdmin) loadFailed();
  } catch (e) {
    stopWatchRun();
    $("curlTimes").classList.add("hidden");
    show($("curlMsg"), e.message, false);
    if (isAdmin) loadFailed();
  }
  clearInterval(tick);
  b.disabled = false;
  b.textContent = "Chạy";
};
