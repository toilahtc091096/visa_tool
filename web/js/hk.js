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
function fmtSeconds(s) { const m = Math.floor(s / 60); return m > 0 ? `${m} phút ${s % 60} giây` : `${s} giây`; }

function showCaptcha(d) {
  remember(d.session_id);
  $('captchaImg').src = d.captcha_image;
  $('captchaCode').value = '';
  show('readyCard', false); show('captchaCard', true);
  $('captchaCode').focus();
}

function showReady(d) {
  remember(d.session_id);
  show('captchaCard', false); show('readyCard', true);
  $('readyTrn').textContent = d.trn || '—';
  $('readySid').textContent = d.session_id || '';
  let left = d.expires_in ?? 0;
  clearInterval(expireTimer);
  const paint = () => { $('readyExpire').textContent = left > 0 ? fmtSeconds(left) + ' không dùng' : 'đã hết hạn'; };
  paint();
  expireTimer = setInterval(() => { left = Math.max(0, left - 1); paint(); }, 1000);
}

function clearCards() { remember(''); clearInterval(expireTimer); show('captchaCard', false); show('readyCard', false); captchaError(''); }

async function loadSessions() {
  const d = await api('/web/hk/sessions');
  $('who').textContent = d.user ? `Đăng nhập: ${d.user}` : '';
  const rows = d.sessions || [];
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
    let saved = '';
    try { saved = sessionStorage.getItem(SESSION_KEY) || ''; } catch (e) {}
    if (saved && rows.some((s) => s.session_id === saved)) await openSession(saved).catch(() => remember(''));
  } catch (e) {
    message(e.status === 401 ? 'Phiên đăng nhập hết hạn. Hãy <a href="/web">đăng nhập lại</a>.' : esc(e.message));
  }
})();
