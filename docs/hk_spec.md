# Visa Hồng Kông (visit) — đặc tả luồng tự động

> **Đọc trước khi làm tiếp (ghi 29/11/2026).** Trạng thái: HK2 (file này) — người dùng đã góp ý, **chưa code gì**.
> Góp ý đã ghi vào file: (1) `hk_ve`, `hk_cho` không có file ban đầu → tool tự tạo như vé + khách sạn L30 TQ (mục 2b);
> (2) HK3 là **trang / link riêng**, không chung luồng TQ (mục 6). Người dùng dặn: dừng ở đây, hôm sau đọc file này + `update.md` (mục HK) rồi làm tiếp.
> Việc kế tiếp: hỏi người dùng còn chỗ nào trong đặc tả cần sửa (tên khoá `hk_thongtin.txt`, mẫu DOCX vé / khách sạn HK,
> danh sách khách sạn HK) → duyệt → làm **HK3**. HK6 vẫn chờ `hk_khai_2_popup.html`.
> Liên quan: hồ sơ thật đầu tiên (số tạm, hạn 13/12/2026, **còn lỗi tên ở ô Alias** phải sửa trước Submit) — ghi ở
> `huongdan-hongkong.md` mục 6.4 (file gitignore, có dữ liệu khách).

Phạm vi: từ lúc nhận thư mục hồ sơ → phân loại file → n8n đọc thông tin → JSON hồ sơ HK → userscript điền **form 1 (Step 1)** trên popup ImmD đến trước nút **Sign**.
Nhân viên làm: captcha, vẽ chữ ký (Sign), Save and Continue, xem lại Step 2, Submit. Email khai = **email admin**.
Nguồn: HAR khai thật 29/11/2026 (`update.md` → HK1). Dữ liệu mẫu trong file này là **bịa**.

```
Thư mục hồ sơ ──► web /web (visa HK) ──► R2 ──► n8n WF-HK ──► JSON hồ sơ HK ──► server lưu theo job
                                                  (phân loại + AI đọc)                 │
Nhân viên: captcha → popup ImmD → bấm "Điền hồ sơ" (userscript) ◄──────────────────────┘
          → kiểm tra → vẽ chữ ký → Save and Continue → Step 2 → Submit
```

## 1. Tên file trong thư mục

Không dấu, tiền tố `hk_`. Nhiều file cùng loại: thêm `_1`, `_2`… (vd `hk_sd_1.jpg`, `hk_sd_2.jpg`). Định dạng jpg / jpeg / png / pdf, mỗi file ≤ 5MB (giới hạn ImmD).

| Tên file | Là gì | AI đọc? | Tải lên mục ImmD (`fileType`) |
|---|---|---|---|
| *(tên gốc)* hộ chiếu | Trang thông tin hộ chiếu | Có (như TQ) | `TRAVEL_DOC` |
| *(tên gốc)* ảnh thẻ | Ảnh chân dung | Không (chỉ cắt 1200×1600 JPG) | `PHOTO` |
| *(tên gốc)* CCCD 2 mặt | Căn cước | Có (địa chỉ) | **Không tải** |
| `hk_cv` | Xác nhận công việc + lương | Có | `INCOME_DOC_PROOF` |
| `hk_np` | Thư / đơn nghỉ phép | Có (ngày nghỉ, tên công ty) | `INCOME_DOC_PROOF` |
| `hk_sd` | Xác nhận số dư / sổ tiết kiệm | Có | `DEPOSIT_DOC_PROOF` |
| `hk_ve` | Vé máy bay — **tool tự tạo** (không có file ban đầu), xem mục 2b | — | `TRANSPORT_ARRANGE` |
| `hk_cho` | Xác nhận đặt khách sạn — **tool tự tạo** (không có file ban đầu), xem mục 2b | — | `OTHER` |
| `hk_khac` | Giấy khác (thư mời, quan hệ…) | Không | `OTHER` |
| `hk_thongtin.txt` | Thông tin chuyến đi + câu hỏi khách (mục 2) | Không — đọc theo khoá | **Không tải** |

Mỗi mục ImmD tối đa **5 file**; quá 5 → báo lỗi ở bước kiểm tra thư mục (gộp PDF).
Hộ chiếu / ảnh thẻ / CCCD để tên gốc: n8n nhận diện như luồng TQ (WF-04).

## 2. File `hk_thongtin.txt` (nhân viên tạo, mỗi hồ sơ một file)

Những thứ **không có trên giấy tờ**. Mỗi dòng `khoá: giá trị`, không dấu hay có dấu đều được; dòng bắt đầu `#` là ghi chú. Bỏ trống = dùng mặc định.

```
# --- chuyến đi ---
ngay_den: 01/01/2027
so_ngay: 7
so_lan: 1                 # 1 / 2 / 3 / nhieu  (người Việt thường: 1)
di_tour: khong            # co / khong
nguoi_di_cung: 0
# --- hỏi khách ---
hon_nhan: doc than         # doc than / da ket hon / ly than / ly hon / goa / khac
so_lan_da_vao_hk: 0
thu_nhap_khai: luong       # luong / so du  (ô Monthly income/deposit)
lich_trinh:                # trống = tool tự sinh theo số ngày (≤ 300 ký tự)
```

Thiếu `ngay_den`, `so_ngay`, `hon_nhan` → lỗi, không chạy.
Chỗ ở và chuyến bay **không** nhập ở đây: tool tự chọn + tự tạo file (mục 2b).

## 2b. Vé máy bay `hk_ve` + khách sạn `hk_cho`: tool tự tạo (giống L30 TQ)

Làm như luồng TQ đang tạo vé + khách sạn:
- TQ: `generate_file/flight_info.py` (`render_flight_ticket_output_pdf`) và `generate_file/hotel_info.py` (`render_L30_hotel`):
  mẫu DOCX (docxtpl) → PDF; khách sạn chọn ngẫu nhiên từ danh sách của loại visa (`visa_types/tourism.py` `choose_hotel`,
  `self.hotels`), chuyến bay theo `flight_templates` (vd `SOUTH_FLIGHT_TEMPLATE`), bỏ qua ngày theo `WEEK_SKIP_BY_TYPE`.
- HK cần thêm:
  - Danh sách **khách sạn HK**: tên, địa chỉ tiếng Anh, **chữ để tìm** trong ô Full Address (vd `1 EXAMPLE ROAD`), giá / đêm.
  - Mẫu chuyến bay **HAN-HKG / SGN-HKG** (Bắc: HAN, Nam: SGN), giờ đi / về.
  - Mẫu DOCX vé + đặt phòng cho HK (hỏi người dùng: dùng lại mẫu TQ đổi nội dung hay có mẫu riêng).
- Từ file đã tạo → điền form: `accommodation` = tên khách sạn, `accommodationAddress` = tìm theo chữ tìm, `flightInfoArr` /
  `flightInfoDep` = số hiệu + chặng + ngày giờ; ngày về = `ngay_den + so_ngay - 1`.
- File tạo ra tải lên ImmD: vé → `TRANSPORT_ARRANGE`, khách sạn → `OTHER`.

## 3. n8n: câu lệnh AI (node OpenAI "image → analyze", như WF-04G)

Mỗi node chỉ trả JSON đúng khoá, không markdown. Hộ chiếu: dùng lại node đọc hộ chiếu của luồng TQ.

### 3.1 CCCD (mặt sau) → địa chỉ
```
Bạn trích xuất thông tin từ ảnh căn cước Việt Nam. Chỉ trả JSON:
{"id_no":"","residence_vi":"","residence_en":"","place_of_birth_vi":""}
- id_no: số định danh cá nhân 12 số.
- residence_vi: "Nơi cư trú" đúng như ảnh.
- residence_en: residence_vi viết IN HOA, KHÔNG DẤU, dịch cấp hành chính sang tiếng Anh, thứ tự nhỏ → lớn,
  ngăn bằng ", ", thêm ", VIETNAM" ở cuối. Vd "Thôn A, Xã B, Tỉnh C" →
  "THON A, B COMMUNE, C PROVINCE, VIETNAM".
- Không thấy / không chắc → "".
```

### 3.2 `hk_cv` — xác nhận công việc và lương
```
Bạn trích xuất từ ảnh giấy xác nhận công việc / lương. Chỉ trả JSON:
{"full_name":"","position_en":"","employer_name_en":"","employer_address_en":"","employer_phone":"",
 "salaries":[{"month":"","amount_vnd":0}],"issue_date":""}
- position_en: chức vụ tiếng Anh IN HOA, sửa lỗi chính tả rõ ràng (vd "Sales Manerger" → "SALES MANAGER").
- employer_name_en / employer_address_en: bản tiếng Anh in trên giấy, IN HOA, không dấu; không có thì tự dịch.
- employer_phone: số điện thoại công ty (chỉ chữ số, bỏ dấu chấm / cách).
- salaries: mỗi tháng một dòng; amount_vnd là số nguyên (bỏ dấu phân cách).
- issue_date: ngày ký giấy, dạng DD/MM/YYYY.
- Không thấy → "" hoặc [].
```

### 3.3 `hk_np` — nghỉ phép
```
Bạn trích xuất từ ảnh đơn / thư nghỉ phép. Chỉ trả JSON:
{"full_name":"","employer_name_en":"","leave_from":"","leave_to":"","destination":"","issue_date":""}
- Ngày dạng DD/MM/YYYY. destination: nơi đến ghi trong đơn (vd "HONG KONG").
```

### 3.4 `hk_sd` — số dư
```
Bạn trích xuất từ ảnh xác nhận số dư ngân hàng. Chỉ trả JSON:
{"full_name":"","bank":"","balance_vnd":0,"confirm_date":""}
- balance_vnd: TỔNG số dư, số nguyên VND. confirm_date: ngày xác nhận DD/MM/YYYY.
```

## 4. JSON hồ sơ HK (n8n → server → userscript)

```json
{
  "job_id": "job-xxxx", "house": "HAI", "visa": "HK",
  "applicant": {
    "surname": "NGUYEN", "given_names": "VAN A", "sex": "M", "dob": "01/02/1990",
    "place_of_birth": "HA NOI, VIETNAM", "nationality": "VNM",
    "passport_no": "C0000000", "passport_issue": "01/01/2024", "passport_expiry": "01/01/2034",
    "passport_place": "VIETNAM", "id_no": "001090000000", "phone": "912345678",
    "marital": "B", "address_en": "SO 1 PHO A, PHUONG B, HA NOI, VIETNAM"
  },
  "job": {
    "occupation": "SALES MANAGER", "employer_name": "ABC COMPANY LIMITED",
    "employer_address": "NO. 1 STREET A, WARD B, HA NOI, VIETNAM", "employer_phone": "241234567",
    "salary_vnd_avg": 24800000, "salary_hkd": 7360, "deposit_vnd": 200000000, "deposit_hkd": 59300,
    "declare": "income"
  },
  "trip": {
    "entry_date": "01/01/2027", "days": 7, "journeys": "S", "tour": false, "companions": 0,
    "accommodation": "EXAMPLE HOTEL", "accommodation_search": "1 EXAMPLE ROAD", "floor": "", "unit": "",
    "flight_arr": "", "flight_dep": "", "itinerary": "ARRIVE HK ON 01/01/2027, ...", "previous_entries": 0
  },
  "files": [
    {"name": "passport.jpg", "immd": "TRAVEL_DOC"}, {"name": "anh.jpg", "immd": "PHOTO"},
    {"name": "hk_cv_1.jpg", "immd": "INCOME_DOC_PROOF"}, {"name": "hk_sd_1.jpg", "immd": "DEPOSIT_DOC_PROOF"}
  ],
  "warnings": ["Thư nghỉ phép 01/11–07/11/2026 không trùng ngày đi 01/01/2027"]
}
```

Quy tắc tính (server làm, không để AI tính):
- `salary_vnd_avg` = trung bình `salaries`; HK$ = VND ÷ tỷ giá `HKD_VND` (cấu hình, mặc định 3370), làm tròn chục.
- `phone`: bỏ số 0 đầu; mã nước `84` điền riêng.
- `itinerary` trống → tự sinh theo `days` (≤ 300 ký tự).
- `email` **không** nằm trong JSON: userscript lấy email admin từ server.

Cảnh báo (`warnings`, hiện cho nhân viên trước khi điền; không chặn):
- Tên trên `hk_cv` / `hk_np` / `hk_sd` khác hộ chiếu.
- Tên công ty `hk_cv` ≠ `hk_np`.
- Ngày nghỉ phép không phủ `entry_date` → `entry_date + days - 1`.
- `hk_sd.confirm_date` hoặc `hk_cv.issue_date` cũ hơn 30 ngày so với ngày khai.
- Hộ chiếu hết hạn trước `entry_date` + 6 tháng.

## 5. Ghép vào form 1003A (tên trường lấy từ HAR)

| Form (giao diện) | Trường `form1003A` | Từ JSON |
|---|---|---|
| Name in English | `engSurName`, `engGivenName` | `surname`, `given_names` — **Alias để trống** |
| Sex | `male` / `female` | `sex` |
| Date of birth | `dobDay/Month/Year` | `dob` |
| Place of birth | `placeOfBirth` | `place_of_birth` |
| E-mail ×2 | `email`, `reEmail` | email admin |
| Marital status | `maritalStatus` (`B` độc thân…) | `marital` |
| Nationality | `nationality` = `VNM` | |
| Travel document type / no. | `travelDocType` = `P`, `travelDocNo` | `passport_no` |
| Place / date of issue, expiry | `travelDocIssuePlace`, `travelDocIssue*`, `travelDocExp*` | |
| Included spouse/children | `tdIncluded` = `N` | |
| Present address | `presentAddress` {addrFmt `O`, langInd `E`, addrLine1} | `address_en` |
| Contact telephone | `contactNoCtryCd` = `84`, `contactNo` | `phone` |
| Country of domicile | `currentDomicile` = `VIETNAM` | |
| Permanent residence → nước | Yes, `prCountry` = `VIETNAM` | |
| Length of residence | `residenceYear`, `residenceMonth` | tính từ `dob` |
| Occupation | `occupation` | `job.occupation` |
| Monthly income / deposit | `monthSalary` / `deposit` | theo `declare` |
| Employer name / address | `employerName`, `employerAddress` {addrFmt `O`} | `job.*` |
| Previous entries to HK | `selectedvalueEntry` | `previous_entries` |
| Proposed date of entry / duration | `proposedEntry*`, `proposedDuration`, `proposedDurationUnit` = `Day` | `trip.*` |
| Purpose of travelling | `travelPurpose` = `V` | |
| Number of journeys | `proposedNoVisit` (`S`…) | `journeys` |
| Accommodation + address | `accommodation`, `accommodationAddress` {addrFmt `S`, floor, unit} | tìm qua `addresslookup` |
| Arrival / departure flight | `flightInfoArr`, `flightInfoDep` | |
| 4. Leisure visit | `visitForLeisure` = `Y`, `anyJoinedTour`, `leisureItineraryInfo`, `invitedCompany` = `N`, `selectedvalueCompansion` | `trip.*` |
| 5. Sponsor | `haveSponsor` = `N`, `noInfoReason` | câu cố định |
| Supplementary | `selectedvalue` = `0` | |
| Supporting documents | `suppDocList` (tải bằng `uploadGetThumbTrn`) | `files` |
| 6. Declaration | `declaredby` = `A`, `nameChanged` / `blockedHKEntry` / `refusedHKVisa` = `N` | |

Lý do không có sponsor (mặc định): `SELF-FUNDED LEISURE TRIP. ALL EXPENSES ARE PAID BY MYSELF.`

## 6. Các bước làm

| Bước | Việc | Ai | Cần |
|---|---|---|---|
| HK2 | Đặc tả này | Claude | — |
| HK3 | **Trang web riêng cho HK** (link / tab khác, vd `/web/hk`), **không chung** form khởi chạy TQ: thả thư mục, kiểm tra thư mục HK (tên file, đủ file, ≤ 5 file/mục), nhập / tải `hk_thongtin.txt` | Claude | HK2 duyệt |
| HK4 | n8n WF-HK: phân loại + AI đọc (mục 3) → gọi server lưu JSON (mục 4) | Người dùng (Claude soạn workflow JSON để import) | HK3 |
| HK5 | Server: tính toán + cảnh báo (mục 4), lưu JSON theo job, API cho userscript (JSON + file) | Claude | HK4 |
| HK6 | Userscript điền popup đến trước Sign | Claude | **HTML popup** (`hk_khai_2_popup.html`) |
