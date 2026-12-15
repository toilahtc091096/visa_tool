// ---------- admin: records of all houses ----------
let isAdmin = false,
  adminLoaded = false,
  adminReady = null,
  aOffset = 0,
  aTotal = 0,
  aSearchTimer = null;
let A_LIMIT = 10; // rows per page of "Danh sách hồ sơ", chosen in #aSize
const UNKNOWN = "_none";
const STATUS_LABEL = {
  draft: "Nháp",
  under_review: "Đang xét",
  pending_review: "Chờ xét",
  submitted: "Đã nộp",
  needs_fix: "Hồ sơ đợi sửa",
  approved: "Đã duyệt",
  _approved_clean: "Đã duyệt — duyệt thẳng (không sai gì)",
  _approved_reason: "Đã duyệt — có lý do (đã sai gì đó)",
  rejected: "Từ chối",
  cancelled: "Huỷ",
  unknown: "Không rõ",
  _reason: "Có lý do (đã sai gì đó)",
};
const staffName = (c) => (c ? c : "Không rõ");
const isoDay = (d) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const num = (n) => Number(n || 0).toLocaleString("vi-VN");
const adminErr = (e) => show($("adminMsg"), e.message, false);

function rangeDays(r) {
  const t = new Date();
  let from = new Date(t),
    to = new Date(t);
  if (r === "yesterday") {
    from.setDate(t.getDate() - 1);
    to = new Date(from);
  } else if (r === "7") from.setDate(t.getDate() - 6);
  else if (r === "month")
    from = new Date(t.getFullYear(), t.getMonth(), 1);
  else if (r === "lastmonth") {
    from = new Date(t.getFullYear(), t.getMonth() - 1, 1);
    to = new Date(t.getFullYear(), t.getMonth(), 0);
  }
  return [isoDay(from), isoDay(to)];
}
function setRange(r) {
  [$("aFrom").value, $("aTo").value] = rangeDays(r);
}
// show which filters are in use: the quick range equal to the two dates (the first one
// when several match, e.g. on the 1st of a month) and every select not on "Tất cả"
function markRange(attr, days, fromId, toId) {
  let found = false;
  document.querySelectorAll(`[data-${attr}]`).forEach((b) => {
    const [from, to] = days(b.dataset[attr]);
    const on = !found && $(fromId).value === from && $(toId).value === to;
    found = found || on;
    b.classList.toggle("on", on);
    b.setAttribute("aria-pressed", on);
  });
}
const markSelects = (ids) =>
  ids.forEach((id) => $(id).classList.toggle("set", !!$(id).value));
function markFilters() {
  markRange("range", rangeDays, "aFrom", "aTo");
  markSelects(["aStaff", "aHouse", "aVisa", "aAgency", "aStatus"]);
}

// logout: nothing of this account stays on the page for the next one
function adminReset() {
  clearTimeout(syncTimer);
  clearTimeout(aSearchTimer);
  adminLoaded = profitLoaded = false;
  adminReady = null;
  aSeq++;
  syncHouses = [];
  nfIds = [];
  ["syncRows", "mTable", "nfTable", "aTiles", "aByStaff", "aByDay", "aRecords", "aPage", "pTiles", "pTable", "pHow"].forEach(
    (id) => ($(id).innerHTML = ""),
  );
  ["mBox", "nfBox"].forEach((id) => $(id).classList.add("hidden"));
  usersReset();
  ["syncMsg", "nfMsg", "adminMsg", "profitMsg"].forEach((id) => clear($(id)));
  ["aStaff", "aHouse", "aVisa", "aAgency", "aStatus", "aStar", "aQ", "pHouse"].forEach((id) => ($(id).value = ""));
  $("aStar").classList.remove("set");
}

function adminInit() {
  if (adminReady) return adminReady;
  setRange("month");
  adminReady = api("/web/admin/options")
    .then((o) => {
      fill($("aStaff"), [
        { value: "", label: "Tất cả" },
        ...o.staff,
        { value: o.unknown_staff, label: "Không rõ" },
      ]);
      fill($("aHouse"), [{ value: "", label: "Tất cả" }, ...o.houses]);
      fill($("aAgency"), [
        { value: "", label: "Tất cả" },
        ...(o.agencies || []).map((a) => ({
          value: a.code,
          label:
            a.name && a.name !== a.code
              ? `${a.code} · ${a.name}`
              : a.code,
        })),
        { value: o.unknown_agency || "_none", label: "(chưa gán)" },
      ]);
      fill($("aStatus"), [
        { value: "", label: "Tất cả" },
        ...o.statuses.map((s) => ({
          value: s,
          label: STATUS_LABEL[s] || s,
        })),
      ]);
    })
    .catch(adminErr);
  return adminReady;
}

function adminQuery(extra) {
  const q = new URLSearchParams({
    date_from: $("aFrom").value,
    date_to: $("aTo").value,
    staff: $("aStaff").value,
    house: $("aHouse").value,
    visa_code: $("aVisa").value,
    agency: $("aAgency").value,
    ...extra,
  });
  [...q.keys()].forEach((k) => {
    if (!q.get(k)) q.delete(k);
  });
  return q.toString();
}
