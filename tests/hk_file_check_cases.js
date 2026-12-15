// Test web/js/hk_file_check.js (docs/hk_spec.md mục 3.1 + 4, bước HK-F2). Chạy: node tests/hk_file_check_cases.js
// (tests/test_hk_file_check.py gọi file này trong bộ unittest).
'use strict';
const assert = require('assert');
const HK = require('../web/js/hk_file_check.js');

let passed = 0;
const failures = [];
function test(name, fn) {
  try { fn(); passed++; } catch (e) { failures.push(`${name}: ${e.message}`); }
}
const F = (...names) => names.map((n) => (typeof n === 'string' ? { rel: n, size: 100000 } : n));
const GOOD = ['anh_the.jpg', 'chu_ky.png', 'passport.jpg', 'cccd_truoc.jpg', 'cccd_sau.jpg', 'xn_cong_viec.pdf',
  'xn_so_du.pdf', 've.pdf', 'dat_phong.pdf'];
const errs = (r) => [...r.folder, ...r.files.flatMap((f) => f.issues)].filter((i) => i.level === 'error').map((i) => i.msg);
const fileOf = (r, rel) => r.files.find((f) => f.rel === rel);

test('thư mục đủ tên: ok, không chờ AI', () => {
  const r = HK.checkFolder(F(...GOOD), { companions: 0 });
  assert.deepStrictEqual(errs(r), []);
  assert.strictEqual(r.ok, true);
  assert.strictEqual(r.waiting, 0);
  assert.deepStrictEqual(r.needed, []);
});

test('tiền tố: hoa thường, dấu, gạch, số, đuôi tuỳ ý', () => {
  assert.strictEqual(HK.prefixOf('Anh-The 1'), 'anh_the');
  assert.strictEqual(HK.prefixOf('ẢNH_THẺ'), 'anh_the');
  assert.strictEqual(HK.prefixOf('ve_khu_hoi'), 've');
  assert.strictEqual(HK.prefixOf('ve2'), 've');
  assert.strictEqual(HK.prefixOf('vegas'), '');
  assert.strictEqual(HK.prefixOf('cccd_truoc_moi'), 'cccd_truoc');
  assert.strictEqual(HK.prefixOf('cccd'), 'cccd');
  assert.strictEqual(HK.prefixOf('cv_tran_thi_b'), 'cv');
  assert.strictEqual(HK.prefixOf('cvx'), '');
  assert.strictEqual(HK.prefixOf('so_luong_huu'), 'so_luong_huu');
  assert.strictEqual(HK.prefixOf('luong_t10'), 'luong');
  assert.strictEqual(HK.prefixOf('IMG_2041'), '');
  assert.strictEqual(HK.prefixOf('Đặt phòng'), 'dat_phong');
});

test('file không tên chờ AI, giấy bắt buộc chưa thấy chỉ là info', () => {
  const r = HK.checkFolder(F('anh_the.jpg', 'chu_ky.png', 've.pdf', 'dat_phong.pdf', 'IMG_1.jpg', 'scan.pdf'), { companions: 0 });
  assert.strictEqual(fileOf(r, 'IMG_1.jpg').source, 'ai');
  assert.strictEqual(r.waiting, 2);
  assert.ok(r.ok, errs(r).join('; '));
  assert.ok(r.folder.some((i) => i.level === 'info' && /AI sẽ tìm trong 2 file/.test(i.msg)));
  assert.ok(r.needed.includes('Chứng minh tài chính'));
});

test('đủ tên mà thiếu giấy bắt buộc: lỗi', () => {
  const r = HK.checkFolder(F(...GOOD.filter((n) => n !== 'xn_so_du.pdf')), { companions: 0 });
  assert.strictEqual(r.ok, false);
  assert.ok(errs(r).some((m) => /Thiếu: Chứng minh tài chính/.test(m)));
});

test('thiếu vé + đặt phòng: hệ thống tự thêm (info, không chặn)', () => {
  const r = HK.checkFolder(F(...GOOD.filter((n) => n !== 've.pdf' && n !== 'dat_phong.pdf')), { companions: 0 });
  assert.ok(r.ok, errs(r).join('; '));
  assert.ok(r.folder.some((i) => i.level === 'info' && /Hệ thống tự thêm: vé máy bay, đặt phòng/.test(i.msg)));
});

test('cách viết khác: chu_ki, chuky, don_xin_nghi…', () => {
  const kinds = Object.fromEntries(['chu_ki.png', 'Chuky.jpg', 'chu_ky.png', 'don_nghi.pdf', 'Đơn xin nghỉ.pdf', 'xin_nghi_2.pdf', 'AnhThe.jpg']
    .map((n) => [n, HK.checkFolder(F(n), {}).files[0]]));
  assert.deepStrictEqual(Object.values(kinds).map((r) => r.kind),
    ['signature', 'signature', 'signature', 'don_nghi', 'don_nghi', 'don_nghi', 'photo']);
  assert.ok(Object.values(kinds).every((r) => r.source === 'prefix'));
  const two = HK.checkFolder(F('chu_ki.png', 'chu_ky.png'), {});
  assert.ok(errs(two).some((m) => /2 file chu_ky/.test(m)));
});

test('ngày đến đề xuất: +75 ngày', () => {
  assert.strictEqual(HK.suggestEntry('2026-12-15T10:00:00'), '2027-02-28');
});

test('cccd 2 mặt 1 file đủ cả trước và sau', () => {
  const names = GOOD.filter((n) => !n.startsWith('cccd')).concat('cccd.pdf');
  assert.deepStrictEqual(HK.checkFolder(F(...names), {}).needed, []);
});

test('ảnh thẻ: thiếu, 2 file, png là info, heic lỗi, cỡ > 5MB vẫn nhận', () => {
  const noPhoto = HK.checkFolder(F(...GOOD.filter((n) => n !== 'anh_the.jpg')), {});
  assert.ok(errs(noPhoto).some((m) => /Thiếu ảnh thẻ/.test(m)));
  assert.ok(errs(HK.checkFolder(F(...GOOD, 'anh_the_2.jpg'), {})).some((m) => /2 file anh_the/.test(m)));
  const png = HK.checkFolder(F(...GOOD.filter((n) => n !== 'anh_the.jpg'), 'anh_the.png'), {});
  assert.ok(png.ok);
  assert.ok(fileOf(png, 'anh_the.png').issues.some((i) => i.level === 'info' && /JPEG/.test(i.msg)));
  const heic = HK.checkFolder(F(...GOOD.filter((n) => n !== 'anh_the.jpg'), 'anh_the.heic'), {});
  assert.strictEqual(heic.ok, false);
  const big = HK.checkFolder(F(...GOOD.filter((n) => n !== 'anh_the.jpg'), { rel: 'anh_the.jpg', size: 8 * 1024 * 1024 }), {});
  assert.ok(big.ok);
});

test('chữ ký: thiếu, sai định dạng', () => {
  assert.ok(errs(HK.checkFolder(F(...GOOD.filter((n) => n !== 'chu_ky.png')), {})).some((m) => /chữ ký/.test(m)));
  assert.strictEqual(HK.checkFolder(F(...GOOD.filter((n) => n !== 'chu_ky.png'), 'chu_ky.pdf'), {}).ok, false);
});

test('đuôi lạ, > 5MB, thư mục con, file rác', () => {
  const r = HK.checkFolder(F(...GOOD, 'ghi_chu.docx', { rel: 'xn_so_du_2.pdf', size: 6 * 1024 * 1024 }, 'con/ve_2.pdf', 'Thumbs.db', '.DS_Store'), {});
  assert.ok(fileOf(r, 'ghi_chu.docx').issues.some((i) => i.level === 'error'));
  assert.ok(fileOf(r, 'xn_so_du_2.pdf').issues.some((i) => /> 5MB/.test(i.msg)));
  assert.ok(fileOf(r, 'con/ve_2.pdf').issues.some((i) => /thư mục con/.test(i.msg)));
  assert.strictEqual(fileOf(r, 'Thumbs.db').source, 'skip');
  assert.strictEqual(fileOf(r, '.DS_Store').source, 'skip');
  assert.strictEqual(r.ok, false);
});

test('người đi cùng: số cv_* phải khớp form', () => {
  assert.ok(HK.checkFolder(F(...GOOD, 'cv_b.jpg'), { companions: 1 }).ok);
  assert.ok(errs(HK.checkFolder(F(...GOOD, 'cv_b.jpg'), { companions: 0 })).some((m) => /0 người đi cùng.*1 file cv_/.test(m)));
  assert.ok(errs(HK.checkFolder(F(...GOOD), { companions: 2 })).some((m) => /2 người đi cùng.*0 file/.test(m)));
});

test('2 passport, 2 lich_trinh: lỗi', () => {
  assert.ok(errs(HK.checkFolder(F(...GOOD, 'passport_2.jpg'), {})).some((m) => /2 file tên passport/.test(m)));
  assert.ok(errs(HK.checkFolder(F(...GOOD, 'lich_trinh.pdf', 'lich_trinh_2.pdf'), {})).some((m) => /1 file lich_trinh/.test(m)));
});

test('mục Other quá 5 file: cảnh báo, không chặn', () => {
  const r = HK.checkFolder(F(...GOOD, 'khac_1.pdf', 'khac_2.pdf', 'khac_3.pdf', 'ket_hon.pdf'), {});   // cccd x2 + 3 khac + ket_hon = 6
  assert.ok(r.ok);
  assert.ok(r.folder.some((i) => i.level === 'warn' && /6 file vào mục Other/.test(i.msg)));
  // vé + phòng + lịch trình gộp vào ô vé: không tính
  assert.ok(!HK.checkFolder(F(...GOOD, 'khac_1.pdf', 'khac_2.pdf'), {}).folder.some((i) => /mục Other/.test(i.msg)));
});

// ---------- form ----------
const TODAY = new Date(2026, 11, 15);
const FORM = { phone: '0912 345 678', email: 'Khach@Example.com', customer_group: 'employee', marital: 'B',
  entry_date: '2027-03-01', days: '5', journeys: 'S', tour: false, itinerary: '', previous_hk: [], previous_visits: [], companions: [] };

test('form đúng ra JSON hồ sơ', () => {
  const r = HK.checkForm(FORM, TODAY);
  assert.deepStrictEqual(r.errors, {});
  assert.strictEqual(r.value.applicant.email, 'khach@example.com');
  assert.strictEqual(r.value.applicant.phone, '0912345678');
  assert.strictEqual(r.value.trip.entry_date, '01/03/2027');
  assert.strictEqual(r.value.trip.days, 5);
});

test('form: ô bắt buộc + ngày đến', () => {
  const r = HK.checkForm({ ...FORM, phone: '12', email: 'x', customer_group: '', marital: '', entry_date: '2026-12-15', days: '0' }, TODAY);
  assert.deepStrictEqual(Object.keys(r.errors).sort(), ['customer_group', 'days', 'email', 'entry_date', 'marital', 'phone']);
  assert.ok(HK.checkForm({ ...FORM, entry_date: '2027-02-30' }, TODAY).errors.entry_date);
});

test('form: lần vào HK, nước đã đi, người đi cùng, lịch trình', () => {
  const r = HK.checkForm({ ...FORM,
    previous_hk: [{ date: '2023-12-01', purpose: 'visit' }, { date: '2027-01-01' }],
    previous_visits: [{ date: '10/01/2024', country: 'japan' }, { date: '2024-02-01', country: '' }],
    companions: [{ file: 'cv_b.jpg', relation: 'friend' }, { file: 'cv_b.jpg', relation: 'SPOUSE' }, { file: '', relation: 'X' }],
    itinerary: 'x'.repeat(301) }, TODAY);
  assert.deepStrictEqual(Object.keys(r.errors).sort(),
    ['companions_1', 'companions_2', 'itinerary', 'previous_hk_1', 'previous_visits_1']);
  assert.deepStrictEqual(r.value.trip.previous_hk[0], { date: '01/12/2023', purpose: 'VISIT' });
  assert.deepStrictEqual(r.value.trip.previous_visits[0], { date: '10/01/2024', country: 'JAPAN' });
  assert.deepStrictEqual(r.value.trip.companions[0], { file: 'cv_b.jpg', relation: 'FRIEND' });
});

test('toDmy', () => {
  assert.strictEqual(HK.toDmy('2027-03-01'), '01/03/2027');
  assert.strictEqual(HK.toDmy('1/3/2027'), '01/03/2027');
  assert.strictEqual(HK.toDmy('31/02/2027'), '');
  assert.strictEqual(HK.toDmy(''), '');
});

if (failures.length) {
  console.log(failures.join('\n'));
  console.log(`${passed} passed, ${failures.length} failed`);
  process.exit(1);
}
console.log(`${passed} passed`);
