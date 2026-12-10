// ---------- tables sorted in the browser (all their rows are on the page) ----------
// Call sortTable(id) after each render: it makes the headers clickable and puts the rows back
// in the chosen order. th.num / th[data-desc] start from the biggest / newest; th[data-nosort] is
// left out. A cell sorts by data-v when it has one (dates), else by its number or its text.
// Empty cells and the "Tổng" row stay at the bottom; a "#" column is numbered again.
const tableSort = {
  aByStaff: { key: "Tổng", dir: "desc" },
  aByDay: { key: "Ngày", dir: "desc" },
  pTable: { key: "Tháng", dir: "desc" },
  nfTable: { key: "Tạo lúc", dir: "desc" },
};
const viText = new Intl.Collator("vi", { numeric: true, sensitivity: "base" });
const nextDir = (cur, key, descFirst) =>
  cur && cur.key === key ? (cur.dir === "asc" ? "desc" : "asc") : descFirst ? "desc" : "asc";
function sortTable(id) {
  const heads = [...$(id).querySelectorAll("th")];
  if (!heads.length) return;
  const body = heads[0].parentNode.parentNode;
  const rows = [...body.querySelectorAll("tr")].filter(
    (tr) => tr.cells[0].tagName === "TD" && !tr.classList.contains("total"),
  );
  const total = body.querySelector("tr.total");
  const keys = heads.map((th) => th.textContent.trim());
  const apply = () => {
    const cur = tableSort[id];
    const col = cur ? keys.indexOf(cur.key) : -1;
    heads.forEach((th, i) =>
      i === col
        ? th.setAttribute("aria-sort", cur.dir === "asc" ? "ascending" : "descending")
        : th.removeAttribute("aria-sort"),
    );
    if (col < 0) return;
    const isNum = heads[col].classList.contains("num");
    const value = (tr) => {
      const td = tr.cells[col];
      const v = td.dataset.v ?? td.textContent.trim();
      return isNum ? Number(v.replace(/[^\d-]/g, "")) : v;
    };
    const sign = cur.dir === "asc" ? 1 : -1;
    rows
      .map((tr) => [value(tr), tr])
      .sort(([a], [b]) => {
        if (a === "" || b === "") return (a === "") - (b === "");
        return sign * (isNum ? a - b : viText.compare(a, b));
      })
      .forEach(([, tr], i) => {
        if (keys[0] === "#") tr.cells[0].textContent = i + 1;
        body.insertBefore(tr, total);
      });
  };
  heads.forEach((th, i) => {
    if (keys[i] === "#" || "nosort" in th.dataset) return;
    const b = document.createElement("button");
    b.type = "button";
    b.className = "sort";
    b.title = "Bấm để sắp xếp";
    b.textContent = keys[i];
    th.replaceChildren(b);
    b.onclick = () => {
      const descFirst = th.classList.contains("num") || "desc" in th.dataset;
      tableSort[id] = { key: keys[i], dir: nextDir(tableSort[id], keys[i], descFirst) };
      apply();
    };
  });
  apply();
}
