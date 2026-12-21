// ---------- curl JSON as a form ("Dạng form" of "Thông tin gửi lên /run"; JSON gốc is the default) ----------
// Staff read labelled boxes grouped by topic instead of raw JSON. Every field /run understands is
// shown, even when the curl does not carry it (father's birth date, nationality…), so it can be
// filled in. Under each box: what the field is used for, and what the server does when it is empty
// (only what the server code really does: main.py build_case, flows/flow_payloads.py,
// flows/flow_step/*). The JSON textarea #curlBody stays the only source of truth: the form writes
// into it on every change, and is rebuilt whenever its value is set from code or edited by hand.

const VISA_SUB_TYPES = {
  L: ["I", "G"],
  M: ["MT", "MP", "MO"],
  Q1: ["QCN", "QPR", "QFC"],
  Q2: ["QCV", "QPV"],
  F: ["AE", "CE", "RE", "NGO", "VOL", "FE", "GSM"],
  X1: ["L"],
  X2: ["S"],
  S2: ["SFM", "SPM"],
};
const cfStr = (v) => String(v ?? "").trim();
const cfVisa = (b) => cfStr(b.visa_type).toUpperCase();
const cfIsM = (b) => cfVisa(b) === "M";
const cfIsFX = (b) => /^(F|X1|X2)$/.test(cfVisa(b));
const cfIsQS = (b) => /^(Q1|Q2|S2)$/.test(cfVisa(b));
const cfOn = (b, k) => b[k] === true || /^(true|1|yes|y|on)$/i.test(cfStr(b[k]));
const cfIsoDate = (v) => /^\d{4}-\d{2}-\d{2}$/.test(cfStr(v));
const cfHasOld = (b) => !!cfStr(b.first_applyid);
const cfOldNote = " Nếu có first_applyid (sửa hồ sơ cũ) thì lấy theo hồ sơ cũ.";

// A field: [key, label, options]. Options:
//   type: text (default) | date | bool | select | json | month
//   opts: [[value, label]…] for select (or a function of the body)
//   help: what it is
//   when: show the box only for this body (a box with a value is always shown)
//   check(value, body): null, or [level, message]; level err = the run will fail / is wrong,
//          warn = the system fills something random or leaves the form blank, info = fine empty.
const lv = (level, msg) => [level, msg];
const emptyInfo = (msg) => (v) => (cfStr(v) ? null : lv("info", msg));
const dateCheck = (emptyMsg) => (v, b) => {
  if (!cfStr(v)) return emptyMsg ? (typeof emptyMsg === "function" ? emptyMsg(b) : emptyMsg) : null;
  return cfIsoDate(v) ? null : lv("warn", "Không đúng dạng yyyy-mm-dd: server sẽ cố đọc, đọc không được thì giữ nguyên chữ này.");
};

const CF_GROUPS = [
  {
    title: "Loại visa",
    fields: [
      ["visa_type", "Loại visa", {
        type: "select",
        opts: [["L15", "L15 – du lịch 15 ngày"], ["L30", "L30 – du lịch 30 ngày"], ["M", "M – thương mại"],
          ["Q1", "Q1 – đoàn tụ dài hạn"], ["Q2", "Q2 – thăm thân ngắn hạn"], ["S2", "S2 – thăm người nước ngoài ở TQ"],
          ["F", "F – trao đổi, học ngắn"], ["X1", "X1 – du học dài hạn"], ["X2", "X2 – du học ngắn hạn"]],
        check: (v) => (cfStr(v) ? null : lv("err", "Bắt buộc. Trống thì chạy dừng ngay: không biết loại visa.")),
      }],
      ["entries_type", "Số lần nhập cảnh", {
        type: "select",
        dropEmpty: true,
        opts: [["S", "1 lần"], ["D", "2 lần"], ["M", "Nhiều lần"]],
        check: (v, b) => (!("entries_type" in b) ? lv("info", "Trống: server dùng 1 lần.") : ["S", "D", "M"].includes(cfStr(v)) ? null : lv("err", "Chỉ nhận S / D / M: chạy sẽ dừng ở bước kiểm tra.")),
      }],
      ["apply_visa_validity", "Thời hạn visa xin (tháng)", { help: "Số tháng hiệu lực xin trên tờ khai.", check: emptyInfo("Trống: lấy theo mặc định của loại visa.") }],
    ],
  },
  {
    title: "Người xin visa",
    fields: [
      ["passportNumber", "Số hộ chiếu", {
        help: "Dùng để lấy ảnh hộ chiếu / chân dung đã tải lên và đặt tên hồ sơ.",
        check: (v) => (cfStr(v) ? null : lv("err", "Bắt buộc. Trống thì không tìm được ảnh hộ chiếu, chạy sẽ lỗi.")),
      }],
      ["id_card_number", "Số CCCD", {
        check: (v) => {
          if (!cfStr(v)) return lv("info", "Trống: ô số CCCD trên tờ khai sẽ để trống.");
          return /^\d{12}$/.test(cfStr(v)) ? null : lv("warn", "CCCD thường có 12 chữ số, kiểm tra lại.");
        },
      }],
      ["phone", "Số điện thoại", { check: emptyInfo("Trống: dùng số trong hồ sơ cũ, không có thì hệ thống tự tạo số. Email cũng được tạo theo số này.") }],
      ["email", "Email", { check: (v) => (!cfStr(v) ? lv("info", "Trống: hệ thống tự tạo email theo số điện thoại và tên.") : /^\S+@\S+\.\S+$/.test(cfStr(v)) ? null : lv("warn", "Không giống email: server sẽ bỏ và tự tạo email.")) }],
      ["province_city_code", "Tỉnh / thành phố", {
        help: "Không dấu, viết hoa (VD: HAI PHONG). Dùng làm nơi sinh trên tờ khai và tỉnh mặc định cho các địa chỉ khác.",
        check: emptyInfo("Trống: nơi sinh trên tờ khai sẽ để trống, các địa chỉ tự điền không có tỉnh."),
      }],
      ["ct08_province_city_code", "Địa chỉ thường trú (CT08)", { help: "Địa chỉ đầy đủ theo giấy CT08, không dấu.", check: emptyInfo("Trống: dùng ô Tỉnh / thành phố ở trên.") }],
      ["guest_name", "Tên khách (guest_name)", { type: "json", when: () => false }],
      ["payName", "Người thanh toán", { when: () => false }],
      ["payMobile", "SĐT người thanh toán", { when: () => false }],
    ],
  },
  {
    title: "Chuyến đi",
    fields: [
      ["arrivalDate", "Ngày đến Trung Quốc", {
        type: "date",
        check: dateCheck((b) => (cfIsM(b) ? lv("err", "Visa M bắt buộc ngày đến và ngày về: trống thì chạy dừng ở bước kiểm tra.") : lv("info", "Trống: hệ thống tự chọn ngày (thứ Hai, sau ngày nộp vài tuần)."))),
      }],
      ["departureDate", "Ngày rời Trung Quốc", {
        type: "date",
        check: (v, b) => {
          const r = dateCheck((bb) => (cfIsM(bb) ? lv("err", "Visa M bắt buộc ngày đến và ngày về: trống thì chạy dừng ở bước kiểm tra.") : lv("info", "Trống: hệ thống tự chọn ngày về theo ngày đến.")))(v, b);
          if (r) return r;
          if (cfIsoDate(b.arrivalDate) && cfStr(v) < cfStr(b.arrivalDate)) return lv("err", "Ngày rời trước ngày đến.");
          if (cfStr(b.arrivalDate) && !cfStr(v)) return lv("warn", "Có ngày đến nhưng thiếu ngày rời: cần cả hai thì mới dùng ngày này.");
          return null;
        },
      }],
      ["fixed_arrived", "Ép ngày đến", { type: "date", help: "Chỉ điền khi cần ép cứng ngày, ghi đè mọi cách chọn ngày khác.", check: dateCheck(lv("info", "Trống: không ép, dùng ngày ở trên.")) }],
      ["fixed_departure", "Ép ngày rời", { type: "date", check: dateCheck(lv("info", "Trống: không ép, dùng ngày ở trên.")) }],
      ["ticket_names", "Tên trên vé (ticket_names)", { type: "json", when: () => false }],
    ],
  },
  {
    title: "Bố mẹ",
    note: "Có tên bố / mẹ thì điền đúng như giấy tờ. Bỏ trống cả bố / mẹ thì hệ thống tự tạo người ngẫu nhiên (người xin trên 50 tuổi: bố ghi \"không áp dụng\").",
    fields: [
      ["fatherFamilyName", "Họ của bố", { check: (v, b) => parentNameCheck(b, "father", "bố") }],
      ["fatherGivenName", "Tên đệm + tên của bố", { check: (v, b) => parentGivenCheck(b, "father", "bố") }],
      ["fatherBirthDate", "Ngày sinh của bố", { type: "date", check: (v, b) => parentDateCheck(b, "father", "bố") }],
      ["fatherNationality", "Quốc tịch của bố", { help: "Mã 3 chữ (VNM, CHN…).", check: (v) => (cfStr(v) ? lv("info", "Lưu ý: hiện server điền quốc tịch bố mẹ theo quốc tịch người xin visa, ô này chưa được dùng.") : null) }],
      ["motherFamilyName", "Họ của mẹ", { check: (v, b) => parentNameCheck(b, "mother", "mẹ") }],
      ["motherGivenName", "Tên đệm + tên của mẹ", { check: (v, b) => parentGivenCheck(b, "mother", "mẹ") }],
      ["motherBirthDate", "Ngày sinh của mẹ", { type: "date", check: (v, b) => parentDateCheck(b, "mother", "mẹ") }],
      ["motherNationality", "Quốc tịch của mẹ", { help: "Mã 3 chữ (VNM, CHN…).", check: (v) => (cfStr(v) ? lv("info", "Lưu ý: hiện server điền quốc tịch bố mẹ theo quốc tịch người xin visa, ô này chưa được dùng.") : null) }],
    ],
  },
  {
    title: "Vợ / chồng",
    fields: [
      ["haveSpouseFlag", "Đã có vợ / chồng", { type: "bool", help: "Không tích: tờ khai ghi không có vợ / chồng." }],
      ["spouseFamilyName", "Họ vợ / chồng", { when: (b) => cfOn(b, "haveSpouseFlag"), check: (v, b) => (cfOn(b, "haveSpouseFlag") && !cfStr(v) && !cfStr(b.spouseFirstName) ? lv("warn", "Đã tích có vợ / chồng nhưng chưa có tên: tờ khai sẽ có vợ / chồng không tên.") : null) }],
      ["spouseFirstName", "Tên vợ / chồng", { when: (b) => cfOn(b, "haveSpouseFlag") }],
      ["spouseBirthday", "Ngày sinh vợ / chồng", { type: "date", when: (b) => cfOn(b, "haveSpouseFlag"), check: dateCheck((b) => (cfOn(b, "haveSpouseFlag") ? lv("warn", "Trống: ngày sinh vợ / chồng trên tờ khai để trống.") : null)) }],
      ["spouseNationalityCountry", "Quốc tịch vợ / chồng", { when: (b) => cfOn(b, "haveSpouseFlag"), help: "Mã 3 chữ: VNM, CHN…" }],
      ["spouseBirthCountry", "Nước sinh vợ / chồng", { when: (b) => cfOn(b, "haveSpouseFlag"), help: "Mã 3 chữ: VNM, CHN…" }],
      ["spouseBirthCity", "Nơi sinh (tỉnh / TP)", { when: (b) => cfOn(b, "haveSpouseFlag") }],
      ["spouseBirthCounty", "Nơi sinh (huyện, chỉ khi sinh ở TQ)", { when: (b) => cfOn(b, "haveSpouseFlag") && cfStr(b.spouseBirthCountry).toUpperCase() === "CHN" }],
      ["spouseAddress", "Địa chỉ vợ / chồng", { when: (b) => cfOn(b, "haveSpouseFlag"), check: emptyInfo("Trống: dùng địa chỉ của người xin visa.") }],
    ],
  },
  {
    title: "Con",
    fields: [
      ["haveChildFlag", "Có con", { type: "bool", help: "Tự bật khi có thông tin con bên dưới." }],
      ["childFamilyName", "Họ của con", { when: (b) => cfOn(b, "haveChildFlag"), check: (v, b) => (cfOn(b, "haveChildFlag") && !cfStr(v) && !cfStr(b.childGivenName) && !(Array.isArray(b.children) && b.children.length) ? lv("warn", "Đã tích có con nhưng chưa có tên con.") : null) }],
      ["childGivenName", "Tên của con", { when: (b) => cfOn(b, "haveChildFlag") }],
      ["childBirthDate", "Ngày sinh của con", { type: "date", when: (b) => cfOn(b, "haveChildFlag"), check: dateCheck() }],
      ["childNationality", "Quốc tịch của con", { when: (b) => cfOn(b, "haveChildFlag"), check: emptyInfo("Trống: dùng quốc tịch người xin visa.") }],
      ["children", "Danh sách con (nhiều con)", { type: "json", help: 'Dạng [{"childFamilyName": "...", "childGivenName": "...", "childBirthDate": "yyyy-mm-dd"}]. Có danh sách thì dùng danh sách này.', when: () => false }],
    ],
  },
  {
    title: "Liên hệ khẩn cấp",
    fields: [
      ["emergencyFamilyName", "Họ", { check: (v, b) => (["emergencyFamilyName", "emergencyGivenName", "emergencyPhone"].some((k) => cfStr(b[k])) ? null : lv("info", "Cả nhóm trống: dùng liên hệ cố định cấu hình trên server; không có thì lấy bố / mẹ / quản lý hoặc tên ngẫu nhiên.")) }],
      ["emergencyGivenName", "Tên"],
      ["emergencyRelationship", "Quan hệ"],
      ["emergencyPhone", "Số điện thoại"],
    ],
  },
  {
    title: "Công việc / học vấn",
    note: "Bỏ trống được: hệ thống tự điền theo mẫu mặc định.",
    fields: [
      ["position", "Chức vụ"],
      ["duty", "Mô tả công việc"],
      ["employer_name", "Tên nơi làm việc"],
      ["employer_address", "Địa chỉ nơi làm việc", { check: emptyInfo("Trống: dùng tỉnh / thành phố của người xin visa.") }],
      ["employer_phone", "SĐT nơi làm việc"],
      ["supervisor_name", "Tên người quản lý"],
      ["supervisor_mobile", "SĐT người quản lý"],
      ["work_from", "Làm từ (yyyy-mm)", { type: "month" }],
      ["work_to", "Làm đến (yyyy-mm)", { type: "month" }],
      ["name_of_institute", "Trường đã học", { check: (v, b) => (["name_of_institute", "diploma_degree", "major"].some((k) => cfStr(b[k])) ? null : lv("info", "Cả 3 ô học vấn trống: hệ thống tự điền quá trình học mặc định.")) }],
      ["diploma_degree", "Bằng cấp"],
      ["major", "Chuyên ngành"],
    ],
  },
  {
    title: "Công ty mời (visa M)",
    when: cfIsM,
    fields: [
      ["inviteCompanyName", "Tên công ty mời", { check: (v, b) => (!cfStr(v) && cfAnyOther(b, "Công ty mời (visa M)", "inviteCompanyName") ? lv("warn", "Có thông tin công ty mời nhưng thiếu tên công ty.") : null) }],
      ["company_address", "Địa chỉ công ty mời"],
      ["inviteCompanyPhone", "SĐT công ty mời"],
      ["inviteZipCode", "Mã bưu chính công ty mời"],
      ["company_passport", "Hộ chiếu dùng chung giấy tờ công ty", { help: "Hộ chiếu của hồ sơ có sẵn giấy tờ công ty để dùng lại." }],
      ["companyNameVi", "Tên công ty bên mình (tiếng Việt)"],
      ["companyAddressUpperNoAccent", "Địa chỉ công ty bên mình (không dấu)"],
      ["companyPhone", "SĐT công ty bên mình"],
      ["managerName", "Tên giám đốc / quản lý"],
    ],
  },
  {
    title: "Trường mời (visa F, X1, X2)",
    when: cfIsFX,
    fields: [
      ["inviteSchoolName", "Tên trường mời", { check: (v, b) => (!cfStr(v) && cfAnyOther(b, "Trường mời (visa F, X1, X2)", "inviteSchoolName") ? lv("warn", "Có thông tin trường mời nhưng thiếu tên trường.") : null) }],
      ["school_address", "Địa chỉ trường mời"],
      ["school_passport", "Hộ chiếu dùng chung giấy tờ trường"],
    ],
  },
  {
    title: "Người mời (visa Q1, Q2, S2)",
    when: cfIsQS,
    fields: [
      ["inviterFamilyName", "Họ người mời", { check: (v, b) => (!cfStr(v) && !cfStr(b.inviterName) && cfAnyOther(b, "Người mời (visa Q1, Q2, S2)", "inviterFamilyName", "inviterGivenName") ? lv("warn", "Có thông tin người mời nhưng thiếu họ tên người mời.") : null) }],
      ["inviterGivenName", "Tên người mời"],
      ["inviterName", "Họ tên đầy đủ người mời", { check: emptyInfo("Trống: ghép từ họ + tên ở trên.") }],
      ["inviterRelation", "Quan hệ với người xin visa"],
      ["inviterSex", "Giới tính người mời", { type: "select", opts: [["M", "Nam"], ["F", "Nữ"]], when: (b) => cfVisa(b) === "S2" }],
      ["inviterBirth", "Ngày sinh người mời", { type: "date", when: (b) => cfVisa(b) === "S2", check: dateCheck() }],
      ["inviterIdCard", "Số giấy tờ người mời"],
      ["inviterPhone", "SĐT người mời"],
      ["inviterAddress", "Địa chỉ người mời"],
      ["inviterProvincePinyin", "Tỉnh (pinyin)"],
      ["inviterCityPinyin", "Thành phố (pinyin)"],
      ["inviterDistrictPinyin", "Quận / huyện (pinyin)"],
      ["guarantorRelation", "Quan hệ người bảo lãnh"],
      ["guarantorNote", "Ghi chú bảo lãnh"],
    ],
  },
  {
    title: "Visa cũ / lịch sử đi lại",
    fields: [
      ["haveChinaVisaFlag", "Đã từng có visa Trung Quốc", { type: "bool" }],
      ["arrivedChinaFlag", "Đã từng đến Trung Quốc", { type: "bool" }],
      ["old_visaType", "Loại visa cũ", { when: (b) => cfOn(b, "haveChinaVisaFlag") }],
      ["old_visaNumber", "Số visa cũ", { when: (b) => cfOn(b, "haveChinaVisaFlag"), check: (v, b) => (cfOn(b, "haveChinaVisaFlag") && !cfStr(v) ? lv("warn", "Đã tích có visa cũ nhưng thiếu số visa cũ.") : null) }],
      ["old_issueDate", "Ngày cấp visa cũ", { type: "date", when: (b) => cfOn(b, "haveChinaVisaFlag"), check: dateCheck() }],
      ["old_issuePlace", "Nơi cấp visa cũ", { when: (b) => cfOn(b, "haveChinaVisaFlag") }],
      ["collectFingerprintFlag", "Đã lấy vân tay", { type: "bool" }],
      ["haveOtherVisaFlag", "Có visa nước khác", { type: "bool" }],
      ["old_otherVisas", "Visa nước khác", { type: "json", when: (b) => cfOn(b, "haveOtherVisaFlag") }],
      ["old_otherCountries", "Các nước đã đi", { type: "json", when: () => false }],
    ],
  },
  {
    title: "Thẻ cư trú Trung Quốc",
    fields: [
      ["chinaResidenceLicenseFlag", "Có thẻ cư trú TQ", { type: "bool" }],
      ["residenceLicenseNumber", "Số thẻ cư trú", { when: (b) => cfOn(b, "chinaResidenceLicenseFlag") }],
      ["residence_issueDate", "Ngày cấp", { type: "date", when: (b) => cfOn(b, "chinaResidenceLicenseFlag"), check: dateCheck() }],
      ["residence_issuePlace", "Nơi cấp (pinyin)", { when: (b) => cfOn(b, "chinaResidenceLicenseFlag") }],
    ],
  },
  {
    title: "Đi cùng / đoàn",
    fields: [
      ["family_passport", "Hộ chiếu người đi cùng gia đình", { when: () => false }],
      ["passengers", "Hành khách", { type: "json", when: () => false }],
      ["addition_adults", "Người lớn đi kèm", { type: "json", when: () => false }],
      ["addition_child", "Trẻ em đi kèm", { type: "json", when: () => false }],
    ],
  },
  {
    title: "Thông tin hệ thống",
    closed: true,
    note: "Ít khi phải sửa. Bấm vào tiêu đề để mở và sửa.",
    fields: [
      ["type_of_visa_sub_value", "Mục đích chi tiết (mã con)", {
        type: "select",
        dropEmpty: true,
        opts: (b) => {
          const vt = cfVisa(b);
          return (VISA_SUB_TYPES[/^L/.test(vt) ? "L" : vt] || []).map((s) => [s, s]);
        },
        check: (v, b) => {
          const vt = cfVisa(b);
          const list = VISA_SUB_TYPES[/^L/.test(vt) ? "L" : vt];
          if (!list) return null;
          if (!cfStr(v)) {
            if (/^L/.test(vt) && !("type_of_visa_sub_value" in b)) return lv("info", "Trống: server dùng I.");
            return lv("err", `Phải chọn (${list.join(", ")}). Trống thì chạy dừng ở bước kiểm tra.`);
          }
          return list.includes(cfStr(v).toUpperCase()) ? null : lv("err", `Visa ${vt} chỉ nhận ${list.join(", ")}: chạy sẽ dừng ở bước kiểm tra.`);
        },
      }],
      ["service_type", "Loại dịch vụ", { type: "select", dropEmpty: true, opts: [["N", "Thường"], ["E", "Nhanh"]], check: (v, b) => (!("service_type" in b) ? lv("info", "Trống: server dùng Thường (N).") : ["N", "E"].includes(cfStr(v)) ? null : lv("warn", "Không phải N / E: loại dịch vụ gửi lên trang visa sẽ rỗng, chọn lại.")) }],
      ["passport_type_code", "Loại hộ chiếu", { type: "select", dropEmpty: true, opts: [["P", "Phổ thông (P)"]], check: emptyInfo("Trống: server dùng hộ chiếu phổ thông.") }],
      ["visa_duration", "Thời gian lưu trú", { help: "Thường để trống, server tự suy ra từ loại visa." }],
      ["first_applyid", "Mã hồ sơ cũ (first_applyid)", { help: "Có mã: sửa hồ sơ đã có, lấy lại thông tin từ hồ sơ đó.", check: emptyInfo("Trống: tạo hồ sơ mới.") }],
      ["register_date", "Ngày nộp", { type: "date", check: dateCheck(lv("info", "Trống: dùng ngày hôm nay.")) }],
      ["authorization", "Token trang visa", { help: "Tự điền token hiện tại của nhà.", check: emptyInfo("Trống: server dùng token đã lưu của nhà.") }],
      ["is_update_info", "Cập nhật thông tin hồ sơ cũ", { type: "bool" }],
      ["is_private", "Hồ sơ riêng", { type: "bool" }],
      ["upload_config_keys", "upload_config_keys", { type: "json", when: () => false }],
    ],
  },
];

// Something else of that group is filled in (so a missing name is worth a warning).
function cfAnyOther(b, title, ...skip) {
  const g = CF_GROUPS.find((x) => x.title === title);
  return !!g && g.fields.some(([k]) => !skip.includes(k) && cfHasValue(b[k]));
}
function parentNameCheck(b, who, vi) {
  const fam = cfStr(b[who + "FamilyName"]), giv = cfStr(b[who + "GivenName"]);
  if (fam || giv) return fam ? null : lv("warn", `Có tên ${vi} nhưng thiếu họ.`);
  // nothing about this parent: fine, the group note says the system makes one up
  if (cfStr(b[who + "BirthDate"])) return lv("warn", `Có ngày sinh ${vi} nhưng chưa có họ tên: hệ thống sẽ tự tạo tên.`);
  return null;
}
function parentGivenCheck(b, who, vi) {
  const fam = cfStr(b[who + "FamilyName"]), giv = cfStr(b[who + "GivenName"]);
  return fam && !giv ? lv("warn", `Có họ ${vi} nhưng thiếu tên.`) : null;
}
function parentDateCheck(b, who, vi) {
  const v = b[who + "BirthDate"];
  const named = cfStr(b[who + "FamilyName"]) || cfStr(b[who + "GivenName"]);
  if (!cfStr(v))
    return named ? lv("warn", `Có tên ${vi} nhưng trống ngày sinh: ngày sinh ${vi} trên tờ khai sẽ để trống.`) : null;
  return dateCheck()(v, b);
}

// ---------- render ----------
const cfSpec = new Map(); // key -> {label, type, …, group}
for (const g of CF_GROUPS)
  for (const [k, label, o] of g.fields) cfSpec.set(k, { label, ...(o || {}), key: k, group: g });

let cfRows = new Map(); // key -> {row, input, msg, spec}
let cfBodyErr = "";
let cfView = "json"; // every page load starts on the raw JSON; "Dạng form" is opened by hand

function cfReadBody() {
  try {
    const b = JSON.parse($("curlBody").value);
    return b && typeof b === "object" && !Array.isArray(b) ? b : null;
  } catch (e) {
    return null;
  }
}
function cfHasValue(v) {
  if (v === undefined || v === null || v === false) return false;
  if (Array.isArray(v)) return v.length > 0;
  if (typeof v === "object") return Object.keys(v).length > 0;
  return cfStr(v) !== "";
}
function cfInputValue(spec, v) {
  if (spec.type === "json") return v === undefined ? "" : JSON.stringify(v, null, 1);
  if (v === undefined || v === null) return "";
  return typeof v === "object" ? JSON.stringify(v) : String(v);
}
function cfEl(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

function cfBuildInput(key, spec, body) {
  const v = body[key];
  let input;
  if (spec.type === "bool") {
    const wrap = cfEl("label", "cf-bool");
    input = document.createElement("input");
    input.type = "checkbox";
    input.checked = cfOn(body, key);
    wrap.append(input, cfEl("span", "", "Có"));
    input.addEventListener("change", () => cfWrite(key, input.checked));
    return { input, node: wrap };
  }
  if (spec.type === "select") {
    input = document.createElement("select");
    cfFillSelect(input, spec, body);
    input.addEventListener("change", () => cfWrite(key, input.value === "" && spec.dropEmpty ? undefined : input.value));
    return { input, node: input };
  }
  if (spec.type === "json") {
    input = document.createElement("textarea");
    input.className = "mono";
    input.rows = 2;
    input.spellcheck = false;
    input.value = cfInputValue(spec, v);
    input.placeholder = "[]";
    input.addEventListener("input", () => {
      const t = input.value.trim();
      if (!t) return cfWrite(key, undefined);
      try {
        cfWrite(key, JSON.parse(t));
        input.classList.remove("bad");
      } catch (e) {
        input.classList.add("bad");
        cfRows.get(key).msg.className = "cf-msg err";
        cfRows.get(key).msg.textContent = "JSON chưa đúng, chưa ghi vào: " + e.message;
      }
    });
    return { input, node: input };
  }
  input = document.createElement("input");
  input.type = "text";
  input.value = cfInputValue(spec, v);
  if (spec.type === "date") input.placeholder = "yyyy-mm-dd";
  if (spec.type === "month") input.placeholder = "yyyy-mm";
  if (v !== undefined && v !== null && typeof v === "object") input.readOnly = true; // edit in JSON
  input.addEventListener("input", () => {
    const orig = cfReadBody() || {};
    const val = input.value;
    // keep numbers as numbers (apply_visa_validity…)
    cfWrite(key, typeof orig[key] === "number" && /^-?\d+(\.\d+)?$/.test(val.trim()) ? Number(val) : val);
  });
  return { input, node: input };
}
function cfFillSelect(sel, spec, body) {
  const v = cfStr(body[spec.key]);
  const opts = typeof spec.opts === "function" ? spec.opts(body) : spec.opts || [];
  sel.textContent = "";
  sel.append(new Option("— trống —", ""));
  for (const [val, label] of opts) sel.append(new Option(label, val));
  if (v && !opts.some(([val]) => val === v)) sel.append(new Option(`${v} (giá trị lạ)`, v));
  sel.value = v;
}

function renderCurlForm() {
  const box = $("curlForm");
  if (!box) return;
  box.textContent = "";
  cfRows = new Map();
  const body = cfReadBody();
  if (!body) {
    cfBodyErr = "JSON đang lỗi: mở tab JSON gốc để sửa, form sẽ hiện lại khi JSON đúng.";
    box.append(cfEl("div", "msg err", cfBodyErr));
    $("cfSummary").textContent = "";
    return;
  }
  cfBodyErr = "";
  const known = new Set(cfSpec.keys());
  const groups = [...CF_GROUPS];
  const rest = Object.keys(body).filter((k) => !known.has(k));
  if (rest.length)
    groups.push({ title: "Trường khác", note: "Trường hệ thống / ít dùng, giữ nguyên nếu không chắc.", closed: true, fields: rest.map((k) => [k, k, { type: typeof body[k] === "boolean" ? "bool" : body[k] !== null && typeof body[k] === "object" ? "json" : "text" }]) });
  // Groups with something filled in come first (open), then the empty ones (closed), then the
  // always-closed system / other groups; each part keeps the usual order. Done once per curl
  // read, not while typing, so the boxes do not jump under the cursor.
  const filled = (g) => !g.closed && g.fields.some(([k]) => cfHasValue(body[k]));
  const rank = (g) => (g.closed ? 2 : filled(g) ? 0 : 1);
  groups.sort((a, b) => rank(a) - rank(b)); // stable: same rank keeps the CF_GROUPS order
  for (const g of groups) {
    const sec = cfEl("details", "cf-group");
    sec.open = filled(g);
    const head = cfEl("summary", "", g.title);
    head.append(cfEl("span", "cf-badge"));
    sec.append(head);
    sec._badge = head.lastChild;
    if (g.note) sec.append(cfEl("div", "cf-note", g.note));
    const grid = cfEl("div", "cf-grid");
    for (const [key, label, o] of g.fields) {
      const spec = { label, ...(o || {}), key, group: g };
      const row = cfEl("div", "cf-row" + (spec.type === "json" ? " cf-wide" : ""));
      const lab = cfEl("label", "cf-label");
      lab.append(cfEl("span", "", label), cfEl("code", "cf-key", key));
      const { input, node } = cfBuildInput(key, spec, body);
      input.id = "cf-" + key;
      lab.htmlFor = input.id;
      row.append(lab, node);
      if (spec.help) row.append(cfEl("div", "cf-help", spec.help));
      const msg = cfEl("div", "cf-msg");
      row.append(msg);
      grid.append(row);
      cfRows.set(key, { row, input, msg, spec, sec });
    }
    sec.append(grid);
    sec._group = g;
    box.append(sec);
  }
  cfRefresh(body);
}

// Show / hide boxes and update the messages, without rebuilding the inputs (keeps the focus).
function cfRefresh(body) {
  const counts = { err: [], warn: [] };
  const secs = new Map();
  for (const [key, r] of cfRows) {
    const { spec } = r;
    const g = spec.group;
    const groupOn = !g.when || g.when(body);
    const shown = cfHasValue(body[key]) || (groupOn && (!spec.when || spec.when(body)));
    r.row.classList.toggle("hidden", !shown);
    if (!secs.has(r.sec)) secs.set(r.sec, false);
    if (shown) secs.set(r.sec, true);
    if (spec.type === "select" && document.activeElement !== r.input) cfFillSelect(r.input, spec, body);
    const res = shown && spec.check ? spec.check(body[key], body) : null;
    r.msg.className = "cf-msg" + (res ? " " + res[0] : "");
    r.msg.textContent = res ? (res[0] === "err" ? "⛔ " : res[0] === "warn" ? "⚠ " : "ℹ ") + res[1] : "";
    r.row.classList.toggle("cf-row-err", !!res && res[0] === "err");
    r.row.classList.toggle("cf-row-warn", !!res && res[0] === "warn");
    r.row.classList.toggle("cf-missing", !(key in body));
    if (res && counts[res[0]]) counts[res[0]].push(key);
  }
  for (const [sec, on] of secs) sec.classList.toggle("hidden", !on);
  // closed groups: show on the title how many boxes inside need a look
  const per = new Map();
  for (const [key, r] of cfRows) {
    const lvl = r.row.classList.contains("cf-row-err") ? "err" : r.row.classList.contains("cf-row-warn") ? "warn" : "";
    if (!lvl) continue;
    const c = per.get(r.sec) || { err: 0, warn: 0 };
    c[lvl]++;
    per.set(r.sec, c);
  }
  for (const sec of secs.keys()) {
    const c = per.get(sec);
    sec._badge.className = "cf-badge" + (c ? (c.err ? " err" : " warn") : "");
    sec._badge.textContent = c ? [c.err && `⛔ ${c.err}`, c.warn && `⚠ ${c.warn}`].filter(Boolean).join(" ") : "";
  }
  cfSummary(counts);
}

function cfSummary(counts) {
  const box = $("cfSummary");
  box.textContent = "";
  box.className = "cf-summary";
  if (!counts.err.length && !counts.warn.length) {
    box.classList.add("ok");
    box.textContent = "✓ Không có ô nào cần xem lại.";
    return;
  }
  box.classList.add(counts.err.length ? "err" : "warn");
  const head = [];
  if (counts.err.length) head.push(`⛔ ${counts.err.length} ô sẽ làm chạy lỗi`);
  if (counts.warn.length) head.push(`⚠ ${counts.warn.length} ô nên xem lại`);
  box.append(cfEl("b", "", head.join(" · ") + ": "));
  for (const key of [...counts.err, ...counts.warn]) {
    const a = cfEl("button", "cf-jump " + (counts.err.includes(key) ? "err" : "warn"), cfRows.get(key).spec.label);
    a.type = "button";
    a.onclick = () => {
      const r = cfRows.get(key);
      r.sec.open = true;
      r.row.scrollIntoView({ behavior: "smooth", block: "center" });
      r.input.focus({ preventScroll: true });
    };
    box.append(a);
  }
}

// Counts for the "Chạy /run?" confirmation.
function curlFormIssues() {
  const body = cfReadBody();
  if (!body) return null;
  let err = 0, warn = 0;
  for (const [key, spec] of cfSpec) {
    if (!spec.check) continue;
    const g = spec.group;
    const shown = cfHasValue(body[key]) || ((!g.when || g.when(body)) && (!spec.when || spec.when(body)));
    const res = shown ? spec.check(body[key], body) : null;
    if (res && res[0] === "err") err++;
    if (res && res[0] === "warn") warn++;
  }
  return { err, warn };
}

// ---------- form -> JSON ----------
let cfWriting = false;
const cfNativeValue = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value");
function cfWrite(key, value) {
  const body = cfReadBody();
  if (!body) return;
  if (value === undefined) delete body[key];
  else body[key] = value;
  cfWriting = true;
  $("curlBody").value = groupedJson(body);
  cfWriting = false;
  $("curlBody").classList.remove("bad");
  cfRefresh(body);
}

// Any code that sets #curlBody.value (Đọc curl, token, overrides, history, failed curls…) rebuilds the form.
(() => {
  const ta = $("curlBody");
  Object.defineProperty(ta, "value", {
    configurable: true,
    get() {
      return cfNativeValue.get.call(this);
    },
    set(v) {
      cfNativeValue.set.call(this, v);
      if (!cfWriting && cfView === "form") renderCurlForm();
    },
  });
  ta.addEventListener("input", () => {
    if (cfView === "form") renderCurlForm();
  });
})();

function setCurlView(view) {
  cfView = view;
  const form = view === "form";
  $("curlForm").classList.toggle("hidden", !form);
  $("cfSummary").classList.toggle("hidden", !form);
  $("curlBody").classList.toggle("hidden", form);
  $("fmtBtn").classList.toggle("hidden", form);
  $("cfViewForm").classList.toggle("on", form);
  $("cfViewJson").classList.toggle("on", !form);
  $("cfViewForm").setAttribute("aria-selected", form);
  $("cfViewJson").setAttribute("aria-selected", !form);
  if (form) renderCurlForm();
}
$("cfViewForm").onclick = () => setCurlView("form");
$("cfViewJson").onclick = () => setCurlView("json");
setCurlView(cfView);
