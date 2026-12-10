// ---------- progress ----------
let pollTimer = null,
  clockTimer = null,
  skew = 0,
  curJob = null;
function stopWatch() {
  clearInterval(pollTimer);
  clearInterval(clockTimer);
  pollTimer = clockTimer = null;
}
// Mốc "Đã nhận" được ghi giờ trước khi DB đặt started_at vài ms -> không để ra số âm
function secs(iso) {
  return Math.max(
    0,
    (Date.parse(iso) - Date.parse(curJob.started_at)) / 1000,
  );
}

// Chỉ giữ dòng cần đọc trong tin lỗi Telegram: Bước, Lỗi, link Xem chi tiết (Job/Folder/Visa/Thời gian đã có ở tiêu đề)
function errorBox(text) {
  const lines = String(text || "")
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean);
  const get = (k) =>
    (lines.find((l) => l.startsWith(k)) || "").slice(k.length).trim();
  const step = get("Bước:"),
    err = get("Lỗi:"),
    link = get("Xem chi tiết:");
  if (!step && !err && !link)
    return `<div class="errbox">${esc(text)}</div>`;
  return (
    '<div class="errbox">' +
    (err ? `<div><b>Lỗi:</b> ${esc(err)}</div>` : "") +
    (step ? `<div><b>Bước:</b> ${esc(step)}</div>` : "") +
    (/^https?:\/\//.test(link)
      ? `<div><a href="${esc(link)}" target="_blank" rel="noopener">Xem chi tiết trong n8n ↗</a></div>`
      : "") +
    "</div>"
  );
}

function drawJob() {
  const j = curJob;
  $("jobTitle").textContent =
    `${j.job_id} · ${j.house} · ${j.visa_type} · ${j.source_prefix}`;
  const reached = {};
  (j.steps || []).forEach((s) => {
    reached[s.step] = s;
  });
  const running = j.status === "running";
  const order = STEPS.map((s) => s.step);
  const lastIdx = Math.max(
    -1,
    ...Object.keys(reached).map((k) => order.indexOf(k)),
  );
  let html = "";
  STEPS.forEach((s, i) => {
    const r = reached[s.step];
    if (r) {
      const current = running && i === lastIdx && s.step !== "done";
      // "Đã tải file" + "Đã tải 10 file" -> một dòng: dùng message nếu nó đã đủ nghĩa
      const text =
        r.message &&
        plain(r.message).startsWith(
          plain(s.label).split(" ").slice(0, 2).join(" "),
        )
          ? esc(r.message)
          : esc(s.label) +
            (r.message
              ? ` <span class="msg-inline">· ${esc(r.message)}</span>`
              : "");
      html += `<li><span>${current ? "▶" : "✔"}</span><span>${text}</span><span class="t">${s.step === "received" ? "" : mmss(secs(r.at))}</span></li>`;
    } else if (running && i === lastIdx + 1) {
      html += `<li class="next"><span>·</span><span>${esc(s.label)}</span><span class="t"></span></li>`; // chỉ hiện bước kế tiếp
    }
  });
  $("steps").innerHTML = html;
  $("jobError").innerHTML = reached.error
    ? errorBox(reached.error.message)
    : "";
  const badge = $("jobState");
  badge.textContent =
    j.status === "done"
      ? "Hoàn tất"
      : j.status === "error"
        ? "Lỗi"
        : "Đang chạy";
  badge.className = "badge " + (j.status === "running" ? "" : j.status);
  let idle = "";
  if (running) {
    // Lâu không có mốc mới: có thể n8n đã dừng mà không báo về được
    const last = (j.steps || []).slice(-1)[0];
    const idleMin = last
      ? (Date.now() + skew - Date.parse(last.at)) / 60000
      : 0;
    if (idleMin >= 15)
      idle = `${Math.floor(idleMin)} phút chưa có cập nhật — xem Telegram hoặc n8n`;
  }
  $("jobIdle").textContent = idle;
}

function tickClock() {
  if (!curJob) return;
  const end = curJob.finished_at
    ? Date.parse(curJob.finished_at)
    : Date.now() + skew;
  $("timer").textContent = mmss(
    Math.max(0, (end - Date.parse(curJob.started_at)) / 1000),
  );
}

async function poll(jobId) {
  try {
    const r = await api(`/web/job/${encodeURIComponent(jobId)}`);
    skew = Date.parse(r.now) - Date.now();
    curJob = r.job;
    drawJob();
    tickClock();
    if (curJob.status !== "running") {
      stopWatch();
      tickClock();
      if (
        curJob.status === "done" &&
        curJob.curl &&
        ls.get("visa_web_curl_loaded") !== curJob.job_id
      ) {
        ls.set("visa_web_curl_loaded", curJob.job_id);
        loadCurl(
          curJob.curl,
          `Hồ sơ ${curJob.job_id} chạy xong — đã chuyển sang tab "Chạy curl" và điền sẵn curl`,
        );
      }
    }
  } catch (e) {
    stopWatch();
    $("jobState").textContent = e.message;
  }
}

function watchJob(jobId) {
  stopWatch();
  ls.set("visa_web_job", jobId);
  $("jobCard").classList.remove("hidden");
  $("timer").textContent = "00:00";
  $("steps").innerHTML = "";
  $("jobState").textContent = "Đang tải…";
  poll(jobId);
  pollTimer = setInterval(() => poll(jobId), 3000);
  clockTimer = setInterval(tickClock, 1000);
}
$("jobClose").onclick = () => {
  stopWatch();
  ls.set("visa_web_job", "");
  $("jobCard").classList.add("hidden");
};
