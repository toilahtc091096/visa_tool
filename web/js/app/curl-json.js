// ---------- curl JSON grouped by topic ----------
// The history keeps the body as JSONB, and Postgres reorders the keys (short names first),
// so related fields end up far apart. Every JSON shown in the curl tab goes through
// groupedJson(): fields of one topic together, a blank line between topics (still valid JSON),
// unknown fields last in their original order. Key order does not matter to /run.
const CURL_GROUPS = [
  [
    "Visa",
    [
      "visa_type",
      "visa_duration",
      "type_of_visa_sub_value",
      "entries_type",
      "apply_visa_validity",
      "service_type",
      "passport_type_code",
    ],
  ],
  [
    "Người xin visa",
    [
      "passportNumber",
      "id_card_number",
      "guest_name",
      "phone",
      "email",
      "payMobile",
      "payName",
      "province_city_code",
      "ct08_province_city_code",
    ],
  ],
  [
    "Chuyến đi",
    [
      "arrivalDate",
      "departureDate",
      "fixed_arrived",
      "fixed_departure",
      "ticket_names",
    ],
  ],
  [
    "Công việc / học vấn",
    [
      "position",
      "duty",
      "work_from",
      "work_to",
      "employer_name",
      "employer_address",
      "employer_phone",
      "supervisor_name",
      "supervisor_mobile",
      "name_of_institute",
      "diploma_degree",
      "major",
    ],
  ],
  [
    "Công ty mời (M)",
    [
      "company_passport",
      "inviteCompanyName",
      "company_address",
      "companyPhone",
      "inviteCompanyPhone",
      "inviteZipCode",
      "companyNameVi",
      "companyAddressUpperNoAccent",
      "managerName",
    ],
  ],
  [
    "Trường mời (F, X)",
    ["school_passport", "inviteSchoolName", "school_address"],
  ],
  [
    "Người mời (Q, S)",
    [
      "inviterFamilyName",
      "inviterGivenName",
      "inviterName",
      "inviterSex",
      "inviterBirth",
      "inviterIdCard",
      "inviterPhone",
      "inviterRelation",
      "inviterAddress",
      "inviterProvincePinyin",
      "inviterCityPinyin",
      "inviterDistrictPinyin",
      "guarantorRelation",
      "guarantorNote",
    ],
  ],
  [
    "Bố mẹ",
    [
      "fatherFamilyName",
      "fatherGivenName",
      "fatherNationality",
      "fatherBirthDate",
      "motherFamilyName",
      "motherGivenName",
      "motherNationality",
      "motherBirthDate",
    ],
  ],
  [
    "Vợ / chồng",
    [
      "haveSpouseFlag",
      "spouseFamilyName",
      "spouseFirstName",
      "spouseNationalityCountry",
      "spouseBirthday",
      "spouseBirthCountry",
      "spouseBirthCity",
      "spouseBirthCounty",
      "spouseAddress",
    ],
  ],
  [
    "Con",
    [
      "haveChildFlag",
      "children",
      "childFamilyName",
      "childGivenName",
      "childNationality",
      "childBirthDate",
    ],
  ],
  [
    "Liên hệ khẩn cấp",
    [
      "emergencyFamilyName",
      "emergencyGivenName",
      "emergencyRelationship",
      "emergencyPhone",
    ],
  ],
  [
    "Visa cũ / lịch sử",
    [
      "haveChinaVisaFlag",
      "arrivedChinaFlag",
      "old_visaType",
      "old_visaNumber",
      "old_issueDate",
      "old_issuePlace",
      "haveOtherVisaFlag",
      "old_otherVisas",
      "old_otherCountries",
      "collectFingerprintFlag",
    ],
  ],
  [
    "Cư trú ở TQ",
    [
      "chinaResidenceLicenseFlag",
      "residenceLicenseNumber",
      "residence_issueDate",
      "residence_issuePlace",
    ],
  ],
  [
    "Đi cùng / đoàn",
    [
      "family_passport",
      "passengers",
      "addition_adults",
      "addition_child",
    ],
  ],
  [
    "Hệ thống",
    [
      "first_applyid",
      "is_vip",
      "is_private",
      "is_update_info",
      "upload_config_keys",
      "register_date",
      "staff",
      "tmp_secret",
      "token",
      "authorization",
    ],
  ],
];
function groupedJson(body) {
  if (!body || typeof body !== "object" || Array.isArray(body))
    return JSON.stringify(body, null, 2);
  const keys = Object.keys(body);
  if (!keys.length) return "{}";
  const used = new Set();
  const blocks = CURL_GROUPS.map(([, ks]) =>
    ks.filter((k) => k in body && !used.has(k) && used.add(k)),
  ).filter((b) => b.length);
  const rest = keys.filter((k) => !used.has(k));
  if (rest.length) blocks.push(rest);
  const line = (k) =>
    `  ${JSON.stringify(k)}: ${JSON.stringify(body[k], null, 2).replace(/\n/g, "\n  ")}`;
  return (
    "{\n" +
    blocks.map((b) => b.map(line).join(",\n")).join(",\n\n") +
    "\n}"
  );
}

function readBody() {
  const box = $("curlBody");
  let body;
  try {
    body = JSON.parse(box.value);
  } catch (e) {
    box.classList.add("bad");
    throw new Error("JSON đang sửa bị lỗi: " + e.message);
  }
  const dupes = duplicateKeys(box.value);
  if (dupes.length) {
    box.classList.add("bad");
    throw new Error(
      "Trường bị trùng (xoá bớt một dòng): " +
        dupes
          .map((d) => `${d.key} (dòng ${d.lines.join(", ")})`)
          .join("; "),
    );
  }
  box.classList.remove("bad");
  return body;
}
// Live check while editing / pasting: JSON errors and duplicate fields under the box.
$("curlBody").addEventListener("input", () => {
  try {
    readBody();
    clear($("curlBodyErr"));
    $("curlBodyErr").classList.add("hidden");
  } catch (e) {
    show($("curlBodyErr"), e.message, false);
    $("curlBodyErr").classList.remove("hidden");
  }
});
$("fmtBtn").onclick = () => {
  try {
    $("curlBody").value = groupedJson(readBody());
    clear($("curlMsg"));
  } catch (e) {
    show($("curlMsg"), e.message, false);
  }
};
