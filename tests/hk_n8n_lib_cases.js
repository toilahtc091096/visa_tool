// Test hk/n8n_src/hk_lib.js (thư viện các node Code của WF-HK-*). Chạy: node tests/hk_n8n_lib_cases.js
'use strict';
const assert = require('assert');
const L = require('../hk/n8n_src/hk_lib.js');

let passed = 0;
const failures = [];
function test(name, fn) {
  try { fn(); passed++; } catch (e) { failures.push(`${name}: ${e.message}`); }
}
const chat = (obj) => ({ choices: [{ message: { content: typeof obj === 'string' ? obj : '```json\n' + JSON.stringify(obj) + '\n```' } }] });

test('ngày về DD/MM/YYYY', () => {
  assert.strictEqual(L.hkDate('01/03/2027'), '01/03/2027');
  assert.strictEqual(L.hkDate('2027-03-01'), '01/03/2027');
  assert.strictEqual(L.hkDate('9 TH MAY 1955'), '09/05/1955');
  assert.strictEqual(L.hkDate('ngày 9 tháng 5 năm 1955'), '09/05/1955');
  assert.strictEqual(L.hkDate('05/1955'), '');
  assert.strictEqual(L.hkDate('31/02/2027'), '');
});

test('nhóm theo loại', () => {
  assert.strictEqual(L.hkGroupOf('cv', 'read'), 'passport');
  assert.strictEqual(L.hkGroupOf('cccd', 'read'), 'cccd');
  assert.strictEqual(L.hkGroupOf('luong', 'read'), 'income');
  assert.strictEqual(L.hkGroupOf('xn_so_du', 'classify'), 'deposit');
  assert.strictEqual(L.hkGroupOf('dau_xnc', 'read'), 'visa');
  assert.strictEqual(L.hkGroupOf('khac', 'classify'), 'none');
  assert.strictEqual(L.hkGroupOf('photo', 'photo'), 'photo');
  assert.strictEqual(L.hkGroupOf('signature', 'none'), 'none');
  L.HK_GROUPS.forEach((g) => assert.ok(g === 'photo' || g === 'none' || L.HK_READERS[g], g));
});

test('gán loại: tiền tố, AI, AI không chắc, 2 hộ chiếu chính', () => {
  const pages = ['x'];
  const r = L.hkAssignKinds([
    { name: 'passport.jpg', kind: 'passport', needs: 'read', pages },
    { name: 'IMG_1.jpg', kind: '', needs: 'classify', pages, ai: { kind: 'passport', confidence: 0.95 } },
    { name: 'IMG_2.jpg', kind: '', needs: 'classify', pages, ai: { kind: 'xn_so_du', confidence: 0.3 } },
    { name: 'IMG_3.jpg', kind: '', needs: 'classify', pages, ai: { kind: 'photo', confidence: 0.9 } },
    { name: 'IMG_4.pdf', kind: '', needs: 'classify', pages, ai: { kind: 'xn_so_du', confidence: 0.8 } },
    { name: 'IMG_5.pdf', kind: '', needs: 'classify', pages, ai: { kind: 've', confidence: 0.9 } },
    { name: 'anh_the.png', kind: 'photo', needs: 'photo', pages: [] },
    { name: 'chu_ky.png', kind: 'signature', needs: 'none', pages: [] },
  ]);
  const by = Object.fromEntries(r.files.map((f) => [f.name, f]));
  assert.deepStrictEqual([by['passport.jpg'].by, by['passport.jpg'].group], ['prefix', 'passport']);
  assert.ok(/cv_/.test(by['IMG_1.jpg'].error));
  assert.strictEqual(by['IMG_1.jpg'].group, 'none');
  assert.deepStrictEqual([by['IMG_2.jpg'].kind, by['IMG_2.jpg'].group], ['khac', 'none']);
  assert.strictEqual(by['IMG_3.jpg'].kind, 'khac');                         // AI không được gán photo
  assert.deepStrictEqual([by['IMG_4.pdf'].kind, by['IMG_4.pdf'].group], ['xn_so_du', 'deposit']);
  assert.deepStrictEqual([by['IMG_5.pdf'].kind, by['IMG_5.pdf'].group], ['khac', 'none']);     // vé phải đặt tên, AI không gán
  assert.strictEqual(by['anh_the.png'].group, 'photo');
  assert.strictEqual(by['chu_ky.png'].group, 'none');
  assert.ok(r.notes.some((n) => /IMG_2.jpg: AI không chắc/.test(n)));
  assert.ok(r.notes.some((n) => /2 file là hộ chiếu khách chính/.test(n)));
});

test('đọc hộ chiếu', () => {
  const r = L.hkReadResult({ name: 'passport.jpg', kind: 'passport', by: 'prefix' }, 'passport', chat({
    surname: 'Nguyễn', given_names: 'Văn A', sex: 'm', dob: '1990-02-01', place_of_birth: 'Hà Nội', nationality: 'VNM',
    passport_no: 'c 0000000', passport_issue: '01/01/2024', passport_expiry: '01 JAN 2034', passport_place: 'Cục QLXNC' }));
  assert.strictEqual(r.error, '');
  assert.deepStrictEqual(r.data, { surname: 'NGUYEN', given_names: 'VAN A', sex: 'M', dob: '01/02/1990', place_of_birth: 'HA NOI',
    nationality: 'VNM', passport_no: 'C0000000', passport_issue: '01/01/2024', passport_expiry: '01/01/2034', passport_place: 'CUC QLXNC' });
  assert.deepStrictEqual(r.warnings, []);
});

test('đọc CCCD, CMCV, CMTC, visa', () => {
  const f = { name: 'x', kind: 'k', by: 'ai', confidence: 0.9 };
  const c = L.hkReadResult(f, 'cccd', chat({ id_no: '001 090 000 001', residence_vi: 'Số 1, Phố A', address_lines_en: ['so 1 pho a', 'Phường Bến Nghé', 'TP HỒ CHÍ MINH'] }));
  assert.deepStrictEqual(c.data.address_lines, ['SO 1 PHO A', 'PHUONG BEN NGHE', 'TP HO CHI MINH']);
  assert.strictEqual(c.data.id_no, '001090000001');
  const i = L.hkReadResult(f, 'income', chat({ doc_kind: 'xn_cong_viec', occupation_en: 'company employee', employer_name_en: 'ABC Co., Ltd',
    salaries: [{ month: '10/2026', amount_vnd: '24.000.000' }, { month: '11/2026', amount_vnd: 25600000 }], issue_date: '01/12/2026' }));
  assert.deepStrictEqual([i.data.occupation, i.data.salary_vnd_avg, i.data.employer_name], ['COMPANY EMPLOYEE', 24800000, 'ABC CO., LTD']);
  const d = L.hkReadResult(f, 'deposit', chat({ balance_vnd: '200,000,000', confirm_date: '10/12/2026' }));
  assert.strictEqual(d.data.balance_vnd, 200000000);
  assert.strictEqual(L.HK_READERS.ve, undefined);                       // vé + phòng do hệ thống sinh: không đọc
  assert.strictEqual(L.HK_READERS.dat_phong, undefined);
  const lv = L.hkReadResult(f, 'leave', chat({ full_name: 'Nguyễn Văn A', employer_name_en: 'Sample Co., Ltd', position_en: 'sales',
    leave_from: '01/03/2027', leave_to: '05/03/2027', destination_en: 'Hong Kong', company_confirmed: true }));
  assert.deepStrictEqual([lv.data.leave_from, lv.data.leave_to, lv.data.days, lv.data.position], ['01/03/2027', '05/03/2027', 5, 'SALES']);
  assert.deepStrictEqual(lv.warnings, []);
  const lb = L.hkReadResult(f, 'leave', chat({ leave_from: '05/03/2027', leave_to: '01/03/2027', destination_en: 'Japan' }));
  assert.strictEqual(lb.data.days, 0);
  assert.ok(lb.warnings.some((w) => /trước ngày đi/.test(w)) && lb.warnings.some((w) => /JAPAN/.test(w)) && lb.warnings.some((w) => /xác nhận/.test(w)));
  assert.strictEqual(L.hkGroupOf('don_nghi', 'read'), 'leave');
  const vs = L.hkReadResult(f, 'visa', chat({ trips: [{ country_en: 'japan', entry_date: '2024-01-10', exit_date: '' }, { country_en: 'Korea', entry_date: '' }],
    visas: [{ country_en: 'Japan', valid_from: '01/01/2024' }, { country_en: 'USA', valid_from: '01/02/2025' }] }));
  assert.deepStrictEqual(vs.data.trips, [{ country: 'JAPAN', entry_date: '10/01/2024', exit_date: '' }]);   // no date -> dropped
  assert.deepStrictEqual(vs.warnings, ['Visa USA (từ 01/02/2025): chưa thấy dấu nhập cảnh, không khai chuyến này']);
  const t = L.hkReadResult(f, 'visa', chat({ trips: [{ country_en: 'Japan', entry_date: '2024-01-10' }, { country_en: '', entry_date: '' }] }));
  assert.deepStrictEqual(t.data.trips, [{ country: 'JAPAN', entry_date: '10/01/2024', exit_date: '' }]);
});

test('AI lỗi hoặc trả rác: thành lỗi của file, không làm hỏng cả luồng', () => {
  const f = { name: 'x.pdf', kind: 'xn_so_du', by: 'prefix' };
  assert.ok(/AI lỗi: 500/.test(L.hkReadResult(f, 'deposit', { error: { message: '500 Server Error' } }).error));
  assert.ok(/không trả JSON/.test(L.hkReadResult(f, 'deposit', chat('xin lỗi tôi không đọc được')).error));
});

test('request OpenAI + câu lệnh phân loại', () => {
  const body = L.hkOpenAiBody('p', ['AAA', 'BBB']);
  assert.strictEqual(body.messages[0].content.length, 3);
  assert.strictEqual(body.messages[0].content[2].image_url.url, 'data:image/jpeg;base64,BBB');
  const p = L.hkClassifyPrompt();
  Object.keys(L.HK_AI_KINDS).forEach((k) => assert.ok(p.includes(`- ${k}:`), k));
  assert.ok(!/anh_the|chu_ky/.test(p));
});

test('body kết quả gom cảnh báo vào notes', () => {
  const b = L.hkResultBody([{ name: 've.pdf', kind: 've', by: 'prefix', confidence: 1, data: { a: 1 }, warnings: ['Vé: thiếu x'] },
    { name: 'anh_the.jpg', renamed_from: 'anh_the.png', kind: 'photo', by: 'prefix' }], ['n1']);
  assert.deepStrictEqual(b.notes, ['n1', 've.pdf: Vé: thiếu x']);
  assert.strictEqual(b.files[1].renamed_from, 'anh_the.png');
});

if (failures.length) {
  console.log(failures.join('\n'));
  console.log(`${passed} passed, ${failures.length} failed`);
  process.exit(1);
}
console.log(`${passed} passed`);
