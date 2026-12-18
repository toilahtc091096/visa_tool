// /web/hk — open an ImmD session: the server takes a ticket and a captcha, staff types the code (docs/hk_spec.md §9).
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
let key = '';
try { key = localStorage.getItem('visa_web_key') || ''; } catch (e) {}
const SESSION_KEY = 'visa_hk_session';
let current = '';            // session id shown in the captcha / ready card
let expireTimer = null;

async function api(path, body) {
  const opts = { method: body === undefined ? 'GET' : 'POST', headers: { 'X-Api-Key': key } };
  if (body !== undefined) { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
  const res = await fetch(path, opts);
  let data = {};
  try { data = await res.json(); } catch (e) {}
  const d = data.detail || data;
  if (!res.ok || (d.ok === false && !d.captcha_image)) {
    const err = new Error(d.error || `Lỗi ${res.status}`); err.status = res.status; throw err;
  }
  return d;
}

function message(html) { $('msg').innerHTML = html; $('msg').classList.toggle('hidden', !html); }
function show(id, on) { $(id).classList.toggle('hidden', !on); }
function busy(btn, on) { btn.disabled = on; if (on) btn.dataset.label = btn.textContent; btn.textContent = on ? 'Đang xử lý…' : (btn.dataset.label || btn.textContent); }
function remember(id) { current = id; try { id ? sessionStorage.setItem(SESSION_KEY, id) : sessionStorage.removeItem(SESSION_KEY); } catch (e) {} }
function captchaError(text) { $('captchaErr').textContent = text || ''; show('captchaErr', !!text); }

// ---- tabs: ① Hồ sơ mới  ② Xem trước & chạy  ③ Hồ sơ đã lưu (hash #moi / #chay / #da-luu) ----
const TABS = ['moi', 'chay', 'da-luu'];
function showTab(name, updateHash = true) {
  if (!TABS.includes(name)) name = 'moi';
  document.querySelectorAll('[data-panel]').forEach((p) => p.classList.toggle('hidden', p.dataset.panel !== name));
  document.querySelectorAll('[data-tab]').forEach((t) => t.setAttribute('aria-selected', String(t.dataset.tab === name)));
  if (updateHash && location.hash !== '#' + name) history.replaceState(null, '', '#' + name);
}
window.hkShowTab = showTab;
document.querySelectorAll('[data-tab]').forEach((t) => t.addEventListener('click', () => showTab(t.dataset.tab)));
window.addEventListener('hashchange', () => showTab(location.hash.slice(1), false));

// session bar: "Bắt đầu khai" only when there is nothing open in this tab
function barState(state) {          // '' | 'captcha' | 'ready'
  show('btnStart', !state); show('barIdle', !state);
  show('captchaCard', state === 'captcha'); show('readyCard', state === 'ready');
}

function showCaptcha(d) {
  remember(d.session_id);
  $('captchaImg').src = d.captcha_image;
  $('captchaCode').value = '';
  barState('captcha');
  $('captchaCode').focus();
}

function showReady(d) {
  remember(d.session_id);
  barState('ready');
  $('readyTrn').textContent = d.trn || '—';
  $('readySid').textContent = d.session_id || '';
  $('btnCopySid').title = d.session_id || '';
  let left = d.expires_in ?? 0;
  clearInterval(expireTimer);
  const paint = () => { $('readyExpire').textContent = left > 0 ? `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}` : 'đã hết hạn'; };
  paint();
  expireTimer = setInterval(() => { left = Math.max(0, left - 1); paint(); }, 1000);
}

function clearCards() { remember(''); clearInterval(expireTimer); barState(''); captchaError(''); }

async function loadSessions() {
  const d = await api('/web/hk/sessions');
  $('who').textContent = d.user ? `Đăng nhập: ${d.user}` : '';
  const rows = d.sessions || [];
  $('sessionsBox').querySelector('summary').textContent = `Phiên đang mở (${rows.length})`;
  $('sessions').innerHTML = rows.length ? `<table><thead><tr><th>Mở lúc</th><th>Người</th><th>Trạng thái</th><th>TRN</th><th></th></tr></thead><tbody>${
    rows.map((s) => `<tr><td>${new Date(s.created_at * 1000).toLocaleTimeString('vi-VN')}</td><td>${esc(s.username)}</td>`
      + `<td>${s.state === 'ready' ? '<span class="good">Sẵn sàng khai</span>' : s.state === 'running' ? 'Đang chạy hồ sơ' : 'Chờ captcha'}</td><td>${esc(s.trn || '—')}</td>`
      + `<td><button class="btn ghost" data-open="${esc(s.session_id)}">Mở</button><button class="btn ghost" data-close="${esc(s.session_id)}">Đóng</button></td></tr>`).join('')
  }</tbody></table>` : 'Chưa có phiên nào.';
  return rows;
}

async function openSession(id) {
  const d = await api(`/web/hk/session/${encodeURIComponent(id)}`);
  if (d.state === 'ready' || d.state === 'running') { showReady(d); return; }
  showCaptcha(await api(`/web/hk/session/${encodeURIComponent(id)}/captcha/refresh`, {}));
}

async function closeSession(id) {
  await api(`/web/hk/session/${encodeURIComponent(id)}/close`, {});
  if (id === current) clearCards();
  await loadSessions();
}

$('btnStart').addEventListener('click', async () => {
  const btn = $('btnStart');
  busy(btn, true); captchaError('');
  try { showCaptcha(await api('/web/hk/session/start', {})); await loadSessions(); }
  catch (e) { message(esc(e.message)); }
  finally { busy(btn, false); }
});

$('btnReload').addEventListener('click', async () => {
  try { showCaptcha(await api(`/web/hk/session/${encodeURIComponent(current)}/captcha/refresh`, {})); captchaError(''); }
  catch (e) { captchaError(e.message); }
});

$('captchaForm').addEventListener('submit', async (ev) => {
  ev.preventDefault();
  const btn = $('btnSubmit');
  busy(btn, true); captchaError('');
  try {
    const d = await api(`/web/hk/session/${encodeURIComponent(current)}/captcha`, { code: $('captchaCode').value });
    if (d.ok === false) { showCaptcha(d); captchaError(d.error); }
    else { showReady(d); message(''); }
    await loadSessions();
  } catch (e) {
    captchaError(e.message);
    if (e.status === 404) { clearCards(); await loadSessions(); }
  } finally { busy(btn, false); }
});

$('btnCancel').addEventListener('click', () => closeSession(current).catch((e) => captchaError(e.message)));
$('btnClose').addEventListener('click', () => closeSession(current).catch((e) => message(esc(e.message))));
$('btnCopySid').addEventListener('click', () => { navigator.clipboard?.writeText($('readySid').textContent).then(() => message('Đã chép session_id')).catch(() => {}); });

// ---- preview (POST /web/hk/preview: same body as /run-hk, always a dry run) ----
let pvBody = null;

async function readBody() {
  const text = $('pvText').value.trim() || (($('pvFile').files[0] && await $('pvFile').files[0].text()) || '').trim();
  if (!text) throw new Error('Chọn file JSON hoặc dán body /run-hk');
  try { return JSON.parse(text); } catch (e) { throw new Error('JSON không đọc được: ' + e.message); }
}

function kb(n) { return n >= 1048576 ? (n / 1048576).toFixed(1) + ' MB' : Math.round(n / 1024) + ' KB'; }

// sub-tabs of the preview result: Tổng quan · Thay đổi · 1…6 (form ImmD) · Lệnh chạy thật
let pvTab = '';
const PV_SHORT = ['1. Người xin', '2. Đi lại', '3. Chuyến đi', '4. Du lịch', '5. Cam đoan', '6. File'];   // hk/preview.py order
function showPv(id) {
  pvTab = id;
  document.querySelectorAll('#pvResult .pv-panel').forEach((p) => p.classList.toggle('hidden', p.dataset.pv !== id));
  document.querySelectorAll('#pvTabs [data-pv-tab]').forEach((t) => t.setAttribute('aria-selected', String(t.dataset.pvTab === id)));
}

function renderPvTabs(d) {
  const nWarn = (d.warnings || []).length;
  const tabs = [{ id: 'tong-quan', label: 'Tổng quan', badge: nWarn, bad: nWarn > 0 }];
  if (d.edit) {
    const n = d.edit.checked ? (d.edit.changes || []).length : '?';
    tabs.push({ id: 'sua', label: 'Thay đổi', badge: n, bad: false });
  }
  (d.preview || []).forEach((s, i) => {
    const empty = s.rows.filter((r) => r.warn).length;
    tabs.push({ id: `s${i + 1}`, label: PV_SHORT[i] || s.title.replace(/\s*\(.*\)\s*$/, ''), badge: empty, bad: empty > 0, title: s.title });
  });
  tabs.push({ id: 'chay', label: 'Chạy thật', badge: 0, title: 'Chạy thật: lưu đơn trên ImmD' });
  $('pvTabs').innerHTML = tabs.map((t) => `<button class="tab" type="button" role="tab" data-pv-tab="${t.id}" title="${esc(t.title || t.label)}">${esc(t.label)}${
    t.badge ? ` <span class="tab-badge${t.bad ? '' : ' neutral'}" title="${t.bad ? 'cảnh báo / ô trống' : 'số ô thay đổi'}">${esc(t.badge)}</span>` : ''}</button>`).join('');
  const ids = tabs.map((t) => t.id);
  showPv(ids.includes(pvTab) ? pvTab : (d.edit?.checked ? 'sua' : 'tong-quan'));
}

$('pvTabs').addEventListener('click', (ev) => {
  const t = ev.target.closest('[data-pv-tab]');
  if (t) showPv(t.dataset.pvTab);
});

function renderEdit(d) {
  const e = d.edit;
  if (!e) { $('pvEdit').innerHTML = ''; return; }
  if (!e.checked) {
    $('pvEdit').innerHTML = `<h2>Sửa đơn ${esc(e.ref_no)}</h2><p class="sub">Chưa so với đơn đang lưu: mở phiên (captcha) và tick "Dùng phiên đang mở" rồi Xem trước lại.</p>`;
    return;
  }
  const f = e.files || {};
  const list = (xs) => (xs && xs.length ? xs.map(esc).join(', ') : '—');
  const ch = e.changes || [];
  $('pvEdit').innerHTML = `<h2>Sửa đơn ${esc(e.ref_no)} <span class="pill">đã lưu ${esc(e.save_count ?? '?')} lần · hạn ${esc(e.save_expired_on || '?')}</span></h2>
    <p class="sub">Chạy thật sẽ lưu đè đơn này (không tạo đơn mới). ${ch.length ? `${ch.length} ô thay đổi:` : '<span class="good">Không ô nào khác đơn đang lưu.</span>'}</p>
    ${ch.length ? `<table class="form-table diff"><thead><tr><th>Ô</th><th>Đang lưu trên ImmD</th><th>Sau khi sửa</th></tr></thead><tbody>${
      ch.map((c) => `<tr><td class="lbl">${esc(c.label)}<small>${esc(c.section)}</small></td><td class="old">${esc(c.before)}</td><td class="new">${esc(c.after)}</td></tr>`).join('')
    }</tbody></table>` : ''}
    <h3>File</h3>
    <dl class="kv"><dt>Giữ (đã có trên ImmD)</dt><dd>${list(f.keep)}</dd><dt>Tải lên mới</dt><dd>${list(f.upload)}</dd>
      <dt>Xoá khỏi đơn</dt><dd>${list(f.delete)}</dd></dl>`;
}

function renderPreview(d, body) {
  const nWarn = (d.warnings || []).length;
  const empty = (d.preview || []).reduce((n, s) => n + s.rows.filter((r) => r.warn).length, 0);
  $('pvHead').innerHTML = (nWarn || empty)
    ? `<span class="err">Cần soát: ${nWarn} cảnh báo, ${empty} ô trống</span>`
    : '<span class="good">✓ Hồ sơ đủ, form dựng được</span>';
  $('pvWarnings').innerHTML = (d.warnings || []).map((w) => `<li>${esc(w)}</li>`).join('');

  const it = d.itinerary || {};
  const passport = body.case?.applicant?.passport_no || '';
  $('pvItin').innerHTML = `<h3>Lịch trình</h3><ol class="days">${(it.days || []).map((x) => `<li>${esc(x)}</li>`).join('')}</ol>`
    + (it.pdf && it.pdf.endsWith('.pdf') ? `<button class="btn ghost" type="button" data-pdf="${esc(passport)}">Mở PDF lịch trình</button>` : `<span class="pill">${esc(it.pdf || '')}</span>`);

  $('pvUploads').innerHTML = `<table><thead><tr><th>#</th><th>File</th><th>Loại</th><th>Mục trên ImmD</th><th>Cỡ</th></tr></thead><tbody>${
    (d.uploads || []).map((u, i) => `<tr><td>${i + 1}</td><td>${esc(u.name)}</td><td>${esc(u.kind)}</td><td>${esc(u.file_type)}</td><td>${kb(u.bytes)}</td></tr>`).join('')
  }</tbody></table>`;

  $('pvSections').innerHTML = (d.preview || []).map((s, i) => `<div class="card pv-panel hidden" data-pv="s${i + 1}"><h2>${esc(s.title)}</h2>
    <table class="form-table"><tbody>${s.rows.map((r) => `<tr class="${r.warn ? 'warn' : ''}">
      <td class="lbl">${esc(r.label)}${r.immd ? `<small>${esc(r.immd)}</small>` : ''}</td>
      <td class="val">${esc(r.value)}</td><td class="key">${esc(r.key)}</td></tr>`).join('')}</tbody></table></div>`).join('');

  renderEdit(d);
  const real = { ...body, session_id: current || '<session_id trên trang này>', dry_run: false };
  $('pvCurl').textContent = '# body chạy thật: lưu đoạn JSON dưới thành run_hk_real.json trên server rồi gọi\n'
    + 'curl -sS -X POST "http://127.0.0.1:10000/run-hk" -H "X-Api-Key: $VISA_API_KEY" \\\n'
    + '     -H "Content-Type: application/json" --data @run_hk_real.json\n\n'
    + JSON.stringify(real, null, 2);
  fillRunBody();
  renderPvTabs(d);
  show('pvResult', true);
}

$('btnPreview').addEventListener('click', async () => {
  const btn = $('btnPreview');
  busy(btn, true); $('pvErr').textContent = ''; show('pvErr', false);
  try {
    const body = await readBody();
    pvBody = { ...body };
    const editRef = $('pvEditRef').value.trim();
    if (editRef) pvBody.edit = { ...(pvBody.edit || {}), ref_no: editRef }; else delete pvBody.edit;
    if ($('pvUseSession').checked && current) pvBody.session_id = current; else delete pvBody.session_id;
    const res = await fetch('/web/hk/preview', { method: 'POST', headers: { 'X-Api-Key': key, 'Content-Type': 'application/json' }, body: JSON.stringify(pvBody) });
    const data = await res.json().catch(() => ({}));
    const d = data.detail || data;
    if (!res.ok) {
      show('pvResult', false);
      $('pvErr').innerHTML = esc(d.error || `Lỗi ${res.status}`) + (d.errors ? `<ul>${d.errors.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : '');
      show('pvErr', true);
      return;
    }
    renderPreview(d, pvBody);
    $('pvResult').scrollIntoView({ behavior: 'smooth', block: 'start' });
  } catch (e) { $('pvErr').textContent = e.message; show('pvErr', true); }
  finally { busy(btn, false); }
});

$('pvFile').addEventListener('change', async () => {
  const file = $('pvFile').files[0];
  if (!file) return;
  $('pvText').value = '';
  try { const b = JSON.parse(await file.text()); $('pvEditRef').value = b.edit?.ref_no || ''; } catch (e) {}
});

$('pvItin').addEventListener('click', async (ev) => {
  const b = ev.target.closest('[data-pdf]');
  if (!b) return;
  try {
    const res = await fetch(`/web/hk/itinerary/${encodeURIComponent(b.dataset.pdf)}`, { headers: { 'X-Api-Key': key } });
    if (!res.ok) throw new Error(((await res.json().catch(() => ({}))).detail || {}).error || `Lỗi ${res.status}`);
    window.open(URL.createObjectURL(await res.blob()), '_blank');
  } catch (e) { message(esc(e.message)); }
});

// ---- run for real from the page (POST /web/hk/run, the user's own key, like /web/run for China) ----
function realBody() {
  const b = { ...(pvBody || {}), dry_run: false };
  if (current) b.session_id = current; else delete b.session_id;
  return b;
}
function fillRunBody() { $('runBody').value = JSON.stringify(realBody(), null, 2); show('runResult', false); }

// JSON, or a curl to /run-hk with the body inline (-d / --data / --data-raw '...')
function parseRunInput(text) {
  text = text.trim();
  if (!text) throw new Error('Chưa có body để chạy');
  if (/^curl\b/.test(text)) {
    if (!/\/run-hk\b/.test(text)) throw new Error('Curl không gọi /run-hk');
    if (/--data(-binary|-raw)?\s+@|-d\s+@/.test(text)) throw new Error('Curl đọc body từ file (@...): dán nội dung JSON thay cho lệnh');
    const m = text.match(/(?:-d|--data(?:-raw|-binary)?)\s+'([\s\S]*)'/);
    if (!m) throw new Error("Không thấy phần -d '{...}' trong curl");
    text = m[1].replace(/'\\''/g, "'");
  }
  let body;
  try { body = JSON.parse(text); } catch (e) { throw new Error('JSON không đọc được: ' + e.message); }
  if (!body || typeof body !== 'object' || !body.case) throw new Error('Body thiếu "case"');
  if (!body.session_id || String(body.session_id).startsWith('<')) {
    if (!current) throw new Error('Chưa mở phiên ImmD: bấm Bắt đầu khai + gõ captcha rồi chạy');
    body.session_id = current;
  }
  return { ...body, dry_run: false };
}

function renderRunResult(ok, d) {
  const box = $('runResult');
  box.className = ok ? 'ok' : 'err';
  if (ok) {
    const w = (d.warnings || []).map((x) => `<li>${esc(x)}</li>`).join('');
    box.innerHTML = `<b class="good">✓ Đã lưu trên ImmD</b> · ref_no <code>${esc(d.ref_no)}</code>${copyBtn(d.ref_no, 'ref_no')}`
      + (d.save_expired_on ? ` · hạn lưu ${esc(d.save_expired_on)}` : '')
      + (d.ern ? ` · ERN ${esc(d.ern)}` : '') + (d.email ? ` · email ${esc(d.email)}` : '')
      + (w ? `<ul class="warn-list">${w}</ul>` : '')
      + '<p class="sub">Phiên đã đóng. Mở đơn trên ImmD (nút ↗ Mở trang ImmD) bằng ref_no + ngày sinh để soát rồi Submit.</p>';
  } else {
    box.innerHTML = `<b class="bad">✗ ${esc(d.error || 'Lỗi')}</b>${d.step ? ` <span class="pill">bước ${esc(d.step)}</span>` : ''}`
      + (d.errors?.length ? `<ul>${d.errors.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : '');
  }
  show('runResult', true);
}

$('btnRunReset').addEventListener('click', fillRunBody);
$('runResult').addEventListener('click', (ev) => {
  const b = ev.target.closest('[data-copy]');
  if (b) navigator.clipboard?.writeText(b.dataset.copy).then(() => message(`Đã chép ${esc(b.dataset.what)}`)).catch(() => {});
});
$('btnRunReal').addEventListener('click', async () => {
  const btn = $('btnRunReal');
  let body;
  try { body = parseRunInput($('runBody').value); } catch (e) { renderRunResult(false, { error: e.message }); return; }
  const who = body.case?.applicant ? `${body.case.applicant.surname || ''} ${body.case.applicant.given_names || ''}`.trim() : '';
  const what = body.edit?.ref_no ? `lưu đè đơn ${body.edit.ref_no}` : 'tạo và lưu đơn mới';
  if (!window.confirm(`Chạy thật: ${what} trên ImmD${who ? ` cho ${who}` : ''}?\nTải file lên ImmD, dùng hết phiên đang mở.`)) return;
  busy(btn, true); show('runResult', false);
  try {
    const res = await fetch('/web/hk/run', { method: 'POST', headers: { 'X-Api-Key': key, 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    const data = await res.json().catch(() => ({}));
    const d = data.detail || data;
    renderRunResult(res.ok && d.ok !== false, res.ok ? d : { ...d, error: d.error || `Lỗi ${res.status}` });
    if (res.ok) loadApps().catch(() => {});
  } catch (e) { renderRunResult(false, { error: e.message }); }
  finally {
    busy(btn, false);
    try { const rows = await loadSessions(); if (current && !rows.some((s) => s.session_id === current)) clearCards(); } catch (e) {}
  }
});

$('btnCopyCurl').addEventListener('click', () => { navigator.clipboard?.writeText($('pvCurl').textContent).then(() => message('Đã chép lệnh chạy thật')).catch(() => {}); });

// ---- applications saved on ImmD (GET /web/hk/applications, hk_applications) ----
let apps = { rows: [], user: '', isAdmin: false, soon: 3 };
let appTimer = null;

function fmtDay(iso) { return iso ? iso.split('-').reverse().join('/') : ''; }
function fmtTime(iso) { return iso ? new Date(iso).toLocaleString('vi-VN', { dateStyle: 'short', timeStyle: 'short' }) : ''; }
function copyBtn(text, label) { return text ? `<button class="btn ghost mini" type="button" data-copy="${esc(text)}" data-what="${esc(label)}">Chép</button>` : ''; }

function expiryCell(r) {
  if (r.status === 'submitted') return '<span class="pill">Đã nộp</span>';
  if (r.days_left === null || r.days_left === undefined) return '—';
  const est = r.expiry_estimated ? ' <small title="ImmD không trả hạn: tính từ lúc lưu + 14 ngày">(ước tính)</small>' : '';
  const day = `${fmtDay(r.expires_on)}${est}`;
  if (r.days_left < 0) return `<span class="bad">Hết hạn</span><small>${day}</small>`;
  const left = r.days_left === 0 ? 'Hết hạn hôm nay' : `Còn ${r.days_left} ngày`;
  return `<span class="${r.days_left <= apps.soon ? 'bad' : ''}">${left}</span><small>${day}</small>`;
}

function statusCell(r) {
  if (r.status === 'saved') return '<span class="good">Đã lưu</span>';
  if (r.status === 'draft') return '<span class="pill">Chưa lưu ImmD</span><small>n8n đã đọc thông tin khách</small>';
  if (r.status === 'submitted') return 'Đã nộp';
  return `<span class="bad">Lỗi</span>${r.error ? `<small class="clip" title="${esc(r.error)}">${esc(r.error)}</small>` : ''}`;
}

function renderApps() {
  const hide = $('appHideDone').checked;
  const rows = apps.rows.filter((r) => !(hide && r.status === 'submitted'));
  if (!rows.length) { $('apps').innerHTML = apps.rows.length ? 'Không có hồ sơ nào chưa nộp.' : 'Chưa có hồ sơ nào.'; return; }
  $('apps').innerHTML = `<div class="scroll"><table class="apps"><thead><tr><th>Khách</th><th>Mã mở lại (ref_no + ngày sinh)</th><th>Hạn lưu</th>`
    + `<th>Người chạy</th><th>Trạng thái</th><th></th></tr></thead><tbody>${rows.map((r) => {
      const mine = apps.isAdmin || r.created_by === apps.user;
      const soon = r.status === 'saved' && r.days_left !== null && r.days_left <= apps.soon;
      return `<tr class="${soon ? 'soon' : ''}${r.status === 'submitted' ? ' done' : ''}">
        <td><b>${esc(r.full_name)}</b><small>${esc(r.passport_no)}${r.email ? ' · ' + esc(r.email) : ''}</small></td>
        <td>${r.ref_no ? `<code>${esc(r.ref_no)}</code>${copyBtn(r.ref_no, 'ref_no')}` : '—'}
          <small>${esc(r.dob)} ${copyBtn(r.dob, 'ngày sinh')}</small></td>
        <td>${expiryCell(r)}</td>
        <td>${esc(r.created_by)}<small>${fmtTime(r.created_at)}${r.house ? ' · ' + esc(r.house) : ''}</small></td>
        <td>${statusCell(r)}</td>
        <td class="acts">${mine && r.status !== 'error' ? `<button class="btn ghost mini" type="button" data-ref="${r.id}">Sửa mã</button>` : ''}${
          r.ref_no && r.status !== 'submitted' ? `<button class="btn ghost mini" type="button" data-immd="${r.id}" title="Chép ref_no rồi mở trang ImmD với ticket mới">Mở trên ImmD</button>` : ''}${
          mine && r.status === 'saved' ? `<button class="btn ghost mini" type="button" data-edit="${r.id}" title="Sửa và lưu đè đơn này trên ImmD (không tạo đơn mới)">Sửa đơn</button>` : ''}${
          mine && r.status === 'saved' ? `<button class="btn ghost mini" type="button" data-status="submitted" data-id="${r.id}">Đã nộp</button>` : ''}${
          mine && r.status === 'submitted' ? `<button class="btn ghost mini" type="button" data-status="saved" data-id="${r.id}">Chưa nộp</button>` : ''}</td>
      </tr>`;
    }).join('')}</tbody></table></div>`;
}

async function loadApps() {
  $('appErr').textContent = ''; show('appErr', false);
  try {
    const d = await api(`/web/hk/applications?q=${encodeURIComponent($('appQ').value.trim())}`);
    apps = { rows: d.applications || [], user: d.user, isAdmin: !!d.is_admin, soon: d.soon_days ?? 3 };
    renderApps();
    const soon = apps.rows.filter((r) => r.status === 'saved' && r.days_left !== null && r.days_left <= apps.soon).length;
    $('tabSoon').textContent = soon ? `${soon} sắp hết hạn` : '';
    show('tabSoon', soon > 0);
  } catch (e) { $('appErr').textContent = e.message; show('appErr', true); }
}

async function updateApp(id, body) {
  const d = await api(`/web/hk/applications/${id}`, body);
  apps.rows = apps.rows.map((r) => (r.id === d.application.id ? { ...r, ...d.application } : r));
  renderApps();
}

$('apps').addEventListener('click', async (ev) => {
  const copy = ev.target.closest('[data-copy]');
  const ref = ev.target.closest('[data-ref]');
  const st = ev.target.closest('[data-status]');
  try {
    if (copy) await navigator.clipboard?.writeText(copy.dataset.copy).then(() => message(`Đã chép ${esc(copy.dataset.what)}: ${esc(copy.dataset.copy)}`));
    if (ref) {
      const row = apps.rows.find((r) => String(r.id) === ref.dataset.ref);
      const val = window.prompt(`Mã ref_no mới của ${row.full_name} (sau lần Save and Exit cuối trên ImmD).\nHạn lưu tính lại từ hôm nay + 14 ngày.`, row.ref_no || '');
      if (val !== null && val.trim() && val.trim() !== row.ref_no) { await updateApp(row.id, { ref_no: val.trim() }); message('Đã cập nhật ref_no'); }
    }
    const immd = ev.target.closest('[data-immd]');
    if (immd) {
      const row = apps.rows.find((r) => String(r.id) === immd.dataset.immd);
      window.open('/web/hk/immd', '_blank', 'noopener,noreferrer');      // new ticketId on every open
      await navigator.clipboard?.writeText(row.ref_no).catch(() => {});
      message(`Đã mở trang ImmD (ticket mới) và chép ref_no <b>${esc(row.ref_no)}</b>. Trên ImmD: tick đồng ý + gõ captcha → `
        + `<b>Retrieve Saved Application</b> → dán ref_no, ngày sinh <b>${esc(row.dob)}</b>.`);
    }
    const edit = ev.target.closest('[data-edit]');
    if (edit) {
      const d = await api(`/web/hk/applications/${edit.dataset.edit}/edit-body`);
      $('pvText').value = JSON.stringify(d.body, null, 2);
      $('pvFile').value = '';
      $('pvEditRef').value = d.body.edit.ref_no;
      showTab('chay');
      $('pvText').scrollIntoView({ behavior: 'smooth', block: 'center' });
      message('Đã nạp body cũ vào ô Xem trước: sửa phần case cần đổi, mở phiên (captcha) rồi bấm Xem trước để thấy các ô thay đổi.');
    }
    if (st) {
      if (st.dataset.status === 'submitted' && !window.confirm('Đánh dấu hồ sơ này đã Submit trên ImmD?')) return;
      await updateApp(Number(st.dataset.id), { status: st.dataset.status });
    }
  } catch (e) { message(esc(e.message)); }
});

$('appQ').addEventListener('input', () => { clearTimeout(appTimer); appTimer = setTimeout(loadApps, 300); });
$('appHideDone').addEventListener('change', renderApps);
$('btnAppReload').addEventListener('click', loadApps);

$('sessions').addEventListener('click', (ev) => {
  const open = ev.target.closest('[data-open]');
  const close = ev.target.closest('[data-close]');
  if (open) openSession(open.dataset.open).catch((e) => message(esc(e.message)));
  if (close) closeSession(close.dataset.close).catch((e) => message(esc(e.message)));
});

(async function init() {
  if (!key) { message('Chưa đăng nhập. Hãy <a href="/web">đăng nhập ở trang khai hồ sơ</a> rồi quay lại.'); return; }
  try {
    const rows = await loadSessions();
    show('app', true);
    showTab(location.hash.slice(1), false);
    loadApps();
    let saved = '';
    try { saved = sessionStorage.getItem(SESSION_KEY) || ''; } catch (e) {}
    if (saved && rows.some((s) => s.session_id === saved)) await openSession(saved).catch(() => remember(''));
  } catch (e) {
    message(e.status === 401 ? 'Phiên đăng nhập hết hạn. Hãy <a href="/web">đăng nhập lại</a>.' : esc(e.message));
  }
})();
