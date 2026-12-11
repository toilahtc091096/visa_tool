// ---------- "Ảnh yêu cầu ban đầu" on the start form (optional) ----------
// One image: picked, dropped or pasted (Ctrl+V anywhere on the start tab). Big photos are scaled
// down to 2000 px JPEG before upload; it is sent right after /web/start, tied to the job.
let reqBlob = null,
  reqUrl = "";
function setReqImage(blob) {
  if (reqUrl) URL.revokeObjectURL(reqUrl);
  reqBlob = blob;
  reqUrl = blob ? URL.createObjectURL(blob) : "";
  $("reqImg").src = reqUrl;
  $("reqInfo").textContent = blob ? `${mb(blob.size)}` : "";
  $("reqEmpty").classList.toggle("hidden", !!blob);
  $("reqPreview").classList.toggle("hidden", !blob);
  $("reqDrop").classList.toggle("has", !!blob);
  // small tab (narrow screens): the thumbnail once there is an image
  $("reqThumb").src = reqUrl;
  $("reqThumb").classList.toggle("hidden", !blob);
  $("reqTabIcon").classList.toggle("hidden", !!blob);
}
// narrow screens: open / close the request image panel beside the small tab
function setReqDock(open) {
  $("reqDock").classList.toggle("open", open);
  $("reqTab").setAttribute("aria-expanded", String(open));
}
$("reqTab").onclick = () => setReqDock(!$("reqDock").classList.contains("open"));
$("reqPanelClose").onclick = () => setReqDock(false);
// dragging an image over the closed tab opens the panel, so it can be dropped there
$("reqTab").addEventListener("dragenter", () => setReqDock(true));
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && $("reqDock").classList.contains("open") && $("imgView").classList.contains("hidden"))
    setReqDock(false);
});
async function shrinkImage(file) {
  const MAX_SIDE = 2000;
  try {
    const bmp = await createImageBitmap(file);
    const scale = Math.min(1, MAX_SIDE / Math.max(bmp.width, bmp.height));
    if (scale === 1 && file.size <= 1.5 * 1024 * 1024) {
      bmp.close();
      return file;
    }
    const c = document.createElement("canvas");
    c.width = Math.round(bmp.width * scale);
    c.height = Math.round(bmp.height * scale);
    c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
    bmp.close();
    const out = await new Promise((ok) =>
      c.toBlob(ok, "image/jpeg", 0.85),
    );
    return out && out.size < file.size ? out : file;
  } catch (e) {
    return file;
  }
}
async function takeReqFile(file) {
  if (!file) return;
  if (!/^image\/(jpeg|png|webp|gif)$/.test(file.type)) {
    toast("Ảnh yêu cầu: chỉ nhận JPG, PNG, WEBP, GIF");
    return;
  }
  const img = await shrinkImage(file);
  if (img.size > 5 * 1024 * 1024) {
    toast("Ảnh yêu cầu lớn hơn 5 MB");
    return;
  }
  setReqImage(img);
}
$("reqDrop").addEventListener("click", (e) => {
  if (e.target.closest("#reqRemove")) return;
  // the image itself: show it big (the drop around it still picks another image)
  if (e.target.closest("#reqImg") && reqUrl) {
    openImgView(reqUrl, "Ảnh yêu cầu ban đầu", "half");
    return;
  }
  $("reqFile").click();
});
$("reqDrop").addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    $("reqFile").click();
  }
});
$("reqFile").addEventListener("change", () => {
  takeReqFile($("reqFile").files[0]);
  $("reqFile").value = "";
});
$("reqRemove").onclick = (e) => {
  e.stopPropagation();
  setReqImage(null);
};
$("reqDrop").addEventListener("dragover", (e) => {
  e.preventDefault();
  $("reqDrop").classList.add("over");
});
$("reqDrop").addEventListener("dragleave", () =>
  $("reqDrop").classList.remove("over"),
);
$("reqDrop").addEventListener("drop", (e) => {
  e.preventDefault();
  $("reqDrop").classList.remove("over");
  takeReqFile(
    [...(e.dataTransfer.files || [])].find((f) =>
      f.type.startsWith("image/"),
    ),
  );
});
// Ctrl+V of an image anywhere on the start tab (text pastes into inputs work as usual)
document.addEventListener("paste", (e) => {
  if (
    $("startCard").classList.contains("hidden") ||
    $("app").classList.contains("hidden")
  )
    return;
  const item = [...(e.clipboardData?.items || [])].find(
    (x) => x.kind === "file" && x.type.startsWith("image/"),
  );
  if (!item) return;
  e.preventDefault();
  takeReqFile(item.getAsFile());
  toast("Đã dán ảnh yêu cầu");
});

$("startBtn").onclick = async () => {
  const b = $("startBtn");
  b.disabled = true;
  clear($("startMsg"));
  try {
    if ($("relation").value.trim() && !relationValue)
      throw new Error(
        "Chọn quan hệ trong danh sách gợi ý (gõ rồi bấm vào một dòng)",
      );
    const needPhone = phoneRequired.includes($("visa").value);
    if (
      needPhone &&
      (!$("inviterPhone").value.trim() || !$("payMobile").value.trim())
    )
      throw new Error(
        "Điền 2 số điện thoại: người mời (bên Trung) và người được mời (bên Việt)",
      );
    const needUpload =
      picked.length &&
      uploadedTo !== `${$("house").value}|${$("prefix").value.trim()}`;
    const fc = needUpload ? runFileCheck() : null;
    if (fc && fc.errors && FC_BLOCK_ERRORS) {
      setFcDetail(true);
      throw new Error(
        `Thư mục còn ${fc.errors} lỗi (❌ trong khung kiểm tra dưới ô thư mục) — sửa rồi Gửi lại`,
      );
    }
    // always confirm: summary of the form (+ folder errors / warnings); × / Sửa lại = back to the form
    const bad = fc && (fc.errors || fc.warns);
    if (
      !(await ask({
        icon: bad ? "!" : "➤",
        tone: !bad ? "info" : fc.errors ? "danger" : "warn",
        title: !bad
          ? "Xác nhận gửi hồ sơ?"
          : fc.errors
            ? "Thư mục còn lỗi — vẫn gửi?"
            : "Thư mục còn cảnh báo — vẫn gửi?",
        message:
          startSummaryLine() +
          (!bad
            ? ""
            : fc.errors
              ? " Các dòng ❌ trong kiểm tra thư mục: hệ thống có thể không nhận đúng file."
              : " Xem lại các dòng ⚠️ trong kiểm tra thư mục."),
        details: [
          ...startSummaryRows(),
          ["Lỗi thư mục", fc && fc.errors ? `${fc.errors}` : ""],
          ["Cảnh báo thư mục", fc && fc.warns ? `${fc.warns}` : ""],
        ],
        okText: bad ? "Vẫn gửi" : "Gửi",
        cancelText: "Sửa lại",
      }))
    ) {
      if (bad) setFcDetail(true);
      b.disabled = false;
      b.textContent = "Gửi";
      return;
    }
    if (needUpload) {
      b.textContent = "Đang tải lên…";
      await uploadPicked();
    }
    b.textContent = "Đang gửi…";
    const r = await api("/web/start", {
      house: $("house").value,
      visa_code: $("visa").value,
      days: $("days").value.trim(),
      months: $("months").value.trim(),
      entries: $("entries").value,
      relation: relationValue,
      source_prefix: $("prefix").value,
      inviter_phone: needPhone ? $("inviterPhone").value.trim() : "",
      phone: $("payMobile").value.trim(),
    });
    // the request image goes with the job; if it fails the case still runs
    let reqWarn = "";
    if (reqBlob) {
      b.textContent = "Đang lưu ảnh yêu cầu…";
      const fd = new FormData();
      fd.append(
        "file",
        reqBlob,
        reqBlob.name ||
          `yeu-cau.${(reqBlob.type.split("/")[1] || "jpg").replace("jpeg", "jpg")}`,
      );
      try {
        await api(
          `/web/job/${encodeURIComponent(r.job_id)}/request-image`,
          fd,
          true,
        );
      } catch (e) {
        reqWarn = `Hồ sơ đã gửi, nhưng chưa lưu được ảnh yêu cầu: ${e.message}`;
      }
    }
    // the form stays as it is after Gửi (folder, R2 folder, choices, request image): only "Làm mới" clears it.
    // uploadedTo stays set, so sending the same house + folder again does not upload the files twice.
    rememberPhone($("payMobile").value);
    rememberRecent("days", $("days").value);
    watchJob(r.job_id);
    // after Gửi (files already on R2): bring the timer / steps card into view
    requestAnimationFrame(() =>
      $("jobCard").scrollIntoView({ behavior: "smooth", block: "start" }),
    );
    if (reqWarn) show($("startMsg"), reqWarn, false);
  } catch (e) {
    show($("startMsg"), e.message, false);
  }
  b.disabled = false;
  b.textContent = "Gửi";
};
