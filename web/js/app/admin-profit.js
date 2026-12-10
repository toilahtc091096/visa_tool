// ---------- admin: profit estimate (records x price per record) ----------
let profitLoaded = false;
// prices come in thousand VND (1k = 1.000 đ); shown in đồng
const kMoney = (n) => `${num(Math.round(n * 1000))} đ`;
const monthLabel = (m) => `Tháng ${Number(m.slice(5))}/${m.slice(0, 4)}`;

function profitDays(r) {
  if (r === "all") return ["", ""];
  const t = new Date();
  let from = new Date(t.getFullYear(), t.getMonth(), 1),
    to = new Date(t);
  if (r === "lastmonth") {
    from = new Date(t.getFullYear(), t.getMonth() - 1, 1);
    to = new Date(t.getFullYear(), t.getMonth(), 0);
  } else if (r === "year") from = new Date(t.getFullYear(), 0, 1);
  return [isoDay(from), isoDay(to)];
}
function setProfitRange(r) {
  [$("pFrom").value, $("pTo").value] = profitDays(r);
}

function profitHow(rules) {
  const d = rules.new_from; // YYYY-MM-DD, first day of the new prices
  const since = `${Number(d.slice(8))}/${Number(d.slice(5, 7))}/${d.slice(0, 4)}`;
  const old = rules.old;
  const byHouse = Object.entries(rules.new_revenue_by_house || {})
    .map(([h, v]) => `nhà ${esc(h)}: <b>${kMoney(v)}</b>`)
    .join(", ");
  return `<ul>
            <li>Hồ sơ tạo <b>trước ${since}</b>: thu <b>${kMoney(old.revenue)}</b>, chi phí <b>${kMoney(old.cost)}</b> → lãi <b>${kMoney(old.revenue - old.cost)}</b> / bộ (mọi nhà).</li>
            <li>Hồ sơ tạo <b>từ ${since}</b>: chi phí <b>${kMoney(rules.new_cost)}</b>; thu ${byHouse}, các nhà còn lại <b>${kMoney(rules.new_revenue_default)}</b>
              → lãi ${Object.entries(rules.new_revenue_by_house || {}).map(([h, v]) => `nhà ${esc(h)} <b>${kMoney(v - rules.new_cost)}</b>`).join(", ")}, nhà khác <b>${kMoney(rules.new_revenue_default - rules.new_cost)}</b> / bộ.</li>
            <li>Hồ sơ do <b>ADMIN</b> tự làm: chi phí mỗi bộ <b>bớt ${kMoney(rules.admin_saving)}</b> → lãi <b>thêm ${kMoney(rules.admin_saving)}</b> / bộ (mọi tháng, mọi nhà).</li>
            <li><b>Doanh thu</b> = số bộ × giá thu. <b>Chi phí</b> = số bộ × chi phí. <b>Lãi</b> = doanh thu − chi phí.</li>
          </ul>`;
}

function renderProfit(d) {
  const t = d.totals;
  // share: part of the revenue (undefined = no bar)
  const tile = (n, l, cls, share) => {
    const pct = t.revenue ? (share / t.revenue) * 100 : 0;
    const bar = share !== undefined && t.revenue > 0;
    return (
      `<div class="tile ${cls}"><div class="l">${l}${bar ? `<span>${Math.round(pct)}%</span>` : ""}</div><div class="n">${n}</div>` +
      (bar
        ? `<div class="share"><i style="width: ${Math.min(100, Math.abs(pct))}%"></i></div>`
        : "") +
      `</div>`
    );
  };
  $("pTiles").innerHTML =
    tile(num(t.n), "Số bộ hồ sơ", "total") +
    tile(kMoney(t.revenue), "Doanh thu", "revenue", t.revenue) +
    tile(kMoney(t.cost), "Chi phí", "cost", t.cost) +
    tile(kMoney(t.profit), t.profit < 0 ? "Lỗ" : "Lãi", t.profit < 0 ? "loss" : "profit", t.profit) +
    tile(t.n ? kMoney(t.profit / t.n) : "—", "Lãi trung bình / bộ", "draft");
  $("pHow").innerHTML = profitHow(d.rules);
  const money = (n) => `<td class="num${n < 0 ? " loss" : n ? "" : " zero"}">${kMoney(n)}</td>`;
  const gain = (n) => `<td class="num ${n < 0 ? "loss" : n ? "gain" : "zero"}">${kMoney(n)}</td>`;
  $("pTable").innerHTML = d.rows.length
    ? `<tr><th data-desc>Tháng</th><th>Nhà</th><th>Người làm</th><th class="num">Số bộ</th><th class="num">Thu / bộ</th><th class="num">Chi / bộ</th><th class="num">Lãi / bộ</th><th class="num">Doanh thu</th><th class="num">Chi phí</th><th class="num">Lãi</th></tr>` +
      d.rows
        .map(
          (r) =>
            `<tr><td data-v="${esc(r.month)}">${monthLabel(r.month)}</td><td><span class="house-tag">${esc(r.house || "?")}</span></td><td>${r.by_admin ? "<b>ADMIN</b>" : "Nhân viên"}</td>${cell(r.n)}` +
            `<td class="num">${kMoney(r.price_revenue)}</td><td class="num">${kMoney(r.price_cost)}</td><td class="num">${kMoney(r.price_profit)}</td>` +
            `${money(r.revenue)}${money(r.cost)}${gain(r.profit)}</tr>`,
        )
        .join("") +
      `<tr class="total"><td>Tổng</td><td></td><td></td>${cell(t.n)}<td></td><td></td><td></td>${money(t.revenue)}${money(t.cost)}${gain(t.profit)}</tr>`
    : '<tr><td class="hint">Không có hồ sơ nào trong khoảng này</td></tr>';
  sortTable("pTable");
}

async function profitLoad() {
  if (!profitLoaded) {
    profitLoaded = true;
    setProfitRange("month");
    try {
      const o = await api("/web/admin/options");
      fill($("pHouse"), [{ value: "", label: "Tất cả" }, ...o.houses]);
    } catch (e) {
      show($("profitMsg"), e.message, false);
    }
  }
  markRange("prange", profitDays, "pFrom", "pTo");
  markSelects(["pHouse"]);
  const b = $("pLoad");
  b.disabled = true;
  clear($("profitMsg"));
  const q = new URLSearchParams({
    date_from: $("pFrom").value,
    date_to: $("pTo").value,
    house: $("pHouse").value,
  });
  [...q.keys()].forEach((k) => {
    if (!q.get(k)) q.delete(k);
  });
  try {
    const who = key;
    const d = await api("/web/admin/profit?" + q.toString());
    if (who === key) renderProfit(d);
  } catch (e) {
    show($("profitMsg"), e.message, false);
  }
  b.disabled = false;
}
$("pLoad").onclick = profitLoad;
["pFrom", "pTo", "pHouse"].forEach((id) => $(id).addEventListener("change", profitLoad));
document.querySelectorAll("[data-prange]").forEach((b) => {
  b.onclick = () => {
    setProfitRange(b.dataset.prange);
    profitLoad();
  };
});
