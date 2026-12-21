// ---------- curl history (runs that went OK, kept 15 days on the server) ----------
// Rebuild a curl from the saved body: same shape as the curl WF-13 sends (only the port matters).
function buildCurl(port, body) {
  const json = JSON.stringify(body).replace(/'/g, "'\\''");
  return `curl -X POST "http://${location.hostname}:${port}/run" -H "Content-Type: application/json" -d '${json}'`;
}

// The curl being edited, kept as a draft when something overwrites it ("↶ Lấy lại" puts it back).
const DRAFT_KEY = "visa_web_curl_draft";
function curlState() {
  return {
    text: $("curlText").value,
    body: $("curlEdit").classList.contains("hidden")
      ? ""
      : $("curlBody").value,
  };
}
function getDraft() {
  try {
    return JSON.parse(ls.get(DRAFT_KEY) || "null");
  } catch (e) {
    return null;
  }
}
function setDraft(d) {
  ls.set(
    DRAFT_KEY,
    d && d.text.trim()
      ? JSON.stringify({ ...d, at: new Date().toISOString() })
      : "",
  );
  showRedo();
}
function draftLabel(d) {
  try {
    const p = parseCurl(d.text).body.passportNumber;
    if (p) return `hộ chiếu ${p}`;
  } catch (e) {}
  return d.text.trim().slice(0, 30) + "…";
}
function showRedo() {
  const d = getDraft();
  $("redoBtn").classList.toggle("hidden", !d);
  if (d)
    $("redoBtn").textContent =
      `↶ Lấy lại curl bị ghi đè (${draftLabel(d)})`;
}
// Put text in the editor; whatever was there (and differs) becomes the draft.
function replaceCurl(text) {
  const cur = curlState();
  if (cur.text.trim() && cur.text.trim() !== text.trim()) setDraft(cur);
  $("curlText").value = text;
}
$("redoBtn").onclick = () => {
  const d = getDraft();
  if (!d) return;
  const now = curlState();
  $("curlText").value = d.text;
  $("parseBtn").click();
  if (d.body && !$("curlEdit").classList.contains("hidden"))
    $("curlBody").value = d.body;
  setDraft(now.text.trim() ? now : null); // swap: the replaced curl can be brought back too
  toast("Đã lấy lại curl bị ghi đè");
};

let histItems = [],
  histTimer = null,
  histOpen = null,
  histSteps = null;
const histTime = (iso) => {
  const d = new Date(iso);
  const p = (n) => String(n).padStart(2, "0");
  return `${p(d.getDate())}/${p(d.getMonth() + 1)} ${p(d.getHours())}:${p(d.getMinutes())}`;
};
const sleep = (ms) => new Promise((ok) => setTimeout(ok, ms));

// One side list (history / failed curls) being loaded: ↻ turns and is disabled, the list fades,
// the pager buttons are off and say "Đang tải…". A load asked while one is going runs once after it
// (search typed meanwhile), so clicks in a row never start several requests.
function sideList(p, url) {
  const st = { page: 1, pages: 1, busy: false, again: false };
  const busy = (on) => {
    $(p + "Reload").classList.toggle("loading", on);
    $(p + "Reload").disabled = on;
    $(p + "List").classList.toggle("list-loading", on);
    $(p + "Prev").disabled = on || st.page <= 1;
    $(p + "Next").disabled = on || st.page >= st.pages;
    if (on)
      $(p + "Page").innerHTML = '<span class="pg-spin">↻</span>Đang tải…';
    else $(p + "Page").textContent = `Trang ${st.page}/${st.pages}`;
  };
  st.load = async (onData) => {
    if (st.busy) {
      st.again = true;
      return;
    }
    st.busy = true;
    busy(true);
    try {
      for (;;) {
        // at least 350 ms of the loading look, so a fast answer does not just flicker
        const [d] = await Promise.all([
          api(url() + "&" + new URLSearchParams({ page: st.page })),
          sleep(350),
        ]);
        st.pages = Math.max(
          1,
          Math.ceil((d.total || 0) / (d.page_size || 10)),
        );
        if (!(d.items || []).length && st.page > 1) {
          st.page = Math.min(st.page - 1, st.pages);
          continue;
        }
        $(p + "Pager").classList.toggle("hidden", st.pages <= 1);
        onData(d);
        break;
      }
    } catch (e) {
      $(p + "List").innerHTML =
        `<div class="msg err">${esc(e.message)}</div>`;
    }
    st.busy = false;
    busy(false);
    if (st.again) {
      st.again = false;
      st.load(onData);
    }
  };
  st.go = (delta, onData) => {
    const to = st.page + delta;
    if (st.busy || to < 1 || to > st.pages) return false;
    st.page = to;
    st.load(onData);
    return true;
  };
  return st;
}

const histList = sideList(
  "hist",
  () =>
    "/web/curl-history?" +
    new URLSearchParams({
      q: $("histQ").value.trim(),
      house: $("histHouse").value,
    }),
);
function onHistory(d) {
  histItems = d.items || [];
  $("histInfo").textContent =
    `${d.total || 0} curl chạy thành công · giữ ${d.keep_days} ngày${isAdmin ? " · mọi nhân viên" : ""}`;
  renderHistory();
}
function loadHistory() {
  return histList.load(onHistory);
}
const secsText = (s) =>
  Number(s) > 0 ? `${Number(s).toFixed(1)} s` : "";
// authorization: the house's token; staff: who the record counts for -> not shown / copied.
const HIST_HIDDEN = new Set(["authorization", "staff"]);
function histJson(body) {
  return groupedJson(
    Object.fromEntries(
      Object.entries(body || {}).filter(([k]) => !HIST_HIDDEN.has(k)),
    ),
  );
}
function renderHistory() {
  if (!histItems.length) {
    $("histList").innerHTML =
      '<div class="hint">Chưa có curl nào chạy thành công.</div>';
    return;
  }
  $("histList").innerHTML = histItems
    .map((it) => {
      const open = histOpen === it.id;
      const steps = histSteps === it.id;
      const hasSteps = Object.keys(it.timings || {}).some(
        (k) => k !== "total",
      );
      return `<div class="hist${open ? " open" : ""}">
      <div class="hist-top"><b>${esc(it.passport_number || "(không có hộ chiếu)")}</b><span class="hint">${esc(histTime(it.created_at))}</span></div>
      <div class="hint">${esc([it.visa_type, "nhà " + it.house, it.full_name, isAdmin ? it.staff_code : ""].filter(Boolean).join(" · "))}${secsText(it.seconds) ? ` · <span class="hist-secs" title="Tổng thời gian chạy /run">⏱ ${secsText(it.seconds)}</span>` : ""}</div>
      <div class="hist-act">
        <button data-act="use" data-id="${it.id}">Dùng lại</button>
        <button class="secondary" data-act="toggle" data-id="${it.id}">${open ? "Ẩn JSON" : "Xem JSON"}</button>
        ${hasSteps ? `<button class="secondary" data-act="steps" data-id="${it.id}" title="Thời gian từng bước của lần chạy này">${steps ? "Ẩn giây" : "⏱ Từng bước"}</button>` : ""}
        <button class="secondary" data-act="zoom" data-id="${it.id}" title="Xem JSON trong cửa sổ lớn">⛶</button>
        <button class="secondary" data-act="curl" data-id="${it.id}" title="Sao chép cả lệnh curl">⧉ curl</button>
        ${isM(it) ? `<button class="secondary" data-act="applyM" data-id="${it.id}" title="Chép hộ chiếu (vào company_passport) và thông tin công ty / thư mời sang JSON bên trái">Áp dụng M</button>` : ""}
        ${isF(it) ? `<button class="secondary" data-act="applyF" data-id="${it.id}" title="Chép hộ chiếu (vào school_passport), thông tin trường mời và học vấn sang JSON bên trái">Áp dụng F</button>` : ""}
      </div>
      ${steps ? `<div class="tbl-wrap"><table class="data">${timingsTable(it.timings, true)}</table></div>` : ""}
      ${
  open
    ? `<div class="hint hjson-hint">Bôi đen các dòng cần, Ctrl+C rồi dán vào JSON bên trái. Trường bị trùng sẽ báo lỗi.</div>
      <pre class="hjson">${esc(histJson(it.body))}</pre>`
    : ""
}
    </div>`;
    })
    .join("");
}
$("histList").addEventListener("click", async (e) => {
  const b = e.target.closest("[data-act]");
  if (!b) return;
  e.preventDefault();
  const it = histItems.find((x) => String(x.id) === b.dataset.id);
  if (!it) return;
  const act = b.dataset.act;
  if (act === "toggle") {
    histOpen = histOpen === it.id ? null : it.id;
    renderHistory();
    return;
  }
  if (act === "steps") {
    histSteps = histSteps === it.id ? null : it.id;
    renderHistory();
    return;
  }
  if (act === "zoom") {
    openJsonViewer(it);
    return;
  }
  if (act === "applyM") {
    applyFrom(it, APPLY.M);
    return;
  }
  if (act === "applyF") {
    applyFrom(it, APPLY.F);
    return;
  }
  const text = buildCurl(it.port, it.body);
  if (act === "curl") {
    await copyText(text);
    toast("Đã sao chép curl");
    return;
  }
  // use: ask before overwriting a curl that is being edited
  const cur = $("curlText").value.trim();
  if (cur && cur !== text.trim()) {
    const ok = await ask({
      icon: "↻",
      tone: "warn",
      title: "Ghi đè curl đang có?",
      message:
        'Curl đang soạn sẽ được lưu nháp. Bấm "↶ Lấy lại curl bị ghi đè" để quay lại bản đó.',
      details: [
        [
          "Dùng lại",
          [it.passport_number, it.visa_type, "nhà " + it.house]
            .filter(Boolean)
            .join(" · "),
        ],
        ["Lúc chạy", histTime(it.created_at)],
      ],
      okText: "Ghi đè",
      cancelText: "Huỷ",
    });
    if (!ok) return;
  }
  loadCurl(text, `Đã điền lại curl ${it.passport_number || ""}`.trim());
});
$("histQ").addEventListener("input", () => {
  clearTimeout(histTimer);
  histTimer = setTimeout(() => {
    histList.page = 1;
    loadHistory();
  }, 300);
});
// House filter: follows the house of the curl being edited; can be changed by hand.
function setHistHouse(house) {
  if ($("histHouse").value === house) return;
  $("histHouse").value = house;
  histList.page = 1;
  histOpen = histSteps = null;
  if (!$("curlCard").classList.contains("hidden")) loadHistory();
}
$("histHouse").addEventListener("change", () => {
  histList.page = 1;
  histOpen = histSteps = null;
  loadHistory();
});
$("histPrev").onclick = () => {
  if (histList.go(-1, onHistory)) histOpen = histSteps = null;
};
$("histNext").onclick = () => {
  if (histList.go(1, onHistory)) histOpen = histSteps = null;
};

// The side columns start closed (more room for the form and the case images): the buttons above the
// editor open / close them. Left: "Ảnh yêu cầu ban đầu" (+ "Curl lỗi" for ADMIN), right: "Lịch sử curl".
function setCurlSide(which, open) {
  const left = which === "left";
  $("curlLayout").classList.toggle(left ? "left-open" : "right-open", open);
  const btn = $(left ? "leftToggle" : "histToggle");
  btn.setAttribute("aria-expanded", open);
  btn.classList.toggle("on", open);
  if (open && !left) $("histQ").focus({ preventScroll: true });
  ivMakeRoom(); // the image column moved: the viewer follows it
}
$("leftToggle").onclick = () => setCurlSide("left", !$("curlLayout").classList.contains("left-open"));
$("histToggle").onclick = () => setCurlSide("right", !$("curlLayout").classList.contains("right-open"));
$("leftCloseBtn").onclick = () => setCurlSide("left", false);
$("histCloseBtn").onclick = () => setCurlSide("right", false);
