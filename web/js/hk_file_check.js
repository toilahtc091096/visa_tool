// ---------- /web/hk: kiểm tra thư mục hồ sơ HK + form hỏi khách, trước khi gửi (docs/hk_spec.md mục 3.1, 4; bước HK-F2) ----------
// Một nơi cho luật tên file HK. Dùng trên trang /web/hk và trong test Node (tests/hk_file_check_cases.js).
// Chỉ đọc tên + cỡ file, không đọc nội dung: file có tiền tố thì biết loại ngay, file không có tiền tố thì chờ AI (n8n, HK-F3).
(function (root) {
  'use strict';

  const MB = 1024 * 1024;
  const IMMD_MAX = 5 * MB;               // ImmD: mỗi file <= 5MB
  const REENCODE_MAX = 20 * MB;          // ảnh thẻ / chữ ký được server làm lại, chỉ chặn file quá lớn
  const IMMD_EXT = ['jpg', 'jpeg', 'png', 'pdf', 'gif', 'tif', 'tiff'];
  const PHOTO_EXT = ['jpg', 'jpeg', 'png', 'webp', 'gif', 'tif', 'tiff'];   // không phải jpg/jpeg thì n8n đổi sang JPEG
  const SIGN_EXT = ['jpg', 'jpeg', 'png'];
  const OTHER_MAX = 5;                   // mục OTHER của ImmD tối đa 5 file
  const JUNK = /^(thumbs\.db|desktop\.ini|\.ds_store)$/i;

  // tiền tố -> [kind gửi đi, nhãn, nhóm]. Nhóm "A" = bắt buộc đặt tên (mục 3.1 A), "B" = AI phân loại được (3.1 B).
  const PREFIXES = {
    anh_the: ['photo', 'Ảnh thẻ', 'A'],
    chu_ky: ['signature', 'Chữ ký khách', 'A'],
    cv: ['cv', 'Hộ chiếu người đi cùng', 'A'],
    lich_trinh: ['lich_trinh', 'Lịch trình tự làm', 'A'],
    passport: ['passport', 'Hộ chiếu khách chính', 'B'],
    cccd_truoc: ['cccd_truoc', 'CCCD mặt trước', 'B'],
    cccd_sau: ['cccd_sau', 'CCCD mặt sau', 'B'],
    cccd: ['cccd', 'CCCD 2 mặt', 'B'],
    hdld: ['hdld', 'Hợp đồng lao động', 'B'],
    qd_bo_nhiem: ['qd_bo_nhiem', 'Quyết định bổ nhiệm', 'B'],
    xn_cong_viec: ['xn_cong_viec', 'Xác nhận công việc', 'B'],
    gpkd: ['gpkd', 'Giấy phép kinh doanh', 'B'],
    qd_huu: ['qd_huu', 'Quyết định nghỉ hưu', 'B'],
    the_huu: ['the_huu', 'Thẻ hưu', 'B'],
    so_luong_huu: ['so_luong_huu', 'Sổ lương hưu', 'B'],
    the_hs_sv: ['the_hs_sv', 'Thẻ học sinh / sinh viên', 'B'],
    xn_dang_hoc: ['xn_dang_hoc', 'Xác nhận đang học', 'B'],
    xn_nhan_than: ['xn_nhan_than', 'Xác nhận nhân thân', 'B'],
    so_yeu_ly_lich: ['so_yeu_ly_lich', 'Sơ yếu lý lịch', 'B'],
    luong: ['luong', 'Sao kê lương', 'B'],
    so_tiet_kiem: ['so_tiet_kiem', 'Sổ tiết kiệm', 'B'],
    xn_so_du: ['xn_so_du', 'Xác nhận số dư', 'B'],
    ve: ['ve', 'Vé máy bay', 'A'],
    dat_phong: ['dat_phong', 'Đặt phòng', 'A'],
    visa_cu: ['visa_cu', 'Visa cũ', 'B'],
    dau_xnc: ['dau_xnc', 'Dấu xuất nhập cảnh', 'B'],
    don_nghi: ['don_nghi', 'Đơn xin nghỉ phép (lấy ngày đi / về)', 'B'],
    // cách viết khác của cùng loại (nhân viên hay gõ): không dấu, thiếu gạch, i / y
    anhthe: ['photo', 'Ảnh thẻ', 'A'],
    chu_ki: ['signature', 'Chữ ký khách', 'A'],
    chuky: ['signature', 'Chữ ký khách', 'A'],
    chuki: ['signature', 'Chữ ký khách', 'A'],
    don_xin_nghi: ['don_nghi', 'Đơn xin nghỉ phép (lấy ngày đi / về)', 'B'],
    xin_nghi: ['don_nghi', 'Đơn xin nghỉ phép (lấy ngày đi / về)', 'B'],
    donnghi: ['don_nghi', 'Đơn xin nghỉ phép (lấy ngày đi / về)', 'B'],
    ket_hon: ['ket_hon', 'Đăng ký kết hôn', 'B'],
    khai_sinh: ['khai_sinh', 'Giấy khai sinh', 'B'],
    khac: ['khac', 'Giấy khác', 'B'],
  };
  const ORDER = Object.keys(PREFIXES).sort((a, b) => b.length - a.length);   // dài trước: cccd_truoc trước cccd
  const INCOME = ['hdld', 'qd_bo_nhiem', 'xn_cong_viec', 'gpkd', 'qd_huu', 'the_huu', 'so_luong_huu', 'the_hs_sv',
    'xn_dang_hoc', 'xn_nhan_than', 'so_yeu_ly_lich', 'luong'];
  const DEPOSIT = ['so_tiet_kiem', 'xn_so_du'];
  // vé + đặt phòng + lịch trình được gộp thành 1 PDF vào ô vé (hk/run.py TRAVEL_MERGE): không tính vào Other
  const OTHER_SLOT = ['cccd_truoc', 'cccd_sau', 'cccd', 'ket_hon', 'khai_sinh', 'khac', 'cv'];
  // Giấy bắt buộc có (mục 3.1 B): chưa thấy theo tên thì chờ AI tìm.
  const NEEDED = [
    ['Hộ chiếu khách chính', ['passport']],
    ['CCCD mặt trước', ['cccd_truoc', 'cccd']],
    ['CCCD mặt sau', ['cccd_sau', 'cccd']],
    ['Chứng minh công việc', INCOME],
    ['Chứng minh tài chính', DEPOSIT],
  ];

  function slug(name) {
    return String(name || '').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[đĐ]/g, 'd')
      .toLowerCase().replace(/[\s\-.]+/g, '_').replace(/_+/g, '_').replace(/^_|_$/g, '');
  }

  function splitName(rel) {
    const name = String(rel || '').split('/').pop();
    const dot = name.lastIndexOf('.');
    return { name, base: dot > 0 ? name.slice(0, dot) : name, ext: dot > 0 ? name.slice(dot + 1).toLowerCase() : '' };
  }

  /** Tiền tố của tên file (không đuôi), hoặc '' nếu không có: "Anh-The 1" -> anh_the, "ve_khu_hoi" -> ve, "vegas" -> ''. */
  function prefixOf(base) {
    const s = slug(base);
    return ORDER.find((p) => s === p || s.startsWith(p + '_') || new RegExp('^' + p + '\\d').test(s)) || '';
  }

  function mb(n) { return (n / MB).toFixed(1) + 'MB'; }

  /**
   * files: [{rel, size}] — rel là đường dẫn bên trong thư mục đã thả (có "/" nếu nằm trong thư mục con).
   * opts.companions: số người đi cùng khai trên form.
   * Trả {files: [{rel, name, ext, size, prefix, kind, label, source, issues}], folder: [issues], ok, needed}
   * source: "prefix" (biết loại theo tên) | "ai" (chờ AI phân loại) | "skip" (file rác, bỏ qua).
   * issue: {level: "error" | "warn" | "info", msg}. Có "error" thì chưa gửi được.
   */
  function checkFolder(files, opts) {
    const companions = Math.max(0, parseInt((opts || {}).companions, 10) || 0);
    const rows = (files || []).map((f) => {
      const { name, base, ext } = splitName(f.rel);
      const row = { rel: f.rel, name, ext, size: f.size || 0, prefix: '', kind: '', label: '', source: 'ai', issues: [] };
      const add = (level, msg) => row.issues.push({ level, msg });
      if (JUNK.test(name) || name.startsWith('.') || name.startsWith('~$')) {
        row.source = 'skip';
        add('info', 'File hệ thống, bỏ qua');
        return row;
      }
      if (String(f.rel).includes('/')) add('error', 'Nằm trong thư mục con: đưa ra thư mục chính (thư mục hồ sơ phải phẳng)');
      row.prefix = prefixOf(base);
      if (row.prefix) {
        [row.kind, row.label] = PREFIXES[row.prefix];
        row.source = 'prefix';
      }
      if (row.kind === 'photo') {
        if (!PHOTO_EXT.includes(ext)) add('error', `Ảnh thẻ phải là ảnh (jpg; png/webp… n8n đổi sang JPEG), không nhận .${ext || '?'}`);
        else if (ext !== 'jpg' && ext !== 'jpeg') add('info', 'Không phải JPEG: n8n sẽ đổi sang JPEG');
        if (row.size > REENCODE_MAX) add('error', `Ảnh quá lớn (${mb(row.size)}), tối đa ${mb(REENCODE_MAX)}`);
      } else if (row.kind === 'signature') {
        if (!SIGN_EXT.includes(ext)) add('error', 'Chữ ký phải là ảnh jpg / png');
        if (row.size > REENCODE_MAX) add('error', `Ảnh quá lớn (${mb(row.size)}), tối đa ${mb(REENCODE_MAX)}`);
      } else {
        if (!IMMD_EXT.includes(ext)) add('error', `ImmD chỉ nhận jpg, png, pdf, gif, tif (file này .${ext || 'không có đuôi'})`);
        if (row.size > IMMD_MAX) add('error', `${mb(row.size)} > 5MB (ImmD): nén lại hoặc tách file`);
      }
      return row;
    });

    const folder = [];
    const live = rows.filter((r) => r.source !== 'skip');
    const of = (kind) => live.filter((r) => r.kind === kind);
    const fail = (msg) => folder.push({ level: 'error', msg });
    if (!live.length) fail('Thư mục trống');
    const photos = of('photo');
    if (!photos.length) fail('Thiếu ảnh thẻ: đặt tên anh_the.jpg');
    if (photos.length > 1) fail(`Có ${photos.length} file anh_the, chỉ được 1`);
    const signs = of('signature');
    if (!signs.length) fail('Thiếu ảnh chữ ký của khách: đặt tên chu_ky.png (hoặc .jpg)');
    if (signs.length > 1) fail(`Có ${signs.length} file chu_ky, chỉ được 1`);
    if (of('passport').length > 1) fail('Có 2 file tên passport: hộ chiếu người đi cùng đặt tên cv_<tên>');
    if (of('lich_trinh').length > 1) fail('Chỉ được 1 file lich_trinh');
    // vé + phòng do hệ thống sinh (hk/travel.py), không cần trong thư mục; AI không tìm hộ (mục 3.1 A)
    const sys = ['ve', 'dat_phong'].filter((k) => !of(k).length).map((k) => PREFIXES[k][1].toLowerCase());
    if (sys.length) folder.push({ level: 'info', msg: `Hệ thống tự thêm: ${sys.join(', ')} (kèm chuyến bay + khách sạn vào body /run-hk)` });
    const cvs = of('cv');
    if (cvs.length !== companions) {
      fail(`Form khai ${companions} người đi cùng nhưng thư mục có ${cvs.length} file cv_* (hộ chiếu người đi cùng)`);
    }
    const otherCount = live.filter((r) => OTHER_SLOT.includes(r.kind)).length;
    if (otherCount > OTHER_MAX) {
      folder.push({ level: 'warn', msg: `Đã có ${otherCount} file vào mục Other của ImmD, tối đa ${OTHER_MAX}: gộp bớt thành 1 PDF` });
    }
    const kinds = new Set(live.map((r) => r.kind));
    const waiting = live.filter((r) => r.source === 'ai').length;
    const needed = NEEDED.filter(([, ks]) => !ks.some((k) => kinds.has(k))).map(([label]) => label);
    if (needed.length) {
      folder.push({ level: waiting ? 'info' : 'error',
        msg: (waiting ? `Chưa thấy theo tên, AI sẽ tìm trong ${waiting} file chưa đặt tên: ` : 'Thiếu: ') + needed.join(', ') });
    }
    const ok = !folder.some((i) => i.level === 'error') && !rows.some((r) => r.issues.some((i) => i.level === 'error'));
    return { files: rows, folder, ok, needed, waiting };
  }

  // ---------- form hỏi khách (mục 4) ----------
  const MARITAL = { B: 'Độc thân', M: 'Đã kết hôn', S: 'Ly thân', D: 'Ly hôn', W: 'Goá', O: 'Khác' };
  const GROUPS = { employee: 'Nhân viên', business: 'Kinh doanh', retired: 'Hưu trí', student: 'Học sinh, sinh viên', freelance: 'Tự do, nội trợ' };
  const JOURNEYS = { S: 'Một lần (Single)', D: 'Hai lần (Double)', T: 'Ba lần (Triple)', M: 'Nhiều lần (Multiple)' };
  const RELATIONS = ['FRIEND', 'SPOUSE', 'FATHER', 'MOTHER', 'SON', 'DAUGHTER', 'BROTHER', 'SISTER', 'RELATIVE', 'COLLEAGUE'];

  /** "2027-03-01" hoặc "01/03/2027" -> "01/03/2027"; sai thì "". */
  /** Ngày đến đề xuất: hôm nay + 75 ngày (2-3 tháng, như hk/travel.py SUGGEST_DAYS), dạng YYYY-MM-DD cho ô date. */
  function suggestEntry(today) {
    const t = today ? new Date(today) : new Date();
    const d = new Date(Date.UTC(t.getFullYear(), t.getMonth(), t.getDate() + 75));
    return d.toISOString().slice(0, 10);
  }

  function toDmy(value) {
    const s = String(value || '').trim();
    let d, m, y;
    let x = s.match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (x) [, y, m, d] = x;
    else if ((x = s.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/))) [, d, m, y] = x;
    else return '';
    const dt = new Date(Date.UTC(+y, +m - 1, +d));
    if (dt.getUTCFullYear() !== +y || dt.getUTCMonth() !== +m - 1 || dt.getUTCDate() !== +d) return '';
    return `${String(d).padStart(2, '0')}/${String(m).padStart(2, '0')}/${y}`;
  }
  const dmyToDate = (s) => { const [d, m, y] = s.split('/').map(Number); return new Date(Date.UTC(y, m - 1, d)); };

  /**
   * form: giá trị thô từ trang (xem web/hk.html). today: Date (để test).
   * Trả {errors: {ô: lời}, value}: value là phần hồ sơ người nhập (khớp khoá JSON hồ sơ mục 7), ghép với thông tin AI ở HK-F4.
   */
  function checkForm(form, today) {
    const f = form || {};
    const errors = {};
    const now = today || new Date();
    const todayUtc = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
    const phone = String(f.phone || '').replace(/[\s.\-()]/g, '');
    if (!/^\+?\d{8,15}$/.test(phone)) errors.phone = 'Số điện thoại 8–15 chữ số';
    const email = String(f.email || '').trim().toLowerCase();
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) errors.email = 'Email khách không hợp lệ';
    if (!GROUPS[f.customer_group]) errors.customer_group = 'Chọn nhóm khách';
    if (!MARITAL[f.marital]) errors.marital = 'Chọn tình trạng hôn nhân';
    const entry = toDmy(f.entry_date);
    if (!entry) errors.entry_date = 'Ngày đến dạng ngày hợp lệ';
    else if (dmyToDate(entry).getTime() <= todayUtc) errors.entry_date = 'Ngày đến phải sau hôm nay';
    const days = parseInt(f.days, 10);
    if (!(days >= 1 && days <= 99)) errors.days = 'Số ngày từ 1 đến 99';
    const journeys = JOURNEYS[f.journeys] ? f.journeys : 'S';

    const previousHk = [];
    (f.previous_hk || []).forEach((p, i) => {
      const d = toDmy(p.date);
      if (!d) errors[`previous_hk_${i}`] = `Lần vào HK ${i + 1}: ngày không hợp lệ`;
      else if (dmyToDate(d).getTime() > todayUtc) errors[`previous_hk_${i}`] = `Lần vào HK ${i + 1}: ngày phải trước hôm nay`;
      previousHk.push({ date: d, purpose: String(p.purpose || 'VISIT').trim().toUpperCase() || 'VISIT' });
    });
    const previousVisits = [];
    (f.previous_visits || []).forEach((p, i) => {
      const d = toDmy(p.date);
      const country = String(p.country || '').trim().toUpperCase();
      if (!d) errors[`previous_visits_${i}`] = `Nước đã đi ${i + 1}: ngày không hợp lệ`;
      else if (!country) errors[`previous_visits_${i}`] = `Nước đã đi ${i + 1}: thiếu tên nước`;
      previousVisits.push({ date: d, country });
    });
    if (previousHk.length > 3) errors.previous_hk = 'Tối đa 3 lần vào HK';
    if (previousVisits.length > 3) errors.previous_visits = 'Tối đa 3 nước';

    const companions = [];
    const usedFiles = new Set();
    (f.companions || []).forEach((c, i) => {
      const relation = String(c.relation || '').trim().toUpperCase();
      if (!c.file) errors[`companions_${i}`] = `Người đi cùng ${i + 1}: chọn file hộ chiếu cv_*`;
      else if (usedFiles.has(c.file)) errors[`companions_${i}`] = `Người đi cùng ${i + 1}: file ${c.file} đã chọn cho người khác`;
      else if (!relation) errors[`companions_${i}`] = `Người đi cùng ${i + 1}: thiếu quan hệ`;
      usedFiles.add(c.file);
      companions.push({ file: c.file || '', relation });
    });
    if (companions.length > 8) errors.companions = 'Tối đa 8 người đi cùng';
    const itinerary = String(f.itinerary || '').trim();
    if (itinerary.length > 300) errors.itinerary = `Lịch trình tối đa 300 ký tự (đang ${itinerary.length})`;

    return {
      errors,
      value: {
        applicant: { phone, email, marital: f.marital || '' },
        job: { customer_group: f.customer_group || '' },
        trip: { entry_date: entry, days: days || 0, journeys, tour: !!f.tour, itinerary,
          previous_hk: previousHk, previous_visits: previousVisits, companions },
      },
    };
  }

  const api = { checkFolder, checkForm, prefixOf, slug, toDmy, suggestEntry, PREFIXES, MARITAL, GROUPS, JOURNEYS, RELATIONS };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.HkFileCheck = api;
})(typeof window !== 'undefined' ? window : globalThis);
