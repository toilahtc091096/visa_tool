// ---------- bio token (with the Tampermonkey script services/bio_token.py serves) ----------
let tokenPoll = null;
const scriptInstalled = () =>
  !!document.documentElement.getAttribute("data-visa-token-script");
function openTokenCard(house) {
  if (house) $("tHouse").value = house;
  $("tokenInstall").classList.toggle("hidden", scriptInstalled());
  $("tokenCard").classList.remove("hidden");
  $("tokenCard").scrollIntoView({ behavior: "smooth", block: "start" });
}
function stopTokenPoll() {
  clearInterval(tokenPoll);
  tokenPoll = null;
}
$("tokenBtn").onclick = () =>
  $("tokenCard").classList.contains("hidden")
    ? openTokenCard()
    : $("tokenCard").classList.add("hidden");
$("tokenClose").onclick = () => {
  stopTokenPoll();
  $("tokenCard").classList.add("hidden");
};
$("tOpen").onclick = async () => {
  // Not seen on this page does not always mean not installed: open anyway, the bio tab
  // shows "Visa tool: …" at the top when the script runs there.
  if (!scriptInstalled()) $("tokenInstall").classList.remove("hidden");
  stopTokenPoll();
  const house = $("tHouse").value;
  const tab = window.open("about:blank", "_blank"); // open now (in the click) so the browser does not block it
  show($("tokenMsg"), `Đang mở trang đăng nhập cho nhà ${house}…`, true);
  try {
    const r = await api("/web/bio/start", { house });
    // hand the ticket to the script (its storage is shared with the bio tab), then open
    const root = document.documentElement;
    root.setAttribute("data-visa-tool-ticket", r.ticket);
    for (
      let i = 0;
      i < 15 &&
      root.getAttribute("data-visa-tool-ticket-ack") !== r.ticket;
      i++
    )
      await new Promise((ok) => setTimeout(ok, 200));
    if (tab) tab.location.href = r.open_url;
    else window.open(r.open_url, "_blank");
    show(
      $("tokenMsg"),
      `Nhà ${house}: tab đăng nhập đã mở. Làm bước xác minh rồi đăng nhập trên tab đó…\n` +
        'Tab bio phải hiện dòng xanh "Visa tool: …" ở đầu trang; không thấy thì script chưa chạy (xem Tampermonkey → Dashboard).',
      true,
    );
    const t0 = Date.now();
    tokenPoll = setInterval(async () => {
      try {
        const st = await api(`/web/bio/ticket/${r.ticket}/status`);
        const wait = mmss((Date.now() - t0) / 1000);
        if (st.state === "done") {
          stopTokenPoll();
          show(
            $("tokenMsg"),
            `✓ ${st.message}. Các curl của nhà ${house} dùng token mới.`,
            true,
          );
          toast(`Đã cập nhật token nhà ${house}`);
          checkAllTokens();
        } else if (st.state === "expired") {
          stopTokenPoll();
          show($("tokenMsg"), st.message, false);
        } else if (
          st.message.startsWith("Đang chờ đăng nhập") &&
          Date.now() - t0 > 15000
        ) {
          // the bio tab never asked for the account: the script did not run there
          show(
            $("tokenMsg"),
            [
              `Nhà ${house} · ${wait} · Tab bio chưa báo về server.`,
              '• Tab bio có dòng xanh "Visa tool: …" ở đầu trang không? Không có: script chưa chạy trên trang bio ' +
                "(Tampermonkey → Dashboard: script phải bật, bản mới nhất; bấm biểu tượng Tampermonkey trên tab bio xem script có được liệt kê).",
              "• Có dòng đỏ: chụp gửi lại.",
              '• Cần ngay: đăng nhập xong dùng "Cách thủ công" bên dưới.',
            ].join("\n"),
            false,
          );
        } else {
          show(
            $("tokenMsg"),
            `Nhà ${house} · ${wait} · ${st.message}`,
            true,
          );
        }
      } catch (e) {
        stopTokenPoll();
        show($("tokenMsg"), e.message, false);
      }
    }, 2000);
  } catch (e) {
    try {
      if (tab) tab.close();
    } catch (_) {}
    show($("tokenMsg"), e.message, false);
  }
};
$("tCheck").onclick = async () => {
  const b = $("tCheck");
  b.disabled = true;
  show(
    $("tokenMsg"),
    `Đang kiểm tra token nhà ${$("tHouse").value}…`,
    true,
  );
  try {
    const r = await api(
      "/web/bio/check?house=" + encodeURIComponent($("tHouse").value),
    );
    show(
      $("tokenMsg"),
      `Nhà ${$("tHouse").value}: ${r.valid ? "✓ token đang dùng được" : "✗ " + r.message + ' — bấm "Mở trang đăng nhập"'}`,
      !!r.valid,
    );
  } catch (e) {
    show($("tokenMsg"), e.message, false);
  }
  b.disabled = false;
};
// Copy: navigator.clipboard needs https; the page is http, so fall back to a hidden textarea.
function copyText(text) {
  try {
    if (navigator.clipboard && window.isSecureContext)
      return navigator.clipboard.writeText(text);
  } catch (e) {}
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.setAttribute("readonly", "");
  ta.style.cssText = "position:fixed;left:-9999px;top:0";
  document.body.appendChild(ta);
  ta.select();
  const ok = document.execCommand("copy");
  ta.remove();
  return ok
    ? Promise.resolve()
    : Promise.reject(new Error("Trình duyệt không cho chép"));
}
async function currentToken(house) {
  return (
    (await api("/web/bio/token?house=" + encodeURIComponent(house)))
      .authorization || ""
  );
}
$("tCopy").onclick = async () => {
  const house = $("tHouse").value;
  try {
    const token = await currentToken(house);
    if (!token) {
      show(
        $("tokenMsg"),
        `Nhà ${house} chưa có token — bấm "Mở trang đăng nhập"`,
        false,
      );
      return;
    }
    await copyText(token);
    show(
      $("tokenMsg"),
      `Đã chép token nhà ${house} (…${token.slice(-10)})`,
      true,
    );
    toast("Đã chép token");
  } catch (e) {
    show($("tokenMsg"), e.message, false);
  }
};
$("tManualSave").onclick = async () => {
  const b = $("tManualSave");
  b.disabled = true;
  show(
    $("tokenMsg"),
    `Đang kiểm tra và lưu token nhà ${$("tHouse").value}…`,
    true,
  );
  try {
    const r = await api("/web/bio/manual", {
      house: $("tHouse").value,
      value: $("tManual").value,
    });
    show(
      $("tokenMsg"),
      `✓ Đã cập nhật token nhà ${r.house}. Các curl của nhà này dùng token mới.`,
      true,
    );
    $("tManual").value = "";
    toast(`Đã cập nhật token nhà ${r.house}`);
    checkAllTokens();
  } catch (e) {
    show($("tokenMsg"), e.message, false);
  }
  b.disabled = false;
};
// /run error that looks like an expired / missing token
const TOKEN_ERR =
  /token|authori[sz]|unauthori|401|login|đăng nhập|登录|过期|认证|令牌/i;

// "Làm mới": the start form back to how it is when the page opens, except the house (staff often do several cases of one house in a row).
function resetStartForm() {
  picked = [];
  uploadedTo = "";
  runFileCheck();
  $("dir").value = "";
  $("dirInfo").textContent = "";
  $("drop").classList.remove("has", "over");
  $("upBox").classList.add("hidden");
  $("upBar").style.width = "0";
  $("upText").textContent = "";
  $("visa").selectedIndex = 0;
  $("days").value = "";
  $("months").value = "";
  $("entries").value = "";
  $("payMobile").value = ""; // the last 10 sent stay offered in the field
  $("inviterPhone").value = "";
  pickRelation(null);
  onVisa();
  $("prefix").value = "";
  setReqImage(null);
  clear($("startMsg"));
  // progress of the previous run (the run itself goes on; Quản trị still lists it)
  stopWatch();
  ls.set("visa_web_job", "");
  $("jobCard").classList.add("hidden");
  renderStartSummary();
}
$("resetBtn").onclick = () => {
  if ($("startBtn").disabled) {
    toast("Đang tải lên / đang gửi — chờ xong rồi hãy làm mới");
    return;
  }
  resetStartForm();
  checkAllTokens();
  toast("Đã làm mới");
};

// ---------- token of every house (each house keeps its own token file on the server) ----------
// One chip per house: ✓ usable, ✗ not (click -> "Lấy token" for that house). Two houses on the
// same token file would overwrite each other's token: that is reported too.
let tokChecking = false,
  tokRes = {};
function drawTokens() {
  const houses = [...$("tHouse").options]
    .map((o) => o.value)
    .filter(Boolean);
  const files = {};
  houses.forEach((h) => {
    const f = tokRes[h] && tokRes[h].token_file;
    if (f) (files[f] = files[f] || []).push(h);
  });
  const shared = Object.entries(files).filter(([, hs]) => hs.length > 1);
  const cur = $("house").value; // the house chosen in the form: marked
  $("tokStatus").innerHTML =
    '<span class="hint">Token:</span>' +
    houses
      .map((h) => {
        const r = tokRes[h],
          mark = h === cur ? " cur" : "";
        if (!r)
          return `<span class="tok-chip wait${mark}">${esc(h)} …</span>`;
        if (r.valid)
          return `<span class="tok-chip ok${mark}" title="${esc(r.message || "Token dùng được")}">${esc(h)} ✓</span>`;
        return `<button type="button" class="tok-chip bad${mark}" data-house="${esc(h)}" title="${esc(r.message || "")} — bấm để lấy token nhà ${esc(h)}">${esc(h)} ✗ ${esc(r.short || "hết hạn")}</button>`;
      })
      .join("") +
    shared
      .map(
        ([f, hs]) =>
          `<span class="tok-warn">⚠ Nhà ${esc(hs.join(", "))} dùng chung file token ${esc(f)}: lấy token nhà này sẽ đè nhà kia — sửa TOKEN_FILE_NAME trong .env của các nhà đó.</span>`,
      )
      .join("");
}
$("house").addEventListener("change", drawTokens);
async function checkAllTokens() {
  if (tokChecking || !key) return;
  tokChecking = true;
  const houses = [...$("tHouse").options]
    .map((o) => o.value)
    .filter(Boolean);
  tokRes = {};
  const res = tokRes;
  const draw = drawTokens;
  draw();
  await Promise.all(
    houses.map(async (h) => {
      try {
        const r = await api(
          "/web/bio/check?house=" + encodeURIComponent(h),
        );
        res[h] = {
          ...r,
          short: r.valid
            ? ""
            : /chưa có/i.test(r.message || "")
              ? "chưa có"
              : "hết hạn",
        };
      } catch (e) {
        res[h] = { valid: false, message: e.message, short: "lỗi" };
      }
      draw();
    }),
  );
  tokChecking = false;
}
$("tokStatus").addEventListener("click", (e) => {
  const b = e.target.closest(".tok-chip.bad");
  if (b) openTokenCard(b.dataset.house);
});
