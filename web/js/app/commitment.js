// ---------- Cam kết (any user): pick a template, fill its fields, signature image -> PDF ----------
// The templates and their fields come from the server (generate_file/commitment.py).
let cmTemplates = [],
  cmValues = {}, // key -> typed value; kept when switching template (same key = same field)
  cmSig = null, // signature image (File)
  cmSigUrl = "",
  cmPdfUrl = "",
  cmPdfName = "",
  cmSeq = 0; // a PDF answered after the form was cleared / logged out is dropped

async function commitLoad() {
  if (cmTemplates.length) return;
  try {
    cmTemplates = (await api("/web/commitment/templates")).templates;
    fill($("cmTemplate"), cmTemplates.map((t) => ({ value: t.key, label: t.label })));
    commitDraw();
  } catch (e) {
    show($("cmMsg"), e.message, false);
  }
}
function commitDraw() {
  const t = cmTemplates.find((x) => x.key === $("cmTemplate").value);
  if (!t) return;
  $("cmFields").innerHTML = t.fields
    .map((f) => {
      const id = `cm_${f.key}`,
        value = cmValues[f.key] ?? f.default,
        attrs = `id="${id}" data-key="${esc(f.key)}" data-type="${f.type}"`,
        hint = f.optional ? "không bắt buộc" : f.type === "date" ? "dd/mm/yyyy" : "";
      let input;
      if (f.type === "area") input = `<textarea ${attrs} rows="3" maxlength="600">${esc(value)}</textarea>`;
      else if (f.type === "select")
        input = `<select ${attrs}>${f.options.map((o) => `<option${o === value ? " selected" : ""}>${esc(o)}</option>`).join("")}</select>`;
      else
        input = `<input ${attrs} value="${esc(value)}" autocomplete="off" maxlength="200" placeholder="${esc(f.placeholder || "")}"${f.type === "date" ? ' inputmode="numeric"' : ""}${f.upper ? ' class="cm-upper"' : ""} />`;
      return `<div class="${f.type === "area" ? "cm-wide" : ""}"><label for="${id}">${esc(f.label)}${hint ? ` <span class="hint">${hint}</span>` : ""}</label>${input}</div>`;
    })
    .join("");
}
// the PDF on screen no longer matches the form
function commitPdfClear() {
  cmSeq++;
  if (cmPdfUrl) URL.revokeObjectURL(cmPdfUrl);
  cmPdfUrl = cmPdfName = "";
  $("cmPdf").removeAttribute("src");
  $("cmResult").classList.add("hidden");
  clear($("cmMsg"));
}
function commitSig(file) {
  if (file && !/^image\/(jpeg|png|webp)$/.test(file.type)) {
    toast("Ảnh chữ ký: chỉ nhận JPG, PNG, WEBP");
    return;
  }
  if (file && file.size > 10 * 1024 * 1024) {
    toast("Ảnh chữ ký lớn hơn 10 MB");
    return;
  }
  if (cmSigUrl) URL.revokeObjectURL(cmSigUrl);
  cmSig = file || null;
  cmSigUrl = file ? URL.createObjectURL(file) : "";
  if (file) $("cmSigImg").src = cmSigUrl;
  else $("cmSigImg").removeAttribute("src");
  $("cmSigImg").classList.toggle("hidden", !file);
  $("cmSigEmpty").classList.toggle("hidden", !!file);
  $("cmSigRemove").classList.toggle("hidden", !file);
  commitPdfClear();
}
function commitClear() {
  cmValues = {};
  commitSig(null);
  commitDraw();
}
// after logout: nothing of the last user's customer stays on the page
function commitReset() {
  commitClear();
  cmTemplates = [];
  $("cmFields").innerHTML = "";
}
async function commitCreate() {
  const b = $("cmCreate");
  commitPdfClear();
  const seq = cmSeq;
  const values = {};
  $("cmFields")
    .querySelectorAll("[data-key]")
    .forEach((el) => (values[el.dataset.key] = el.value));
  const fd = new FormData();
  fd.append("template", $("cmTemplate").value);
  fd.append("values", JSON.stringify(values));
  if (cmSig) fd.append("signature", cmSig, cmSig.name || "chu-ky.png");
  b.disabled = true;
  b.textContent = "Đang tạo PDF…";
  try {
    const res = await fetch("/web/commitment/pdf", { method: "POST", headers: { "X-Api-Key": key }, body: fd });
    if (!res.ok) {
      if (res.status === 401) logout();
      const d = await res.json().catch(() => ({}));
      throw new Error((d.detail && d.detail.error) || `Lỗi ${res.status}`);
    }
    const blob = await res.blob();
    if (seq === cmSeq) {
      cmPdfUrl = URL.createObjectURL(blob);
      cmPdfName = (/filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") || "") || [])[1] || "cam-ket.pdf";
      $("cmPdf").src = cmPdfUrl;
      $("cmDownload").href = cmPdfUrl;
      $("cmDownload").download = cmPdfName;
      $("cmOpen").href = cmPdfUrl;
      $("cmResult").classList.remove("hidden");
      $("cmResult").scrollIntoView({ behavior: "smooth", block: "start" });
    }
  } catch (e) {
    if (seq === cmSeq) show($("cmMsg"), e.message, false);
  }
  b.disabled = false;
  b.textContent = "Tạo PDF";
}

$("cmTemplate").addEventListener("change", () => {
  commitPdfClear();
  commitDraw();
});
$("cmFields").addEventListener("input", (e) => {
  if (!e.target.dataset.key) return;
  cmValues[e.target.dataset.key] = e.target.value;
  commitPdfClear();
});
// 12122005 -> 12/12/2005 on leaving a date field
$("cmFields").addEventListener("change", (e) => {
  const el = e.target;
  if (el.dataset.type !== "date") return;
  el.value = el.value.trim().replace(/^(\d{2})(\d{2})(\d{4})$/, "$1/$2/$3");
  cmValues[el.dataset.key] = el.value;
});
$("cmCreate").onclick = commitCreate;
$("cmClear").onclick = commitClear;
$("cmSigDrop").onclick = () => $("cmSigFile").click();
$("cmSigFile").addEventListener("change", () => {
  if ($("cmSigFile").files[0]) commitSig($("cmSigFile").files[0]);
  $("cmSigFile").value = "";
});
$("cmSigRemove").onclick = () => commitSig(null);
$("cmSigDrop").addEventListener("dragover", (e) => {
  e.preventDefault();
  $("cmSigDrop").classList.add("over");
});
$("cmSigDrop").addEventListener("dragleave", () => $("cmSigDrop").classList.remove("over"));
$("cmSigDrop").addEventListener("drop", (e) => {
  e.preventDefault();
  $("cmSigDrop").classList.remove("over");
  if (e.dataTransfer.files[0]) commitSig(e.dataTransfer.files[0]);
});
// Ctrl+V of an image on this tab
document.addEventListener("paste", (e) => {
  if ($("commitCard").classList.contains("hidden") || $("app").classList.contains("hidden")) return;
  const item = [...(e.clipboardData?.items || [])].find((x) => x.kind === "file" && x.type.startsWith("image/"));
  if (!item) return;
  e.preventDefault();
  commitSig(item.getAsFile());
});
