// ---------- case images (R2: passport image, edited portrait, inviter paper, invitation letter, decision, old visa, CT07 - see web_portal.case_image) ----------
const imageUrls = [];
let caseImgCur = null; // { house, passport } of the images shown
function clearCaseImages() {
  imageUrls.splice(0).forEach((u) => URL.revokeObjectURL(u));
  caseImgCur = null;
  closeImgView(); // its blob URL was just revoked
  $("curlImages").classList.add("hidden");
}
// date: the curl's old_issueDate, to show the old visa the curl was filled from.
// visa: the curl's visa_type; Q1 / Q2 / S2 also show the inviter's first paper (qmoi_1 / smoi_1).
async function showCaseImages(house, passport, date, visa) {
  clearCaseImages();
  if (!house || !passport) return;
  date = String(date || "").trim();
  visa = String(visa || "")
    .trim()
    .toUpperCase();
  caseImgCur = { house, passport, date, visa };
  const invite = /^(Q1|Q2|S2)/.test(visa);
  $("img-moi").querySelector("figcaption span").textContent =
    visa.startsWith("S") ? "smoi_1" : "qmoi_1";
  $("img-qdct").querySelector("figcaption span").textContent = visa.startsWith("F")
    ? "QĐ cử đi học (fqddh)"
    : "QĐ cử đi công tác (qdct)";
  $("curlImagesInfo").textContent =
    `· nhà ${house} · hộ chiếu ${passport}`;
  $("curlImages").classList.remove("hidden");
  $("img-moi").classList.toggle("hidden", !invite);
  // Q1 / Q2 / S2: when the applicant sent their own letter (gốc, the one uploaded), the letter made
  // from the template is kept as …_backup.pdf: show both, captions say which is which
  $("img-thumoi").querySelector("figcaption span").textContent = "Thư mời";
  $("img-thumoi_backup").classList.add("hidden");
  const kinds = [
    "passport",
    "portrait",
    ...(invite ? ["moi"] : []),
    "thumoi",
    ...(invite ? ["thumoi_backup"] : []),
    "qdct",
    "visa",
    "ct07",
  ];
  await Promise.all(
    kinds.map(async (kind) => {
      const card = $("img-" + kind),
        box = card.querySelector(".img-box"),
        dl = card.querySelector(".img-dl");
      box.innerHTML = '<span class="img-empty">Đang tải…</span>';
      dl.classList.add("hidden");
      card.classList.remove("hidden");
      try {
        const q = new URLSearchParams({ house, passport, kind });
        if (kind === "visa" && date) q.set("date", date);
        const res = await fetch("/web/case-image?" + q, {
          headers: { "X-Api-Key": key },
        });
        // no old visa / no CT07 is normal: hide the card instead of an error box
        if (res.status === 404 && card.classList.contains("img-opt")) {
          card.classList.add("hidden");
          return;
        }
        if (!res.ok) {
          let msg = `Lỗi ${res.status}`;
          try {
            const d = await res.json();
            msg = (d.detail || d).error || msg;
          } catch (e) {}
          box.innerHTML = `<span class="img-empty">${esc(msg)}</span>`;
          return;
        }
        const blob = await res.blob();
        if (kind === "thumoi_backup")
          $("img-thumoi").querySelector("figcaption span").textContent =
            "Thư mời gốc (khách đưa, đã tải lên)";
        const ext =
          {
            "image/jpeg": "jpg",
            "image/png": "png",
            "image/webp": "webp",
            "image/gif": "gif",
          }[blob.type] || "png";
        const url = URL.createObjectURL(blob);
        imageUrls.push(url);
        const img = document.createElement("img");
        img.src = url;
        img.alt = card.querySelector("figcaption span").textContent;
        img.title = "Bấm để xem ảnh lớn (khung bên phải)";
        img.onclick = () =>
          openImgView(
            url,
            `${card.querySelector("figcaption span").textContent} · ${passport}`,
            undefined,
            // one file on R2 (not stacked pages / PDF): "Cập nhật" can write it back
            res.headers.get("X-Case-Image-Single") === "1"
              ? {
                  house,
                  passport,
                  kind,
                  date: kind === "visa" ? date : "",
                  label: card.querySelector("figcaption span").textContent,
                }
              : null,
          );
        box.innerHTML = "";
        box.appendChild(img);
        dl.href = url;
        dl.download = `${passport}_${kind}.${ext}`;
        dl.classList.remove("hidden");
      } catch (e) {
        box.innerHTML = `<span class="img-empty">${esc(e.message)}</span>`;
      }
    }),
  );
}
// ---------- "Ảnh yêu cầu ban đầu" of the curl's job (curls built by n8n carry job_id) ----------
let reqViewUrl = "",
  reqViewFor = "";
// top of the left column of the curl tab; text when there is no image
function syncReqView(text) {
  const has = !!reqViewUrl;
  $("reqViewImg").classList.toggle("hidden", !has);
  $("reqView").classList.toggle("has", has);
  if (!has)
    $("reqViewInfo").textContent =
      text || "Đọc curl để xem ảnh yêu cầu của hồ sơ.";
}
function clearReqView(text) {
  if (reqViewUrl) {
    if ($("ivImg").getAttribute("src") === reqViewUrl) closeImgView();
    URL.revokeObjectURL(reqViewUrl);
  }
  reqViewUrl = "";
  reqViewFor = "";
  $("reqViewImg").removeAttribute("src");
  syncReqView(text);
}
async function showReqView(jobId, passport) {
  // WF-13 curls carry no job_id: the server finds the job from the passport in its stored curl
  const want = `${jobId}|${passport}`;
  if (want === reqViewFor && reqViewUrl) return; // same curl: keep it
  const none = "Hồ sơ này không có ảnh yêu cầu.";
  clearReqView(jobId || passport ? "Đang tải ảnh yêu cầu…" : none);
  if (!jobId && !passport) return;
  reqViewFor = want;
  try {
    const res = await fetch(
      "/web/request-image?" +
        new URLSearchParams({ job_id: jobId, passport }),
      { headers: { "X-Api-Key": key } },
    );
    if (reqViewFor !== want) return;
    if (!res.ok) {
      syncReqView(none);
      return;
    } // 404 = no image for this case (it is optional)
    const foundJob = res.headers.get("X-Job-Id") || jobId;
    const url = URL.createObjectURL(await res.blob());
    if (reqViewFor !== want) {
      URL.revokeObjectURL(url);
      return;
    } // another curl was read meanwhile
    reqViewUrl = url;
    reqViewJob = foundJob;
    $("reqViewImg").src = url;
    $("reqViewInfo").textContent =
      [passport ? "hộ chiếu " + passport : "", foundJob]
        .filter(Boolean)
        .join(" · ") + " · bấm ảnh để xem lớn";
    syncReqView();
  } catch (e) {
    if (reqViewFor === want) syncReqView(none);
  }
}
let reqViewJob = "";
$("reqViewImg").onclick = () => {
  if (reqViewUrl)
    openImgView(
      reqViewUrl,
      `Ảnh yêu cầu ban đầu · ${reqViewJob}`,
      "left",
    );
};
