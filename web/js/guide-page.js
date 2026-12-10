const $ = (id) => document.getElementById(id);

// HOUSES: set in guide.html (the server fills in the list of houses)
const VISAS = Object.keys(GUIDES);
const q = new URLSearchParams(location.search);
let visa = VISAS.includes(q.get('visa')) ? q.get('visa') : VISAS[0];
let house = HOUSES.includes(q.get('house')) ? q.get('house') : HOUSES[0];
Object.keys(guideOpt).forEach((k) => {
  if (!q.has(k)) return;
  guideOpt[k] = GUIDE_BOOL.includes(k) ? q.get(k) === 'true' : q.get(k);
});

function pickers() {
  const chips = (k, items, cur) => `<div class="seg" role="group">${items.map((v) =>
    `<button type="button" data-pick="${k}" data-v="${esc(v)}" class="${v === cur ? 'on' : ''}" title="${esc(k === 'visa' ? GUIDES[v].title : 'Nhà ' + v)}">${esc(v)}</button>`).join('')}</div>`;
  $('pickVisa').innerHTML = chips('visa', VISAS, visa);
  $('pickHouse').innerHTML = chips('house', HOUSES, house);
}

// Page only: last section = every example of the files in this guide, loaded when opened.
function examplesSection() {
  const seen = new Map();
  $('body').querySelectorAll('.exbtn').forEach((b) => {
    if (!seen.has(b.dataset.ex)) seen.set(b.dataset.ex, { name: b.dataset.name, what: b.dataset.what });
  });
  if (!seen.size) return;
  const n = $('body').querySelectorAll('details').length + 1;
  const d = document.createElement('details');
  d.dataset.id = 'examples';
  d.innerHTML = `<summary>${n}. Ảnh ví dụ của từng file<span class="hint">${seen.size} loại file</span></summary>
    <div class="guide-sec">${[...seen].map(([key, x]) => `<div class="exall-item" data-key="${esc(key)}">
      <h4><span class="fname">${esc(x.name)}.jpg</span><span class="hint">${esc(x.what)}</span></h4><div class="exall-files hint">Đang tải…</div></div>`).join('')}</div>`;
  let loaded = false;
  d.addEventListener('toggle', () => {
    if (!d.open || loaded) return;
    loaded = true;
    d.querySelectorAll('.exall-item').forEach(async (it) => {
      const ex = await guideExamples(it.dataset.key);
      it.querySelector('.exall-files').outerHTML = ex.files.length
        ? guideExGrid(it.dataset.key, ex)
        : '<div class="exempty">Chưa có ảnh ví dụ.</div>';
    });
  });
  $('body').appendChild(d);
}

function render() {
  const keepExamples = $('body').querySelector('details[data-id="examples"]')?.open;
  const g = guideFill($('body'), visa, house);
  $('title').textContent = g ? g.title : `Visa ${visa} — chuẩn bị file`;
  document.title = (g ? g.title : 'Hướng dẫn') + ' · Hướng dẫn chuẩn bị hồ sơ visa';
  examplesSection();
  if (keepExamples) $('body').querySelector('details[data-id="examples"]')?.setAttribute('open', '');
  $('openAll').textContent = 'Mở hết';
  pickers();
  history.replaceState(null, '', guidePageUrl(visa, house));
}

document.querySelector('.pick').addEventListener('click', (e) => {
  const b = e.target.closest('button[data-pick]');
  if (!b) return;
  if (b.dataset.pick === 'visa') { visa = b.dataset.v; $('body').innerHTML = ''; }   // other type: start with its default open sections
  else house = b.dataset.v;
  render();
});
$('body').addEventListener('click', (e) => {
  const ex = e.target.closest('.exbtn');
  if (ex) { e.preventDefault(); openExamples(ex); return; }
  const b = e.target.closest('.seg button');
  if (b) guidePick(b, $('body'), render);
});
$('openAll').onclick = () => { $('openAll').textContent = guideToggleAll($('body')); };
$('copyLink').onclick = async () => {
  try { await navigator.clipboard.writeText(location.href); $('copyLink').textContent = '✓ Đã chép link'; }
  catch (_) { prompt('Chép link này:', location.href); }
  setTimeout(() => { $('copyLink').textContent = '🔗 Chép link'; }, 2000);
};

// example photos of one file (view only; ADMIN adds / deletes them from the popup in /web)
async function openExamples(btn) {
  const key = btn.dataset.ex;
  $('exTitle').textContent = `Ảnh ví dụ — ${btn.dataset.name}.jpg`;
  $('exBody').innerHTML = `<p class="hint">${esc(btn.dataset.what)}</p><p class="hint">Đang tải ảnh…</p>`;
  $('exDlg').classList.remove('hidden');
  $('exClose').focus();
  const ex = await guideExamples(key);
  if ($('exDlg').classList.contains('hidden')) return;
  $('exBody').innerHTML = `<p class="hint">${esc(btn.dataset.what)}</p>` + (ex.files.length
    ? `<p class="hint">Làm file của mình giống các ảnh dưới đây: đủ giấy, rõ chữ, không mất góc. Bấm vào ảnh / PDF để xem cỡ lớn.</p>${guideExGrid(key, ex)}`
    : `<div class="exempty">Chưa có ảnh ví dụ cho <b>${esc(btn.dataset.name)}.jpg</b>.</div>`);
}
function closeExamples() { $('exDlg').classList.add('hidden'); $('exBody').innerHTML = ''; }
$('exClose').onclick = closeExamples;
$('exDlg').addEventListener('click', (e) => { if (e.target === $('exDlg')) closeExamples(); });
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !$('exDlg').classList.contains('hidden')) closeExamples(); });

render();
