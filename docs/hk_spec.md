# Visa Hồng Kông (visit, đơn ID 1003A): đặc tả + kế hoạch làm

## 0. Bàn giao: đọc mục này trước khi làm tiếp

> **Cập nhật 15/12/2026.** Đã chốt nghiệp vụ và phân tích xong API ImmD từ 2 file HAR (mục 6).
> Người dùng dặn: **chỉ code khi được yêu cầu**. Làm theo bảng bước ở mục 10, mỗi bước xong thì cập nhật cột Trạng thái
> và ghi một dòng vào Nhật ký (mục 11).
> 15/12: xong HK-A1, HK-A2, HK-C2a, HK-C3a, HK-B1, HK-B2, HK-B3, HK-C1, HK-C2b. Người dùng đã mở phiên thật trên `/web/hk` → có TRN.
> `/run-hk` chạy được với hồ sơ mẫu ở chế độ dry run (mục 9.5), tự tạo PDF lịch trình và ghi `hk_applications` khi chạy thật.
> Gọi bằng curl (chưa cần nút trên web), chưa thử R2. `/web/hk` có bảng **Xem trước hồ sơ** (HK-C3b một phần).
> 15/12: xong **HK-C3c**. Người dùng chạy thật `/run-hk` với hồ sơ mẫu → ImmD lưu đúng (`ref_no` có, mở lại trên ImmD khớp).
> **Đang dừng ở (15/12):** người dùng chốt luồng: thả thư mục lên web → phân loại + đọc → đẩy R2 → dựng curl → báo thiếu, chia thành **HK-F1…F5** (mục 10).
> **HK-F1** (bộ file ban đầu, **mục 3.1**) đã duyệt: ảnh thẻ không JPEG thì n8n tự đổi; AI chạy ở n8n, mỗi loại giấy một WF.
> **HK-F2** xong 15/12 (thẻ "Hồ sơ mới" trên `/web/hk`, mục 9.4), chờ người dùng thử.
> **HK-F3** code xong 15/12 (**mục 5.2**): job phân loại trên server + 8 workflow n8n mới trong `n8n-flow/patched-hk/`. Vé + đặt phòng do hệ thống sinh: phải đặt tên, n8n không phân loại, không đọc (người dùng chốt 15/12).
> **Chờ người dùng:** import n8n theo mục 5.2, thêm `N8N_HK_START_WEBHOOK_URL`, chạy thử 1 thư mục thật, báo file nào phân loại / đọc sai.
> **HK-F4** code xong 15/12 (**mục 5.3**): nút "Dựng body /run-hk + xem trước" trên thẻ kết quả job. Vé + phòng lấy từ hệ thống (`hk/travel.py`); tạm thời là **file gốc** `resources/hongkong/he_thong/` (PDF từ `Ve_VNA_*.docx`, `ve_bandau_*.docx`, tên + ngày của khách khác: chỉ để thử, **không Submit**). Ngày đến đề xuất = hôm nay + 75 ngày. Việc tiếp: thay nguồn tạm bằng hệ thống sinh vé/phòng thật, rồi **HK-F5**.
> Sau F4 (15/12, đã push): lịch sử lưu sớm (dòng `draft` khi n8n đọc xong, mục 9.3); **HK-F6** đơn xin nghỉ → ngày đi / về (WF-HK-18);
> lịch sử đi từ visa cũ → `previous_hk` / `previous_visits` (mục 5.1); vé + phòng + lịch trình gộp 1 PDF vào ô vé (mục 3); tiền tố viết khác (`chu_ki`…).
> **E-2930 đã rõ (mục 6.7):** ImmD trả `selectedvalueCompansion` -1 khi Retrieve đơn 0 người đi cùng. Edit tay: chọn lại "0".
>
> **16/12: HK-C4 code xong (cách 2, mục 6.7.2)**: body `/run-hk` thêm `"edit": {"ref_no": …}` → lưu đè CÙNG đơn trên ImmD.
> HAR người dùng đưa 16/12 vẫn chỉ có phần Retrieve; phần lưu lại dựa vào JS của trang ImmD (nhánh "existing reference":
> `newReference=false`, giữ `refNo`). **Chờ người dùng thử thật** với 1 đơn mẫu đã lưu (mục 6.7.2 "Cách thử"); nếu ImmD
> trả lỗi ở drawFormA / signingFormA / saveCase thì cần HAR "Retrieve → Edit → Save and Exit" để so.
> HAR có trong `resources/hongkong/` (gitignore, không commit): `webapp.es2.immd.gov.hk.har` (khai tay tới saveCase), `2_webapp.es2.immd.gov.hk.har`
> (mở phiên, đủ JS), `edit+webapp.es2.immd.gov.hk.har` (Retrieve: searchSavedAppInfo + retrieveApp, mục 6.7.1; có dữ liệu khách thật, xoá khi xong HK-C4).
>
> File HAR (`*.har`) và ghi chú có dữ liệu khách **không commit** (`.gitignore` đã chặn). Dữ liệu mẫu trong file này là **bịa**.

Thay đổi lớn so với bản 29/11:

- **Bỏ userscript.** Server gọi thẳng API ImmD qua endpoint riêng **`/run-hk`**, không dùng chung `/run` của TQ.
- **Bỏ `hk_thongtin.txt`.** Thông tin hỏi khách nhập trên trang **`/web/hk`**.
- n8n **tự phân loại file** bằng AI. Tiền tố tên file chỉ là gợi ý.
- Không phân miền: HK dùng chung cho Bắc và Nam, **code tách hẳn khỏi TQ** (gói riêng `hk/`).

## 1. Quyết định đã chốt (15/12/2026)

| #   | Vấn đề                 | Chốt                                                                                                                                      |
| --- | ---------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Email khai             | **Email của khách**. Lưu `refNo`, email, ngày sinh, hạn hộ chiếu vào DB để tra lại                                                        |
| 2   | File chuyến đi + file thông tin | Tool được sinh không giới hạn số lượng file thông tin phục vụ hồ sơ (ví dụ: lịch trình, tóm tắt chuyến đi, thư giải trình, checklist); có thể xuất PDF / DOCX / TXT để nhân viên xem và tải xuống. Chứng từ chính thức như vé, xác nhận khách sạn, tài chính, công việc phải lấy từ nguồn phát hành thật. |
| 3   | Người đi cùng          | Mỗi người khai **đơn riêng**. Trong đơn này chỉ điền mục người đi cùng (`comp*`). Hộ chiếu người đi cùng đặt tên `cv_<tên>` trong thư mục |
| 4   | Số điện thoại          | Theo mẫu. HAR gửi `contactNo` **không có số 0 đầu**, `contactNoCtryCd` = `84`                                                             |
| 5   | Miền                   | Không phân miền, tách khỏi code TQ                                                                                                        |
| 6   | Chữ ký                 | **Ảnh chữ ký của khách** (khách gửi, hoặc ký qua link trên điện thoại), chỉnh về PNG 500×300. Nhân viên không vẽ thay                     |
| 7   | Mở phiên ImmD          | **Phương án B**: server lấy ticket + ảnh captcha, hiện lên `/web/hk`, nhân viên gõ mã, server chạy hết tới `saveCase`                     |
| 8   | Submit                 | Nhân viên mở hồ sơ bằng `refNo` trên ImmD, kiểm tra, rồi tự Submit. Tool không Submit                                                     |

## 2. Luồng tổng

```
Thư mục hồ sơ ─► /web/hk (thả thư mục + form hỏi khách) ─► R2 ─► n8n WF-HK-00..03
   (phân loại + AI đọc + kiểm tra đủ/thiếu + JSON hồ sơ HK) ─► lưu JSON theo job, báo Telegram / web
Nhân viên: /web/hk "Bắt đầu khai" ─► server lấy ticket + captcha ─► nhân viên gõ captcha
   ─► /run-hk: lấy trn → upload file → drawFormA → signingFormA → saveCase ─► refNo (hạn 14 ngày)
   ─► nhân viên mở hồ sơ trên ImmD bằng refNo → kiểm tra → Submit
```

## 3. Giấy tờ, kiểm tra đủ/thiếu (theo `resources/hongkong/giay_to_can_nop.docx`)

AI gán mỗi file một **loại**. Các luật dưới đây chạy bằng code (node Code của n8n), không để AI tự kết luận.

| Nhóm          | Loại file (AI gán)                                                                                                                                                                                                             | Luật                                                                                              | Mức                                                                                                                          |
| ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| Nhân thân     | `passport` (trang 2+3), `photo` (4×6 nền trắng), `cccd_truoc`, `cccd_sau`                                                                                                                                                      | Đủ cả 4                                                                                           | **Chặn**                                                                                                                     |
|               | `khai_sinh`                                                                                                                                                                                                                    | Bắt buộc nếu đi cùng bố mẹ / anh chị em ruột                                                      | Chặn                                                                                                                         |
|               | `ket_hon`                                                                                                                                                                                                                      | Bắt buộc nếu đi cùng vợ/chồng                                                                     | Chặn                                                                                                                         |
| CMCV          | `hdld`, `qd_bo_nhiem`, `xn_cong_viec` (nhân viên) · `gpkd` (kinh doanh) · `qd_huu`, `the_huu`, `so_luong_huu` (hưu trí) · `the_hs_sv`, `xn_dang_hoc` (học sinh, sinh viên) · `xn_nhan_than`, `so_yeu_ly_lich` (tự do, nội trợ) | Ít nhất 1 file **đúng loại theo nhóm khách** chọn trên web                                        | Chặn                                                                                                                         |
| CMTC          | `so_tiet_kiem`, `xn_so_du`                                                                                                                                                                                                     | Có ít nhất 1 file. Tổng số dư ≥ **50.000.000 VND**                                                | Không có file thì chặn. Dưới 50 triệu thì cảnh báo, hoặc cho qua nếu người nhà đi cùng đủ tiền (bảo lãnh tài chính cho nhau) |
| Đi lại        | `ve` (vé máy bay), `dat_phong`                                                                                                                                                                                                 | Có cả hai (file thật, xem mục 1 ý 2)                                                              | Chặn trước `saveCase`                                                                                                        |
| Lịch sử       | `visa_cu`, `dau_xnc`                                                                                                                                                                                                           | Không bắt buộc. Có thì dùng cho mục các nước đã đi                                                | —                                                                                                                            |
| Người đi cùng | `cv_*` (hộ chiếu)                                                                                                                                                                                                              | Theo số người đi cùng khai trên web                                                               | Chặn                                                                                                                         |
| Khác          | `khac` (cà vẹt, sổ đỏ…)                                                                                                                                                                                                        |                                                                                                   | —                                                                                                                            |
| ImmD          | mọi file                                                                                                                                                                                                                       | ≤ 5MB. Mỗi mục ≤ 5 file (mục chứng minh đi nước khác ≤ 8 file). Ảnh thẻ: JPG, tối thiểu 1200×1600 | Chặn, gợi ý gộp PDF                                                                                                          |

Kết quả gửi về web + Telegram, ví dụ: `Thiếu: CCCD mặt sau; CMTC < 50tr (đọc được 32.000.000)`.

Loại file → mục tải lên ImmD (`fileType`):

| Loại                                                                                                                                 | `fileType`            |
| ------------------------------------------------------------------------------------------------------------------------------------ | --------------------- |
| `passport`                                                                                                                           | `TRAVEL_DOC`          |
| `photo` (đã cắt 1200×1600 JPG)                                                                                                       | `PHOTO`               |
| CMCV, tiền lương                                                                                                                     | `INCOME_DOC_PROOF`    |
| CMTC                                                                                                                                 | `DEPOSIT_DOC_PROOF`   |
| `visa_cu`, `dau_xnc` của chuyến thứ n                                                                                                | `VISIT_DOC_PROOF_<n>` |
| `ve` + `dat_phong` + lịch trình: **gộp thành 1 PDF** (vé → phòng → lịch trình, tên = tên file vé; `hk/run.py` `merge_travel`, 15/12) | `TRANSPORT_ARRANGE` |
| CCCD, `ket_hon`, `khai_sinh`, `khac`, `cv_*`, visa không khớp chuyến                                                                 | `OTHER` (tối đa 5)    |

### 3.1 Bộ file ban đầu: file nào đặt tên, file nào AI tự phân loại (người dùng duyệt 15/12)

Nhân viên bỏ mọi file của **1 khách** vào **1 thư mục phẳng** (không thư mục con) rồi thả lên `/web/hk`.
**Tiền tố** = phần đầu tên file, không phân biệt hoa thường; có thể thêm `_1`, `_2` hoặc chữ tuỳ ý phía sau
(`anh_the.jpg`, `cv_tran_thi_b.jpg`, `ve_khu_hoi.pdf`). File có tiền tố đúng thì **không qua AI phân loại**, chỉ qua AI đọc thông tin
(nếu loại đó cần đọc). File không có tiền tố thì AI phân loại.

**A. Bắt buộc đặt tên** (AI không phân biệt chắc được, hoặc file không phải giấy tờ)

| Tiền tố                                         | File                                                  | Định dạng                                | Vì sao phải đặt tên                                                                                                                                                                                       |
| ----------------------------------------------- | ----------------------------------------------------- | ---------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `anh_the`                                       | Ảnh thẻ 4×6 nền trắng (avatar trên ImmD, mục `PHOTO`) | **JPEG** (`.jpg` / `.jpeg`), đúng 1 file | Ảnh chân dung dễ lẫn với ảnh trang hộ chiếu. ImmD chỉ nhận JPEG. File không phải JPEG thì **luồng n8n tự đổi sang JPEG** (chốt 15/12); server cắt về 1200×1600                                            |
| `chu_ky` (cũng nhận `chu_ki`, `chuky`, `chuki`) | Ảnh chữ ký của khách                                  | jpg / png, đúng 1 file                   | Không phải giấy tờ, không tải lên mục nào; server chỉnh về PNG 500×300 đưa vào `signature`                                                                                                                |
| `cv_<tên>`                                      | Hộ chiếu **người đi cùng** (mỗi người 1 file)         | jpg / png / pdf                          | AI không biết hộ chiếu nào là của khách chính. Hộ chiếu không có tiền tố = khách chính (chỉ được 1)                                                                                                       |
| `lich_trinh`                                    | Lịch trình nhân viên cung cấp (không bắt buộc) | pdf | Không có file thì server tự sinh; có file thì dùng file đã cung cấp |
| `ve`                                            | Vé / giữ chỗ máy bay | pdf / ảnh | Chấp nhận file do nhân viên cung cấp; thiếu thì hệ thống dùng dữ liệu chuyến bay để dựng file xem trước. File dựng từ dữ liệu không thay thế vé / giữ chỗ do hãng bay hoặc đại lý phát hành |
| `dat_phong`                                     | Xác nhận đặt phòng | pdf / ảnh | Chấp nhận file do nhân viên cung cấp; thiếu thì hệ thống dùng dữ liệu khách sạn để dựng file xem trước. File dựng từ dữ liệu không thay thế xác nhận do cơ sở lưu trú hoặc đại lý phát hành |

**B. AI tự phân loại** (đặt tiền tố thì nhanh và chắc hơn, nhưng không bắt buộc)

| Tiền tố gợi ý                                                                                                                                             | Loại (`kind`)                                       | AI đọc gì (mục 5.1)                                                                                                                                | Bắt buộc có?                                       |
| --------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------- |
| `passport`                                                                                                                                                | Hộ chiếu khách chính, trang 2+3                     | họ tên, giới tính, ngày sinh, nơi sinh, số, ngày cấp / hết hạn, nơi cấp                                                                            | **Có**                                             |
| `cccd_truoc`, `cccd_sau` (hoặc `cccd` = 2 mặt trong 1 file)                                                                                               | Căn cước                                            | mặt sau: địa chỉ thường trú → 3 dòng tiếng Anh                                                                                                     | **Có** (cả 2 mặt)                                  |
| `hdld`, `qd_bo_nhiem`, `xn_cong_viec`, `gpkd`, `qd_huu`, `the_huu`, `so_luong_huu`, `the_hs_sv`, `xn_dang_hoc`, `xn_nhan_than`, `so_yeu_ly_lich`, `luong` | Chứng minh công việc                                | nghề, nơi làm, địa chỉ nơi làm, lương                                                                                                              | **Có** ≥ 1 file đúng nhóm khách                    |
| `so_tiet_kiem`, `xn_so_du`                                                                                                                                | Chứng minh tài chính                                | tổng số dư VND                                                                                                                                     | **Có** ≥ 1 file                                    |
| `visa_cu`, `dau_xnc`                                                                                                                                      | Visa cũ, dấu xuất nhập cảnh                         | nước + ngày nhập cảnh (tối đa 3 chuyến trong 36 tháng)                                                                                             | Không                                              |
| `ket_hon`, `khai_sinh`                                                                                                                                    | Đăng ký kết hôn, khai sinh                          | —                                                                                                                                                  | Khi đi cùng vợ/chồng, bố mẹ / anh chị em           |
| `don_nghi`                                                                                                                                                | Đơn xin nghỉ phép (leave request, công ty xác nhận) | ngày nghỉ từ / đến, nơi đi, họ tên, chức vụ, công ty. **Ngày nghỉ = ngày đi / về của chuyến** (thay ngày của form). Tải lên mục `INCOME_DOC_PROOF` | Không (nên có)                                     |
| `khac`                                                                                                                                                    | Cà vẹt, sổ đỏ, giấy khác                            | —                                                                                                                                                  | Không. AI không xếp được loại nào thì cũng vào đây |

**C. Kiểm tra ngay trên trình duyệt khi thả thư mục** (trước khi gửi, không tốn AI):

- Định dạng ImmD nhận: jpg, jpeg, png, pdf, gif, tif; mỗi file ≤ **5MB**. Khác thì báo lỗi theo tên file.
- Có đúng 1 `anh_the` (không phải JPEG thì chỉ ghi chú "n8n sẽ đổi sang JPEG"); có đúng 1 `chu_ky`; không có 2 hộ chiếu khách chính đặt tên `passport`.
- Số file `cv_*` khớp số người đi cùng khai trên form.

**D. Sau khi phân loại**, server đổi tên file theo loại (`passport.jpg`, `cccd_sau.jpg`, `xn_so_du_1.pdf`, `visa_cu_1.jpg`…) rồi mới đẩy lên R2,
để body `/run-hk` và curl đọc được ngay file nào là gì. Thư mục mẫu `resources/hongkong/mock_case/` đổi theo bảng này (ảnh thẻ thành `anh_the.jpg`).

**Luồng người dùng chốt (15/12):** thả thư mục lên web → phân loại file + AI đọc thông tin → đẩy R2 (tên đã chuẩn hoá) →
dựng body `/run-hk` + curl từ thông tin đọc được + form hỏi khách → báo thiếu (giấy tờ theo mục 3, ô trống bắt buộc của form ImmD).
Khác mục 2 ở chỗ **phân loại trước, đẩy R2 sau**.
**AI chạy ở n8n** như luồng TQ (chốt 15/12): workflow phân loại riêng, rồi **mỗi loại giấy một workflow đọc** (giống WF-04 → WF-04B…H của TQ).

## 4. Form hỏi khách trên `/web/hk`

| Trường                                                | Ghi chú                                                                                    |
| ----------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| Số điện thoại                                         | Bắt buộc                                                                                   |
| Email khách                                           | Bắt buộc (mục 1 ý 1)                                                                       |
| Nhóm khách                                            | nhân viên / kinh doanh / hưu trí / học sinh-sinh viên / tự do-nội trợ (dùng cho luật CMCV) |
| Tình trạng hôn nhân                                   | `B` độc thân, `M` đã kết hôn, ly thân, ly hôn, goá, khác (mã chính xác lấy ở HK-A1)        |
| Ngày đến, số ngày                                     | Bắt buộc                                                                                   |
| Số lần đi (`proposedNoVisit`)                         | Mặc định `S` (Single)                                                                      |
| Đi tour                                               | Mặc định không                                                                             |
| Các lần vào HK trước (tối đa 3): ngày + mục đích      | Mặc định 0. AI lấy từ dấu nhập cảnh HK (mục 5.1, "Lịch sử đi vào body")                    |
| Các nước đã đi trong 36 tháng (tối đa 3): ngày + nước | Mặc định 0. AI gợi ý từ `visa_cu` / `dau_xnc`                                              |
| Người đi cùng: quan hệ (mỗi người)                    | Thông tin còn lại đọc từ hộ chiếu `cv_*`                                                   |
| Lịch trình                                            | Trống thì tool tự sinh                                                                     |

## 5. n8n: bộ workflow riêng (không đụng WF01-GENERAL)

| Workflow                 | Việc                                                                                                              |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| WF-HK-00 Web Start       | Webhook `visa-hk-start`, nhận job từ `/web/hk`                                                                    |
| WF-HK-01 Classify + Read | PDF → ảnh (dùng lại `/pdf-to-images`). AI phân loại từng file theo loại ở mục 3, rồi đọc nội dung theo loại (5.1) |
| WF-HK-02 Check           | Chạy luật mục 3. Thiếu thì báo và dừng                                                                            |
| WF-HK-03 Build           | Dựng JSON hồ sơ HK (mục 7), gửi server lưu theo job, báo Telegram (WF-20) và web                                  |

Dùng lại phần hạ tầng: WF-20 Telegram, các node `Progress:`, lưu trữ R2 (WF14). Quy trình sửa n8n theo `docs/n8n-improvement-tracker.md` mục 0
(liệt kê node, export bản mới nhất, script ghi ra `n8n-flow/patched-hk/`, so khác biệt).

### 5.1 Câu lệnh AI (mỗi node chỉ trả JSON đúng khoá, không markdown)

**Hộ chiếu, hộ chiếu người đi cùng (`cv_*`)**: dùng lại node đọc hộ chiếu của luồng TQ.

**CCCD (mặt sau) → địa chỉ**

```
Bạn trích xuất thông tin từ ảnh căn cước Việt Nam. Chỉ trả JSON:
{"id_no":"","residence_vi":"","address_lines_en":["","",""],"place_of_birth_vi":""}
- id_no: số định danh cá nhân 12 số.
- residence_vi: "Nơi cư trú" đúng như ảnh.
- address_lines_en: residence_vi viết IN HOA, KHÔNG DẤU, tách tối đa 3 dòng theo thứ tự nhỏ → lớn
  (vd ["THON A", "XA B", "TINH C"]), mỗi dòng ≤ 35 ký tự.
- Không thấy / không chắc → "".
```

**CMCV (mọi loại)**

```
Bạn trích xuất từ ảnh giấy chứng minh công việc. Chỉ trả JSON:
{"doc_kind":"","full_name":"","occupation_en":"","employer_name_en":"","employer_address_lines_en":["","",""],
 "salaries":[{"month":"","amount_vnd":0}],"issue_date":""}
- doc_kind: một trong hdld / qd_bo_nhiem / xn_cong_viec / gpkd / qd_huu / the_huu / so_luong_huu / the_hs_sv /
  xn_dang_hoc / xn_nhan_than / so_yeu_ly_lich.
- occupation_en: IN HOA, ngắn (vd "COMPANY EMPLOYEE", "BUSINESS - DIRECTOR", "RETIRED", "STUDENT").
- employer_*: IN HOA, không dấu; giấy không có bản tiếng Anh thì tự dịch.
- salaries: mỗi tháng một dòng, amount_vnd là số nguyên. issue_date: DD/MM/YYYY.
- Không thấy → "" hoặc [].
```

**CMTC**

```
Bạn trích xuất từ ảnh sổ tiết kiệm / xác nhận số dư. Chỉ trả JSON:
{"full_name":"","bank":"","balance_vnd":0,"confirm_date":""}
- balance_vnd: TỔNG số dư, số nguyên VND. confirm_date: DD/MM/YYYY.
```

Vé máy bay, đặt phòng: **không đọc bằng AI** (do hệ thống sinh, chốt 15/12).

**Đơn xin nghỉ phép** (WF-HK-18)

```
Bạn trích xuất từ ảnh đơn xin nghỉ phép (leave request). Chỉ trả JSON:
{"full_name":"","employer_name_en":"","position_en":"","leave_from":"","leave_to":"","destination_en":"","company_confirmed":false}
- leave_from / leave_to: ngày bắt đầu / kết thúc nghỉ, DD/MM/YYYY.
```

Chuẩn hoá: `days` = to − from + 1. Cảnh báo: thiếu ngày, ngày về trước ngày đi, nơi đến không phải Hồng Kông, chưa thấy công ty xác nhận.

**Visa cũ / dấu xuất nhập cảnh** (WF-HK-16)

```
Chỉ trả JSON: {"trips":[{"country_en":"","entry_date":"","exit_date":""}],
 "visas":[{"country_en":"","visa_type":"","valid_from":"","valid_to":""}]}
- trips: MỖI dấu NHẬP CẢNH vào một nước / vùng (không tính dấu xuất cảnh Việt Nam) là 1 chuyến.
- visas: mỗi visa dán trong hộ chiếu (kể cả chưa dùng).
```

Chuẩn hoá: bỏ chuyến không có ngày nhập cảnh; visa không có dấu nhập cảnh cùng nước → cảnh báo "chưa thấy dấu nhập cảnh, không khai".

**Lịch sử đi vào body `/run-hk`** (`hk/case_builder.py` `_history`, 15/12): gom `trips` của mọi file `visa_cu` / `dau_xnc`, bỏ trùng (nước + ngày),
bỏ ngày sau hôm nay và quá **36 tháng** (ghi chú). **Hồng Kông** → `trip.previous_hk` (`purpose` VISIT, form ImmD mục "các lần vào HK");
nước khác → `trip.previous_visits` (mã nước qua `immd_codes.visit_country_code`; nước không có trong danh sách ImmD → ghi chú, nhập tay).
Mỗi mục mới nhất trước, tối đa 3 (thừa → ghi chú). Form web đã khai mục nào thì dùng form cho mục đó.
File visa / dấu được gán `visit_index` = dòng chuyến nó chứng minh (mục `VISIT_DOC_PROOF_n`); không khớp chuyến nào thì chuyển sang `khac` (mục Other).
`form_builder` điền `entryDay/Month/Year1..3` + `purpose1..3` và `visitDay/Month/Year1..3` + `visitCountries1..3` từ đây.

### 5.2 Đã làm ở HK-F3 (15/12): job phân loại + bộ workflow n8n HK

**Luồng:** `/web/hk` "Gửi phân loại" → `POST /web/hk/jobs` (server kiểm lại tên, đuôi, cỡ ≤ 20MB, đúng 1 `photo` + 1 `signature`)
→ tải từng file lên R2 của nhà `hk_jobs/<job_id>/<tên gốc>` → `/start` gọi webhook n8n `visa-hk-start` → trang hỏi trạng thái 3 giây/lần.
Thực tế file lên R2 **trước** khi phân loại (n8n trên Railway cần lấy file); đổi tên theo loại làm ở HK-F4.

**Server** (`hk/jobs.py`, bảng `hk_jobs`, `database/crud/hk_job.py`): `/hk/jobs/{id}/ai-input` trả mỗi file `needs` =
`classify` (không tiền tố) / `read` (loại cần đọc) / `photo` (ảnh thẻ không phải JPEG, kèm bản gốc base64) / `none`,
và `pages`: PDF → 4 trang đầu, ảnh → 1 trang, đều JPEG ≤ 1280px base64 (n8n không phải tự đổi PDF). Phân loại dùng 2 trang đầu.
n8n báo `progress` (`n8n_started`, `classified`, `error` → job `error`) và `result` → job `done`.

**n8n** (`python scripts/hk_build_n8n.py` → `n8n-flow/patched-hk/`, thư mục bị gitignore như cả `n8n-flow/`: máy nào import thì chạy script ở máy đó; chỉ workflow mới, không sửa workflow TQ):

| Workflow (id)                                                                                                                   | Việc                                                                                                                                                                                                                                                                    |
| ------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| WF-HK-00 Web Start (`HkWf00WebStart00`)                                                                                         | Webhook `visa-hk-start`, kiểm `X-Api-Key`, trả OK, gọi WF-HK-01                                                                                                                                                                                                         |
| WF-HK-01 Classify (`HkWf01Classify00`)                                                                                          | ai-input → file chưa đặt tên: AI phân loại (`gpt-6-luna`, 5 file/lượt) → gán loại (tiền tố > AI; AI < 50% → `khac` + ghi chú; >1 hộ chiếu chính → lỗi "đặt tên cv\_") → Switch 9 nhóm → workflow đọc → Merge → `result`. Lỗi bất kỳ → `progress` error + Telegram WF-20 |
| WF-HK-10 Passport · 11 CCCD · 12 CMCV · 13 CMTC · 16 Old Visa · 18 Leave (đơn xin nghỉ; không có 14 / 15: vé + phòng không đọc) | Mỗi loại giấy 1 workflow: câu lệnh mục 5.1 (hộ chiếu: thêm họ tên, giới tính, ngày sinh, nơi sinh, số, ngày cấp/hết hạn, nơi cấp) + chuẩn hoá (IN HOA không dấu, ngày DD/MM/YYYY, số tiền nguyên, CMCV tính lương trung bình)                                           |
| WF-HK-17 Photo JPEG                                                                                                             | Ảnh thẻ không JPEG → Edit Image → JPEG → `/r2/images` (`hk_jobs/<job>/anh_the.jpg`)                                                                                                                                                                                     |

Code các node Code = `hk/n8n_src/hk_lib.js` + `hk/n8n_src/nodes/*.js`; sửa ở đó rồi chạy lại script (test `tests/test_hk_n8n.py` báo nếu file sinh sẵn cũ).

**Triển khai (người dùng):**

1. Import vào n8n theo thứ tự: WF-HK-10, 11, 12, 13, 16, 17, 18 → WF-HK-01 → WF-HK-00 (node Call trỏ theo id ở bảng trên; nếu n8n đổi id khi import thì chọn lại workflow trong node Call).
   Kiểm tra credential OpenAI ở các node "Read Document" / "Classify Document" (lấy theo WF-04: `OpenAI account`). Publish WF-HK-00.
2. `.env` cả 3 instance: `N8N_HK_START_WEBHOOK_URL=https://n8n-production-d4d9.up.railway.app/webhook/visa-hk-start`; `git pull`, khởi động lại (bảng `hk_jobs` tự tạo).
3. Thử: `/web/hk` → thả thư mục mẫu → điền form → "Gửi phân loại" → xem thẻ "Kết quả phân loại + đọc".

### 5.3 Đã làm ở HK-F4 (15/12): body /run-hk từ job

**Chính sách sinh file thông tin:** không giới hạn số lượng file hoặc số lần sinh. Có thể tạo các file thông tin phục vụ nhân viên và hồ sơ như lịch trình, tóm tắt chuyến đi, thư giải trình, checklist; lưu để xem/tải xuống theo hồ sơ. Giới hạn dung lượng và số file ở mục ImmD chỉ áp dụng cho file tải lên ImmD, không áp dụng cho việc sinh/lưu file thông tin nội bộ. File thông tin không được trình bày như chứng từ do bên thứ ba phát hành; vé, đặt phòng và giấy tờ chứng minh phải dựa trên chứng từ thật.


- `hk/travel.py`: nguồn vé + phòng. `SOURCE` tạm = file gốc người dùng đưa (chốt 15/12): `resources/hongkong/he_thong/ve.pdf`
  và `dat_phong.pdf` (2 file .docx gốc đã xoá khỏi repo 16/12), chuyến cố định VN592 HAN 10:25 → HKG 13:30,
  VN593 HKG 14:30 → HAN 15:35, khách sạn HARBOUR GRAND KOWLOON, 20 TAK FUNG STREET, WHAMPOA GARDEN, HUNG HOM, KOWLOON.
  Ngày bay = ngày đến / ngày đến + số ngày − 1. **Hai file này mang tên + ngày của khách khác: chỉ dùng để thử, không Submit.**
  Khi có hệ thống sinh vé / phòng thật: thay `SOURCE` + `file_bytes()` (giữ nguyên `trip_fields()` trả về).
- `hk/case_builder.py` `build(job)`: form hỏi khách (email, điện thoại, hôn nhân, nhóm, ngày, người đi cùng chọn file `cv_*`)
  - n8n đọc (hộ chiếu chính → `applicant`; CCCD mặt sau / 2 mặt → địa chỉ; CMCV → nghề, nơi làm, lương cao nhất; CMTC → tổng số dư;
    visa cũ → `previous_visits` nếu form không khai, `visit_index` theo nước) + `travel.trip_fields()`. Thư mục không có `ve` / `dat_phong`
    thì thêm `ve_he_thong.pdf` / `dat_phong_he_thong.pdf` và chép lên R2. `missing` = ô bắt buộc trống (theo tên dễ đọc) + lỗi kiểm tra của `RunHkRequest`.
- Lịch trình: `/run-hk` tự sinh từ `init_5N4D` (HK-B2) theo ngày + chuyến bay + khách sạn ở trên.
- Web: ô "Ngày đến HK" điền sẵn hôm nay + 75 ngày (2–3 tháng); thư mục thiếu vé / phòng chỉ là thông báo "Hệ thống tự thêm".
  Job xong → nút "Dựng body /run-hk + xem trước": hiện thiếu gì, tải body JSON, đổ body vào khối "Xem trước hồ sơ" và tự bấm Xem trước
  (dry run; khối này đã có lệnh curl chạy thật).

## 6. API ImmD (phân tích từ HAR ngày 15/12/2026)

### 6.1 Khoá và token

**Không có API key, không có cookie, không có Bearer token.** Mọi request API mang header:

```
ticketId: 838-<uuid>
Content-Type: application/json
Accept-Language: en-US,en;q=0.9
```

| Thứ                     | Ai sinh / lấy ở đâu                                     | Sống bao lâu                                                  | Server giữ ở đâu                                         |
| ----------------------- | ------------------------------------------------------- | ------------------------------------------------------------- | -------------------------------------------------------- |
| `ticketId`              | `getTicketGet` trả 307, `ticketId` nằm trong `Location` | Gọi `renewTicket` khoảng 8 phút/lần; xong thì `releaseTicket` | Bộ nhớ, theo phiên                                       |
| `captchaId`             | HTML captcha (`t=…`)                                    | Tới khi gõ xong                                               | Bộ nhớ                                                   |
| Mã captcha              | **Nhân viên gõ** trên `/web/hk`                         | 1 lần mỗi phiên                                               | Không lưu                                                |
| `trn`                   | `getSecureTrn`: 16 ký tự đầu của `result`               | Theo hồ sơ                                                    | DB                                                       |
| `webAccessToken`        | Phần còn lại của `getSecureTrn`                         | —                                                             | **Không dùng** (chỉ cho iAM Smart và ký bằng điện thoại) |
| `altTrn`                | `getTrnNew`                                             | Theo phiên                                                    | Bộ nhớ                                                   |
| `ern`, `applicantForm1` | Response `signingFormA`                                 |                                                               | DB (`ern`)                                               |
| **`refNo`**             | Response `saveCase`                                     | **14 ngày** (`tmSaveExpired`)                                 | **DB**                                                   |
| `X-Api-Key`             | Của mình (đã có)                                        |                                                               | `.env`, dùng để gọi `/run-hk`                            |

Không có secret nào của ImmD cần đặt trong `.env`.

### 6.2 Thứ tự gọi

Gốc: `W = https://webapp.es2.immd.gov.hk`, `A = W/applies2-services/eservice2/`, `C = W/common-services/captcha_4_0_beta_3_5/`.

| #   | Request                                                                                                                                    | Ghi chú                                                                                                                                                                                         |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | `GET https://eservices.es2.immd.gov.hk/surgecontrolgate/ticket/getTicketGet?svcId=838&applicationId=838&language=en&country=US&appType=VT` | `Referer: https://www.gov.hk/`. Không tự theo redirect; đọc `ticketId` từ `Location`. Có thể bị xếp hàng khi đông (chưa gặp)                                                                    |
| 2   | `POST A/surgeGate//renewTicket {"ticketId":…}`                                                                                             | Gọi khoảng 8 phút/lần trong cả phiên (có 2 dấu `/` như HAR)                                                                                                                                     |
| 3   | `GET C/botdetectcaptcha?get=html&c=enCaptcha`                                                                                              | Lấy `captchaId` từ `t=…` trong HTML                                                                                                                                                             |
| 4   | `GET C/botdetectcaptcha?get=image&c=enCaptcha&t=<captchaId>`                                                                               | Ảnh JPEG, không cần header. Đưa lên web                                                                                                                                                         |
| 5   | `POST C/captchaValidate {"captchaCode":"ABCD","captchaId":…}`                                                                              | Nhận `{"success":true}`. Sai thì lấy ảnh mới (`&d=<ms>`)                                                                                                                                        |
| 6   | `GET A/common/getSecureTrn?appId=838`                                                                                                      | `result[:16]` = `trn`                                                                                                                                                                           |
| 7   | `GET A/common/getTrnNew?appId=838`                                                                                                         | `result` = `altTrn`                                                                                                                                                                             |
| 8   | `POST A/common/uploadGetThumbTrn?trn=<trn>&dependent_trn=<altTrn>` (mỗi file một lần)                                                      | Body và response ở 6.3                                                                                                                                                                          |
| 8b  | `POST A/common/deleteFileWithTrn?principle_trn=<trn>&type=&dependent_trn=<altTrn>`                                                         | Body = `fullFilename` (chuỗi thô). Dùng khi cần xoá                                                                                                                                             |
| 9   | `POST A/pnv/visit/drawFormA?lang=`                                                                                                         | Toàn bộ hồ sơ (6.4). Response `{"status":0}`                                                                                                                                                    |
| 10  | `POST A/pnv/visit/signingFormA`                                                                                                            | Như bước 9, thêm `form1003A.signature` = PNG 500×300 base64 (không có tiền tố `data:`). Response = hồ sơ, thêm `ern`, `applicationInfo.applicantForm1`                                          |
| 11  | `POST A/pnv/visit/saveCase?lang=en-US`                                                                                                     | Body = response bước 10, đặt `applicationInfo.readyToSave=true`, `newReference=true`. Response có **`refNo`**, `saveExpiredOn` (YYYYMMDD), `applicationInfo.tmSaveExpired`, `notificationEmail` |
| 12  | `POST A/surgeGate//releaseTicket {"ticketId":…}`                                                                                           | Trả chỗ ở cổng (đường dẫn lấy từ `main.js`, HAR chưa có)                                                                                                                                        |

Bỏ qua:

- `get=p` (`{sp, hs}`) là bài toán băm chạy ở trình duyệt của BotDetect. Kết quả không gửi lên server.
- `waitFileWithTrn` và `clearCompositeSignFiles` thuộc phần ký bằng điện thoại.
- `getAnnouncements` và các file i18n.

Ngoài ra, `main.js` có `getSecureTrnEx` (POST captcha kèm theo) và `validateOnlineToken`: luồng web hiện tại không dùng.

### 6.3 Upload file

```json
{
  "files": [
    {
      "base64value": "<base64, không tiền tố>",
      "filename": "APP1#<tên>",
      "filemime": { "ext": "pdf", "mime": "application/pdf" },
      "filesize": 12345,
      "fileType": "INCOME_DOC_PROOF",
      "id": 3,
      "maxFiles": 5,
      "ern": "",
      "rawFilename": "<tên>"
    }
  ]
}
```

Response: `{"result":["<fileType>#<ms>APP1#<tên>","<thumbnail JPEG base64>"]}`. Đưa vào `form1003A.suppDocList`:

```json
{
  "fullFilename": "<result[0]>",
  "filename": "<tên>",
  "thumb": "<result[1]>",
  "filesize": 12345,
  "docType": "<fileType>"
}
```

`id` trong HAR khác nhau theo ô trên giao diện (3 = hộ chiếu, 11 = khác…). Khi code, bám đúng giá trị từng ô theo HAR.
`maxFiles` = 5, riêng `VISIT_DOC_PROOF_n` = 8.

### 6.4 Body `drawFormA` / `signingFormA`

Khung gốc:

```json
{"appType":"2VT4","appVer":"2511","partyRole":"10","trn":"<trn>","lang":"en-US",
 "form1003A":{…khoảng 200 khoá…},"form1003B":null,
 "applicationInfo":{"flowType":"2VT4","altTrn":"<altTrn>","trn":"<trn>","submissionEmail":"<email khách>",
   "option4":"NN","saveVer":2, …các khoá còn lại để rỗng / false như HAR…},
 "depDobDay":"","depDobMonth":"","depDobYear":"","depPob":"","depDeclaredCnt":0,"companyKey":"","engGivenName":"","applicationCount":0}
```

Khi code, mẫu đủ khoá lấy từ HAR (mọi giá trị để rỗng) lưu thành `hk/templates/form1003A_blank.json`. **Không chép dữ liệu khách.**
`appVer` để trong cấu hình (`HK_IMMD_APP_VER`, mặc định `2511`). ImmD đổi phiên bản thì báo lỗi rõ.

### 6.5 Mã danh sách (đã trích ở HK-A1: `hk/codes/immd_codes.json`)

Sinh lại bằng `python scripts/hk_extract_codes.py`. Script đọc `resources/hongkong/hk_session_captcha.har` (lấy `main.*.js`, chunk form visitor, i18n)
và `hk_step1_form.har` (lấy `drawFormA`). Hai file HAR bị gitignore. Tra mã bằng `hk/immd_codes.py`.

| Ô                                          | Danh sách (component Angular)                             | Ghi chú                                                                                           |
| ------------------------------------------ | --------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| `nationality`                              | `nationality` (199 mục, `nat-domicile-drop-down`)         | Hiển thị tên nước: `VNM` = VIETNAM                                                                |
| `visitCountries1..3`                       | `visit_countries` (203 mục, `nat-entry-drop-down`)        | **`TWP` = "- Mainland" (Trung Quốc đại lục)**, `TWN` = Đài Loan, `DHK` = Hồng Kông, `MSP` = Macao |
| `compCountries1..8`                        | `companion_countries` (203 mục, `nat-domicile-drop-down`) | Thêm `CHN` = Mainland (sống ở nước ngoài)                                                         |
| `travelDocType`                            | `travel_doc_types` (26 mục)                               | `P` = Passport                                                                                    |
| `maritalStatus`                            | radio                                                     | `B` độc thân, `M` kết hôn, `S` ly thân, `D` ly hôn, `W` goá, `O` khác                             |
| `proposedNoVisit`                          | radio                                                     | `S` / `D` / `T` / `M`                                                                             |
| `incomeDeposit`                            | radio                                                     | `I` thu nhập / `D` số dư (ô chọn trên giao diện, không có trong body HAR)                         |
| `selectedvalueEntry`, `selectedvalueVisit` | select                                                    | `0`, `1`, `2`, `3` (= "3 or above")                                                               |
| `selectedvalueCompansion`, `selectedvalue` | select                                                    | `0`…`8`                                                                                           |
| `proposedDurationUnit`                     | select                                                    | `Day` / `Month` / `Year`                                                                          |
| Độ dài tối đa                              | `maxlength` (95 ô)                                        | vd `engGivenName` 40, `placeOfBirth` 38, `leisureItineraryInfo` 300, `compansionRelation*` 25     |

Mẫu body rỗng: `hk/templates/form1003A_blank.json` (234 khoá trong `form1003A`). Chỉ giữ hằng số của form
(`appType`, `appVer`, `partyRole`, `lang`, `flowType`, `option4`, `saveVer`, `addrFmt`, `langInd`); mọi giá trị khác đã xoá.
ImmD đổi giao diện (đổi tên `main.*.js` hoặc `appVer`) thì bắt HAR mới và chạy lại script.

### 6.6 Chưa kiểm chứng (thử ở HK-A3 / HK-E1)

Đã thử thật từ máy dev ngày 15/12/2026: `getTicketGet` trả 307 + ticket ngay (0,7 giây, không xếp hàng), `renewTicket`, captcha html + ảnh JPEG,
`captchaValidate` sai mã trả `false`, `releaseTicket` nhận. Header giống trình duyệt, không bị chặn. Chưa thử: mã đúng → `trn`, và từ VPS.

- ImmD có kiểm tra `Referer`/`Origin`/`User-Agent` không. Server sẽ gửi giống trình duyệt.
- Server ImmD gắn captcha với `ticketId` hay với gì khác (ở trình duyệt, request sau captcha không mang theo mã).
- Cổng `surgecontrolgate` khi đông có trả hàng chờ không, trả dạng gì.
- Gọi từ IP của VPS (`160.250.5.191`) có bị chặn không.

### 6.7 Mở lại đơn đã lưu (chưa Submit) — phân tích 15/12 từ JS trong HAR

- `saveCase` (bước cuối của `/run-hk`) = nút **Save and Exit** trên ImmD. `refNo` trả về = **Temporary Application
  Reference Number**. Đơn giữ **14 ngày** (`saveExpiredOn`; trang ImmD ghi thêm "Please complete your application within 7 days").
  ImmD gửi email có mã cho khách. Server lưu `ref_no`, `dob`, `save_expired_at` vào `hk_applications`.
- **Mở lại tay trên ImmD:** vào trang khai đơn 1003A → trang đầu (cam đoan) tick đồng ý + gõ captcha →
  bấm **"Retrieve Saved Application"** (không bấm Start) → nhập **Temporary Application Reference Number** (`ref_no`)
  - **Applicant's date of birth** → "Saved application data loaded" → Continue → soát từng trang → Submit.
- API phía sau (thấy trong `main.*.js`): `POST applies2-services/eservice2/pnv/visit/retrieveApp`, body `{trn: <ref_no>, dob: <ngày sinh>}`
  (sau khi qua captcha); trả model đơn + `webAccessToken`. **Chưa có HAR thật của bước này**: chưa rõ định dạng `dob`,
  header nào cần, và mã nào dùng cho các bước sau.
- Lưu lại trên ImmD (Save and Exit lần nữa) thì dùng mã của **lần lưu cuối** (ImmD: "provided to you after the last Save and Exit"),
  khả năng là mã mới → `ref_no` trong DB thành cũ: sửa bằng nút **Sửa mã** trên `/web/hk` (HK-C3c), hạn lưu tính lại hôm nay + 14 ngày.
- **Lỗi E-2930 khi Edit đơn mở lại (15/12):** đơn `/run-hk` (0 người đi cùng) mở lại, bấm Edit → "Number of travel companions"
  hiện "-Please Select-" và báo E-2930. Đã so: `form1003A` của `/run-hk` **trùng khoá và kiểu** với lần khai tay trong HAR
  (`selectedvalueCompansion` = `"0"` ở drawFormA/signingFormA, `0` ở saveCase, như HAR). JS ImmD: ô lấy `visitorForm.selectedvalueCompansion`,
  null thì về -1 → E-2930 (`showCompansion('0')`). Nghĩa là dữ liệu ImmD trả khi Retrieve **thiếu giá trị này** khi bằng 0, nghi do phía ImmD.
  Kiểm tra: mở lại đơn khai tay `241104226` (cũng 0 người đi cùng, hạn 29/12); cũng lỗi thì là ImmD, nhân viên chọn lại 0 khi Edit.
  Muốn chắc: HAR bước Retrieve (HK-C4) cho thấy ImmD trả gì.
  **Đã xác nhận bằng HAR Retrieve (15/12):** `retrieveApp` trả `selectedvalueCompansion: -1` (số nguyên) cho đơn 0 người đi cùng
  → lỗi do ImmD lưu / trả -1. Khi Edit tay: chọn lại "0". Khi tool gửi lại: đổi -1 thành `"0"` trước drawFormA.

#### 6.7.1 HAR "Retrieve" (`edit+webapp.es2.immd.gov.hk.har`, 15/12; chỉ tới bước mở đơn, chưa có Edit / Save)

Cùng phiên như khai mới (ticket `getTicketGet` → header `ticketId`, `renewTicket`, captcha `captchaValidate`), rồi:

| #   | Request                                | Body / kết quả                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| --- | -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | `POST A/pnv/common/searchSavedAppInfo` | `{"lang":"","dobDay":"DD","dobMonth":"MM","dobYear":"YYYY","flowType":"2VT","refNo":"<ref_no 9 số>","saveVer":2,` + các ô rỗng / `false` như HAR (`previousArn`, `tdExp*`, `option1..5`, `extraInfo`, `altTrn`, `companyKey`, `needPassword`, `newReference`, `inputInfo`, `readyToSave`, `emailDifferent`, `emailInvalid`, `saveCompleted`, `saveError`, `savedExpDate: null`)`}`. Đúng → `{"status":0,"trn":"<16 số>","flowType":"2VT4","webAccessToken":…}`. **Sai ngày sinh → HTTP 400 `{"errorMessages":[]}`** |
| 2   | `POST A/pnv/visit/retrieveApp`         | `{"depDobDay":"","depDobMonth":"","depDobYear":"","depPob":"","depDeclaredCnt":0,"companyKey":"","engGivenName":"","applicationCount":0,"trn":"<trn bước 1>","dob":"YYYYMMDD"}` → model đơn                                                                                                                                                                                                                                                                                                                         |

Model trả về (top: `partyRole`, `appType` `2VT4`, `dob`, `appVer`, `saveExpiredOn`, `webAccessToken`, `form1003A`, `depAppInfoList`, `applicationInfo`, `trn`):

- `form1003A` 181 khoá: **bỏ các ô trống** so với body drawFormA của tool; `selectedvalue*`, `proposedDuration` là **số nguyên** (tool gửi chuỗi).
- `suppDocList`: đủ file đã tải lên (`docType`, `appNo`, `fullFilename`, `filename`, `thumb`, `filesize`) → gửi lại không cần tải lại file.
- `signature` **rỗng**: muốn lưu lại phải ký lại (tool có `chu_ky` trên R2 của job).
- `applicationInfo`: `trn`, `ern`, `altTrn`, `refNo`, `saveCnt`, `tmLastSave`, `tmSaveExpired`, `notificationEmail`, `appDob`, `caseStatus`…
- Header: chỉ `ticketId` (như các bước khác); `webAccessToken` không thấy gửi lại ở request nào.

**Sửa rồi gọi lại API (dự kiến, chưa có HAR Edit → Save):** phiên mới + captcha → 1 → 2 → sửa ô trong `form1003A` của model
(đổi `selectedvalueCompansion` -1 → `"0"`) → `drawFormA` → `signingFormA` (gửi lại chữ ký) → `saveCase` với `trn` / `applicationInfo` của model.
Chưa biết: `newReference` / `readyToSave` khi lưu lại, mã `refNo` có đổi không, đổi file thì `deleteFileWithTrn` + `uploadGetThumbTrn`
dùng `trn` / `altTrn` nào. **Cần HAR:** Retrieve → Edit (sửa 1 ô) → tới Declaration / ký → **Save and Exit** (không Submit).

#### 6.7.2 Sửa đơn đã lưu qua `/run-hk` (HK-C4, code xong 16/12, chờ thử thật)

**Cách 1 (dùng ngay, không code):** sửa body → `/web/hk` mở phiên mới + gõ captcha → thay `session_id` → chạy lại `dry_run: false`.
ImmD tạo đơn mới, `ref_no` mới, email mới cho khách; tải lại toàn bộ file. Đơn cũ chưa Submit thì bỏ (ImmD xoá sau 14 ngày);
dòng cũ trong lịch sử đánh dấu bỏ, chỉ dùng `ref_no` mới để Retrieve / Submit.

**Cách 2 (HK-C4):** body `/run-hk` thêm `"edit": {"ref_no": "<mã 9 số>"}` (ngày sinh lấy `case.applicant.dob`):

1. Phiên đã qua captcha → `searchSavedAppInfo` (dobDay / dobMonth / dobYear + refNo) → `trn` đơn cũ. Sai ngày sinh → 400: báo rõ.
2. `retrieveApp` (`trn` + `dob` YYYYMMDD) → model đơn: `suppDocList` (file đã tải), `applicationInfo`, `altTrn`, `ern`.
3. Dựng `form1003A` từ `case` (phần đã sửa) bằng `form_builder`, nhưng dùng `trn` / `altTrn` / `ern` của đơn cũ và `suppDocList` cũ
   (không tải lại file; nếu `case.files` đổi thì mới xoá / tải file đó). `selectedvalueCompansion` -1 → `"0"` (E-2930).
4. `drawFormA` → `signingFormA` (ký lại bằng `chu_ky` của job) → `saveCase` → ghi `ref_no` vào **cùng dòng** `hk_applications`.
   Bước 1–2 đã có HAR (6.7.1). Bước 3–4: HAR Edit chưa có (file người dùng đưa 16/12 chỉ có Retrieve), nên dựa vào JS trang ImmD
   (`doSaveDialog*`): đơn có `applicationInfo.refNo` thì trang đi nhánh **"existing reference"**: `setRetrievedReference(refNo)`,
   `newReference=false`, `readyToSave=true`, rồi `saveCase`; kết quả `saveCnt` tăng. Server làm giống vậy.

**Đã code (16/12):**

- `hk/immd_client.py`: `search_saved_app(ref_no, dob)` (400 → "sai ref_no / ngày sinh, hoặc đã nộp / hết hạn"), `retrieve_app(trn, dob YYYYMMDD)`.
- `hk/models.py`: `RunHkRequest.edit = {ref_no, reupload[]}`.
- `hk/run.py` `_run_edit`: form dựng lại từ `case`; giữ `trn`, `altTrn`, `ern`, `applicationInfo` của đơn cũ (thêm
  `submissionEmail`, `appDob`); `selectedvalueCompansion` theo case (sửa luôn lỗi -1 / E-2930). File: cùng mục + cùng tên → giữ
  mục cũ trong `suppDocList`; khác → tải mới vào `trn` / `altTrn` cũ; **file gộp vé + phòng + lịch trình luôn tải lại**;
  `reupload` ép tải lại; file cũ không còn dùng thì `deleteFileWithTrn` **sau khi** saveCase xong (lỗi xoá chỉ báo cảnh báo).
  Lỗi trước saveCase → đơn trên ImmD giữ nguyên bản cũ. `ref_no` đổi (nếu ImmD đổi) → cảnh báo.
- Dry run + `edit` + `session_id`: chỉ đọc (searchSavedAppInfo + retrieveApp), trả `edit.changes` (ô đổi: trước / sau),
  `edit.files` (giữ / tải mới / xoá), `saved_preview`; phiên vẫn `ready`. Không `session_id`: không so, có cảnh báo.
- DB: `hk_application.finish_edit(ref_no cũ, …)` cập nhật dòng mới nhất có `ref_no` đó (không có thì thêm dòng).
- `/web/hk`: ô "Sửa đơn đã lưu, ref_no" ở thẻ Xem trước; thẻ "Sửa đơn …" (bảng ô đổi + file); danh sách hồ sơ có nút **Sửa đơn**
  (`GET /web/hk/applications/{id}/edit-body` nạp body lần chạy cuối + `edit.ref_no`). `curl.txt` phần 4).

**Cách thử (người dùng, dùng đơn mẫu đã lưu, không Submit):**

1. `/web/hk` → Bắt đầu khai → captcha. 2. Danh sách hồ sơ → **Sửa đơn** ở dòng đơn mẫu → sửa 1 ô trong `case` (vd. `job.occupation`).
2. Xem trước (tick "Dùng phiên đang mở") → thẻ "Sửa đơn" phải hiện đúng ô vừa đổi. 4. Bấm "Chép lệnh" → chạy curl trên server.
3. Kết quả `edited: true`, `ref_no` → Retrieve tay trên ImmD bằng `ref_no` + ngày sinh, xem ô đã đổi.
   Lỗi ở drawFormA / signingFormA / saveCase → ghi HAR "Retrieve → Edit 1 ô → Save and Exit" trên ImmD để so body.

## 7. JSON hồ sơ HK (n8n → server)

```json
{
  "job_id": "job-xxxx",
  "house": "HAI",
  "applicant": {
    "surname": "NGUYEN",
    "given_names": "VAN A",
    "sex": "M",
    "dob": "01/02/1990",
    "place_of_birth": "HA NOI",
    "passport_no": "C0000000",
    "passport_issue": "01/01/2024",
    "passport_expiry": "01/01/2034",
    "passport_place": "HA NOI",
    "email": "khach@example.com",
    "phone": "912345678",
    "marital": "B",
    "address_lines": ["SO 1 PHO A", "PHUONG B", "HA NOI"]
  },
  "job": {
    "customer_group": "employee",
    "occupation": "COMPANY EMPLOYEE",
    "employer_name": "ABC COMPANY LIMITED",
    "employer_address_lines": ["NO. 1 STREET A", "WARD B", "HA NOI"],
    "salary_vnd_avg": 24800000,
    "deposit_vnd": 200000000
  },
  "trip": {
    "entry_date": "01/03/2027",
    "days": 5,
    "journeys": "S",
    "tour": false,
    "accommodation": "HARBOUR GRAND KOWLOON",
    "accommodation_address": "20 TAK FUNG STREET, HUNG HOM",
    "flight_arr": "VN592 01/03/2027",
    "flight_dep": "VN593 05/03/2027",
    "itinerary": "",
    "previous_hk": [{ "date": "01/12/2023", "purpose": "VISIT" }],
    "previous_visits": [{ "date": "10/01/2024", "country": "JPN" }],
    "companions": [
      {
        "surname": "TRAN",
        "given_names": "THI B",
        "sex": "F",
        "dob": "01/01/1992",
        "nationality": "VNM",
        "relation": "FRIEND"
      }
    ]
  },
  "files": [
    { "r2_key": "…/passport.jpg", "kind": "passport", "immd": "TRAVEL_DOC" }
  ],
  "signature": { "r2_key": "…/chu_ky.png" },
  "warnings": []
}
```

Server tính (không để AI tính):

- HK$ = VND ÷ `HKD_VND` (cấu hình, mặc định 3370), làm tròn tới hàng chục.
- `residenceYear` / `residenceMonth` tính từ ngày sinh tới ngày khai. `dtDeclared` = ngày khai, dạng `DD-MM-YYYY`.
- `phone`: bỏ số 0 đầu.
- Lịch trình trống thì sinh theo số ngày, chuyến bay, khách sạn (≤ 300 ký tự cho `leisureItineraryInfo`; bản PDF đầy đủ tải vào `OTHER`).

Cảnh báo (hiện trước khi chạy, không chặn):

- Tên trên giấy tờ khác hộ chiếu.
- Hộ chiếu hết hạn trước ngày đến + 6 tháng.
- Giấy xác nhận cũ hơn 30 ngày.
- Ngày trên vé hoặc đặt phòng không khớp ngày đến và số ngày.

## 8. Ghép vào `form1003A`

| Giao diện                        | Khoá                                                                                                                                                                                                                                                                                                                                                                                                            | Giá trị                                                                                                                                                                                             |
| -------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Name in English                  | **`engGivenName`** = `"SURNAME, GIVEN NAMES"`, `engSurName` = `""`                                                                                                                                                                                                                                                                                                                                              | HAR: cả tên nằm trong `engGivenName`. `alias` để trống                                                                                                                                              |
| Sex                              | `male` / `female` (bool)                                                                                                                                                                                                                                                                                                                                                                                        |                                                                                                                                                                                                     |
| Date of birth                    | `dobDay`, `dobMonth`, `dobYear` (chuỗi 2/2/4 số)                                                                                                                                                                                                                                                                                                                                                                |                                                                                                                                                                                                     |
| Place of birth                   | `placeOfBirth`                                                                                                                                                                                                                                                                                                                                                                                                  |                                                                                                                                                                                                     |
| E-mail                           | `email`, `reEmail`, `applicationInfo.submissionEmail`                                                                                                                                                                                                                                                                                                                                                           | email khách                                                                                                                                                                                         |
| Marital                          | `maritalStatus` (`B`…)                                                                                                                                                                                                                                                                                                                                                                                          |                                                                                                                                                                                                     |
| Nationality                      | `nationality` = `VNM`                                                                                                                                                                                                                                                                                                                                                                                           |                                                                                                                                                                                                     |
| Travel doc                       | `travelDocType` = `P`, `travelDocNo`, `travelDocIssuePlace`, `travelDocIssueDay/Month/Year`, `travelDocExpDay/Month/Year`, `tdIncluded` = `N`                                                                                                                                                                                                                                                                   |                                                                                                                                                                                                     |
| Present address                  | `presentAddress` {`addrFmt` `O`, `langInd` `E`, `addrLine1..3`, `addrDisplay` = 3 dòng nối liền}                                                                                                                                                                                                                                                                                                                |                                                                                                                                                                                                     |
| Phone                            | `contactNoCtryCd` = `84`, `contactNo`                                                                                                                                                                                                                                                                                                                                                                           |                                                                                                                                                                                                     |
| Domicile                         | `currentDomicile` = `VIET NAM`, `prCountry` = `VIET NAM`, `residenceYear`, `residenceMonth`                                                                                                                                                                                                                                                                                                                     |                                                                                                                                                                                                     |
| Occupation                       | `occupation`                                                                                                                                                                                                                                                                                                                                                                                                    |                                                                                                                                                                                                     |
| Income / deposit (HK$)           | `monthSalary`, `deposit`; ô "Not applicable": `applicableIncome`, `depositIncome`                                                                                                                                                                                                                                                                                                                               |                                                                                                                                                                                                     |
| Employer                         | `employerName`, `employerAddress` {`addrFmt` `O`, 3 dòng}                                                                                                                                                                                                                                                                                                                                                       |                                                                                                                                                                                                     |
| Vào HK trước                     | `selectedvalueEntry` (số lần), `entryDay/Month/Year1..3`                                                                                                                                                                                                                                                                                                                                                        |                                                                                                                                                                                                     |
| Ở HK làm việc/học trong 24 tháng | `acquiredLand` = `N`                                                                                                                                                                                                                                                                                                                                                                                            |                                                                                                                                                                                                     |
| Nước đã đi                       | `selectedvalueVisit`, `visitDay/Month/Year1..3`, `visitCountries1..3`, `visitNatOther1..3`                                                                                                                                                                                                                                                                                                                      | file `VISIT_DOC_PROOF_n`                                                                                                                                                                            |
| Ngày đến, thời gian ở            | `proposedEntryDay/Month/Year`, `proposedDuration` (vd `"05"`), `proposedDurationUnit` = `Day`                                                                                                                                                                                                                                                                                                                   |                                                                                                                                                                                                     |
| Mục đích                         | `travelPurpose` = `V`, `visitForLeisure` = `Y`, các `visitFor*` khác = `N`, `proposedNoVisit` = `S`                                                                                                                                                                                                                                                                                                             |                                                                                                                                                                                                     |
| Khách sạn                        | `accommodation`; `accommodationAddress` = **Within Hong Kong** {`addrFmt` `S`, `langInd` `E`, `unitDescptr` `""`, `floorDescn` / `unit` null (không điền tầng / phòng), `addrLine1..3` null, `fullAddress` = `addrDisplay` = `engPremisesAddress.fullAddress`, `adiAddress` = nguyên 1 kết quả `GET common-services/cdsapi2/rest/api/addresslookup/<địa chỉ>` (không ticket, không cookie), phải có `refCSUid`} | `hk/address.py`: chọn kết quả có `buildingName` = tên khách sạn và đường (+ số nhà) nằm trong địa chỉ; tra theo địa chỉ rồi theo tên. Không thấy / API lỗi → `O` {`addrLine1` = địa chỉ} + cảnh báo |
| Chuyến bay                       | `flightInfoArr`, `flightInfoDep` (chuỗi tự do; HAR chỉ ghi ngày)                                                                                                                                                                                                                                                                                                                                                |                                                                                                                                                                                                     |
| Leisure                          | `anyJoinedTour` = `N`, `leisureItineraryInfo`, `invitedCompany` = `N`                                                                                                                                                                                                                                                                                                                                           |                                                                                                                                                                                                     |
| Người đi cùng                    | `selectedvalueCompansion`, `compEngSurName1..8`, `compMale/compFemale1..8`, `compdobDay/Month/Year1..8`, `compCountries1..8`, `compansionRelation1..8`                                                                                                                                                                                                                                                          |                                                                                                                                                                                                     |
| Sponsor                          | `haveSponsor` = `N`, `noInfoReason` = `I pay for my own trip.`                                                                                                                                                                                                                                                                                                                                                  |                                                                                                                                                                                                     |
| Supplementary                    | `selectedvalue` = `0`, `selectedvaluePerson` = `-1`                                                                                                                                                                                                                                                                                                                                                             |                                                                                                                                                                                                     |
| Files                            | `suppDocList` (mục 6.3)                                                                                                                                                                                                                                                                                                                                                                                         |                                                                                                                                                                                                     |
| Declaration                      | `declaredby` = `A`, `nameChanged` / `blockedHKEntry` / `refusedHKVisa` = `N`, `dtDeclared`                                                                                                                                                                                                                                                                                                                      |                                                                                                                                                                                                     |
| Chữ ký                           | `signature` (chỉ ở `signingFormA` và `saveCase`)                                                                                                                                                                                                                                                                                                                                                                |                                                                                                                                                                                                     |

## 9. Server: `/run-hk`, phiên ImmD, DB, web

### 9.1 Code tách riêng: gói `hk/`

```
hk/
  codes/immd_codes.json        mã nước, quốc tịch, hôn nhân… (HK-A1)
  immd_client.py               gọi API ImmD (HK-A2)
  session.py                   giữ phiên: ticket, captcha, renew nền, release (HK-C2)
  models.py                    JSON hồ sơ + body /run-hk (pydantic) (HK-B1)
  form_builder.py              JSON hồ sơ → form1003A + tính toán + cảnh báo + lịch trình ngắn (HK-B1)
  images.py                    ảnh thẻ → JPG 1200×1600, chữ ký → PNG 500×300 (HK-B3)
  templates/form1003A_blank.json
  preview.py                   form1003A → bảng đọc được (mục 9.4): nhãn tiếng Việt, nhãn ImmD, giá trị đã đổi mã ra chữ
  itinerary.py                 lịch trình theo ngày → PDF (templates/itinerary.docx) + bản ≤ 300 ký tự (HK-B2)
  templates/itinerary.docx     mẫu docxtpl, tạo từ resources/hongkong/init_5N4D.docx bằng scripts/hk_make_itinerary_template.py
  run.py                       các bước /run-hk (HK-C2)
scripts/hk_extract_codes.py, scripts/hk_probe.py, scripts/hk_make_itinerary_template.py, scripts/hk_make_mock_case.py
database/crud/hk_application.py   bảng hk_applications (HK-C1)
```

Không import gì từ `flows/`, `visa_types/`, `api/` của TQ. Được dùng chung phần hạ tầng: `utils/access_guard`, R2, `run_progress`, kết nối DB, retry.

### 9.2 Endpoint

| Endpoint                                                                 | Việc                                                                                                                                                                                                                                               |
| ------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /web/hk`                                                            | Trang HK (public như `/web`; khoá người dùng lấy từ `localStorage` `visa_web_key`)                                                                                                                                                                 |
| `GET /web/hk/sessions`                                                   | Tên người dùng + các phiên đang mở của họ (ADMIN thấy tất cả)                                                                                                                                                                                      |
| `POST /web/hk/session/start`                                             | Server lấy ticket + captcha, trả `session_id` và ảnh captcha (data URL)                                                                                                                                                                            |
| `POST /web/hk/session/{id}/captcha/refresh`                              | Ảnh captcha mới (cùng `captchaId`, thêm `&d=`)                                                                                                                                                                                                     |
| `POST /web/hk/session/{id}/captcha`                                      | Body `{code}`. Đúng → `state=ready` + `trn`. Sai → `ok:false` + ảnh mới; sai 5 lần thì đóng phiên                                                                                                                                                  |
| `GET /web/hk/session/{id}`                                               | Trạng thái phiên                                                                                                                                                                                                                                   |
| `POST /web/hk/session/{id}/close`                                        | Đóng phiên, `releaseTicket`                                                                                                                                                                                                                        |
| `POST /run-hk`                                                           | Khoá chung `X-Api-Key` (như `/run`). Body ở mục 9.5. `dry_run` (mặc định `true`): kiểm tra + dựng body, **không gửi ImmD**. `dry_run:false` + `session_id` đã qua captcha: upload → drawFormA → signingFormA → saveCase → `ref_no`, rồi đóng phiên |
| `POST /web/hk/preview`                                                   | Khoá người dùng `/web`. Cùng body `/run-hk`, luôn dry run; `session_id` (nếu có) phải là phiên của người đó. Trả thêm `preview` cho bảng xem trước                                                                                                 |
| `GET /web/hk/itinerary/{số hộ chiếu}`                                    | PDF lịch trình của lần xem trước / chạy gần nhất (`resources/hongkong/output/`)                                                                                                                                                                    |
| `GET /web/hk/immd`                                                       | Link "Mở trang ImmD": 302 tới cổng ticket (`TICKET_URL`), `no-store`: mỗi lần mở là **ticketId mới** (cổng nhận link mở thẳng, không cần Referer gov.hk, thử 16/12). Dùng để Retrieve tay bằng ref_no + ngày sinh                                  |
| `GET /web/hk/applications`                                               | Danh sách hồ sơ HK đã lưu (HK-C3c). `POST /web/hk/applications/{id}` sửa `ref_no` / hạn / trạng thái                                                                                                                                               |
| `POST /web/hk/jobs` · `GET /web/hk/jobs`                                 | Tạo job phân loại (danh sách file + loại theo tên + form hỏi khách) · job gần đây (HK-F3, mục 5.2)                                                                                                                                                 |
| `POST /web/hk/jobs/{id}/files` · `/start` · `GET /web/hk/jobs/{id}`      | Tải 1 file lên R2 `hk_jobs/<job>/` · gửi n8n (`N8N_HK_START_WEBHOOK_URL`) · trạng thái + kết quả                                                                                                                                                   |
| `POST /web/hk/jobs/{id}/case`                                            | Job đã đọc xong → `{body, missing, notes}`: body `/run-hk` dry run (`r2_folder` = thư mục job), chép vé / phòng của hệ thống lên R2 (HK-F4, mục 5.3)                                                                                               |
| `GET /hk/jobs/{id}/ai-input` · `POST /hk/jobs/{id}/progress` · `/result` | Cho n8n (khoá chung): trang ảnh JPEG base64 · tiến độ · kết quả đọc                                                                                                                                                                                |

Phiên giữ trong bộ nhớ của instance (`hk/session.py`, `store`): mỗi người tối đa 3 phiên; luồng nền `hk-session-keeper`
mỗi phút một lần gia hạn ticket đã quá 7 phút và đóng phiên bỏ không 30 phút. Khởi động lại server là mất phiên (nhân viên mở lại).
Route nằm ở `hk/web_routes.py`, `server.py` chỉ `include_router`.

### 9.5 Body `/run-hk`, hồ sơ mẫu, curl

```json
{"session_id": "", "dry_run": true,
 "r2_folder": "hk_mock/NGUYEN_VAN_A",          // hoặc "local_folder": "resources/hongkong/mock_case" (chỉ trong resources/hongkong/)
 "case": { …JSON hồ sơ mục 7…,
   "files": [{"name": "passport.jpg", "kind": "passport"}, {"name": "visa_nhat.jpg", "kind": "visa_cu", "visit_index": 1}, …],
   "signature": {"name": "chu_ky.png"} }}
```

- Server tải từng file `r2_folder/<name>` trong bucket của instance (nhà), hoặc đọc từ `local_folder`.
- `kind` → mục ImmD do **server** quyết định (`hk/run.py` `file_type_of`), không tin n8n.
- `id` của từng ô tải lên lấy từ HAR: hộ chiếu 3, vé 4, khác 11, thu nhập / số dư / chuyến đi 13, ảnh 1.
- Thiếu hộ chiếu / ảnh / vé / đặt phòng / CMCV / CMTC, file > 5MB, quá số file mỗi mục → 400 kèm danh sách `errors`.
- File thông tin: cho phép sinh không giới hạn số lượng và số lần; lưu bản nội bộ để nhân viên xem / tải xuống. Các giới hạn kích thước, số file bên dưới chỉ áp dụng file nộp ImmD.
- **Lịch trình**: nếu `files` chưa có file `kind: "lich_trinh"`, server tạo `lich_trinh.pdf` (`hk/itinerary.py`, Word → PDF),
  tải lên mục OTHER, và chép 1 bản vào `resources/hongkong/output/<số hộ chiếu>/` (gitignore) để nhân viên xem.
  Ngày 1 = bay sang + nhận phòng, ngày cuối = trả phòng + bay về, các ngày giữa lần lượt: City tour, Lantau, Disneyland,
  The Peak, Ocean Park, Stanley, Kowloon, Sai Kung (dài hơn thì lặp lại). `leisureItineraryInfo` = bản tóm tắt ≤ 300 ký tự
  của cùng lịch trình (hoặc `trip.itinerary` nếu nhân viên tự gõ). `flight_arr` / `flight_dep` dạng
  `VN592 01/03/2027 10:25 HAN-HKG 13:30` (tối đa 50 ký tự); có mã sân bay VN thì ghi đúng thành phố (HAN → HANOI), không có thì VIETNAM.
- Kết quả dry run: `warnings`, `uploads` (tên, loại, mục ImmD, cỡ), `itinerary` (`summary`, `days`, `pdf`), `body` (body `drawFormA`, thumbnail và chữ ký rút gọn).
- Kết quả chạy thật: `ref_no`, `save_expired_on`, `trn`, `ern`, `email`, `itinerary`, `db_id` (dòng trong `hk_applications`).
- Lỗi ImmD sau khi đã upload: đóng phiên (tránh file thừa trên TRN cũ), mở phiên mới để chạy lại.

Hồ sơ mẫu (dữ liệu bịa, mọi file in chữ SAMPLE): `python scripts/hk_make_mock_case.py` → `resources/hongkong/mock_case/`
(10 file + `case.json` + `run_hk_local_dry.json` + `run_hk_r2_dry.json` + `curl.txt`). Thêm `--upload-r2 [thư mục]` để đẩy lên R2.
**Chỉ dùng hồ sơ mẫu với dry run**: chạy thật sẽ tạo hồ sơ giả trên hệ thống ImmD.

```
curl -sS -X POST "$HOST/run-hk" -H "X-Api-Key: $KEY" -H "Content-Type: application/json" \
     --data @resources/hongkong/mock_case/run_hk_local_dry.json
```

### 9.3 DB: bảng `hk_applications`

`id`, `job_id`, `house`, `created_by`, `passport_no`, `full_name`, `email`, `dob`, `passport_expiry`, `trn`, `ern`,
`ref_no`, `save_expired_at`, `status` (`draft` / `saved` / `submitted` / `error`), `error`, `payload_json` (đã bỏ base64), `created_at`, `updated_at`.
Tạo bằng `database/schema.sql` khi server khởi động (`CREATE TABLE IF NOT EXISTS`). Ghi ở `hk/run.py` sau mỗi lần chạy thật:
`saved` (có `ref_no`) hoặc `error` (`error` = `bước: lời ImmD`). `payload_json` = `{case, r2_folder, local_folder}` (chỉ tên file).
`house` = `case.house` hoặc `HOUSE` của instance; `created_by` = người mở phiên. Ghi DB lỗi thì vẫn trả `ref_no`, kèm cảnh báo.
**Lưu sớm (15/12, người dùng yêu cầu):** n8n gửi kết quả job (`hk/jobs.py` `save_customer`) là có ngay 1 dòng `status = draft` theo `job_id`: tên, số hộ chiếu, **ngày sinh**, hạn hộ chiếu (hộ chiếu khách chính) + email của form. Lần đọc sau chỉ điền ô còn trống (`save_draft`). Chạy thật `/run-hk` (`finish_run`) cập nhật chính dòng `draft` / `error` chưa có `ref_no` của job đó thành `saved` / `error`; không có thì thêm dòng mới. Trên web dòng `draft` hiện "Chưa lưu ImmD" + ngày sinh (nút Chép); nhân viên tự lưu trên ImmD rồi bấm Sửa mã thì dòng thành `saved`.

### 9.4 Trang `/web/hk`

**Bố cục (16/12, người dùng chọn "Tab + thanh phiên"):** trên cùng là **thanh phiên ImmD** (dính khi cuộn): Bắt đầu khai →
ô captcha mở ngay trong thanh → "● Sẵn sàng · TRN · còn mm:ss · Chép session_id · Đóng phiên"; "Phiên đang mở (n)" thu gọn.
Dưới là 3 tab (link `#moi`, `#chay`, `#da-luu`, giữ phiên + dữ liệu khi chuyển): **① Hồ sơ mới** (thả thư mục, hỏi khách,
kết quả phân loại + đọc) · **② Xem trước & chạy** (body / ref_no sửa đơn, bảng form ImmD, thay đổi, lệnh chạy thật) ·
**③ Hồ sơ đã lưu** (danh sách, nhãn đỏ "n sắp hết hạn" trên tab). "Dựng body" ở ① và "Sửa đơn" ở ③ tự chuyển sang ②.
Kết quả Xem trước ở ② cũng chia tab con: **Tổng quan** (cảnh báo, lịch trình + PDF, file → mục ImmD) · **Thay đổi** (chỉ khi sửa đơn;
mặc định mở tab này) · **1. Người xin … 6. File** (mỗi mục form ImmD một tab, nhãn đỏ = số ô bắt buộc trống) · **Chạy thật** (curl).
Xem trước lại thì giữ tab đang mở.
**Đã có (15/12):** mở phiên (captcha → TRN, `session_id` + nút Chép) và **Xem trước hồ sơ**: chọn file body `/run-hk`
(hoặc dán JSON), tick "Dùng phiên đang mở" → `POST /web/hk/preview` → hiện:
cảnh báo + số ô trống bắt buộc; lịch trình theo ngày + nút mở PDF; bảng file → mục ImmD; 6 bảng theo thứ tự form ImmD
(1 Thông tin người xin, 2 Đi lại trước đây, 3 Chuyến đi này, 4 Du lịch / người đi cùng, 5 Bảo lãnh / cam đoan,
6 File + TRN), mỗi dòng: nhãn tiếng Việt, nhãn trên ImmD, giá trị (mã đổi ra chữ, vd. `VIETNAM (VNM)`, `Single (S)`),
khoá trường ImmD; ô trống bắt buộc tô đỏ. Cuối trang: lệnh curl chạy thật với body đã thêm `session_id` + `dry_run:false` (nút Chép lệnh).
Chạy thật vẫn bằng curl. `resources/hongkong/mock_case/curl.txt` chú thích từng phần lệnh, body và mã lỗi.

**Hồ sơ mới (HK-F2, 15/12):** thẻ đầu trang. Thả / chọn thư mục → bảng file (Loại, Nguồn: Theo tên / Chờ AI / Bỏ qua, Ghi chú)
theo luật mục 3.1 C; form hỏi khách mục 4 (người đi cùng: chọn file `cv_*` + quan hệ; số người tự gợi ý theo số file `cv_*`).
Lỗi tô đỏ; "Dữ liệu sẽ gửi n8n" hiện JSON nháp `{folder, files[{name, bytes, kind, by}], applicant, job, trip}` (khoá như mục 7).
Nút "Gửi phân loại (n8n)" còn tắt, mở ở HK-F3. Luật ở `web/js/hk_file_check.js` (`HkFileCheck.checkFolder` / `checkForm`), giao diện `web/js/hk_new.js`.
Chưa có: lưu nháp form khi tải lại trang.

**Hồ sơ đã lưu trên ImmD (HK-C3c, 15/12):** thẻ trên `/web/hk`, đọc `GET /web/hk/applications?q=` (mới nhất trước, tối đa 300;
tìm theo hộ chiếu / tên / `ref_no` / email / người chạy). Mọi nhân viên thấy hết (để người khác tiếp hồ sơ); chỉ người chạy hoặc admin được sửa.
Mỗi dòng: tên + hộ chiếu + email; `ref_no` và ngày sinh, mỗi cái có nút Chép (đủ để bấm Retrieve trên ImmD);
hạn lưu "Còn N ngày" (≤ 3 ngày tô đỏ cả dòng) lấy từ `save_expired_at` (`saveExpiredOn` của ImmD; nhận `YYYYMMDD`, `YYYY-MM-DD`, `DD/MM/YYYY`),
không có thì ước tính `created_at` + 14 ngày và ghi "(ước tính)"; người chạy, lúc chạy, nhà; trạng thái (Đã lưu / Đã nộp / Lỗi + lời lỗi).
Nút: **Sửa mã** (`ref_no` mới sau Save and Exit trên ImmD) và **Đã nộp** / **Chưa nộp**; ô "Ẩn hồ sơ đã nộp" (mặc định bật).
Sửa: `POST /web/hk/applications/{id}` body `{ref_no?, save_expired_at?, status?}` (`status` ∈ `saved`/`submitted`/`error`);
đổi `ref_no` mà không gửi `save_expired_at` → hạn = hôm nay + 14 ngày. CRUD `update_application`; mỗi lần sửa ghi log `hk_application_updated`.

**Còn lại:**
Gồm thả thư mục, form hỏi khách (mục 4), xem kết quả n8n (đủ/thiếu + cảnh báo), nút **Bắt đầu khai** (ảnh captcha + ô gõ),
tiến độ, kết quả `refNo` + hạn, và danh sách hồ sơ HK.

## 10. Các bước làm (cập nhật Trạng thái khi xong)

| Bước      | Việc                                                                                                                                                                                                                                                                                                    | Phụ thuộc      | Kiểm tra xong khi                                                               | Trạng thái                                                                                                                                                                                          |
| --------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------- | ------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **HK-A1** | Trích mã ImmD từ `main.js` (quốc tịch, nước/vùng, hôn nhân, `travelDocType`, `proposedNoVisit`…) → `hk/codes/immd_codes.json`, kèm `scripts/hk_extract_codes.py`. Tạo `hk/templates/form1003A_blank.json` từ HAR (xoá hết giá trị)                                                                      | —              | JSON có `VNM`, `JPN`, `TWP`=Mainland; mẫu form không còn dữ liệu khách          | **Xong** 15/12 (`tests/test_hk_codes.py` 8/8)                                                                                                                                                       |
| **HK-A2** | `hk/immd_client.py`: ticket (đọc 307), renew/release, captcha html/image/validate, getSecureTrn/getTrnNew, upload, delete, drawFormA, signingFormA, saveCase. Timeout + retry, header giống trình duyệt                                                                                                 | A1             | Test giả lập HTTP (dùng response mẫu đã xoá dữ liệu) chạy qua                   | **Xong** 15/12 (`tests/test_hk_immd_client.py`)                                                                                                                                                     |
| **HK-A3** | `scripts/hk_probe.py`: chạy thật bước 1–7 (ticket → captcha lưu ra file ảnh → gõ mã ở terminal → trn) rồi `releaseTicket`. **Không upload, không lưu hồ sơ**                                                                                                                                            | A2             | Chạy trên máy dev và trên VPS đều lấy được `trn`. Ghi kết quả vào mục 6.6       | **Đang làm**: script xong; máy dev chạy thật tới ảnh captcha + trả ticket OK. Còn: người gõ captcha → `trn`, và chạy trên VPS                                                                       |
| HK-B1     | `hk/models.py` + `hk/form_builder.py`: JSON hồ sơ (mục 7) → `form1003A` (mục 8), các phép tính, cảnh báo                                                                                                                                                                                                | A1             | Test: hồ sơ bịa ra đúng các khoá như HAR                                        | **Xong** 15/12 (`tests/test_hk_run.py`)                                                                                                                                                             |
| HK-B2     | `hk/itinerary.py`: lịch trình từ `init_5N4D.docx` theo số ngày → PDF + bản ≤ 300 ký tự                                                                                                                                                                                                                  | B1             | Test 1, 2, 3, 5, 7, 12 ngày                                                     | **Xong** 15/12 (mẫu `hk/templates/itinerary.docx`; PDF tải lên OTHER)                                                                                                                               |
| HK-B3     | `hk/images.py`: ảnh chữ ký khách → PNG 500×300 nền trắng; ảnh thẻ → JPG 1200×1600                                                                                                                                                                                                                       | —              | Test kích thước                                                                 | **Xong** 15/12                                                                                                                                                                                      |
| HK-C1     | Bảng `hk_applications` (`database/schema.sql`) + CRUD                                                                                                                                                                                                                                                   | —              | Tạo bảng khi server khởi động; test CRUD                                        | **Xong** 15/12 (`database/crud/hk_application.py`, test giả lập DB)                                                                                                                                 |
| HK-C2a    | `hk/session.py` + `hk/web_routes.py`: phiên ImmD (ticket, captcha, gia hạn nền, đóng) + endpoint `/web/hk/session/*`                                                                                                                                                                                    | A2             | Test giả lập (`tests/test_hk_session.py`, `tests/test_hk_web.py`)               | **Xong** 15/12                                                                                                                                                                                      |
| HK-C2b    | `hk/run.py` + `POST /run-hk`: từ phiên `ready` → upload theo `files` → drawFormA → signingFormA → saveCase → `refNo`. Chặn khi thiếu vé/phòng/chữ ký                                                                                                                                                    | C2a, B1–B3, C1 | Test giả lập cả luồng; lỗi ImmD trả rõ bước nào                                 | **Xong** 15/12 (dry run + chạy thật giả lập, ghi `hk_applications`). Chưa chạy thật với ImmD                                                                                                        |
| HK-C3a    | Trang `/web/hk` phần mở phiên: Bắt đầu khai → ảnh captcha → gõ mã → TRN; danh sách phiên; link 🇭🇰 Visa HK trên `/web` (`web/hk.html`, `web/js/hk.js`, `web/css/hk.css`)                                                                                                                                 | C2a            | Test endpoint + `node --check`; người dùng thử tay                              | **Xong** 15/12 (chờ người dùng thử với captcha thật)                                                                                                                                                |
| HK-C3b    | Trang `/web/hk` phần còn lại (mục 9.4): thả thư mục, form hỏi khách, kết quả n8n, chạy `/run-hk`, `refNo`, danh sách hồ sơ HK                                                                                                                                                                           | C2b, D3        | Chạy tay trên máy dev                                                           | **Một phần** 15/12: bảng xem trước (`hk/preview.py`, `POST /web/hk/preview`) + lệnh curl chạy thật; còn thả thư mục, form hỏi khách, nút chạy, danh sách hồ sơ                                      |
| HK-C3c    | `/web/hk`: danh sách hồ sơ đã lưu (`GET /web/hk/applications`, CRUD `list_applications` có sẵn): tên, hộ chiếu, `ref_no`, ngày sinh, hạn lưu (còn N ngày, sắp hết tô đỏ), người chạy, trạng thái, lỗi; nút Chép `ref_no` / ngày sinh; sửa `ref_no` khi lưu lại trên ImmD; đánh dấu Đã nộp (`submitted`) | C1             | Test endpoint + `node --check`; người dùng thử                                  | **Xong** 15/12 (`tests/test_hk_web.py`; chờ người dùng thử trên server có DB)                                                                                                                       |
| HK-C4     | Server tự mở lại đơn: từ phiên đã qua captcha gọi `searchSavedAppInfo` + `retrieveApp` (`ref_no` + ngày sinh) → bảng "đang lưu trên ImmD" như bảng xem trước, để đối chiếu; sau đó sửa + lưu lại                                                                                                        | C2a, C3c       | HAR Retrieve đã có (mục 6.7.1); phần sửa + lưu lại chờ HAR Edit → Save and Exit | **Code xong** 16/12 (`_run_edit`, `edit.ref_no`; 92 test HK). Chờ người dùng thử thật với đơn mẫu (mục 6.7.2 "Cách thử")                                                                            |
| **HK-F1** | Chốt bộ file ban đầu: tiền tố bắt buộc / AI tự phân loại / kiểm tra trên trình duyệt / đổi tên sau phân loại (mục 3.1)                                                                                                                                                                                  | —              | Người dùng duyệt mục 3.1                                                        | **Xong** 15/12 (đã duyệt)                                                                                                                                                                           |
| HK-F2     | `/web/hk` thả thư mục: đọc tên file theo mục 3.1, kiểm tra C (định dạng, ≤ 5MB, 1 `anh_the` JPEG, 1 `chu_ky`, số `cv_*`), bảng "file → loại (tiền tố / chờ AI)" + form hỏi khách (mục 4). Chưa gửi đi đâu                                                                                               | F1             | Test + `node --check`; người dùng thả thư mục mẫu                               | **Xong** 15/12 (`web/js/hk_file_check.js` + `hk_new.js`, `tests/hk_file_check_cases.js` 15/15; chờ người dùng thử)                                                                                  |
| HK-F3     | Phân loại + đọc thông tin bằng AI ở **n8n** (chốt 15/12): WF phân loại + mỗi loại giấy một WF đọc (hộ chiếu, CCCD, CMCV, CMTC, visa cũ; vé + phòng không đọc), câu lệnh mục 5.1; đổi ảnh thẻ sang JPEG. Làm theo quy ước n8n (`docs/n8n-improvement-tracker.md` mục 0)                                  | F2             | Thư mục mẫu ra đúng loại + đúng thông tin                                       | **Code xong** 15/12 (mục 5.2; test giả lập 67 test HK). Bỏ WF đọc vé / phòng 15/12. **Chờ người dùng:** import n8n + `.env` + chạy thử 1 thư mục thật                                               |
| HK-F4     | Dựng body `/run-hk` (`case` mục 7, `r2_folder` = `hk_jobs/<job>`) từ thông tin AI + form hỏi khách + vé / phòng của hệ thống → hiện bảng Xem trước + curl                                                                                                                                               | F3, C3b        | Body dry run qua; bảng xem trước đủ ô                                           | **Code xong** 15/12 (mục 5.3; 77 test HK). Không đổi tên file (tên trong thư mục job đã khác nhau, loại nằm ở `files[].kind`). Vé / phòng: **nguồn tạm** = file gốc. Chờ người dùng chạy thử sau F3 |
| HK-F6     | Đơn xin nghỉ phép (`don_nghi`): AI phân loại + WF-HK-18 đọc ngày nghỉ; body `/run-hk` lấy ngày đi = ngày bắt đầu nghỉ, số ngày = số ngày nghỉ (vé, phòng, lịch trình theo đó); `/web/hk/jobs/{id}/case` trả thêm `curl` dry run                                                                         | F4             | Đơn mẫu 21–25/12 → entry 21/12, 5 ngày                                          | **Code xong** 15/12 (80 test HK). Chờ import WF-HK-18 + WF-HK-01 mới                                                                                                                                |
| HK-F5     | Báo thiếu: luật mục 3 (thiếu giấy, CMTC < 50tr…) + ô bắt buộc trống của form ImmD + cảnh báo mục 7, trên web (và Telegram nếu dùng n8n). Nút "Chạy thật" thay cho curl                                                                                                                                  | F4             | Thiếu CCCD / thiếu vé báo đúng tên giấy                                         | Chưa làm                                                                                                                                                                                            |
| HK-D1     | n8n WF-HK-01: phân loại + đọc (mục 5.1)                                                                                                                                                                                                                                                                 | —              | Chạy với 2 thư mục mẫu                                                          | Chưa làm (gộp vào HK-F3 nếu chọn n8n)                                                                                                                                                               |
| HK-D2     | n8n WF-HK-02: luật đủ/thiếu (mục 3)                                                                                                                                                                                                                                                                     | D1             | Thiếu CCCD / CMTC < 50tr báo đúng                                               | Chưa làm (gộp vào HK-F5)                                                                                                                                                                            |
| HK-D3     | n8n WF-HK-00 + WF-HK-03, server nhận JSON theo job                                                                                                                                                                                                                                                      | D2, C1         | Job từ `/web/hk` ra JSON lưu ở server                                           | Chưa làm (gộp vào HK-F3/F4 nếu chọn n8n)                                                                                                                                                            |
| HK-E1     | Chạy thật 1 hồ sơ từ đầu đến `refNo`, mở trên ImmD để đối chiếu                                                                                                                                                                                                                                         | C3, D3         | Mọi trường trên ImmD đúng; nhân viên Submit được                                | Chưa làm                                                                                                                                                                                            |
| HK-E2     | `docs/hk_dat_ve_phong.md`: hướng dẫn đặt giữ chỗ vé + phòng thật từng bước                                                                                                                                                                                                                              | —              | Người dùng duyệt                                                                | Chưa làm                                                                                                                                                                                            |
| HK-E3     | Cập nhật `HUONGDAN.md` / README (cách dùng `/web/hk`), triển khai lên 3 instance                                                                                                                                                                                                                        | E1             |                                                                                 | Chưa làm                                                                                                                                                                                            |

## 11. Nhật ký

| Ngày       | Việc                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| ---------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 2026-11-28 | HK1: khai tay 1 hồ sơ thật, ghi HAR Step 1                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| 2026-11-29 | HK2: đặc tả bản đầu (userscript, `hk_thongtin.txt`, tool tự tạo vé/phòng)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| 2026-12-15 | Đọc `form_khai_thac.docx` (22 ảnh) + `giay_to_can_nop.docx`. Chốt: email khách, người đi cùng điền `comp*` (hộ chiếu `cv_*`), không phân miền, tách khỏi TQ, chữ ký của khách, phương án B. Phân tích 2 HAR: không key/cookie, chỉ `ticketId` + captcha người gõ; `TWP` = Trung Quốc đại lục. Viết lại file này + bảng bước HK-A1…E3.                                                                                                                                                                                                                                                         |
| 2026-12-15 | HK-A1 xong: chép 2 HAR vào `resources/hongkong/` (gitignore); `scripts/hk_extract_codes.py` → `hk/codes/immd_codes.json` + `hk/templates/form1003A_blank.json`; `hk/immd_codes.py` tra mã theo tên (CHINA → `TWP`, TAIWAN → `TWN`…); test 8/8. Nationality dùng tên nước (`VNM` = VIETNAM)                                                                                                                                                                                                                                                                                                    |
| 2026-12-15 | HK-A2 + HK-C2a + HK-C3a xong: `hk/immd_client.py`, `hk/session.py`, `hk/web_routes.py` (gắn vào `server.py` bằng `include_router`), trang `web/hk.html` + `js/hk.js` + `css/hk.css`, link 🇭🇰 trên `/web`; `scripts/hk_probe.py` (HK-A3). Test HK 31/31. Chạy thật máy dev: ticket → captcha → trả ticket OK. Còn chờ: người dùng gõ captcha thật lấy `trn` (web hoặc probe), chạy trên VPS. Bộ test cả repo: 2 lỗi có sẵn của TQ (`test_visa_profiles` L15, `test_flow_snapshots`), không liên quan HK                                                                                        |
| 2026-12-15 | Người dùng mở phiên thật trên `/web/hk` → TRN. HK-B1 (`hk/models.py`, `hk/form_builder.py`), HK-B3 (`hk/images.py`), HK-C2b (`hk/run.py`, `POST /run-hk` với dry run) xong; hồ sơ mẫu `scripts/hk_make_mock_case.py` → `resources/hongkong/mock_case/` + curl. Email gửi chữ thường như HAR. Test HK 44/44. Chưa: DB (C1), PDF lịch trình, chạy thật với ImmD                                                                                                                                                                                                                                 |
| 2026-12-15 | HK-C1 + HK-B2 xong: bảng `hk_applications` + `database/crud/hk_application.py`, `/run-hk` ghi `saved` / `error`; mẫu `hk/templates/itinerary.docx` (từ `init_5N4D.docx`, có biến), `hk/itinerary.py` tạo lịch trình theo số ngày → `lich_trinh.pdf` (OTHER) + tóm tắt ≤ 300 ký tự cho `leisureItineraryInfo`. Hồ sơ mẫu thêm giờ bay. Test HK 50/50. Gọi bằng curl; R2 chưa thử                                                                                                                                                                                                               |
| 2026-12-15 | HK-C3b một phần: `hk/preview.py` + `POST /web/hk/preview` + `GET /web/hk/itinerary/{hộ chiếu}`; `/web/hk` có thẻ "Xem trước hồ sơ" (6 bảng theo form ImmD, ô trống tô đỏ, file → mục ImmD, lịch trình + PDF, lệnh curl chạy thật). `curl.txt` viết lại có chú thích. Dry run trả thêm `preview`. Test HK 53/53                                                                                                                                                                                                                                                                                |
| 2026-12-15 | Phân tích cách mở lại đơn đã lưu chưa Submit (mục 6.7): `ref_no` + ngày sinh → "Retrieve Saved Application" (API `pnv/visit/retrieveApp`). Thêm HK-C3c (danh sách hồ sơ đã lưu) và HK-C4 (server tự retrieve, chờ HAR). Dừng ở đây, chờ người dùng chọn                                                                                                                                                                                                                                                                                                                                       |
| 2026-12-15 | HK-C3c xong: thẻ "Hồ sơ đã lưu trên ImmD" trên `/web/hk` (tìm, Chép `ref_no` / ngày sinh, còn N ngày tô đỏ ≤ 3, Sửa mã, Đã nộp), `GET /web/hk/applications`, `POST /web/hk/applications/{id}`, CRUD `update_application`. Test HK 56/56, `node --check` OK. Máy dev không có DB nên chưa xem trang với dữ liệu thật. HAR cũ không còn trong `resources/`                                                                                                                                                                                                                                      |
| 2026-12-15 | Chạy thật `/run-hk` với hồ sơ mẫu: ImmD lưu, `ref_no` + `db_id` 1, người dùng mở lại trên ImmD thấy đúng (đơn bịa, không Submit, để tự hết hạn 29/12). Người dùng chốt luồng web → phân loại → R2 → curl → báo thiếu; chia HK-F1…F5. Viết mục 3.1 (bộ file ban đầu), chờ duyệt                                                                                                                                                                                                                                                                                                                |
| 2026-12-15 | Duyệt mục 3.1: ảnh thẻ không JPEG thì n8n tự đổi; AI ở n8n, mỗi loại giấy một WF. Người dùng báo E-2930 (số người đi cùng trống khi Edit đơn mở lại): body `/run-hk` trùng HAR khai tay, nghi ImmD không trả giá trị 0 khi Retrieve; chờ thử đơn khai tay `241104226` (mục 6.7)                                                                                                                                                                                                                                                                                                               |
| 2026-12-15 | 2 HAR trong `resources/hongkong/` là HAR thực tế (người dùng đổi tên). HK-F2 xong: thẻ "Hồ sơ mới" trên `/web/hk` (thả thư mục, bảng file theo tiền tố / chờ AI, kiểm tra định dạng, ≤ 5MB, 1 `anh_the`, 1 `chu_ky`, số `cv_*`, mục Other ≤ 5; form hỏi khách). `web/js/hk_file_check.js` + `hk_new.js`, test Node 15/15, chụp trang headless OK                                                                                                                                                                                                                                              |
| 2026-12-15 | HK-F3 code xong: bảng `hk_jobs` + `hk/jobs.py` + endpoint `/web/hk/jobs*`, `/hk/jobs/*` (ai-input: trang JPEG ≤ 1280px base64); `scripts/hk_build_n8n.py` → `n8n-flow/patched-hk/` 10 workflow (WF-HK-00, 01, 10…17), code node từ `hk/n8n_src/`; thẻ "Kết quả phân loại + đọc" trên `/web/hk`. Test HK 67/67 (gồm mô phỏng code node cả luồng bằng Node). Chưa chạy trên n8n thật: chờ người dùng import                                                                                                                                                                                     |
| 2026-12-15 | Người dùng: vé + đặt phòng do hệ thống sinh, n8n không cần đọc. Bỏ WF-HK-14 Flight, WF-HK-15 Hotel (còn 8 workflow); `ve` / `dat_phong` sang nhóm A mục 3.1 (bắt buộc đặt tên, thiếu thì trình duyệt báo lỗi ngay, AI không gán 2 loại này)                                                                                                                                                                                                                                                                                                                                                   |
| 2026-12-15 | HK-F4 code xong: `hk/travel.py` (vé + phòng của hệ thống; tạm = file gốc `Ve_VNA_*` / `ve_bandau_*` đổi sang PDF ở `resources/hongkong/he_thong/`, chỉ để thử), `hk/case_builder.py` + `POST /web/hk/jobs/{id}/case`, nút dựng body + xem trước trên `/web/hk`, ngày đến đề xuất +75 ngày. Test HK 77/77 (gồm body dựng ra chạy qua dry run thật của `/run-hk`)                                                                                                                                                                                                                               |
| 2026-12-15 | Lịch sử HK lưu sớm: n8n đọc xong là có dòng `draft` trong `hk_applications` (tên, số hộ chiếu, ngày sinh, email), đọc thêm thì điền ô trống, chạy thật cập nhật chính dòng đó (mục 9.3). Test HK 78/78; SQL mới chưa chạy trên Postgres thật                                                                                                                                                                                                                                                                                                                                                  |
| 2026-12-15 | HK-F6: đơn xin nghỉ phép (`don_nghi`, mẫu người dùng gửi: leave request công ty xác nhận) → WF-HK-18 Leave đọc ngày nghỉ; `case_builder` lấy ngày nghỉ làm ngày đi / về (ghi chú nếu khác form, báo thiếu nếu ngày đi đã qua), thiếu CMCV thì lấy chức vụ / công ty của đơn; thẻ job hiện curl dry run. Test HK 80/80                                                                                                                                                                                                                                                                         |
| 2026-12-15 | WF-HK-16 đọc thêm `visas` + `exit_date`, cảnh báo visa chưa dùng; `case_builder._history`: HK → `previous_hk`, nước khác → `previous_visits`, lọc 36 tháng / ngày tương lai / nước lạ, mới nhất 3, form khai thì form thắng, file visa không khớp chuyến → `khac`. Test HK 82/82                                                                                                                                                                                                                                                                                                              |
| 2026-12-15 | Trình duyệt nhận thêm cách viết tiền tố: `chu_ki` / `chuky` / `chuki` = chữ ký, `anhthe` = ảnh thẻ, `don_xin_nghi` / `xin_nghi` / `donnghi` = đơn xin nghỉ (người dùng thử thật: `chu_ki.png` bị "Chờ AI")                                                                                                                                                                                                                                                                                                                                                                                    |
| 2026-12-15 | `/run-hk` gộp vé + đặt phòng + lịch trình thành 1 PDF vào ô vé (`TRANSPORT_ARRANGE`), bỏ khỏi `OTHER` (lỗi thật: OTHER 6 file). Trình duyệt không còn tính phòng / lịch trình vào Other. Gộp lỗi hoặc > 5MB thì báo trong danh sách lỗi. Test HK 83/83; gộp 2 file `he_thong` + lịch trình = 540KB                                                                                                                                                                                                                                                                                            |
| 2026-12-15 | Phân tích HAR Retrieve (mục 6.7.1): `searchSavedAppInfo` (ngày sinh + ref_no → `trn`) → `retrieveApp` (`trn` + `dob` YYYYMMDD → model đơn, file đã tải giữ nguyên, chữ ký rỗng). E-2930 xác nhận: ImmD trả `selectedvalueCompansion` -1. Phần sửa + lưu lại chờ HAR Edit → Save and Exit                                                                                                                                                                                                                                                                                                      |
| 2026-12-15 | Người dùng hỏi sửa đơn đã lưu qua `/run-hk`: ghi kế hoạch mục 6.7.2 (cách 1 chạy lại → `ref_no` mới; cách 2 = HK-C4 `edit.ref_no`, chờ HAR Edit → Save and Exit). Dừng ngày, làm tiếp hôm sau                                                                                                                                                                                                                                                                                                                                                                                                 |
| 2026-12-15 | Gộp vé + phòng + lịch trình: bỏ trang trắng (không chữ, < 0,1% điểm ảnh tối khi vẽ nhỏ; `hk/run.py` `is_blank_page`), cả file đều trắng thì giữ nguyên. Thử 3 file thật (vé, phòng `he_thong`, lịch trình 5 ngày Word) = 3 trang 625KB. Test HK 83/83                                                                                                                                                                                                                                                                                                                                         |
| 2026-12-16 | HK-C4 code xong: sửa đơn đã lưu, lưu đè cùng `ref_no` (`edit.ref_no`; searchSavedAppInfo + retrieveApp + drawFormA + signingFormA + saveCase với `newReference=false`, giữ `trn` / `ern` / file cũ, chỉ tải file mới, file gộp vé + phòng luôn tải lại, xoá file thừa sau khi lưu). Dry run + phiên = bảng ô thay đổi. `/web/hk`: nút Sửa đơn + ô ref_no. HAR mới chỉ có Retrieve; phần lưu lại theo JS trang ImmD. Test HK 92/92. Chờ thử thật                                                                                                                                               |
| 2026-12-16 | `/web/hk` chia bố cục: thanh phiên ImmD dính trên cùng (captcha trong thanh) + 3 tab ① Hồ sơ mới ② Xem trước & chạy ③ Hồ sơ đã lưu (hash `#moi` / `#chay` / `#da-luu`, nhãn "sắp hết hạn"). Giữ nguyên id, không đổi API. Chụp thử Edge headless 3 tab                                                                                                                                                                                                                                                                                                                                        |
| 2026-12-16 | Kết quả Xem trước chia tab con: Tổng quan · Thay đổi (sửa đơn) · 1–6 mục form ImmD (nhãn đỏ số ô trống) · Chạy thật. Chụp thử Edge headless                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| 2026-12-16 | Link mở trang ImmD với ticket mới mỗi lần: `GET /web/hk/immd` (302 → cổng ticket, không lưu đệm). Tab ③: nút "↗ Mở trang ImmD" + nút "Mở trên ImmD" từng dòng (chép ref_no, mở tab ImmD, nhắc ngày sinh); cột nút xếp dọc                                                                                                                                                                                                                                                                                                                                                                     |
| 2026-12-18 | Địa chỉ khách sạn gửi dạng **Within Hong Kong** (`addrFmt` `S`) như trang ImmD khi chọn từ danh sách địa chỉ chuẩn: `hk/address.py` gọi `addresslookup`, chọn đúng tòa nhà (HARBOUR GRAND KOWLOON → `refCSUid` 3786518209T20050430), `Trip.accommodation_adi`, `run.add_hotel_address` (cả dry run); không tra được thì vẫn `O` + cảnh báo. Không điền tầng / phòng. Bảng xem trước ghi "(Within Hong Kong)". Test `tests/test_hk_address.py` + mẫu `tests/fixtures/hk_addresslookup_tak_fung.json`. Chưa chạy thật `drawFormA` với `S`: lần đầu mở PDF / đơn trên ImmD kiểm tra dòng địa chỉ |
| 2026-12-18 | Cho phép sinh không giới hạn file thông tin nội bộ (lịch trình, tóm tắt, thư giải trình, checklist); giới hạn ImmD chỉ áp dụng file nộp. Chứng từ vé, phòng và minh chứng phải từ nguồn thật. |
| 2026-12-18 | Chạy thật ngay trên `/web/hk` (như tab Chạy curl bên TQ): `POST /web/hk/run` dùng key đăng nhập của người dùng, luôn `dry_run=false`, bắt buộc `session_id` của chính người đó (admin được mọi phiên). Tab con "Chạy thật": ô JSON sửa được (điền sẵn body xem trước + phiên đang mở), nhận cả curl `/run-hk` có `-d '{...}'`, hỏi xác nhận, hiện `ref_no` / lỗi + bước; lệnh curl cũ để trong mục thu gọn. Nút "↗ Mở trang ImmD" chuyển lên thanh phiên (hiện ở mọi tab) |
