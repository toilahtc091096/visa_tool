// ---------- Thư viện chung cho các workflow n8n HK (docs/hk_spec.md mục 3.1, 5.1; bước HK-F3) ----------
// scripts/hk_build_n8n.py chép nguyên file này (hk/n8n_src/) vào đầu mỗi node Code của WF-HK-*; test: tests/hk_n8n_lib_cases.js.
// Không dùng require / module trong n8n: phần export ở cuối chỉ chạy trong Node.

const HK_MODEL = 'gpt-6-luna';          // như WF-04 / WF-06 của TQ
const HK_SERVER = 'http://160.250.5.191';

// Loại AI được trả khi phân loại file chưa đặt tên (mục 3.1 B). anh_the / chu_ky / cv_ / lich_trinh / ve / dat_phong
// phải đặt tên, AI không gán (vé + phòng do hệ thống sinh, đã có tên và thông tin, không cần đọc).
const HK_AI_KINDS = {
  passport: 'Hộ chiếu Việt Nam, trang có ảnh và dòng MRZ',
  cccd_truoc: 'Căn cước / CCCD mặt trước (ảnh, số 12 chữ số, họ tên)',
  cccd_sau: 'Căn cước / CCCD mặt sau (nơi cư trú, vân tay, mã MRZ 3 dòng)',
  cccd: 'Căn cước có cả 2 mặt trong cùng 1 ảnh / 1 file',
  hdld: 'Hợp đồng lao động',
  qd_bo_nhiem: 'Quyết định bổ nhiệm',
  xn_cong_viec: 'Giấy xác nhận công việc / xác nhận nhân sự của công ty',
  gpkd: 'Giấy chứng nhận đăng ký kinh doanh / doanh nghiệp / hộ kinh doanh',
  qd_huu: 'Quyết định nghỉ hưu',
  the_huu: 'Thẻ hưu trí',
  so_luong_huu: 'Sổ lương hưu / giấy lĩnh lương hưu',
  the_hs_sv: 'Thẻ học sinh / sinh viên',
  xn_dang_hoc: 'Giấy xác nhận đang học',
  xn_nhan_than: 'Giấy xác nhận nhân thân / xác nhận của địa phương',
  so_yeu_ly_lich: 'Sơ yếu lý lịch',
  luong: 'Sao kê tài khoản nhận lương / bảng lương',
  so_tiet_kiem: 'Sổ tiết kiệm',
  xn_so_du: 'Giấy xác nhận số dư tài khoản / tiền gửi của ngân hàng',
  visa_cu: 'Visa nước khác đã dán trong hộ chiếu',
  dau_xnc: 'Trang hộ chiếu có dấu xuất / nhập cảnh',
  don_nghi: 'Đơn xin nghỉ phép / leave request (có ngày nghỉ từ… đến…, công ty xác nhận)',
  ket_hon: 'Giấy chứng nhận kết hôn',
  khai_sinh: 'Giấy khai sinh',
  khac: 'Giấy khác (cà vẹt xe, sổ đỏ, giấy không rõ loại…)',
};
const HK_INCOME = ['hdld', 'qd_bo_nhiem', 'xn_cong_viec', 'gpkd', 'qd_huu', 'the_huu', 'so_luong_huu', 'the_hs_sv',
  'xn_dang_hoc', 'xn_nhan_than', 'so_yeu_ly_lich', 'luong'];
// Nhóm = cổng của node Switch trong WF-HK-01 -> workflow đọc (thứ tự này là thứ tự cổng).
const HK_GROUPS = ['passport', 'cccd', 'income', 'deposit', 'visa', 'leave', 'photo', 'none'];
const HK_MIN_CONFIDENCE = 0.5;

function hkGroupOf(kind, needs) {
  if (needs === 'photo') return 'photo';
  if (needs !== 'read' && needs !== 'classify') return 'none';
  if (kind === 'passport' || kind === 'cv') return 'passport';
  if (kind === 'cccd_truoc' || kind === 'cccd_sau' || kind === 'cccd') return 'cccd';
  if (HK_INCOME.includes(kind)) return 'income';
  if (kind === 'so_tiet_kiem' || kind === 'xn_so_du') return 'deposit';
  if (kind === 'visa_cu' || kind === 'dau_xnc') return 'visa';
  if (kind === 'don_nghi') return 'leave';
  return 'none';
}

// ---- ngày: cùng toIsoDate của WF-06 (sửa thì sửa cả 2 chỗ) ----
function toIsoDate(value, fullOnly = false) {
  const t = String(value ?? '').normalize('NFD').replace(/\p{M}/gu, '').replace(/[đĐ]/g, 'D').toUpperCase()
    .replace(/\s+/g, ' ').replace(/^[\s.,;:]+|[\s.,;:]+$/g, '');
  if (!t) return '';
  const monthNo = (x) => 'JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC'.indexOf(x) / 3 + 1;
  const build = (y, m, d) => {
    let mm = Number(m || 0);
    let dd = Number(d || 0);
    if (fullOnly && (!mm || !dd)) return '';
    mm = mm || 1;
    dd = dd || 1;
    if (mm > 12 || dd > new Date(Date.UTC(Number(y), mm, 0)).getUTCDate()) return '';
    return `${y}-${String(mm).padStart(2, '0')}-${String(dd).padStart(2, '0')}`;
  };
  let m;
  if ((m = t.match(/^(\d{4}) ?[-\/. 年] ?(\d{1,2}) ?[-\/. 月] ?(\d{1,2}) ?日?(?:[T ]\d{1,2}:.*)?$/))) return build(m[1], m[2], m[3]);
  if ((m = t.match(/^(\d{4})(\d{2})(\d{2})$/))) return build(m[1], m[2], m[3]);
  if ((m = t.match(/^(\d{4}) ?[-\/. 年] ?(\d{1,2}) ?月?$/))) return build(m[1], m[2], 0);
  if ((m = t.match(/^(\d{4}) ?年?$/))) return build(m[1], 0, 0);
  if ((m = t.match(/^(\d{1,2}) ?[-\/. ] ?(\d{1,2}) ?[-\/. ] ?(\d{4})$/))) return build(m[3], m[2], m[1]);
  if ((m = t.match(/^(\d{1,2}) ?[-\/. ] ?(\d{4})$/))) return build(m[2], m[1], 0);
  if ((m = t.match(/^(?:NGAY )?(\d{1,2})[ ,]*(?:THANG|THG|TH)\.? ?(\d{1,2})[ ,]*(?:NAM )?(\d{4})$/))) return build(m[3], m[2], m[1]);
  if ((m = t.match(/^(?:THANG|THG|TH)\.? ?(\d{1,2})[ ,]*(?:NAM )?(\d{4})$/))) return build(m[2], m[1], 0);
  if ((m = t.match(/^(\d{1,2}) ?(?:ST|ND|RD|TH)?[^A-Z0-9]*(?:(?:DAY )?OF )?(?:\d{1,2} ?月[ \/]*)?(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)[A-Z]*[^0-9]*(\d{4})$/))) return build(m[3], monthNo(m[2]), m[1]);
  if ((m = t.match(/^(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)[A-Z]*[^A-Z0-9]*(\d{1,2}) ?(?:ST|ND|RD|TH)?[^A-Z0-9]*(\d{4})$/))) return build(m[3], monthNo(m[1]), m[2]);
  if ((m = t.match(/^(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)[A-Z]*[^A-Z0-9]*(\d{4})$/))) return build(m[2], monthNo(m[1]), 0);
  if ((m = t.match(/^(\d{4})[^A-Z0-9]*(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)[A-Z]*[^A-Z0-9]*(\d{1,2}) ?(?:ST|ND|RD|TH)?$/))) return build(m[1], monthNo(m[2]), m[3]);
  return '';
}
/** Ngày dạng hồ sơ HK: DD/MM/YYYY (đủ ngày tháng), sai thì "". */
function hkDate(value) {
  const iso = toIsoDate(value, true);
  return iso ? iso.split('-').reverse().join('/') : '';
}
/** IN HOA, không dấu, gọn khoảng trắng (ImmD chỉ nhận chữ Latin không dấu). */
function hkUpper(value) {
  return String(value ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[đĐ]/g, 'D')
    .toUpperCase().replace(/\s+/g, ' ').trim();
}
function hkInt(value) {
  const n = Number(String(value ?? '').replace(/[^\d]/g, ''));
  return Number.isFinite(n) ? n : 0;
}
function hkLines(value, max = 3, width = 35) {
  const arr = Array.isArray(value) ? value : String(value || '').split(/\n|,(?=\s)/);
  return arr.map((x) => hkUpper(x).slice(0, width)).filter(Boolean).slice(0, max);
}

// ---- AI ----
function hkAiText(json) {
  const chat = json?.choices?.[0]?.message?.content;
  if (chat) return chat;
  return json?.content?.[0]?.text ?? json?.text ?? json?.output ?? '';
}
function hkParseJson(text) {
  const cleaned = String(text || '').replace(/^```[a-zA-Z]*\s*/i, '').replace(/\s*```$/i, '').trim();
  try { return JSON.parse(cleaned); } catch (e) {}
  const m = cleaned.match(/\{[\s\S]*\}/);
  if (m) { try { return JSON.parse(m[0]); } catch (e) {} }
  throw new Error('AI không trả JSON: ' + cleaned.slice(0, 200));
}
function hkOpenAiBody(prompt, pagesB64) {
  return {
    model: HK_MODEL,
    reasoning_effort: 'low',
    messages: [{
      role: 'user',
      content: [{ type: 'text', text: prompt },
        ...pagesB64.map((b64) => ({ type: 'image_url', image_url: { url: `data:image/jpeg;base64,${b64}` } }))],
    }],
  };
}

function hkClassifyPrompt() {
  return [
    'Bạn phân loại giấy tờ trong hồ sơ xin visa Hồng Kông của người Việt Nam. Ảnh là 1 file (có thể nhiều trang).',
    'Chọn đúng 1 loại trong danh sách (khoá: mô tả):',
    ...Object.entries(HK_AI_KINDS).map(([k, v]) => `- ${k}: ${v}`),
    'Chỉ trả JSON, không markdown: {"kind":"<khoá>","confidence":<0..1>,"note":"<lý do ngắn, tiếng Việt>"}',
    'Không chắc loại nào thì kind = "khac" và confidence thấp.',
  ].join('\n');
}

// ---- workflow đọc: câu lệnh (mục 5.1) + chuẩn hoá ----
const HK_READERS = {
  passport: {
    prompt: () => [
      'Bạn trích xuất thông tin từ ảnh trang thông tin hộ chiếu. Chỉ trả JSON, không markdown:',
      '{"surname":"","given_names":"","sex":"","dob":"","place_of_birth":"","nationality":"","passport_no":"",',
      ' "passport_issue":"","passport_expiry":"","passport_place":""}',
      '- surname / given_names: đúng như dòng tiếng Anh trên hộ chiếu (vd surname "NGUYEN", given_names "VAN A").',
      '- sex: "M" hoặc "F". Ngày dạng DD/MM/YYYY. nationality: mã 3 chữ (VNM).',
      '- place_of_birth, passport_place (nơi cấp): đúng chữ trên hộ chiếu, không dấu.',
      '- Đối chiếu dòng MRZ để kiểm tra số hộ chiếu và ngày. Không thấy / không chắc → "".',
    ].join('\n'),
    normalize(ai) {
      const d = {
        surname: hkUpper(ai.surname).replace(/[^A-Z ]/g, ''),
        given_names: hkUpper(ai.given_names).replace(/[^A-Z ]/g, ''),
        sex: ['M', 'F'].includes(hkUpper(ai.sex)) ? hkUpper(ai.sex) : '',
        dob: hkDate(ai.dob),
        place_of_birth: hkUpper(ai.place_of_birth),
        nationality: hkUpper(ai.nationality).slice(0, 3) || 'VNM',
        passport_no: hkUpper(ai.passport_no).replace(/[^A-Z0-9]/g, ''),
        passport_issue: hkDate(ai.passport_issue),
        passport_expiry: hkDate(ai.passport_expiry),
        passport_place: hkUpper(ai.passport_place),
      };
      const warnings = ['surname', 'given_names', 'sex', 'dob', 'passport_no', 'passport_expiry']
        .filter((k) => !d[k]).map((k) => `Hộ chiếu: không đọc được ${k}`);
      return { data: d, warnings };
    },
  },
  cccd: {
    prompt: () => [
      'Bạn trích xuất thông tin từ ảnh căn cước Việt Nam. Chỉ trả JSON:',
      '{"id_no":"","residence_vi":"","address_lines_en":["","",""],"place_of_birth_vi":""}',
      '- id_no: số định danh cá nhân 12 số.',
      '- residence_vi: "Nơi cư trú" / "Nơi thường trú" đúng như ảnh.',
      '- address_lines_en: residence_vi viết IN HOA, KHÔNG DẤU, tách tối đa 3 dòng theo thứ tự nhỏ → lớn',
      '  (vd ["THON A", "XA B", "TINH C"]), mỗi dòng ≤ 35 ký tự.',
      '- Không thấy / không chắc → "".',
    ].join('\n'),
    normalize(ai) {
      const d = {
        id_no: String(ai.id_no ?? '').replace(/\D/g, ''),
        residence_vi: String(ai.residence_vi ?? '').trim(),
        address_lines: hkLines(ai.address_lines_en),
        place_of_birth_vi: String(ai.place_of_birth_vi ?? '').trim(),
      };
      const warnings = [];
      if (d.id_no && d.id_no.length !== 12) warnings.push(`CCCD: số định danh ${d.id_no} không đủ 12 số`);
      return { data: d, warnings };
    },
  },
  income: {
    prompt: () => [
      'Bạn trích xuất từ ảnh giấy chứng minh công việc. Chỉ trả JSON:',
      '{"doc_kind":"","full_name":"","occupation_en":"","employer_name_en":"","employer_address_lines_en":["","",""],',
      ' "salaries":[{"month":"","amount_vnd":0}],"issue_date":""}',
      `- doc_kind: một trong ${HK_INCOME.join(' / ')}.`,
      '- occupation_en: IN HOA, ngắn (vd "COMPANY EMPLOYEE", "BUSINESS - DIRECTOR", "RETIRED", "STUDENT").',
      '- employer_*: IN HOA, không dấu; giấy không có bản tiếng Anh thì tự dịch.',
      '- salaries: mỗi tháng một dòng, amount_vnd là số nguyên. issue_date: DD/MM/YYYY.',
      '- Không thấy → "" hoặc [].',
    ].join('\n'),
    normalize(ai) {
      const salaries = (Array.isArray(ai.salaries) ? ai.salaries : [])
        .map((s) => ({ month: String(s?.month ?? '').trim(), amount_vnd: hkInt(s?.amount_vnd) }))
        .filter((s) => s.amount_vnd > 0);
      const d = {
        doc_kind: HK_INCOME.includes(String(ai.doc_kind)) ? String(ai.doc_kind) : '',
        full_name: hkUpper(ai.full_name),
        occupation: hkUpper(ai.occupation_en),
        employer_name: hkUpper(ai.employer_name_en),
        employer_address_lines: hkLines(ai.employer_address_lines_en),
        salaries,
        salary_vnd_avg: salaries.length ? Math.round(salaries.reduce((a, s) => a + s.amount_vnd, 0) / salaries.length) : 0,
        issue_date: hkDate(ai.issue_date),
      };
      return { data: d, warnings: d.occupation ? [] : ['CMCV: không đọc được nghề nghiệp'] };
    },
  },
  deposit: {
    prompt: () => [
      'Bạn trích xuất từ ảnh sổ tiết kiệm / xác nhận số dư. Chỉ trả JSON:',
      '{"full_name":"","bank":"","balance_vnd":0,"confirm_date":""}',
      '- balance_vnd: TỔNG số dư, số nguyên VND. confirm_date: DD/MM/YYYY.',
    ].join('\n'),
    normalize(ai) {
      const d = { full_name: hkUpper(ai.full_name), bank: hkUpper(ai.bank), balance_vnd: hkInt(ai.balance_vnd),
        confirm_date: hkDate(ai.confirm_date) };
      return { data: d, warnings: d.balance_vnd ? [] : ['CMTC: không đọc được số dư'] };
    },
  },
  // Visa cũ / dấu xuất nhập cảnh -> lịch sử đi (server: HK vào previous_hk, nước khác vào previous_visits, 36 tháng, tối đa 3).
  visa: {
    prompt: () => [
      'Bạn đọc ảnh trang hộ chiếu có visa nước ngoài và / hoặc dấu xuất nhập cảnh. Chỉ trả JSON:',
      '{"trips":[{"country_en":"","entry_date":"","exit_date":""}],',
      ' "visas":[{"country_en":"","visa_type":"","valid_from":"","valid_to":""}]}',
      '- trips: MỖI dấu NHẬP CẢNH vào một nước / vùng (không tính dấu xuất cảnh Việt Nam) là 1 chuyến.',
      '  entry_date = ngày trên dấu nhập cảnh; exit_date = ngày dấu xuất khỏi nước đó nếu thấy, không thấy thì "".',
      '- visas: mỗi visa dán trong hộ chiếu (kể cả visa chưa dùng). valid_from / valid_to: hiệu lực.',
      '- country_en: tên tiếng Anh IN HOA (vd "JAPAN", "KOREA", "CHINA", "TAIWAN", "THAILAND", "HONG KONG", "MACAO").',
      '- Ngày DD/MM/YYYY. Dấu mờ, không chắc ngày thì bỏ chuyến đó. Không thấy gì → [].',
    ].join('\n'),
    normalize(ai) {
      const trips = (Array.isArray(ai.trips) ? ai.trips : [])
        .map((t) => ({ country: hkUpper(t?.country_en), entry_date: hkDate(t?.entry_date), exit_date: hkDate(t?.exit_date) }))
        .filter((t) => t.country && t.entry_date);
      const visas = (Array.isArray(ai.visas) ? ai.visas : [])
        .map((v) => ({ country: hkUpper(v?.country_en), visa_type: hkUpper(v?.visa_type),
          valid_from: hkDate(v?.valid_from), valid_to: hkDate(v?.valid_to) }))
        .filter((v) => v.country);
      const warnings = [];
      if (!trips.length && !visas.length) warnings.push('Visa cũ: không đọc được nước / ngày');
      visas.filter((v) => !trips.some((t) => t.country === v.country))
        .forEach((v) => warnings.push(`Visa ${v.country}${v.valid_from ? ' (từ ' + v.valid_from + ')' : ''}: chưa thấy dấu nhập cảnh, không khai chuyến này`));
      return { data: { trips, visas }, warnings };
    },
  },
  // Đơn xin nghỉ phép: ngày nghỉ = ngày đi / về của chuyến (HK-F6), server lấy làm entry_date + days.
  leave: {
    prompt: () => [
      'Bạn trích xuất từ ảnh đơn xin nghỉ phép (leave request). Chỉ trả JSON:',
      '{"full_name":"","employer_name_en":"","position_en":"","leave_from":"","leave_to":"","destination_en":"","company_confirmed":false}',
      '- leave_from / leave_to: ngày bắt đầu / kết thúc nghỉ, DD/MM/YYYY (vd "from 21/12/2026 to 25/12/2026").',
      '- full_name, employer_name_en, position_en: IN HOA, không dấu. destination_en: nơi đi nếu đơn ghi (vd "HONG KONG").',
      '- company_confirmed: true nếu có phần công ty xác nhận / đồng ý (chữ ký, dấu đỏ).',
      '- Không thấy / không chắc → "".',
    ].join('\n'),
    normalize(ai) {
      const d = { full_name: hkUpper(ai.full_name), employer_name: hkUpper(ai.employer_name_en), position: hkUpper(ai.position_en),
        leave_from: hkDate(ai.leave_from), leave_to: hkDate(ai.leave_to), destination: hkUpper(ai.destination_en),
        company_confirmed: ai.company_confirmed === true || ai.company_confirmed === 'true', days: 0 };
      const warnings = [];
      const utc = (s) => { const [dd, mm, yy] = s.split('/').map(Number); return Date.UTC(yy, mm - 1, dd); };
      if (!d.leave_from || !d.leave_to) warnings.push('Đơn xin nghỉ: không đọc được ngày nghỉ');
      else if (utc(d.leave_to) < utc(d.leave_from)) warnings.push(`Đơn xin nghỉ: ngày về ${d.leave_to} trước ngày đi ${d.leave_from}`);
      else d.days = Math.round((utc(d.leave_to) - utc(d.leave_from)) / 86400000) + 1;
      if (d.destination && !/HONG ?KONG/.test(d.destination)) warnings.push(`Đơn xin nghỉ: nơi đến ghi ${d.destination}, không phải Hồng Kông`);
      if (!d.company_confirmed) warnings.push('Đơn xin nghỉ: chưa thấy công ty xác nhận');
      return { data: d, warnings };
    },
  },
};

/**
 * Gán loại cuối cho mọi file (sau bước phân loại).
 * files: [{name, kind, needs, error, ai?: {kind, confidence, note}}] (kind = theo tên, "" = AI).
 * Trả {files: [{...file, kind, by, confidence, group, error}], notes: [...]}.
 */
function hkAssignKinds(files) {
  const notes = [];
  const out = files.map((f) => {
    if (f.kind) return { ...f, by: 'prefix', confidence: 1 };
    const ai = f.ai || {};
    let kind = HK_AI_KINDS[ai.kind] ? ai.kind : 'khac';
    const confidence = Number(ai.confidence) || 0;
    let error = f.error || ai.error || '';
    if (!error && confidence < HK_MIN_CONFIDENCE) {
      notes.push(`${f.name}: AI không chắc (${Math.round(confidence * 100)}%, đoán ${ai.kind || '?'}), xếp vào khac — kiểm tra lại`);
      kind = 'khac';
    }
    return { ...f, kind, by: 'ai', confidence, error };
  });
  // Hộ chiếu không có tiền tố = khách chính; chỉ được 1 (người đi cùng phải đặt tên cv_*)
  const passports = out.filter((f) => f.kind === 'passport');
  if (passports.length > 1) {
    passports.filter((f) => f.by === 'ai').forEach((f) => {
      f.error = 'Có hơn 1 hộ chiếu khách chính: hộ chiếu người đi cùng phải đặt tên cv_<tên>';
    });
    notes.push(`${passports.length} file là hộ chiếu khách chính (${passports.map((f) => f.name).join(', ')}): đặt tên cv_<tên> cho người đi cùng`);
  }
  for (const f of out) {
    const needs = f.needs === 'classify' ? 'classify' : f.needs;
    f.group = f.error ? 'none' : hkGroupOf(f.kind, needs);
    if (f.group !== 'none' && f.group !== 'photo' && !(f.pages || []).length) f.group = 'none';
  }
  return { files: out, notes };
}

/** Kết quả 1 file đọc xong (node Parse của workflow đọc). */
function hkReadResult(file, group, response) {
  const base = { name: file.name, kind: file.kind, by: file.by, confidence: file.confidence ?? 1, data: {}, warnings: [], error: '' };
  if (response?.error) return { ...base, error: `AI lỗi: ${String(response.error.message || response.error).slice(0, 200)}` };
  try {
    const ai = hkParseJson(hkAiText(response));
    const { data, warnings } = HK_READERS[group].normalize(ai);
    return { ...base, data, warnings };
  } catch (e) {
    return { ...base, error: e.message.slice(0, 300) };
  }
}

/** Body gửi /hk/jobs/{id}/result từ mọi file (đã đọc hoặc không cần đọc). */
function hkResultBody(files, notes) {
  const all = [...(notes || [])];
  const out = files.map((f) => {
    (f.warnings || []).forEach((w) => all.push(`${f.name}: ${w}`));
    return { name: f.name, renamed_from: f.renamed_from || '', kind: f.kind, by: f.by || '', confidence: f.confidence ?? 0,
      data: f.data || {}, error: f.error || '' };
  });
  return { files: out, notes: all };
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = { HK_AI_KINDS, HK_GROUPS, HK_READERS, HK_INCOME, hkGroupOf, toIsoDate, hkDate, hkUpper, hkInt, hkLines,
    hkAiText, hkParseJson, hkOpenAiBody, hkClassifyPrompt, hkAssignKinds, hkReadResult, hkResultBody };
}
