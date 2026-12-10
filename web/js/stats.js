const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const fmt = (n) => Number(n || 0).toLocaleString('vi-VN');
let key = '';
try { key = localStorage.getItem('visa_web_key') || ''; } catch (e) {}

const STATUS_VI = { draft: 'Nháp', submitted: 'Đã nộp', pending_review: 'Chờ duyệt', under_review: 'Đang duyệt', needs_fix: 'Hồ sơ đợi sửa',
  approved: 'Đạt', rejected: 'Từ chối', cancelled: 'Huỷ', unknown: 'Không rõ' };
// Same meaning as the table chips: green done, red refused, amber needs fixing, blues in progress, grey draft
const STATUS_COLOR = { approved: 'var(--good)', rejected: 'var(--bad)', cancelled: 'var(--c5)', needs_fix: 'var(--c4)',
  under_review: 'var(--c1)', pending_review: 'var(--c7)', submitted: 'var(--c3)', draft: 'var(--h0)', unknown: 'var(--axis)' };
let OPTS = { unknown_staff: '_none', unknown_agency: '_none', agencies: [] };
const NONE_LABEL = { staff: '(chưa ghi)', agency: '(chưa gán)' };
// Màu đi theo nhà, cố định (lọc bớt nhà thì nhà còn lại vẫn giữ màu cũ)
const HOUSE_ORDER = ['HAI', 'PHONG', 'TAI'];
const houseColor = (h) => { const i = HOUSE_ORDER.indexOf(h); return `var(--h${i >= 0 ? i + 1 : 0})`; };
const houseName = (h) => h || '(trống)';
function sortHouses(list) {
  return [...new Set(list)].sort((a, b) => (HOUSE_ORDER.indexOf(a) + 1 || 99) - (HOUSE_ORDER.indexOf(b) + 1 || 99) || a.localeCompare(b));
}
function houseRows(houses) {
  return sortHouses(Object.keys(houses || {})).filter((h) => houses[h]).map((h) => [`<i style="background:${houseColor(h)}"></i>${esc(houseName(h))}`, fmt(houses[h])]);
}
function legend(list) {
  $('legend').innerHTML = 'Màu theo nhà:' + sortHouses([...HOUSE_ORDER, ...list]).map((h) =>
    `<span><i style="background:${houseColor(h)}"></i>${esc(houseName(h))}</span>`).join('');
}

async function api(path) {
  const res = await fetch(path, { headers: { 'X-Api-Key': key } });
  let data = {};
  try { data = await res.json(); } catch (e) {}
  const d = data.detail || data;
  if (!res.ok || d.ok === false) { const err = new Error(d.error || `Lỗi ${res.status}`); err.status = res.status; throw err; }
  return d;
}
function message(html) { $('msg').innerHTML = html; $('msg').classList.remove('hidden'); }

// ---------- filters ----------
const FILTERS = ['from', 'to', 'house', 'agency', 'staff', 'visa', 'status', 'vip'];
const today = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 10); };
function shift(days) { const d = new Date(); d.setDate(d.getDate() - days); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 10); }
function setRange(r) {
  if (r === 'all') { $('from').value = ''; $('to').value = ''; }
  else if (r === 'month') { $('from').value = today().slice(0, 8) + '01'; $('to').value = today(); }
  else { $('from').value = shift(Number(r) - 1); $('to').value = today(); }
  markPreset(r);
}
function markPreset(r) { document.querySelectorAll('#presets button').forEach((b) => b.classList.toggle('on', b.dataset.range === r)); }
function query(extra = {}) {
  const p = new URLSearchParams();
  const map = { from: 'date_from', to: 'date_to', house: 'house', agency: 'agency', staff: 'staff', visa: 'visa_code', status: 'status', vip: 'vip' };
  FILTERS.forEach((id) => { if ($(id).value) p.set(map[id], $(id).value); });
  Object.entries(extra).forEach(([k, v]) => { if (v !== '' && v != null) p.set(k, v); });
  return p.toString();
}
function saveFilters() { try { localStorage.setItem('visa_stats_filters', JSON.stringify(Object.fromEntries(FILTERS.map((id) => [id, $(id).value])))); } catch (e) {} }
function loadFilters() {
  try {
    const f = JSON.parse(localStorage.getItem('visa_stats_filters') || 'null');
    if (f) { FILTERS.forEach((id) => { if (typeof f[id] === 'string') $(id).value = f[id]; }); return true; }
  } catch (e) {}
  return false;
}
function fillSelect(id, items, allLabel = 'Tất cả') {
  $(id).innerHTML = `<option value="">${esc(allLabel)}</option>` +
    items.map((x) => `<option value="${esc(x.value)}">${esc(x.label)}</option>`).join('');
}

// ---------- tooltip ----------
const tip = $('tip');
function showTip(e, title, rows) {
  tip.innerHTML = `<div><b>${esc(rows[0][1])}</b> <span class="muted">${esc(rows[0][0])}</span></div>` +
    `<div class="hint" style="margin:2px 0 4px">${esc(title)}</div>` +
    rows.slice(1).map(([k, v]) => `<div class="row"><span>${k.startsWith('<i ') ? k : esc(k)}</span><span>${esc(v)}</span></div>`).join('');
  tip.classList.remove('hidden');
  const r = e.target.getBoundingClientRect ? e.target.getBoundingClientRect() : { left: e.clientX, top: e.clientY, width: 0 };
  const x = Math.min(window.innerWidth - tip.offsetWidth - 8, Math.max(8, (e.clientX ?? r.left + r.width / 2) + 12));
  const y = Math.max(8, (e.clientY ?? r.top) - tip.offsetHeight - 10);
  tip.style.left = x + 'px'; tip.style.top = y + 'px';
}
const hideTip = () => tip.classList.add('hidden');

// ---------- horizontal bars ----------
function hbars(el, rows, { label, filterId, valueFor, max = 12 }) {
  if (!rows.length) { el.innerHTML = '<div class="empty">Không có dữ liệu</div>'; return; }
  let list = rows.slice(0, max);
  if (rows.length > max) {
    const rest = rows.slice(max);
    list.push({ key: '__other', n: rest.reduce((s, r) => s + r.n, 0), approved: rest.reduce((s, r) => s + r.approved, 0),
                rejected: rest.reduce((s, r) => s + r.rejected, 0), other: rest.length,
                houses: rest.reduce((acc, r) => { for (const [h, n] of Object.entries(r.houses || {})) acc[h] = (acc[h] || 0) + n; return acc; }, {}) });
  }
  const top = Math.max(...list.map((r) => r.n), 1);
  const current = filterId ? $(filterId).value : '';
  el.innerHTML = '';
  list.forEach((r) => {
    const name = r.key === '__other' ? `Khác (${r.other})` : label(r.key);
    const row = document.createElement('div');
    row.className = 'hrow' + (filterId && (valueFor ? valueFor(r.key) : r.key) === current && current ? ' on' : '');
    row.tabIndex = 0;
    row.setAttribute('role', 'button');
    row.setAttribute('aria-label', `${name}: ${r.n} hồ sơ`);
    const lab = document.createElement('div'); lab.className = 'hlabel'; lab.textContent = name; lab.title = name;
    const track = document.createElement('div'); track.className = 'htrack';
    const bar = document.createElement('div'); bar.className = 'hbar'; bar.style.width = `${(78 * r.n / top).toFixed(1)}%`;
    const hs = r.houses && Object.keys(r.houses).length ? r.houses : { '': r.n };
    sortHouses(Object.keys(hs)).filter((h) => hs[h]).forEach((h) => {
      const s = document.createElement('span'); s.style.flex = `${hs[h]} 1 0`; s.style.background = houseColor(h); bar.append(s);
    });
    const val = document.createElement('div'); val.className = 'hval'; val.textContent = fmt(r.n);
    track.append(bar, val); row.append(lab, track);
    const tipRows = [['hồ sơ', fmt(r.n)], ['Đạt', fmt(r.approved)], ['Từ chối / huỷ', fmt(r.rejected)], ...houseRows(r.houses)];
    row.addEventListener('pointermove', (e) => showTip(e, name, tipRows));
    row.addEventListener('pointerleave', hideTip);
    row.addEventListener('focus', (e) => { const b = row.getBoundingClientRect(); showTip({ clientX: b.left + 40, clientY: b.top, target: row }, name, tipRows); });
    row.addEventListener('blur', hideTip);
    if (filterId && r.key !== '__other') {
      const pick = () => { const v = valueFor ? valueFor(r.key) : r.key; $(filterId).value = $(filterId).value === v ? '' : v; hideTip(); reload(); };
      row.addEventListener('click', pick);
      row.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); } });
    } else { row.style.cursor = 'default'; }
    el.append(row);
  });
}

// ---------- column chart by day (stacked by house) ----------
function columns(el, data) {
  if (!data.length) { el.innerHTML = '<div class="empty">Không có dữ liệu</div>'; return; }
  // fill the missing days between the first and the last day (or the chosen range)
  const start = $('from').value || data[0].key, end = $('to').value || data[data.length - 1].key;
  const byKey = Object.fromEntries(data.map((d) => [d.key, d]));
  const days = [];
  for (let d = new Date(start + 'T00:00:00Z'); d <= new Date(end + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + 1)) {
    const k = d.toISOString().slice(0, 10); days.push({ key: k, n: byKey[k]?.n || 0, houses: byKey[k]?.houses || {} });
    if (days.length > 400) break;
  }
  const W = Math.max(el.clientWidth, 300), H = 240, L = 34, B = 22, T = 10, GAP = 2;
  const top = Math.max(...days.map((d) => d.n), 1);
  const nice = Math.ceil(top / Math.pow(10, Math.floor(Math.log10(top)))) * Math.pow(10, Math.floor(Math.log10(top)));
  const yMax = Math.max(nice, 1), step = (W - L) / days.length;
  const bw = Math.min(24, Math.max(2, step - 2));
  const y = (v) => T + (H - T - B) * (1 - v / yMax);
  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Số hồ sơ theo ngày, chia theo nhà">`;
  [0, 0.5, 1].forEach((f) => {
    const v = Math.round(yMax * f), yy = y(v);
    svg += `<line class="${f === 0 ? 'baseline' : 'gridline'}" x1="${L}" x2="${W}" y1="${yy}" y2="${yy}"/>`;
    svg += `<text x="${L - 6}" y="${yy + 4}" text-anchor="end">${fmt(v)}</text>`;
  });
  const every = Math.ceil(days.length / Math.max(2, Math.floor((W - L) / 64)));
  days.forEach((d, i) => {
    const x = L + i * step + (step - bw) / 2;
    svg += `<g class="col" data-i="${i}">`;
    // houses bottom -> top in fixed order; 2px surface gap between segments; 4px rounded top on the last one
    const segs = sortHouses(Object.keys(d.houses)).filter((h) => d.houses[h]);
    if (!segs.length && d.n) segs.push('');
    let acc = 0;
    segs.forEach((h, j) => {
      const n = h === '' && !d.houses[h] ? d.n : d.houses[h];
      const y0 = y(acc), y1 = y(acc + n);
      acc += n;
      const bottom = j === 0 ? y0 : y0 - GAP / 2, topY = j === segs.length - 1 ? y1 : y1 + GAP / 2;
      const h2 = bottom - topY;
      if (h2 <= 0.5) return;
      if (j === segs.length - 1) {
        const r = Math.min(4, bw / 2, h2);
        svg += `<path class="seg" fill="${houseColor(h)}" d="M${x},${bottom} V${topY + r} Q${x},${topY} ${x + r},${topY} H${x + bw - r} Q${x + bw},${topY} ${x + bw},${topY + r} V${bottom} Z"/>`;
      } else {
        svg += `<rect class="seg" fill="${houseColor(h)}" x="${x}" y="${topY}" width="${bw}" height="${h2}"/>`;
      }
    });
    // hit area = the whole column slot (bigger than the mark)
    svg += `<rect class="hit" data-i="${i}" x="${L + i * step}" y="${T}" width="${step}" height="${H - T - B}" fill="transparent"/></g>`;
    if (i % every === 0) svg += `<text x="${L + i * step + step / 2}" y="${H - 6}" text-anchor="middle">${d.key.slice(8, 10)}/${d.key.slice(5, 7)}</text>`;
  });
  svg += '</svg>';
  el.innerHTML = svg;
  const total = days.reduce((s, d) => s + d.n, 0);
  $('daySub').textContent = `Số hồ sơ tạo mới mỗi ngày (giờ Việt Nam), chia theo nhà · ${fmt(total)} hồ sơ trong ${days.length} ngày`;
  el.querySelectorAll('.hit').forEach((h) => {
    const d = days[Number(h.dataset.i)];
    const label = `${d.key.slice(8, 10)}/${d.key.slice(5, 7)}/${d.key.slice(0, 4)}`;
    h.addEventListener('pointermove', (e) => { el.querySelectorAll('.col.hl').forEach((b) => b.classList.remove('hl'));
      h.parentNode.classList.add('hl'); showTip(e, label, [['hồ sơ', fmt(d.n)], ...houseRows(d.houses)]); });
    h.addEventListener('pointerleave', () => { el.querySelectorAll('.col.hl').forEach((b) => b.classList.remove('hl')); hideTip(); });
  });
}

// ---------- donut (part-to-whole): <= 7 parts + "Khác"; color = slot in that order, houses keep the house colors ----------
const PIE_MAX = 7;
function donut(el, rows, { label, filterId, valueFor, colorFor }) {
  const sum = rows.reduce((t, r) => t + r.n, 0);
  if (!sum) { el.innerHTML = '<div class="empty">Không có dữ liệu</div>'; return; }
  let list = rows.filter((r) => r.n > 0).slice(0, PIE_MAX);
  const rest = rows.filter((r) => r.n > 0).slice(PIE_MAX);
  if (rest.length) list.push({ key: '__other', n: rest.reduce((t, r) => t + r.n, 0), approved: rest.reduce((t, r) => t + r.approved, 0),
    rejected: rest.reduce((t, r) => t + r.rejected, 0), other: rest.length,
    houses: rest.reduce((acc, r) => { for (const [h, n] of Object.entries(r.houses || {})) acc[h] = (acc[h] || 0) + n; return acc; }, {}) });
  const current = filterId ? $(filterId).value : '';
  const parts = list.map((r, i) => ({ ...r,
    name: r.key === '__other' ? `Khác (${r.other})` : label(r.key),
    color: r.key === '__other' ? 'var(--h0)' : (colorFor ? colorFor(r.key, i) : `var(--c${i + 1})`),
    pct: 100 * r.n / sum,
    on: !!current && r.key !== '__other' && (valueFor ? valueFor(r.key) : r.key) === current }));
  const R = 88, r0 = 56, C = 90;
  const pt = (a, rad) => `${(C + rad * Math.sin(a)).toFixed(2)},${(C - rad * Math.cos(a)).toFixed(2)}`;
  let a = 0, svg = `<svg viewBox="0 0 180 180" role="img" aria-label="${esc(parts.map((x) => `${x.name} ${x.pct.toFixed(1)}%`).join(', '))}">`;
  parts.forEach((x, i) => {
    const da = 2 * Math.PI * x.n / sum;
    if (parts.length === 1) {
      svg += `<path class="slice" data-i="${i}" tabindex="0" fill="${x.color}" fill-rule="evenodd" d="M${C},${C - R} A${R},${R} 0 1 1 ${C - 0.01},${C - R} Z M${C},${C - r0} A${r0},${r0} 0 1 0 ${C + 0.01},${C - r0} Z"/>`;
    } else {
      const big = da > Math.PI ? 1 : 0;
      svg += `<path class="slice${x.on ? ' on' : ''}" data-i="${i}" tabindex="0" fill="${x.color}" d="M${pt(a, R)} A${R},${R} 0 ${big} 1 ${pt(a + da, R)} L${pt(a + da, r0)} A${r0},${r0} 0 ${big} 0 ${pt(a, r0)} Z"/>`;
    }
    a += da;
  });
  svg += `<text class="ctr-v" x="${C}" y="${C + 4}" text-anchor="middle">${fmt(sum)}</text><text class="ctr-k" x="${C}" y="${C + 22}" text-anchor="middle">hồ sơ</text></svg>`;
  const listHtml = parts.map((x, i) => `<div class="prow${x.on ? ' on' : ''}" data-i="${i}" tabindex="0" role="button" aria-label="${esc(x.name)}: ${x.n} hồ sơ, ${x.pct.toFixed(1)}%">
      <i style="background:${x.color}"></i><span class="pn" title="${esc(x.name)}">${esc(x.name)}</span><span class="pv">${fmt(x.n)}</span><span class="pp">${x.pct.toFixed(1)}%</span></div>`).join('');
  el.innerHTML = svg + `<div class="plist">${listHtml}</div>`;
  const marks = (i) => el.querySelectorAll(`[data-i="${i}"]`);
  el.querySelectorAll('[data-i]').forEach((m) => {
    const i = Number(m.dataset.i), x = parts[i];
    const tipRows = [['hồ sơ', fmt(x.n)], ['Tỉ lệ', `${x.pct.toFixed(1)}%`], ['Đạt', fmt(x.approved)], ['Từ chối / huỷ', fmt(x.rejected)], ...houseRows(x.houses)];
    const on = (e) => { marks(i).forEach((k) => k.classList.add('hl')); showTip(e, x.name, tipRows); };
    const off = () => { marks(i).forEach((k) => k.classList.remove('hl')); hideTip(); };
    m.addEventListener('pointermove', on);
    m.addEventListener('pointerleave', off);
    m.addEventListener('focus', () => { const b = m.getBoundingClientRect(); on({ clientX: b.left + b.width / 2, clientY: b.top, target: m }); });
    m.addEventListener('blur', off);
    if (filterId && x.key !== '__other') {
      const pick = () => { const v = valueFor ? valueFor(x.key) : x.key; $(filterId).value = $(filterId).value === v ? '' : v; hideTip(); reload(); };
      m.addEventListener('click', pick);
      m.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); } });
    } else { m.style.cursor = 'default'; }
  });
}

// ---------- view tabs (remembered per browser) ----------
let view = 'bars';
function setView(v) {
  view = v === 'pie' ? 'pie' : 'bars';
  $('viewBars').classList.toggle('hidden', view !== 'bars');
  $('viewPie').classList.toggle('hidden', view !== 'pie');
  document.querySelectorAll('.tabs button').forEach((b) => { const on = b.dataset.view === view; b.classList.toggle('on', on); b.setAttribute('aria-selected', String(on)); });
  try { localStorage.setItem('visa_stats_view', view); } catch (e) {}
  if (view === 'bars' && lastDays) columns($('byDay'), lastDays);   // its width is 0 while hidden
}

// ---------- tiles ----------
function tiles(t) {
  const decided = t.approved + t.rejected;
  const rate = decided ? `${(100 * t.approved / decided).toFixed(1)}%` : '—';
  const items = [
    ['Tổng hồ sơ', fmt(t.total), '', ''],
    ['Đạt', fmt(t.approved), 'good', ''],
    ['Tỉ lệ đạt', rate, '', decided ? `trên ${fmt(decided)} hồ sơ đã có kết quả` : 'chưa có kết quả'],
    ['Từ chối / huỷ', fmt(t.rejected), 'bad', ''],
    ['Đang xử lý', fmt(t.in_progress), 'info', 'đã nộp, chờ / đang duyệt, đợi sửa'],
    ['Nháp', fmt(t.draft), '', ''],
    ['VIP', fmt(t.vip), 'warn', ''],
  ];
  $('tiles').innerHTML = items.map(([k, v, cls, s]) =>
    `<div class="tile"><div class="k">${esc(k)}</div><div class="v ${cls}">${esc(v)}</div>${s ? `<div class="s">${esc(s)}</div>` : ''}</div>`).join('');
}

// ---------- table ----------
const LIMIT = 50;
const two = (n) => String(n).padStart(2, '0');
// created_at comes as ISO with offset: show it in the browser's time (Vietnam), dd/mm/yyyy hh:mm
const when = (iso) => { if (!iso) return ''; const t = new Date(iso); if (isNaN(t)) return iso;
  return `${two(t.getDate())}/${two(t.getMonth() + 1)}/${t.getFullYear()} ${two(t.getHours())}:${two(t.getMinutes())}`; };
let offset = 0, total = 0, qTimer = null;
// sorted by the server (the list has pages): all the records, not only the 50 shown
let sort = { key: 'created', dir: 'desc' }, rowsSeq = 0;
function markSort() {
  document.querySelectorAll('#heads button.sort').forEach((b) => {
    if (b.dataset.sort === sort.key) b.parentNode.setAttribute('aria-sort', sort.dir === 'asc' ? 'ascending' : 'descending');
    else b.parentNode.removeAttribute('aria-sort');
  });
}
markSort();
$('heads').addEventListener('click', (e) => {
  const b = e.target.closest('button.sort');
  if (!b) return;
  const k = b.dataset.sort;
  const dir = sort.key === k ? (sort.dir === 'asc' ? 'desc' : 'asc') : (k === 'created' || k === 'vip' ? 'desc' : 'asc');
  sort = { key: k, dir }; offset = 0; markSort();
  loadRows().catch((err) => message(esc(err.message)));
});
async function loadRows() {
  const my = ++rowsSeq;
  const d = await api('/web/admin/records?' + query({ q: $('q').value.trim(), sort: sort.key, dir: sort.dir, limit: LIMIT, offset }));
  if (my !== rowsSeq) return;   // a newer search / sort is on its way
  total = d.total;
  $('rows').innerHTML = d.items.map((r) => `<tr>
      <td class="num">${esc(when(r.created_at))}</td><td class="name">${esc(r.full_name)}</td>
      <td class="mono">${esc(r.passport_number)}</td><td>${esc(r.visa_type)}</td>
      <td><span class="chip ${esc(r.status)}">${esc(STATUS_VI[r.status] || r.status)}</span></td>
      <td class="reason">${esc(r.reject_reason)}</td><td${r.agency_code ? '' : ' class="dim"'}>${esc(r.agency_code || '—')}</td>
      <td>${esc(r.house)}</td><td${r.staff_code ? '' : ' class="dim"'}>${esc(r.staff_code || '—')}</td><td>${r.is_vip ? '<span class="vip">VIP</span>' : ''}</td></tr>`).join('')
    || '<tr><td colspan="10" class="muted">Không có hồ sơ</td></tr>';
  $('tableSub').textContent = `${fmt(total)} hồ sơ theo bộ lọc`;
  $('pageInfo').textContent = total ? `${offset + 1}–${Math.min(offset + LIMIT, total)} / ${fmt(total)}` : '';
  $('prev').disabled = offset === 0; $('next').disabled = offset + LIMIT >= total;
}

// ---------- load ----------
let seq = 0, lastDays = null;
async function reload() {
  saveFilters();
  const my = ++seq;
  $('root').classList.add('loading');
  try {
    const [c] = await Promise.all([api('/web/admin/charts?' + query()), (offset = 0, loadRows())]);
    if (my !== seq) return;
    tiles(c.totals);
    legend(c.houses || []);
    lastDays = c.by_day;
    if (view === 'bars') columns($('byDay'), c.by_day);
    hbars($('byAgency'), c.by_agency, { label: (k) => k === OPTS.unknown_agency ? NONE_LABEL.agency : (agencyName(k)), filterId: 'agency', max: 12 });
    hbars($('byVisa'), c.by_visa, { label: (k) => k || '(trống)', filterId: 'visa' });
    hbars($('byStatus'), c.by_status, { label: (k) => STATUS_VI[k] || k, filterId: 'status' });
    hbars($('byStaff'), c.by_staff, { label: (k) => k === OPTS.unknown_staff ? NONE_LABEL.staff : k, filterId: 'staff' });
    hbars($('byHouse'), c.by_house, { label: (k) => k || '(trống)', filterId: 'house' });
    const agencyLabel = (k) => k === OPTS.unknown_agency ? NONE_LABEL.agency : agencyName(k);
    donut($('pieStatus'), c.by_status, { label: (k) => STATUS_VI[k] || k, filterId: 'status', colorFor: (k, i) => STATUS_COLOR[k] || `var(--c${i + 1})` });
    donut($('pieVisa'), c.by_visa, { label: (k) => k || '(trống)', filterId: 'visa' });
    donut($('pieHouse'), c.by_house, { label: (k) => k || '(trống)', filterId: 'house', colorFor: (k) => houseColor(k) });
    donut($('pieStaff'), c.by_staff, { label: (k) => k === OPTS.unknown_staff ? NONE_LABEL.staff : k, filterId: 'staff' });
    donut($('pieAgency'), c.by_agency, { label: agencyLabel, filterId: 'agency' });
    $('msg').classList.add('hidden');
  } catch (e) {
    message(esc(e.message));
  } finally { if (my === seq) $('root').classList.remove('loading'); }
}
function agencyName(code) {
  const a = OPTS.agencies.find((x) => x.code === code);
  return a && a.name && a.name !== code ? `${code} · ${a.name}` : code;
}

async function init() {
  if (!key) { message('Bạn chưa đăng nhập. <a href="/web">Đăng nhập ở trang khai hồ sơ</a> rồi mở lại trang này.'); return; }
  try {
    const me = await api('/web/me');
    $('who').textContent = `${me.username} (${me.staff})`;
    OPTS = { ...OPTS, ...(await api('/web/admin/options')) };
    fillSelect('house', (OPTS.houses || []).map((h) => ({ value: h, label: h })));
    fillSelect('agency', [{ value: OPTS.unknown_agency, label: NONE_LABEL.agency },
      ...OPTS.agencies.map((a) => ({ value: a.code, label: agencyName(a.code) + (a.houses?.length ? ` (${a.houses.join(', ')})` : '') }))]);
    fillSelect('staff', [{ value: OPTS.unknown_staff, label: NONE_LABEL.staff }, ...(OPTS.staff || []).map((s) => ({ value: s, label: s }))]);
    fillSelect('visa', (me.visa_codes || []).map((v) => ({ value: v, label: v })));
    fillSelect('status', (OPTS.statuses || []).map((s) => ({ value: s, label: STATUS_VI[s] || s })));
  } catch (e) {
    if (e.status === 403) { message('Trang thống kê chỉ dành cho tài khoản <b>ADMIN</b>.'); return; }
    if (e.status === 401) { message('Phiên đăng nhập hết hạn. <a href="/web">Đăng nhập lại</a>.'); return; }
    message(esc(e.message)); return;
  }
  $('app').classList.remove('hidden');
  document.querySelectorAll('.tabs button').forEach((b) => { b.onclick = () => setView(b.dataset.view); });
  try { setView(localStorage.getItem('visa_stats_view') || 'bars'); } catch (e) { setView('bars'); }
  if (!loadFilters()) setRange('30'); else markPreset('');
  document.querySelectorAll('#presets button').forEach((b) => { b.onclick = () => { setRange(b.dataset.range); reload(); }; });
  FILTERS.forEach((id) => $(id).addEventListener('change', () => { if (id === 'from' || id === 'to') markPreset(''); reload(); }));
  $('reset').onclick = () => { FILTERS.forEach((id) => { $(id).value = ''; }); setRange('30'); reload(); };
  $('q').addEventListener('input', () => { clearTimeout(qTimer); qTimer = setTimeout(() => { offset = 0; loadRows().catch((e) => message(esc(e.message))); }, 350); });
  $('prev').onclick = () => { offset = Math.max(0, offset - LIMIT); loadRows(); };
  $('next').onclick = () => { offset += LIMIT; loadRows(); };
  let rt; window.addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(() => { if (lastDays && view === 'bars') columns($('byDay'), lastDays); }, 200); });
  reload();
}
init();
