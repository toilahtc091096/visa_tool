// ---------- folder upload ----------
const SKIP = /(^|\/)(\.|desktop\.ini$|thumbs\.db$)/i;
let picked = []; // [{file, rel}]
let uploadedTo = ""; // "<house>|<prefix>" already uploaded
fcOn = true;
// list = [{file, top, rel}]: top = tên thư mục (điền vào ô R2), rel = đường dẫn bên trong thư mục
function setPicked(list) {
  picked = list.filter((x) => !SKIP.test(x.rel) && x.file.size > 0);
  uploadedTo = "";
  $("drop").classList.toggle("has", picked.length > 0);
  if (!picked.length) {
    $("dirInfo").textContent = "Thư mục trống hoặc không có file hợp lệ";
    runFileCheck();
    return;
  }
  if (picked[0].top) $("prefix").value = picked[0].top;
  $("dirInfo").textContent =
    `${picked[0].top ? "📂 " + picked[0].top + " · " : ""}${picked.length} file, ${mb(picked.reduce((s, x) => s + x.file.size, 0))} — sẽ tải lên khi bấm Gửi`;
  runFileCheck();
}

// ---------- kiểm tra thư mục trước khi tải lên (web/file_check.js, update.md K2) ----------
// Chạy lại khi đổi thư mục / loại visa / nhà / quan hệ. ❌ = không cho Gửi, ⚠️ = Gửi sau khi xác nhận.
// "Đổi tên" chỉ đổi tên khi tải lên R2; file trên máy giữ nguyên.
// false (lúc đầu): ❌ chỉ hỏi xác nhận như ⚠️. Khi bộ kiểm tra hết báo nhầm (update.md K2) -> true: ❌ chặn hẳn.
const FC_BLOCK_ERRORS = false;
const FC_ICON = { err: "❌", warn: "⚠️", info: "ℹ️" };
const FC_ORDER = { err: 0, warn: 1, info: 2 };
const fcExt = (rel) => (rel.match(/\.[^./]+$/) || [""])[0];
function runFileCheck() {
  renderStartSummary();
  if (!fcOn) return null;
  const box = $("fcheck");
  if (!picked.length || !window.FileCheck) {
    box.classList.add("hidden");
    setFcDetail(false);
    return null;
  }
  const r = FileCheck.checkFolder(
    picked.map((x) => ({ rel: x.rel, size: x.file.size })),
    { visa: $("visa").value, house: $("house").value, relation: relationValue },
  );
  const head = r.errors
    ? `<div class="fc-head err">❌ ${r.errors} lỗi nên sửa${r.warns ? ` · ⚠️ ${r.warns} cảnh báo` : ""} — ${FC_BLOCK_ERRORS ? "chưa Gửi được" : "Gửi sẽ hỏi xác nhận"}</div>`
    : r.warns
      ? `<div class="fc-head warn">⚠️ ${r.warns} cảnh báo — xem lại trước khi Gửi</div>`
      : `<div class="fc-head ok">✅ Tên file ổn (${picked.length} file, visa ${esc($("visa").value)}, nhà ${esc($("house").value)})</div>`;
  const folder = [...r.folder]
    .sort((a, b) => FC_ORDER[a.level] - FC_ORDER[b.level])
    .map((i) => `<li class="${i.level}">${FC_ICON[i.level]} ${esc(i.msg)}</li>`);
  const files = r.files
    .map((f, idx) => ({ f, idx }))
    .filter(({ f }) => f.issues.length)
    .sort((a, b) => FC_ORDER[a.f.level] - FC_ORDER[b.f.level])
    .flatMap(({ f, idx }) =>
      f.issues.map((i) => {
        const btn = i.fix
          ? `<button type="button" class="secondary fc-fix" data-i="${idx}" data-fix="${esc(i.fix)}">Đổi tên → ${esc(i.fix + fcExt(f.rel))}</button>`
          : "";
        return `<li class="${i.level}">${FC_ICON[i.level]} <span class="fc-file">${esc(f.rel)}</span>: ${esc(i.msg)}${btn}</li>`;
      }),
    );
  const okCount = r.files.filter((f) => !f.issues.length).length;
  // Tóm tắt: các file sẽ tải lên là gì (theo tên, như n8n sẽ hiểu). File cơ bản: chỉ đếm, tên ở tooltip.
  const sum = (r.summary || [])
    .map((g) => {
      const list = g.files.some((f) => f.what)
        ? ": " +
          g.files
            .map((f) => `<span class="fc-file">${esc(f.name.replace(/\.[^.]+$/, ""))}</span>${f.what ? ` <span class="hint">${esc(f.what)}</span>` : ""}`)
            .join(" · ")
        : "";
      const note = g.note ? ` <span class="hint">— ${esc(g.note)}</span>` : "";
      const tip = g.files.some((f) => f.what) ? "" : ` title="${esc(g.files.map((f) => f.name).join("\n"))}"`;
      return `<div${tip}><b>${esc(g.label)} (${g.files.length})</b>${list}${note}</div>`;
    })
    .join("");
  // right panel: everything (groups, every error / warning, Đổi tên)
  $("fcDetailBody").innerHTML =
    head +
    (sum ? `<div class="fc-sum">${sum}</div>` : "") +
    (folder.length || files.length ? `<ul>${[...folder, ...files].join("")}</ul>` : "") +
    (files.length
      ? `<div class="hint" style="margin-top:6px">${okCount} file khác ổn. "Đổi tên" chỉ đổi tên khi tải lên, file trên máy giữ nguyên.</div>`
      : "");
  // box in the form: fixed height — head + "Xem chi tiết", file count per group, the first problem
  const counts = (r.summary || []).map((g) => `${esc(g.label)} ${g.files.length}`).join(" · ");
  const first =
    [...r.folder, ...r.files.flatMap((f) => f.issues.map((i) => ({ ...i, msg: `${f.rel}: ${i.msg}` })))]
      .filter((i) => i.level === "err" || i.level === "warn")
      .sort((a, b) => FC_ORDER[a.level] - FC_ORDER[b.level])[0];
  box.innerHTML =
    `<div class="fc-top">${head}<button type="button" class="secondary mini fc-more">Xem chi tiết ›</button></div>` +
    `<div class="fc-line hint" title="${esc(counts)}">${counts || "&nbsp;"}</div>` +
    `<div class="fc-line ${first ? first.level : "hint"}" title="${esc(first ? first.msg : "")}">${
      first ? `${FC_ICON[first.level]} ${esc(first.msg)}` : "Không có lỗi hay cảnh báo."
    }</div>`;
  box.classList.remove("hidden");
  return r;
}
function setFcDetail(open) {
  $("fcDetail").classList.toggle("hidden", !open);
}
$("fcheck").addEventListener("click", (e) => {
  if (e.target.closest(".fc-more")) setFcDetail(true);
});
$("fcDetailClose").onclick = () => setFcDetail(false);
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("fcDetail").classList.contains("hidden") && $("imgView").classList.contains("hidden"))
    setFcDetail(false);
});
$("fcDetailBody").addEventListener("click", (e) => {
  const b = e.target.closest(".fc-fix");
  const x = b && picked[Number(b.dataset.i)];
  if (!x) return;
  const dir = x.rel.includes("/") ? x.rel.slice(0, x.rel.lastIndexOf("/") + 1) : "";
  const rel = dir + b.dataset.fix + fcExt(x.rel);
  if (picked.some((y) => y !== x && y.rel.toLowerCase() === rel.toLowerCase())) {
    toast(`Đã có file ${rel} — đổi tên khác hoặc bỏ bớt 1 file`);
    return;
  }
  toast(`Đổi tên khi tải lên: ${x.rel} → ${rel}`);
  x.rel = rel;
  uploadedTo = "";
  runFileCheck();
});
["visa", "house"].forEach((id) => $(id).addEventListener("change", runFileCheck));

$("dir").addEventListener("change", () => {
  setPicked(
    [...$("dir").files].map((f) => {
      const parts = (f.webkitRelativePath || f.name).split("/");
      return {
        file: f,
        top: parts.length > 1 ? parts[0] : "",
        rel: parts.slice(1).join("/") || f.name,
      };
    }),
  );
});

// Đọc cả cây thư mục khi kéo thả (Chrome/Edge/Firefox: webkitGetAsEntry)
function readAllEntries(dirEntry) {
  const reader = dirEntry.createReader();
  return new Promise((resolve, reject) => {
    const all = [];
    const next = () =>
      reader.readEntries((batch) => {
        if (!batch.length) resolve(all);
        else {
          all.push(...batch);
          next();
        }
      }, reject);
    next();
  });
}
async function walk(entry, path, top, out) {
  if (entry.isFile) {
    const file = await new Promise((res, rej) => entry.file(res, rej));
    out.push({ file, top, rel: path + file.name });
  } else if (entry.isDirectory) {
    for (const child of await readAllEntries(entry))
      await walk(child, path + entry.name + "/", top, out);
  }
}
const drop = $("drop");
drop.addEventListener("click", (e) => {
  if (!e.target.closest("#dirClear")) $("dir").click();
});
// × : drop the picked folder (the R2 folder name filled from it goes too)
$("dirClear").onclick = (e) => {
  e.stopPropagation();
  const top = picked[0] && picked[0].top;
  if (top && $("prefix").value.trim() === top) $("prefix").value = "";
  $("dir").value = "";
  setPicked([]);
  $("dirInfo").textContent = "";
  $("upBox").classList.add("hidden");
};
drop.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    $("dir").click();
  }
});
["dragenter", "dragover"].forEach((ev) =>
  drop.addEventListener(ev, (e) => {
    e.preventDefault();
    drop.classList.add("over");
  }),
);
["dragleave", "dragend"].forEach((ev) =>
  drop.addEventListener(ev, (e) => {
    if (!drop.contains(e.relatedTarget)) drop.classList.remove("over");
  }),
);
drop.addEventListener("drop", async (e) => {
  e.preventDefault();
  drop.classList.remove("over");
  const entries = [...(e.dataTransfer.items || [])]
    .map((it) => it.webkitGetAsEntry && it.webkitGetAsEntry())
    .filter(Boolean);
  const out = [];
  try {
    $("dirInfo").textContent = "Đang đọc thư mục…";
    if (entries.length === 1 && entries[0].isDirectory) {
      // Thả 1 thư mục: tên thư mục = thư mục trên R2, file giữ đường dẫn bên trong
      for (const child of await readAllEntries(entries[0]))
        await walk(child, "", entries[0].name, out);
    } else if (entries.length) {
      for (const en of entries) await walk(en, "", "", out);
    } else {
      [...e.dataTransfer.files].forEach((f) =>
        out.push({ file: f, top: "", rel: f.name }),
      );
    }
    setPicked(out);
    if (out.length && !out[0].top)
      toast("Đã nhận file lẻ — nhớ gõ tên thư mục trên R2");
  } catch (err) {
    $("dirInfo").textContent = "Không đọc được thư mục: " + err.message;
  }
});
// Thả nhầm ra ngoài vùng thì trình duyệt không mở file
["dragover", "drop"].forEach((ev) =>
  window.addEventListener(ev, (e) => {
    if (!drop.contains(e.target)) e.preventDefault();
  }),
);
["house", "prefix"].forEach((id) =>
  $(id).addEventListener("input", () => {
    uploadedTo = "";
  }),
);
$("house").addEventListener("change", () => {
  uploadedTo = "";
});

async function uploadPicked() {
  const house = $("house").value,
    prefix = $("prefix").value.trim();
  const stat = await api("/web/folder-stat", {
    house,
    source_prefix: prefix,
  });
  if (
    stat.files > 0 &&
    !(await ask({
      tone: "warn",
      title: "Thư mục trên R2 đã có file",
      message:
        "Tải thêm sẽ để chung với các file đang có. Nếu là hồ sơ khác, hãy đổi tên thư mục.",
      details: [
        ["Nhà", house],
        ["Thư mục", prefix],
        ["Đang có", `${stat.files} file`],
        [
          "Sẽ tải thêm",
          `${picked.length} file, ${mb(picked.reduce((a, x) => a + x.file.size, 0))}`,
        ],
      ],
      okText: "Vẫn tải thêm",
      cancelText: "Huỷ",
    }))
  ) {
    throw new Error("Đã huỷ tải lên");
  }
  $("upBox").classList.remove("hidden");
  let done = 0;
  const total = picked.length;
  const tick = () => {
    $("upBar").style.width = `${((100 * done) / total).toFixed(0)}%`;
    $("upText").textContent = `Đã tải ${done}/${total} file`;
  };
  tick();
  const queue = [...picked];
  const worker = async () => {
    while (queue.length) {
      const x = queue.shift();
      const fd = new FormData();
      fd.append("house", house);
      fd.append("source_prefix", prefix);
      fd.append("relative_path", x.rel);
      fd.append("file", x.file);
      try {
        await api("/web/upload", fd, true);
      } catch (e) {
        throw new Error(`Lỗi tải "${x.rel}": ${e.message}`);
      }
      done++;
      tick();
    }
  };
  await Promise.all([worker(), worker(), worker()]);
  uploadedTo = `${house}|${prefix}`;
}
