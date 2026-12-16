// /web/hk — "Hồ sơ mới": thả thư mục + form hỏi khách, kiểm tra trên trình duyệt (docs/hk_spec.md mục 3.1, 4; bước HK-F2).
// Luật nằm ở hk_file_check.js (HkFileCheck). Dùng $ và esc của hk.js. Gửi n8n (HK-F3), dựng body /run-hk (HK-F4).
(function () {
  'use strict';
  const HK = window.HkFileCheck;
  const form = $('hkForm');
  let picked = [];          // [{file, rel}]
  let folderName = '';
  let touched = false;      // chưa gõ gì / chưa chọn thư mục thì chưa tô đỏ form
  let last = { check: null, form: null, ready: false };   // lần kiểm tra gần nhất (nút Gửi dùng)
  let sending = false;
  if (!form.elements.entry_date.value) form.elements.entry_date.value = HK.suggestEntry();

  // ---- ô chọn ----
  const options = (sel, pairs, value) => {
    form.elements[sel].innerHTML = pairs.map(([v, label]) => `<option value="${esc(v)}">${esc(label)}</option>`).join('');
    if (value !== undefined) form.elements[sel].value = value;
  };
  options('customer_group', [['', '— chọn —'], ...Object.entries(HK.GROUPS)], '');
  options('marital', [['', '— chọn —'], ...Object.entries(HK.MARITAL)], '');
  options('journeys', Object.entries(HK.JOURNEYS), 'S');
  const nums = (n) => Array.from({ length: n + 1 }, (_, i) => [String(i), String(i)]);
  options('companions_n', nums(8), '0');
  options('previous_hk_n', nums(3), '0');
  options('previous_visits_n', nums(3), '0');
  $('hkRelations').innerHTML = HK.RELATIONS.map((r) => `<option value="${r}">`).join('');

  // ---- các dòng lặp (người đi cùng, lần vào HK, nước đã đi): giữ giá trị đã gõ khi đổi số dòng ----
  function rows(boxId, n, make) {
    const box = $(boxId);
    const keep = [...box.querySelectorAll('.row')].map((r) => Object.fromEntries([...r.querySelectorAll('[data-k]')].map((x) => [x.dataset.k, x.value])));
    box.innerHTML = Array.from({ length: n }, (_, i) => `<div class="row">${make(i, keep[i] || {})}</div>`).join('');
  }
  const cvFiles = () => picked.map((p) => p.rel).filter((rel) => HK.prefixOf(rel.split('/').pop().replace(/\.[^.]*$/, '')) === 'cv');
  function drawRows() {
    const cvs = cvFiles();
    rows('hkCompanions', +form.elements.companions_n.value, (i, v) => `<span class="n">${i + 1}</span>
      <select data-k="file" aria-label="Hộ chiếu người đi cùng ${i + 1}"><option value="">— file hộ chiếu cv_* —</option>${
        cvs.map((c) => `<option ${c === (v.file || cvs[i]) ? 'selected' : ''}>${esc(c)}</option>`).join('')}</select>
      <input data-k="relation" list="hkRelations" placeholder="Quan hệ (FRIEND, SPOUSE…)" value="${esc(v.relation || '')}">`);
    rows('hkPrevHk', +form.elements.previous_hk_n.value, (i, v) => `<span class="n">${i + 1}</span>
      <input data-k="date" type="date" aria-label="Ngày vào HK lần ${i + 1}" value="${esc(v.date || '')}">
      <input data-k="purpose" placeholder="Mục đích (VISIT)" value="${esc(v.purpose || 'VISIT')}">`);
    rows('hkPrevVisits', +form.elements.previous_visits_n.value, (i, v) => `<span class="n">${i + 1}</span>
      <input data-k="date" type="date" aria-label="Ngày nhập cảnh nước ${i + 1}" value="${esc(v.date || '')}">
      <input data-k="country" placeholder="Nước (JAPAN, KOREA…)" value="${esc(v.country || '')}">`);
  }
  const rowValues = (boxId) => [...$(boxId).querySelectorAll('.row')]
    .map((r) => Object.fromEntries([...r.querySelectorAll('[data-k]')].map((x) => [x.dataset.k, x.value])));

  function formValues() {
    const e = form.elements;
    return {
      phone: e.phone.value, email: e.email.value, customer_group: e.customer_group.value, marital: e.marital.value,
      entry_date: e.entry_date.value, days: e.days.value, journeys: e.journeys.value, tour: e.tour.checked,
      itinerary: e.itinerary.value, companions: rowValues('hkCompanions'),
      previous_hk: rowValues('hkPrevHk'), previous_visits: rowValues('hkPrevVisits'),
    };
  }

  // ---- kiểm tra + vẽ ----
  const SOURCE = { prefix: 'Theo tên', ai: 'Chờ AI', skip: 'Bỏ qua' };
  const kb = (n) => (n >= 1048576 ? (n / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB');
  const issueLi = (i) => `<li class="${i.level}">${esc(i.msg)}</li>`;

  function refresh() {
    const companions = +form.elements.companions_n.value;
    const check = picked.length ? HK.checkFolder(picked.map((p) => ({ rel: p.rel, size: p.file.size })), { companions }) : null;
    const f = HK.checkForm(formValues());

    $('hkFolderIssues').innerHTML = check ? check.folder.map(issueLi).join('') : '';
    if (check) {
      const order = { prefix: 0, ai: 1, skip: 2 };
      const files = [...check.files].sort((a, b) => order[a.source] - order[b.source] || a.rel.localeCompare(b.rel, undefined, { numeric: true }));
      $('hkFiles').innerHTML = `<div class="scroll"><table class="hk-files"><thead><tr><th>File</th><th>Cỡ</th><th>Loại</th><th>Nguồn</th><th>Ghi chú</th></tr></thead><tbody>${
        files.map((r) => `<tr class="${r.issues.some((i) => i.level === 'error') ? 'bad-row' : ''} src-${r.source}">
          <td>${esc(r.rel)}</td><td>${kb(r.size)}</td><td>${r.kind ? `${esc(r.label)} <small>${esc(r.kind)}</small>` : '—'}</td>
          <td>${SOURCE[r.source]}</td><td><ul class="issue-list">${r.issues.map(issueLi).join('')}</ul></td></tr>`).join('')
      }</tbody></table></div>`;
    } else $('hkFiles').innerHTML = '';

    const formIssues = Object.values(f.errors).map((msg) => ({ level: 'error', msg }));
    $('hkFormIssues').innerHTML = touched ? formIssues.map(issueLi).join('') : '';
    form.querySelectorAll('[name]').forEach((x) => x.classList.toggle('invalid', touched && !!f.errors[x.name]));

    const ready = !!check && check.ok && !formIssues.length;
    last = { check, form: f, ready };
    $('btnHkSend').disabled = !ready || sending;
    if (!sending) {
      $('hkReady').innerHTML = !check ? 'Chưa chọn thư mục.'
        : ready ? `<span class="good">✓ Đủ để gửi phân loại</span>${check.waiting ? ` (${check.waiting} file chờ AI phân loại)` : ''}.`
          : '<span class="bad">Còn lỗi ở trên, sửa xong mới gửi được.</span>';
    }
    $('hkDraft').textContent = JSON.stringify(draftBody(check, f), null, 2);
  }

  function draftBody(check, f) {
    return {
      folder: folderName,
      files: check ? check.files.filter((r) => r.source !== 'skip').map((r) => ({ name: r.rel, bytes: r.size, kind: r.kind || '' })) : [],
      form: f.value,
    };
  }

  // ---- gửi: tạo job -> tải file lên R2 -> gửi n8n -> chờ kết quả (hk/jobs.py, docs/hk_spec.md HK-F3) ----
  const JOB_KEY = 'visa_hk_job';
  let pollTimer = null;

  async function jobApi(path, opts = {}) {
    const res = await fetch(path, { ...opts, headers: { 'X-Api-Key': key, ...(opts.headers || {}) } });
    const data = await res.json().catch(() => ({}));
    const d = data.detail || data;
    if (!res.ok || d.ok === false) throw new Error(d.error || `Lỗi ${res.status}`);
    return d;
  }

  $('btnHkSend').addEventListener('click', async () => {
    if (!last.ready || sending) return;
    sending = true;
    $('btnHkSend').disabled = true;
    const say = (html) => { $('hkReady').innerHTML = html; };
    try {
      const body = draftBody(last.check, last.form);
      const job = await jobApi('/web/hk/jobs', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      const byName = new Map(picked.map((p) => [p.rel, p.file]));
      for (let i = 0; i < body.files.length; i++) {
        const name = body.files[i].name;
        say(`Đang tải lên ${i + 1}/${body.files.length}: ${esc(name)}…`);
        const fd = new FormData();
        fd.append('file', byName.get(name), name);
        await jobApi(`/web/hk/jobs/${job.job_id}/files`, { method: 'POST', body: fd });
      }
      say('Đang gửi n8n…');
      await jobApi(`/web/hk/jobs/${job.job_id}/start`, { method: 'POST' });
      try { sessionStorage.setItem(JOB_KEY, job.job_id); } catch (e) {}
      watchJob(job.job_id);
    } catch (e) {
      say(`<span class="bad">${esc(e.message)}</span>`);
    } finally {
      sending = false;
      refresh();
    }
  });

  const KIND_LABEL = Object.fromEntries(Object.values(HK.PREFIXES).map(([k, label]) => [k, label]));
  const STATUS = { uploading: 'Đang tải file', classifying: 'n8n đang phân loại + đọc', done: 'Đã đọc xong', error: 'Lỗi' };
  const show2 = (id, on) => $(id).classList.toggle('hidden', !on);

  function fmtData(d) {
    return Object.entries(d || {}).filter(([, v]) => v !== '' && v !== 0 && !(Array.isArray(v) && !v.length))
      .map(([k, v]) => `<div><small>${esc(k)}</small> ${esc(Array.isArray(v) ? v.map((x) => (typeof x === 'object' ? Object.values(x).join(' ') : x)).join(' · ') : typeof v === 'number' ? v.toLocaleString('vi-VN') : v)}</div>`)
      .join('');
  }

  function renderJob(j) {
    show2('hkJob', true);
    const done = j.status === 'done' || j.status === 'error';
    $('hkJobHead').innerHTML = `Job <code>${esc(j.job_id)}</code> · ${esc(j.folder || '')} · `
      + `<span class="${j.status === 'error' ? 'bad' : j.status === 'done' ? 'good' : ''}">${STATUS[j.status] || esc(j.status)}</span>`
      + (done ? '' : ' <span class="sub">(tự cập nhật)</span>');
    $('hkJobSteps').innerHTML = (j.steps || []).map((s) => `<li class="${s.step === 'error' ? 'error' : 'info'}">${esc(new Date(s.at).toLocaleTimeString('vi-VN'))} · ${esc(s.message || s.step)}</li>`).join('');
    show2('btnHkCase', j.status === 'done');
    currentJob = j.job_id;
    const r = j.result || {};
    $('hkJobNotes').innerHTML = (r.notes || []).map((n) => `<li class="warn">${esc(n)}</li>`).join('');
    $('hkJobFiles').innerHTML = (r.files || []).length ? `<div class="scroll"><table class="hk-files"><thead><tr><th>File</th><th>Loại</th><th>Nguồn</th><th>Đọc được</th></tr></thead><tbody>${
      r.files.map((f) => `<tr class="${f.error ? 'bad-row' : ''}"><td>${esc(f.name)}${f.renamed_from ? `<small> (từ ${esc(f.renamed_from)})</small>` : ''}</td>
        <td>${esc(KIND_LABEL[f.kind] || f.kind)} <small>${esc(f.kind)}</small></td>
        <td>${f.by === 'ai' ? `AI ${Math.round((f.confidence || 0) * 100)}%` : 'Theo tên'}</td>
        <td>${f.error ? `<span class="bad">${esc(f.error)}</span>` : fmtData(f.data)}</td></tr>`).join('')
    }</tbody></table></div>` : '';
    return done;
  }

  // ---- HK-F4: body /run-hk từ job (POST /web/hk/jobs/{id}/case), rồi xem trước bằng khối Xem trước của hk.js ----
  let currentJob = '';
  $('btnHkCase').addEventListener('click', async () => {
    const btn = $('btnHkCase');
    btn.disabled = true;
    try {
      const d = await jobApi(`/web/hk/jobs/${encodeURIComponent(currentJob)}/case`, { method: 'POST' });
      show2('hkCase', true);
      $('hkCaseMissing').innerHTML = d.missing.length
        ? d.missing.map((m) => `<li class="error">Thiếu: ${esc(m)}</li>`).join('')
        : '<li class="info">Đủ thông tin bắt buộc</li>';
      $('hkCaseNotes').innerHTML = (d.notes || []).map((n) => `<li class="warn">${esc(n)}</li>`).join('');
      const text = JSON.stringify(d.body, null, 2);
      const dl = $('hkCaseDownload');
      if (dl.href) URL.revokeObjectURL(dl.href);
      dl.href = URL.createObjectURL(new Blob([text], { type: 'application/json' }));
      dl.download = `run_hk_${currentJob}.json`;
      $('hkCaseCurl').textContent = d.curl || '';
      $('pvFile').value = '';
      $('pvText').value = text;
      $('pvEditRef').value = '';
      window.hkShowTab?.('chay');
      if (!d.missing.length) $('btnPreview').click();
    } catch (e) {
      show2('hkCase', true);
      $('hkCaseMissing').innerHTML = `<li class="error">${esc(e.message)}</li>`;
    } finally { btn.disabled = false; }
  });

  function watchJob(jobId) {
    clearTimeout(pollTimer);
    const tick = async () => {
      try {
        const j = await jobApi(`/web/hk/jobs/${encodeURIComponent(jobId)}`);
        if (!renderJob(j)) pollTimer = setTimeout(tick, 3000);
      } catch (e) {
        $('hkJobHead').innerHTML = `<span class="bad">${esc(e.message)}</span>`;
        if (/Không có job/.test(e.message)) { try { sessionStorage.removeItem(JOB_KEY); } catch (x) {} }
      }
    };
    tick();
  }
  $('btnHkJobClose').addEventListener('click', () => {
    clearTimeout(pollTimer);
    show2('hkJob', false);
    try { sessionStorage.removeItem(JOB_KEY); } catch (e) {}
  });
  try { const saved = sessionStorage.getItem(JOB_KEY); if (saved && key) watchJob(saved); } catch (e) {}

  form.addEventListener('input', () => { touched = true; refresh(); });
  form.addEventListener('change', (ev) => {
    touched = true;
    if (/_n$/.test(ev.target.name || '')) drawRows();
    refresh();
  });

  // ---- chọn / thả thư mục ----
  function setPicked(list, name) {
    picked = list;
    folderName = name || '';
    touched = true;
    $('hkDirInfo').textContent = list.length ? ` · ${folderName ? folderName + ': ' : ''}${list.length} file` : '';
    // số người đi cùng gợi ý theo số file cv_* (người dùng vẫn đổi được)
    const cvs = cvFiles().length;
    if (cvs && +form.elements.companions_n.value === 0) form.elements.companions_n.value = String(Math.min(cvs, 8));
    drawRows();
    refresh();
  }

  $('hkDir').addEventListener('change', () => {
    const files = [...$('hkDir').files];
    const top = files[0] && files[0].webkitRelativePath ? files[0].webkitRelativePath.split('/')[0] : '';
    setPicked(files.map((file) => ({ file, rel: (file.webkitRelativePath || file.name).split('/').slice(top ? 1 : 0).join('/') })), top);
  });

  function readAll(dir) {
    const reader = dir.createReader();
    return new Promise((resolve, reject) => {
      const all = [];
      const next = () => reader.readEntries((batch) => { if (!batch.length) resolve(all); else { all.push(...batch); next(); } }, reject);
      next();
    });
  }
  async function walk(entry, path, out) {
    if (entry.isFile) out.push({ file: await new Promise((res, rej) => entry.file(res, rej)), rel: path + entry.name });
    else if (entry.isDirectory) for (const child of await readAll(entry)) await walk(child, path + entry.name + '/', out);
  }

  const drop = $('hkDrop');
  drop.addEventListener('click', () => $('hkDir').click());
  drop.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); $('hkDir').click(); } });
  ['dragenter', 'dragover'].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add('over'); }));
  ['dragleave', 'dragend'].forEach((ev) => drop.addEventListener(ev, (e) => { if (!drop.contains(e.relatedTarget)) drop.classList.remove('over'); }));
  drop.addEventListener('drop', async (e) => {
    e.preventDefault();
    drop.classList.remove('over');
    const entries = [...(e.dataTransfer.items || [])].map((it) => it.webkitGetAsEntry && it.webkitGetAsEntry()).filter(Boolean);
    const out = [];
    try {
      $('hkDirInfo').textContent = ' · Đang đọc thư mục…';
      if (entries.length === 1 && entries[0].isDirectory) {
        for (const child of await readAll(entries[0])) await walk(child, '', out);
        setPicked(out, entries[0].name);
      } else {
        for (const en of entries) await walk(en, '', out);
        if (!entries.length) [...e.dataTransfer.files].forEach((file) => out.push({ file, rel: file.name }));
        setPicked(out, '');
      }
    } catch (err) {
      $('hkDirInfo').textContent = ' · Không đọc được thư mục: ' + err.message;
    }
  });

  drawRows();
  refresh();
})();
