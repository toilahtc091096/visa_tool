// ---------- admin: draft-status sync, one button per house ----------
const SYNC_SOURCE = {
  admin: "bấm tay",
  after_run: "sau khi chạy /run",
  scheduler: "theo lịch",
};
let syncTimer = null,
  syncHouses = [];

function syncBadge(h) {
  if (h.ok === false) return `<span class="badge error">Lỗi</span>`;
  if (h.running) return `<span class="badge run">Đang đồng bộ</span>`;
  if (!h.enabled) return `<span class="badge">Đang tắt</span>`;
  if (!h.last) return `<span class="badge">Chưa chạy</span>`;
  return h.last.ok
    ? `<span class="badge done">Xong</span>`
    : `<span class="badge error">Lỗi</span>`;
}

function syncInfo(h) {
  const note = (html, cls = "") => `<div class="sync-note ${cls}">${html}</div>`;
  const when = (html) => `<div class="sync-when">${html}</div>`;
  if (h.ok === false) return note(esc(h.error || "Không đọc được trạng thái"), "err");
  const source = (x) => esc(SYNC_SOURCE[x] || x || "");
  let out = "";
  if (h.running)
    out += when(
      `Đang chạy từ <b>${esc(h.started_at || "")}</b> · ${source(h.source)}` +
        (h.pending ? " · đã xếp thêm 1 lượt sau" : ""),
    );
  else if (!h.enabled) out += when("SYNC_DRAFT_ENABLED=0 trong .env của nhà");
  const l = h.last;
  if (!l)
    return h.running
      ? out
      : out + when("Chưa đồng bộ lần nào từ khi khởi động lại server.");
  out += when(
    `Lần cuối: <b>${esc(l.finished_at)}</b><br />${source(l.source)} · ${num(l.seconds)} giây`,
  );
  const box = (n, label) =>
    `<div class="${n ? "" : "zero"}"><b>${num(n)}</b><span>${label}</span></div>`;
  const changed = (l.matched_items || []).length;
  if (!isAdmin) {
    // staff: the server sends only their own records, no totals of the house
    out += changed
      ? `<button type="button" class="sync-mine" data-matched="${esc(h.house)}">${num(changed)} hồ sơ của bạn đổi trạng thái ›</button>`
      : `<div class="sync-mine">Không có hồ sơ nào của bạn đổi trạng thái</div>`;
    if (l.error) out += note(`Lỗi: ${esc(l.error)}`, "err");
    if (l.token_expired)
      out += note(`Token nhà ${esc(h.house)} đã hết hạn: bấm "Nhập token" rồi đồng bộ lại.`);
    else if (l.not_found)
      out += note(`${num(l.not_found)} hồ sơ của bạn không tìm thấy trên web visa của nhà này, hãy báo ADMIN.`);
    return out;
  }
  out +=
    `<div class="sync-nums">` +
    box(l.total, "Hồ sơ") +
    box(l.updated, "Cập nhật") +
    (changed
      ? `<button type="button" data-matched="${esc(h.house)}" title="Xem các hồ sơ đổi trạng thái"><b>${num(changed)}</b><span>Đổi trạng thái ›</span></button>`
      : box(0, "Đổi trạng thái")) +
    box(l.matched, "Khớp") +
    box(l.display_only, "Chỉ hiển thị") +
    box(l.skipped, "Bỏ qua") +
    `</div>`;
  if (l.error) out += note(`Lỗi: ${esc(l.error)}`, "err");
  const reasons = Object.entries(l.skip_reasons || {});
  // the "Xem / xoá" list shows only records also in another house: count those (server: not_found_deletable)
  const missing = h.running
    ? 0
    : typeof l.not_found_deletable === "number"
      ? l.not_found_deletable
      : (l.not_found_ids || []).length;
  if (reasons.length || missing)
    out += note(
      (reasons.length
        ? `Bỏ qua vì: ${reasons.map(([r, n]) => `${esc(r)} (${num(n)})`).join(", ")}`
        : "") +
        (missing
          ? `<button type="button" data-nf="${esc(h.house)}">Xem / xoá ${num(missing)} hồ sơ không tìm thấy</button>`
          : ""),
    );
  return out;
}

function renderSync(houses) {
  $("syncRows").innerHTML = houses
    .map((h) => {
      const bad = h.ok === false || (!h.running && h.last && !h.last.ok);
      return `<div class="sync-house${h.running ? " run" : bad ? " err" : ""}">
              <div class="sync-top">
                <span class="h">${esc(h.house)}</span>
                ${syncBadge(h)}
              </div>
              <div class="sync-act">
                <button type="button" class="secondary" data-token="${esc(h.house)}">Nhập token</button>
                <button type="button" class="${h.running ? "secondary" : ""}" data-sync="${esc(h.house)}"${
            h.ok === false || !h.enabled ? " disabled" : ""
          }>${h.running ? "Xếp thêm 1 lượt" : "Đồng bộ"}</button>
              </div>
              ${syncInfo(h)}
            </div>`;
    })
    .join("");
}

async function syncLoad() {
  clearTimeout(syncTimer);
  try {
    const who = key;
    const d = await api("/web/admin/sync");
    if (who !== key) return;
    // a house has just finished: the numbers and the list below are old
    const done = (d.houses || []).some(
      (h) => h.ok !== false && !h.running && syncHouses.some((x) => x.house === h.house && x.running),
    );
    syncHouses = d.houses || [];
    if (done) statsLoad().catch(adminErr);
    renderSync(syncHouses);
    // follow while a house is syncing (only when the admin tab is open)
    if ((d.houses || []).some((h) => h.running) && !$("adminCard").classList.contains("hidden"))
      syncTimer = setTimeout(syncLoad, 5000);
  } catch (e) {
    show($("syncMsg"), e.message, false);
  }
}

// ---------- records the last sync did not find with the house's account (wrong house) ----------
let nfHouse = "",
  nfIds = [];
// ADMIN ticks the records to delete (none ticked at first); the header box ticks / unticks all.
const nfPicked = () =>
  [...$("nfTable").querySelectorAll("input.nf-pick:checked")].map((c) => Number(c.value));
function nfMark() {
  const boxes = [...$("nfTable").querySelectorAll("input.nf-pick")];
  const n = boxes.filter((c) => c.checked).length;
  const all = $("nfAll");
  if (all) {
    all.checked = !!boxes.length && n === boxes.length;
    all.indeterminate = n > 0 && n < boxes.length;
  }
  boxes.forEach((c) => c.closest("tr").classList.toggle("picked", c.checked));
  $("nfDelete").textContent = n ? `Xoá ${n} hồ sơ đã chọn khỏi DB` : "Chọn hồ sơ để xoá";
  $("nfDelete").disabled = !n;
}
async function nfOpen(house) {
  clear($("nfMsg"));
  $("mBox").classList.add("hidden");
  $("nfBox").classList.remove("hidden");
  $("nfTitle").textContent = `Nhà ${house}: hồ sơ không tìm thấy khi đồng bộ`;
  $("nfHint").textContent = "";
  $("nfTable").innerHTML = "";
  $("nfDelete").disabled = true;
  nfHouse = house;
  nfIds = [];
  try {
    const d = await api(`/web/admin/sync/${encodeURIComponent(house)}/not-found`);
    // only records that also exist in another house are listed (those are the ones that can go)
    const items = d.items.filter((r) => String(r.other_houses || "").trim());
    const hiddenN = d.items.length - items.length;
    nfIds = items.map((r) => r.id);
    $("nfHint").textContent =
      `Lần đồng bộ ${d.finished_at}: tài khoản nhà ${house} không thấy các hồ sơ này trên web visa ` +
      `(lý do "api need new token"), thường là hồ sơ ghi sai nhà. Chỉ hiện hồ sơ cùng số hộ chiếu đã có bản ghi ở nhà khác` +
      (hiddenN ? ` (${hiddenN} hồ sơ không có ở nhà khác: không hiện)` : "") +
      `. Tích chọn hồ sơ cần xoá rồi bấm Xoá.`;
    $("nfTable").innerHTML =
      '<tr><th>#</th><th data-nosort class="nf-col"><input type="checkbox" id="nfAll" title="Chọn / bỏ chọn tất cả" aria-label="Chọn tất cả" /></th>' +
      "<th>Họ tên</th><th>Hộ chiếu</th><th>Visa</th><th>Trạng thái</th><th>Nhân viên</th><th data-desc>Tạo lúc</th><th>Có ở nhà khác</th></tr>" +
      items
        .map(
          (r, i) => `<tr><td>${i + 1}</td><td class="nf-col"><input type="checkbox" class="nf-pick" value="${esc(r.id)}" aria-label="Chọn ${esc(r.full_name)}" /></td>
                  <td>${esc(r.full_name)}</td><td>${esc(r.passport_number)}</td>
                  <td>${esc(r.visa_type)}</td><td>${esc(STATUS_LABEL[r.status] || r.status)}</td>
                  <td>${esc(staffName(r.staff_code))}</td><td data-v="${esc(r.created_at)}">${esc(r.created_at ? new Date(r.created_at).toLocaleString("vi-VN") : "")}</td>
                  <td>${esc(r.other_houses)}</td></tr>`,
        )
        .join("");
    sortTable("nfTable");
    nfMark();
    $("nfBox").scrollIntoView({ block: "nearest" });
    if (!nfIds.length) show($("nfMsg"), "Không có hồ sơ nào đã có ở nhà khác để xoá.", true);
  } catch (e) {
    show($("nfMsg"), e.message, false);
  }
}
$("nfTable").addEventListener("change", (e) => {
  if (e.target.id === "nfAll")
    $("nfTable").querySelectorAll("input.nf-pick").forEach((c) => (c.checked = e.target.checked));
  nfMark();
});
// a click anywhere on the row ticks it (not on the box itself, not on the sort buttons)
$("nfTable").addEventListener("click", (e) => {
  const tr = e.target.closest("tr");
  if (!tr || e.target.closest("input, button") || !tr.querySelector("input.nf-pick")) return;
  const c = tr.querySelector("input.nf-pick");
  c.checked = !c.checked;
  nfMark();
});
$("nfClose").onclick = () => $("nfBox").classList.add("hidden");
$("nfDelete").onclick = async () => {
  const ids = nfPicked();
  if (!ids.length) return;
  const names = [...$("nfTable").querySelectorAll("input.nf-pick:checked")].map((c) => {
    const cells = c.closest("tr").cells;
    return `${cells[2].textContent.trim()} · ${cells[3].textContent.trim()}`;
  });
  const go = await ask({
    tone: "danger",
    title: `Xoá ${ids.length} hồ sơ đã chọn của nhà ${nfHouse}?`,
    message:
      "Xoá hẳn các bản ghi này khỏi DB (không đụng tới web visa và thư mục R2). " +
      "Trước khi xoá, server lưu bản sao các dòng vào thư mục backups/ trên VPS.",
    details: names.slice(0, 8).map((t, i) => [String(i + 1), t]).concat(
      names.length > 8 ? [["…", `và ${names.length - 8} hồ sơ nữa`]] : [],
    ),
    okText: "Xoá",
    cancelText: "Huỷ",
  });
  if (!go) return;
  $("nfDelete").disabled = true;
  try {
    const r = await api(`/web/admin/sync/${encodeURIComponent(nfHouse)}/not-found/delete`, { ids });
    // the deleted rows leave the table; the others stay, unticked
    $("nfTable").querySelectorAll("input.nf-pick:checked").forEach((c) => c.closest("tr").remove());
    nfIds = nfIds.filter((id) => !ids.includes(id));
    $("nfTable").querySelectorAll("tr").forEach((tr, i) => {
      if (i && tr.cells[0].tagName === "TD") tr.cells[0].textContent = i;
    });
    if (!nfIds.length) $("nfTable").innerHTML = "";
    nfMark();
    show($("nfMsg"), `Đã xoá ${r.deleted} hồ sơ. Bản sao: backups/${r.backup}`, true);
  } catch (e) {
    show($("nfMsg"), e.message, false);
    nfMark();
  }
};

// ---------- records the last sync matched: status before -> after ----------
function mOpen(house) {
  const h = syncHouses.find((x) => x.house === house);
  const l = (h && h.last) || {};
  // only records whose status changed (the server leaves out the unchanged ones)
  const items = (l.matched_items || []).filter((m) => m.before !== m.after);
  const st = (v) => `<span class="st ${esc(v)}">${esc(STATUS_LABEL[v] || v || "—")}</span>`;
  $("mTitle").textContent = `Nhà ${house}: ${items.length} hồ sơ đổi trạng thái`;
  $("mHint").textContent = !isAdmin
    ? `Lần đồng bộ ${l.finished_at || ""}, chỉ gồm hồ sơ của bạn.`
    : `Lần đồng bộ ${l.finished_at || ""}: khớp ${l.matched || 0} hồ sơ, ${items.length} hồ sơ đổi trạng thái (các hồ sơ giữ nguyên không hiện).`;
  $("mTable").innerHTML =
    "<tr><th>#</th><th>Họ tên</th><th>Hộ chiếu</th><th>Visa</th><th>Trước</th><th>Sau</th><th>Trên web visa</th></tr>" +
    items
      .map((m, i) => {
        return `<tr><td>${i + 1}</td><td>${esc(m.full_name)}</td>
                <td>${esc(m.passport_number)}</td><td>${esc(m.visa_type)}</td><td>${st(m.before)}</td>
                <td>→ ${st(m.after)}${m.saved ? "" : ' <span class="hint">(chưa lưu được)</span>'}</td>
                <td>${esc(m.remote_status)}</td></tr>`;
      })
      .join("");
  sortTable("mTable");
  $("nfBox").classList.add("hidden");
  $("mBox").classList.remove("hidden");
  $("mBox").scrollIntoView({ block: "nearest" });
}
$("mClose").onclick = () => $("mBox").classList.add("hidden");

$("syncRows").addEventListener("click", async (e) => {
  const mb = e.target.closest("button[data-matched]");
  if (mb) return mOpen(mb.dataset.matched);
  const nf = e.target.closest("button[data-nf]");
  if (nf) return nfOpen(nf.dataset.nf);
  const tk = e.target.closest("button[data-token]");
  if (tk) return openTokenCard(tk.dataset.token);
  const b = e.target.closest("button[data-sync]");
  if (!b) return;
  const house = b.dataset.sync;
  const go = await ask({
    icon: "⟳",
    title: `Đồng bộ nhà ${house}?`,
    message:
      "Lấy trạng thái mới nhất của các hồ sơ nhà này trên web visa về. Chạy nền, mất vài phút.",
    okText: "Đồng bộ",
    cancelText: "Huỷ",
  });
  if (!go) return;
  b.disabled = true;
  clear($("syncMsg"));
  try {
    const r = await api(`/web/admin/sync/${encodeURIComponent(house)}`, {});
    show(
      $("syncMsg"),
      r.queued
        ? `Nhà ${house} đang đồng bộ: đã xếp thêm 1 lượt chạy ngay sau lượt này.`
        : `Đã bắt đầu đồng bộ nhà ${house}.`,
      true,
    );
  } catch (err) {
    show($("syncMsg"), `Nhà ${house}: ${err.message}`, false);
  }
  await syncLoad();
});

async function statsLoad() {
  const who = key; // an answer that comes after a logout is dropped
  const d = await api("/web/admin/stats?" + adminQuery({}));
  if (who !== key) return;
  renderStats(d.rows);
  await adminRecords();
}

async function adminLoad() {
  adminLoaded = true;
  syncLoad();
  aOffset = 0;
  await adminInit();
  markFilters();
  const b = $("aLoad");
  b.disabled = true;
  clear($("adminMsg"));
  try {
    await statsLoad();
  } catch (e) {
    adminErr(e);
  }
  b.disabled = false;
}

function cell(n) {
  return `<td class="num${n ? "" : " zero"}">${num(n)}</td>`;
}

// tiles that filter "Danh sách hồ sơ" when clicked: tile key -> status filter
const TILE_FILTERS = {
  approved_clean: "_approved_clean",
  approved_reason: "_approved_reason",
  has_reason: "_reason",
};
const TILE_TIPS = {
  approved_clean: "Đã duyệt, Lý do để trống: duyệt thẳng. Bấm để xem danh sách.",
  approved_reason: "Đã duyệt nhưng có Lý do khác: đã sai gì đó. Bấm để xem danh sách.",
  has_reason: "Hồ sơ có Lý do khác rỗng, ở bất kỳ trạng thái nào. Bấm để xem danh sách.",
};

function renderStats(rows) {
  const KEYS = ["total", "draft", "in_progress", "approved_clean", "approved_reason", "rejected", "has_reason"];
  const sum = Object.fromEntries(KEYS.map((k) => [k, 0]));
  const byStaff = {},
    byDay = {},
    colTotal = {};
  rows.forEach((r) => {
    KEYS.forEach((k) => {
      sum[k] += r[k];
    });
    const s = (byStaff[r.staff_code] ||= {
      ...Object.fromEntries(KEYS.map((k) => [k, 0])),
      houses: {},
    });
    KEYS.forEach((k) => {
      s[k] += r[k];
    });
    s.houses[r.house || "?"] = (s.houses[r.house || "?"] || 0) + r.total;
    // columns of "Theo ngày": people for ADMIN, houses for a staff account (only its own records)
    const col = isAdmin ? r.staff_code : r.house;
    const d = (byDay[r.day] ||= {});
    d[col] = (d[col] || 0) + r.total;
    colTotal[col] = (colTotal[col] || 0) + r.total;
  });
  $("aTiles").innerHTML = [
    ["total", "Tổng số bộ"],
    ["draft", "Nháp"],
    ["in_progress", "Đang xử lý"],
    ["approved_clean", "Duyệt thẳng (không sai gì)"],
    ["approved_reason", "Duyệt nhưng đã sai gì đó"],
    ["rejected", "Từ chối / huỷ"],
    ["has_reason", "Có lý do (đã sai gì đó)"],
  ]
    .map(([k, l]) => {
      const pct = sum.total ? (sum[k] / sum.total) * 100 : 0;
      const share =
        k === "total" || !sum.total
          ? ""
          : `<small>${sum[k] && pct < 1 ? "<1" : Math.round(pct)}%</small>`;
      const tip = TILE_TIPS[k] ? ` title="${TILE_TIPS[k]}"` : "";
      return `<div class="tile ${k}${sum[k] ? "" : " zero"}"${tip}><div class="l">${l}</div><div class="n">${num(sum[k])}${share}</div><div class="share"><i style="width: ${pct}%"></i></div></div>`;
    })
    .join("");
  // these tiles list their records below
  Object.entries(TILE_FILTERS).forEach(([k, status]) => {
    $("aTiles").querySelector(`.tile.${k}`).onclick = () => {
      $("aStatus").value = status;
      markFilters();
      aOffset = 0;
      reloadRecords();
      $("aRecords").scrollIntoView({ behavior: "smooth", block: "start" });
    };
  });

  const order = Object.keys(byStaff).sort(
    (a, b) => byStaff[b].total - byStaff[a].total,
  );
  const houseText = (h) =>
    Object.entries(h)
      .map(([k, v]) => `<span class="house-tag">${esc(k)} ${num(v)}</span>`)
      .join("");
  $("aByStaff").innerHTML = rows.length
    ? `<tr><th>Người làm</th><th class="num">Tổng</th><th class="num">Nháp</th><th class="num">Đang xử lý</th><th class="num" title="Đã duyệt, Lý do để trống">Duyệt thẳng</th><th class="num" title="Đã duyệt, có Lý do khác">Duyệt có sai</th><th class="num">Từ chối / huỷ</th><th class="num" title="Hồ sơ có Lý do khác rỗng">Có lý do</th><th data-nosort>Theo nhà</th></tr>` +
      order
        .map((k) => {
          const s = byStaff[k];
          return `<tr class="click" title="Lọc theo người này" data-staff="${esc(k || UNKNOWN)}"><td>${esc(staffName(k))}</td>${KEYS.map((x) => cell(s[x])).join("")}<td>${houseText(s.houses)}</td></tr>`;
        })
        .join("") +
      `<tr class="total"><td>Tổng</td>${KEYS.map((x) => cell(sum[x])).join("")}<td></td></tr>`
    : '<tr><td class="hint">Không có hồ sơ nào trong khoảng này</td></tr>';
  sortTable("aByStaff");
  $("aByStaff")
    .querySelectorAll("tr.click")
    .forEach((tr) => {
      tr.onclick = () => {
        $("aStaff").value = tr.dataset.staff;
        adminLoad();
      };
    });

  const cols = Object.keys(colTotal).sort((a, b) => colTotal[b] - colTotal[a]);
  const colName = (c) => (isAdmin ? staffName(c) : c || "?");
  const days = Object.keys(byDay).sort().reverse();
  $("aByDay").innerHTML = rows.length
    ? `<tr><th data-desc>Ngày</th>${cols.map((c) => `<th class="num">${esc(colName(c))}</th>`).join("")}<th class="num">Tổng</th></tr>` +
      days
        .map((d) => {
          const r = byDay[d];
          const t = Object.values(r).reduce((a, b) => a + b, 0);
          return `<tr><td data-v="${d}">${d.split("-").reverse().join("/")}</td>${cols.map((c) => cell(r[c] || 0)).join("")}<td class="num sum">${num(t)}</td></tr>`;
        })
        .join("")
    : '<tr><td class="hint">Không có hồ sơ nào trong khoảng này</td></tr>';
  sortTable("aByDay");
}

// the list has pages: the server sorts all the records, not only the page shown
const A_COLS = [
  ["created", "Ngày tạo"],
  ["house", "Nhà"],
  ["staff", "Người làm"],
  ["name", "Họ tên"],
  ["passport", "Hộ chiếu"],
  ["visa", "Loại"],
  ["status", "Trạng thái"],
  ["code", "Mã hồ sơ"],
  ["agency", "Đại lý"],
  ["reason", "Lý do"],
];
let aSort = { key: "created", dir: "desc" },
  aSeq = 0;
$("aRecords").addEventListener("click", async (e) => {
  const b = e.target.closest("button.sort");
  if (!b) return;
  const key = b.dataset.sort;
  aSort = { key, dir: nextDir(aSort, key, key === "created") };
  aOffset = 0;
  try {
    await adminRecords();
    $("aRecords").querySelector(`[data-sort="${key}"]`).focus(); // the header was drawn again
  } catch (err) {
    adminErr(err);
  }
});

async function adminRecords() {
  const my = ++aSeq;
  const d = await api(
    "/web/admin/records?" +
      adminQuery({
        q: $("aQ").value.trim(),
        status: $("aStatus").value,
        star: $("aStar").value,
        sort: aSort.key,
        dir: aSort.dir,
        limit: A_LIMIT,
        offset: aOffset,
      }),
  );
  if (my !== aSeq) return; // a newer search / sort is on its way
  aTotal = d.total;
  const two = (n) => String(n).padStart(2, "0");
  const fmt = (iso) => {
    if (!iso) return "";
    const t = new Date(iso);
    return `${two(t.getDate())}/${two(t.getMonth() + 1)}/${t.getFullYear()} ${two(t.getHours())}:${two(t.getMinutes())}`;
  };
  $("aRecords").innerHTML =
    `<tr><th class="star-col" title="Gắn sao: báo khi hồ sơ đổi trạng thái">★</th>${A_COLS.filter(([k]) => isAdmin || k !== "staff").map(
      ([k, l]) =>
        `<th${k === aSort.key ? ` aria-sort="${aSort.dir === "asc" ? "ascending" : "descending"}"` : ""}><button type="button" class="sort" data-sort="${k}" title="Bấm để sắp xếp">${l}</button></th>`,
    ).join("")}</tr>` +
    (d.items.length
      ? d.items
          .map(
            (r) =>
              `<tr><td class="star-col"><button type="button" class="star${r.starred ? " on" : ""}" data-star="${esc(r.id)}" aria-pressed="${!!r.starred}" title="${r.starred ? "Bỏ gắn sao" : "Gắn sao: báo khi hồ sơ đổi trạng thái"}">${r.starred ? "★" : "☆"}</button></td><td>${fmt(r.created_at)}</td><td>${esc(r.house)}</td>${isAdmin ? `<td>${esc(staffName(r.staff_code))}</td>` : ""}` +
              `<td class="name">${esc(r.full_name)}${r.is_vip ? ' <span class="st approved">VIP</span>' : ""}</td><td class="mono">${esc(r.passport_number)}</td><td>${esc(r.visa_type)}</td>` +
              `<td><span class="st ${esc(r.status)}">${esc(STATUS_LABEL[r.status] || r.status)}</span></td><td class="mono">${esc(r.application_code)}</td><td>${esc(r.agency_code)}</td><td class="reason">${esc(r.reject_reason)}</td></tr>`,
          )
          .join("")
      : '<tr><td colspan="11" class="hint">Không có hồ sơ</td></tr>');
  $("aPage").textContent = aTotal
    ? `${num(aOffset + 1)}–${num(aOffset + d.items.length)} / ${num(aTotal)}`
    : "0 hồ sơ";
  $("aPrev").disabled = aOffset <= 0;
  $("aNext").disabled = aOffset + A_LIMIT >= aTotal;
}

function reloadRecords() {
  adminRecords().catch(adminErr);
}
document.querySelectorAll("[data-range]").forEach((b) => {
  b.onclick = () => {
    setRange(b.dataset.range);
    adminLoad();
  };
});
$("aLoad").onclick = adminLoad;
["aFrom", "aTo", "aStaff", "aHouse", "aVisa", "aAgency"].forEach((id) =>
  $(id).addEventListener("change", adminLoad),
);
$("aStatus").addEventListener("change", () => {
  markFilters();
  aOffset = 0;
  reloadRecords();
});
$("aQ").addEventListener("input", () => {
  clearTimeout(aSearchTimer);
  aSearchTimer = setTimeout(() => {
    aOffset = 0;
    reloadRecords();
  }, 350);
});
$("aPrev").onclick = () => {
  aOffset = Math.max(0, aOffset - A_LIMIT);
  reloadRecords();
};
$("aNext").onclick = () => {
  aOffset += A_LIMIT;
  reloadRecords();
};
$("aSize").onchange = () => {
  A_LIMIT = Number($("aSize").value) || 10;
  aOffset = 0;
  reloadRecords();
};
