# Theo dõi cải tiến hệ thống n8n Visa

File này ghi từng thay đổi theo 3 trạng thái:

- **Ban đầu**: hệ thống đang chạy thế nào, kèm bằng chứng.
- **Kỳ vọng**: tiêu chí đo được để coi là xong.
- **Hiện tại**: kết quả thật sau khi test trên hồ sơ thật.

## Quy tắc ghi

1. **Ban đầu** chụp một lần trước khi sửa, sau đó không sửa lại. Bằng chứng ghi rõ file, workflow, node và mốc export (mục 1).
2. **Kỳ vọng** viết trước khi sửa. Mỗi tiêu chí phải trả lời được "đạt" hoặc "không đạt".
3. **Hiện tại** chỉ ghi sau khi chạy bộ hồ sơ test (mục 2). Ghi ngày, hồ sơ đã chạy và kết quả của từng tiêu chí. Không đạt thì ghi nguyên nhân rồi quay lại sửa.
4. Mỗi đợt làm 2–3 hạng mục. Chưa xong đợt trước thì chưa sang đợt sau.
5. Phạm vi miền: nâng cấp hệ thống (retry, bảo mật, hạ tầng, lưu trữ) áp dụng cả 2 miền. Chỉ thay đổi nghiệp vụ mới tách riêng miền Nam.

Trạng thái: `Chưa làm` · `Đang làm` · `Chờ test` · `Đạt` · `Không đạt` · `Bỏ`

---

## 0. Bàn giao: đọc mục này trước khi làm tiếp (cập nhật 2026-11-27)

> **2026-11-27:** W1, W2, W3 đã đóng (đang dùng thật). Mới thêm H1 (sao lưu DB), H2 (WF-16 Health Check, `n8n-flow/patched-health/`), H3 (`scripts\deploy.ps1`), xem README. Việc còn mở: W4; pre-commit chạy test (để sau). Phần dưới là bàn giao cũ ngày 2026-11-20.

### Hệ thống đang chạy ra sao
- **n8n** chạy trên **Railway**: `https://n8n-production-d4d9.up.railway.app` (n8n 2.25.7).
  - Biến môi trường đặt trong Railway → Variables. Đã có `N8N_ENCRYPTION_KEY` và `N8N_BLOCK_ENV_ACCESS_IN_NODE=false`, nên restart không mất credential và node đọc được `$env.X`.
- **Server Python (FastAPI)** chạy trên **VPS Windows `160.250.5.191`**, 3 instance, mỗi instance là một **nhà** và có bucket R2 riêng:
  - `HAI`: cổng 10000, bucket `visa-data`
  - `PHONG`: cổng 20000, bucket `visa-data-phong`
  - `TAI`: cổng 30000, bucket `visa-data-tai`
  - Cập nhật code: `git pull`, rồi khởi động lại instance (lệnh có trong README).
- **Người chạy:** nhân viên `LONG`, `BAO`, `HANG` và chủ `ADMIN`. Mỗi người có **1 bot Telegram và 1 chat cho mỗi nhà**, khai trong biến Railway `TELE_<NGƯỜI>_<NHÀ>_TOKEN` và `_CHAT`, cùng `TELE_PEOPLE`, `TELE_HOUSES`, `TELE_OWNER`, `TELE_FALLBACK_*`. Mọi tin gửi cho nhân viên cũng gửi một bản cho chủ, theo nhà (WF-20 `Route To Groups`).
- **Bảo vệ server:** `ACCESS_GUARD=enforce`. Mọi lời gọi từ ngoài VPS phải có header `X-Api-Key` = `VISA_API_KEY`; giá trị này giống nhau trên Railway và trong `.env` của cả 3 instance. `/health` mở cho mọi nơi. `/web` cũng mở, nhưng tự kiểm tra khoá riêng của từng người dùng.
- **Khởi chạy hồ sơ**, có 2 cách:
  - (cũ) Sửa node 2 của WF-01 theo người và nhà (`BAO-HAI`, `LONG_PHONG`…), rồi chạy tay.
  - (mới) Trang **`http://160.250.5.191:10000/web`**: đăng nhập → kéo thả thư mục hoặc gõ tên thư mục R2 → chọn loại visa, số ngày, quan hệ → Gửi. Server gọi webhook n8n **WF-00 Web Start**, WF-00 gọi WF01-GENERAL.
- **Kết quả:** WF-13 dựng lệnh curl `/run` và gửi Telegram. Nhân viên chạy curl bằng Postman, hoặc ở tab **Chạy curl** trên web (chạy xong trang tự điền curl vào tab này). Sau khi gửi curl, WF14 chuyển thư mục gốc vào `_archive/<giờ>__<SỐ HỘ CHIẾU>/<thư mục>/`; quy tắc Lifecycle của R2 tự xoá sau 30 ngày. Chạy lại hồ sơ dùng tab **Chạy lại hồ sơ** trên web: **chỉ cần số hộ chiếu**, server tự dò cả 3 nhà để tìm bản lưu trữ và tên thư mục. Bản lưu trữ cũ (trước bản sửa này, tên không có số hộ chiếu) thì phải chọn nhà và nhập tên thư mục. Cũng có thể dùng WF-15.

### Đã xong và đã kiểm tra trên hệ thống thật
A1–A4, B1–B2, C1–C3, E1, E2, E4, E5, G1, G2 (chi tiết ở mục 5). D1 và E3 đã bỏ (lý do ở mục 5).

### Đã code, đã push, nhưng có thể chưa triển khai hết: W1 (trang web)
Code Python: các commit trên `main` từ `838d3c6` đến `63c90cf`. Kiểm tra lại:
1. VPS đã `git pull` và khởi động lại **cả 3 instance** chưa (tải file lên và `/r2/folders/stat` chạy trên instance của từng nhà). Bảng `web_users` và `web_jobs`, cột `web_jobs.curl` được tạo tự động khi server khởi động.
2. `.env` của instance 10000 có `N8N_START_WEBHOOK_URL=https://n8n-production-d4d9.up.railway.app/webhook/visa-start` chưa. Nếu `.env` có đặt `ACCESS_PUBLIC_PATHS` thì phải có `/web`.
3. Đã tạo tài khoản chưa: `python scripts\web_user.py add <tên> <MÃ>`.
4. Trên n8n đã import **WF14 bản mới** (`n8n-flow/patched-rerun/`, gửi kèm số hộ chiếu khi lưu trữ) chưa. Đã import và **Publish** WF-00 (`n8n-flow/patched-web/`) chưa. Đã import **bản mới nhất** 4 file trong `n8n-flow/patched-progress/` (WF01-GENERAL, WF-04, WF-12, WF-13) chưa. Bản mới nhất là bản đã chuyển các node `Progress:` lên **phía trên** nhánh chính (xem lưu ý về thứ tự nhánh bên dưới), và WF-13 `Progress: done` có gửi kèm curl.
5. Chạy bảng test 10 dòng của W1 (mục 5, W1), ghi kết quả vào cột "Hiện tại".

### Việc tiếp theo
- **Đóng W1**, sau khi bạn triển khai và test xong.
- **W2 + W3** (thống kê cho admin, gộp 3 DB về 1): đã code xong cả Python và n8n (`n8n-flow/patched-W2/`: WF01-GENERAL, WF-13). Chờ bạn triển khai theo các bước ở mục 5, W2 và W3.
- **F1:** bạn bảo bỏ qua (2026-11-20).
- **W4 (chưa làm, đã chốt yêu cầu 2026-11-24):** khai nhiều thư mục liên tiếp (nối tiếp) + hàng chờ curl riêng từng người, lưu DB, có nút xoá. Chi tiết ở mục 5, W4.
- Đã biết nhưng **bạn chọn không sửa**: WF-02 báo "PDF conversion returned no pages" với một số PDF tên có chữ Hán. Hiện chỉ cần web báo lỗi và dừng, và việc đó đã làm.

### Cách làm việc với n8n (quy ước của dự án)
- Trước khi sửa: liệt kê các workflow và node sẽ sửa. Bạn export bản mới nhất vào `n8n-flow/workflows/` (thư mục này bị gitignore; export bằng PowerShell nên có BOM, đọc bằng `utf-8-sig`).
- Chép thư mục `workflows` sang `n8n-flow/backup-<ngày>-before-<đợt>/`. Script sửa ghi ra `n8n-flow/patched-<đợt>/`, chỉ sửa đúng các node cần sửa. So khác biệt để chắc connections và các node khác không đổi. Chạy thử đoạn code đã sửa bằng Node trước khi đưa bạn import.
- Nếu hai đợt sửa cùng một workflow, dựng đợt sau **trên file của đợt trước** để import sau không ghi đè mất thay đổi trước.
- **Thứ tự nhánh trong n8n (executionOrder v1):** khi một output nối ra nhiều node, n8n chạy hết nhánh **nằm trên** rồi mới chạy nhánh dưới. Node phụ (báo tiến độ…) phải đặt **phía trên** nhánh chính. Nếu không, nó chỉ chạy sau cùng, hoặc không bao giờ chạy nếu nhánh chính kết thúc bằng Stop and Error.
- **Viết script và code có dấu `\`** bằng công cụ ghi file, không dùng heredoc của Bash: heredoc biến `\\` thành `\` và đã từng làm hỏng code.
- **Push file này** (`docs/n8n-improvement-tracker.md`) bị chặn tự động vì bảng hồ sơ test (mục 2) có tên thư mục khách hàng. Bạn tự push file này. Code thì push bình thường lên `main`.

### File và chỗ quan trọng
| Việc | Ở đâu |
|---|---|
| Lớp chặn truy cập | `utils/access_guard.py` (+ middleware trong `server.py`) |
| Lưu trữ và khôi phục thư mục R2 | `api/r2_archive.py`; endpoint `/r2/folders/archive`, `/restore`, `/stat` |
| Trang web | `web/index.html` (markup), JS `web/js/app/`, CSS `web/css/app/` theo chức năng (xem `web/README.md`), `services/web_portal.py`, các endpoint `/web/*` trong `server.py` |
| DB trang web | `database/schema.sql` (`web_users`, `web_jobs`), `database/crud/web_user.py`, `web_job.py` |
| Tài khoản web | `scripts/web_user.py` |
| Trang thống kê (ADMIN) | `web/stats.html` tại `/web/stats`; dữ liệu từ `/web/admin/charts`, `/web/admin/records`, `/web/admin/options`; truy vấn trong `database/crud/admin_report.py` (đọc mọi nhà, lọc theo ngày, nhà, đại lý, nhân viên, visa, trạng thái, VIP) |
| Danh sách quan hệ (nhãn gửi trong curl) | `services/web_portal.py` `RELATIONS`; WF-12 node 5 nhận nhãn viết hoa và dùng nguyên |
| DB chung, nhà của instance | `database/house.py` (`HOUSE`, mặc định theo `PORT`); mọi hàm trong `database/crud/visa_registration.py`, `agency.py`, `approval_print_job.py` tự lọc theo nhà |
| Báo cáo admin (đọc mọi nhà) | `database/crud/admin_report.py`, endpoint `/web/admin/*`, tab "Quản trị" trong `web/index.html` |
| Gộp DB | `scripts/merge_databases.py` (mặc định chạy thử rồi huỷ, `--apply` mới ghi) |
| Test | `tests/test_access_guard.py`, `test_r2_archive.py`, `test_web_portal.py`, `test_house_db.py` (68 test). Chạy: `.venv\Scripts\python.exe -m unittest tests.test_web_portal tests.test_access_guard tests.test_r2_archive tests.test_house_db` |

---

## 1. Mốc export dùng làm "Ban đầu"

Nguồn: `n8n-flow/workflows/` export ngày 2026-11-20. Trước khi sửa một workflow, export lại và so `updatedAt` với bảng này. Nếu khác thì workflow đã bị sửa ngoài kế hoạch, phải so khác biệt trước.

| Workflow                        | ID               | updatedAt            | sha256 (12 ký tự) |
| ------------------------------- | ---------------- | -------------------- | ----------------- |
| WF01-GENERAL                    | C7zccdpfM4nLJmlf | 2026-11-04T02:49:01Z | a21076d11a88      |
| WF-01 phong                     | r4vVvDt56FwmflqS | 2026-11-18T08:49:17Z | 206f43a9f575      |
| WF-01 tai                       | AkNjcGjlytwjbcZx | 2026-11-18T15:08:57Z | b200e72d6988      |
| WF-01 hai                       | bUmUMb6rFmTS0ccG | 2026-10-05T16:10:54Z | cc76b500f667      |
| WF-02 PDF & Image Preprocessing | Bt8AQrVkd2IKp3yi | 2026-11-04T13:29:38Z | 1245d65578a6      |
| WF-04C Family Extractor         | ZQ9W66UJELHrlmFs | 2026-09-25T14:09:29Z | caca3ec300f0      |
| WF-04D School Processor         | zgLbsWp4suTyj8Je | 2026-11-16T07:25:33Z | 28e512c6c1bc      |
| WF-04D Special Documents        | a0y4E80S1K4C6G2C | 2026-11-17T09:59:55Z | 4a3e46916dde      |
| WF-04E Under 18                 | fFsXlOd0OtbhxhJM | 2026-11-04T13:31:49Z | c03f106b7d94      |
| WF-04F Companion                | VcrPlOGoBoRW4fdC | 2026-09-25T06:40:02Z | 67968eeaeffa      |
| WF-04G Work                     | jWF3sHSXuEiHnl9D | 2026-07-25T06:31:40Z | e677d766327d      |
| WF-04H Edu                      | zpn0b1KPRYaZgj0S | 2026-09-01T07:01:20Z | 29ac888838b9      |
| WF-04I Visit Relatives          | OF4tiRSogscqGIbi | 2026-11-18T09:14:00Z | 73f4d340b4e0      |
| WF-06 Passport                  | f11sck2DRHkfvgC4 | 2026-11-18T14:57:22Z | c2194fc687e8      |
| WF-07 Residence                 | eI1YA38wzABK7YuU | 2026-11-10T03:31:37Z | 71823d6198e4      |
| WF-07B Residence PDF Builder    | kfG0wbFqgu1l69d2 | 2026-11-13T07:11:11Z | 994f11a8cb31      |
| WF-08 Portrait                  | Aridvz5RwDbpEiFR | 2026-09-28T07:25:17Z | 4c2df11172fb      |
| WF-09 China Visa                | lY6VcyI3JRIs637I | 2026-11-18T14:57:45Z | 396e44a01ba4      |
| WF-10 Foreign Visa              | kqwZxNDonOh0ag4Z | 2026-09-25T07:49:59Z | 9c943cd68826      |
| WF-11 Blank Passport            | WsuEAHyY88thLoaj | 2026-09-25T07:50:22Z | d0bde9c6ba96      |
| WF-13 Submission                | h1RDOQmZvv0Bac1j | 2026-11-18T06:27:36Z | 3901d10997f1      |
| WF14 Clear File                 | gnqcu6RCLLvFanYw | 2026-07-14T12:29:59Z | dbfeb411633d      |
| WF-20 Notification Service      | V7kay5BbH88xyMf2 | 2026-09-25T06:44:54Z | a4758a22e13e      |
| Get Folder Name                 | 7WNUsheS0xBb00Aq | 2026-07-14T04:48:56Z | 34dc5a0cf45e      |
| WF-COMMON Merge N Images To PDF | KhwcRsV8AZ56vYg0 | 2026-11-04T07:54:56Z | 80e6c7bbcc87      |
| WF- Extracted INFO              | dx8GBdy53PZ1NnyP | 2026-11-18T14:01:22Z | ecadded1f372      |

Code Python: commit `19e4c34` trên `main`.

---

## 2. Bộ hồ sơ test cố định

Mọi đợt đều chạy lại đúng bộ này để so sánh được với nhau. Không ghi số hộ chiếu vào file này.

| Mã    | Đặc điểm cần có                                           | Bucket          | Thư mục R2 (source_prefix)         | Trạng thái            |
| ----- | --------------------------------------------------------- | --------------- | ---------------------------------- | --------------------- |
| TC-01 | Hồ sơ L15 thường: hộ chiếu, chân dung, cư trú             | `visa-data`     | `XXX`            | Dùng                  |
| TC-02 | Hồ sơ S2                                                  | `visa-data-tai` | `XXX` | Dùng                  |
| TC-03 | Hồ sơ Q2 180 ngày                                         | `visa-data-tai` | `XXX` | Dùng                  |
| TC-04 | Gia đình nhiều thành viên, có con (payload dài)           | —               | —                                  | Bỏ qua, chưa có hồ sơ |
| TC-05 | Thăm thân: con rể, mời mẹ (WF-04I)                        | `visa-data-tai` | `con-re-moi-me`                    | Dùng                  |
| TC-06 | Dưới 18 tuổi, hoặc có trang hộ chiếu trắng (WF-04E/WF-11) | —               | —                                  | Bỏ qua, chưa có hồ sơ |

Tên thư mục chép đúng như nhận được, kể cả dấu cách. Nếu chưa có hồ sơ nào chứa dấu `'`, A1 sẽ được thử bằng cách sửa tạm một giá trị trong curl của TC-01.

**Chạy mốc ban đầu (làm một lần, trước khi sửa bất cứ thứ gì):** chạy 4 hồ sơ đang dùng trên workflow hiện tại. Lấy phần JSON body trong curl Telegram, lưu vào `tests/n8n-baseline/TC-0x.before.json`. Ghi thời lượng execution vào mục 3.

**Cách so kết quả:** sau mỗi đợt, lưu body mới vào `tests/n8n-baseline/TC-0x.after-<đợt>.json`, rồi so với bản `before`. Thư mục `tests/n8n-baseline/` có dữ liệu hộ chiếu nên đã được gitignore. Khác biệt nào không nằm trong phần "Kỳ vọng" của hạng mục đang làm đều tính là hỏng.

---

## 3. Chỉ số theo dõi

| Chỉ số                                                                                | Ban đầu                  | Cách đo                                                                      | Kỳ vọng sau đợt A–C                            |
| ------------------------------------------------------------------------------------- | ------------------------ | ---------------------------------------------------------------------------- | ---------------------------------------------- |
| Job lỗi do AI/mạng lỗi tạm thời (429, 5xx, timeout) mỗi tuần                          | chưa đo                  | n8n → Executions, lọc Error, đếm lỗi mà nội dung có 429/5xx/timeout          | giảm rõ, mục tiêu gần 0                        |
| Curl hỏng khi chạy (dấu `'`, bị cắt)                                                  | đã xảy ra, chưa đếm      | nhân viên báo lại mỗi lần gặp                                                | 0                                              |
| Số lần phải chạy lại cả hồ sơ                                                         | chưa đo                  | ghi vào nhật ký (mục 6)                                                      | giảm                                           |
| Thời gian chạy một hồ sơ (WF-01 đến khi nhận curl)                                    | chưa đo bằng số; 2026-11-20 bạn xác nhận sau đợt A thời gian chạy không đổi đáng kể | thời lượng execution trong n8n, lấy 4 hồ sơ của mục 2 | không tăng quá 10% (retry chỉ chạy khi có lỗi) |
| Endpoint server mở ra internet không cần khoá tất cả (`server.py`, không có xác thực) | gọi thử từ máy ngoài VPS | chỉ `/health`; `/run` phải kèm khoá                                          |
| Thời gian giữ dữ liệu execution của n8n                                               | chưa biết                | xem biến `EXECUTIONS_DATA_PRUNE`, `EXECUTIONS_DATA_MAX_AGE` của n8n trên VPS | ghi lại, rồi quyết định                        |

---

## 4. Bảng tổng

| ID  | Đợt | Hạng mục                                                                              | Phạm vi                | Trạng thái | Ngày xong |
| --- | --- | ------------------------------------------------------------------------------------- | ---------------------- | ---------- | --------- |
| A1  | A   | Curl gửi qua Telegram được escape dấu `'`                                             | n8n WF-13              | Đạt        | 2026-11-20 |
| A2  | A   | Retry cho các node AI, Vision, upload R2, tạo PDF                                     | n8n (16 workflow)      | Đạt        | 2026-11-20 |
| A3  | A   | Retry và chạy tiếp khi lỗi cho `Send Curl1`, `Send Error1`                            | n8n WF-20              | Đạt        | 2026-11-20 |
| A4  | A   | Sửa node báo lỗi `Build Error Notification1` (gọi sai tên node, nên không có tin báo lỗi nào tới Telegram) | n8n WF01-GENERAL | Đạt | 2026-11-20 |
| B1  | B   | WF14 chuyển thư mục gốc vào `_archive/` thay vì xoá, Cloudflare tự xoá sau 7 ngày     | n8n WF14 + Python + R2 | Đạt | 2026-11-20 |
| B2  | B   | Quy trình chạy lại hồ sơ và workflow hỗ trợ WF-15                                     | n8n + Python           | Đạt | 2026-11-20 |
| C1  | C   | Server: mọi lời gọi từ ngoài VPS (n8n trên Railway, curl của nhân viên) phải có khoá `X-Api-Key` | Python + n8n           | Đạt | 2026-11-20 |
| C2  | C   | Token Telegram chuyển sang credential hoặc biến môi trường                            | n8n                    | Đạt | 2026-11-20 |
| C3  | C   | Tắt truy cập công khai r2.dev, bỏ `r2_public_url` khỏi trường bắt buộc                | R2 + n8n               | Đạt | 2026-11-20 |
| D1  | D   | WF-01 nhập liệu bằng Form Trigger, gộp 3 bản thành 1                                  | n8n                    | Bỏ (thay bằng trang web nhập liệu, làm sau cùng) |  |
| E1  | E   | Get Folder Name kiểm tra `ready` trước khi đổi `folder_name`                          | n8n                    | Đạt | 2026-11-20 |
| E2  | E   | WF-11 gắn cờ khi upload lỗi                                                           | n8n                    | Đạt | 2026-11-20 |
| E3  | E   | Gom code lặp (`Apply Folder Context`, hàm tìm api_port, 3 nhánh School)               | n8n                    | Bỏ | 2026-11-20 |
| E4  | E   | Tên file upload cố định cho 4 node rồi bật retry                                      | n8n WF-07B, 10, 11     | Đạt | 2026-11-20 |
| E5  | E   | Tin báo lỗi ghi rõ workflow con và node gây lỗi (hiện chỉ ghi `Call PDF & Image Preprocessing'1`) | n8n WF01-GENERAL       | Đạt | 2026-11-20 |
| W1  | W   | Trang web nhập liệu `/web` (đăng nhập, khởi chạy, chạy lại) | Python + n8n | Đạt | 2026-11-27 |
| W2  | W   | Admin xem số bộ mỗi người làm, lọc theo ngày, người, nhà, loại visa; danh sách hồ sơ | Python + n8n WF01-GENERAL, WF-13 | Đạt | 2026-11-27 |
| W3  | W   | Gộp 3 DB (mỗi nhà một DB) về 1 DB, mỗi dòng có mã nhà                                  | Python + Postgres | Đạt | 2026-11-27 |
| W4  | W   | Khai nhiều thư mục liên tiếp (nối tiếp); curl có khi đang chạy curl khác thì vào hàng chờ riêng từng người (lưu DB, có nút xoá) | Python + trang `/web` | Chưa làm (đã chốt yêu cầu) |  |
| H1  | H   | Sao lưu DB mỗi đêm (pg_dump → `backups\` + R2 `_db-backup/`, giữ 30 ngày) | Python + task VPS | Đã code, chờ cài task trên VPS |  |
| H2  | H   | WF-16 Health Check: 7h, 13h, 19h gọi `/health` 3 nhà, lỗi thì báo bot của chủ | n8n (workflow mới) | Chờ import |  |
| H3  | H   | `scripts\deploy.ps1`: git pull + khởi động lại 3 nhà + kiểm tra `/health` | PowerShell | Đã code |  |
| F1  | F   | Kịch bản dựng VPS mới nhanh và đầy đủ                                                 | hạ tầng                | Bỏ qua (bạn chọn, 2026-11-20) |           |
| G1  | —   | AI đọc cùng giấy tờ ra kết quả khác nhau (loại visa cũ, nơi cấp, ngày sinh chỉ có năm) | n8n WF-09, 04C (nghiệp vụ, cả 2 miền) | Đạt | 2026-11-20 |
| G2  | —   | Giấy 停留 (MRZ `VTCHN`) bị nhận là visa cũ thay vì giấy cư trú                          | n8n WF-04, WF-09       | Đạt | 2026-11-20 |
---

## 5. Chi tiết từng hạng mục

### A1 — Escape dấu `'` trong curl Telegram

**Ban đầu**

- WF-20 `Send Curl1` gửi `text = $json.caption`. `caption` do WF-13 `Override Visa Type1` tạo bằng `JSON.stringify(body)` và **không escape dấu `'`**.
- WF-20 `format curl1` có tạo trường `text` đã escape (`'` thành `'\''`), nhưng `Send Curl1` không dùng trường này.
- Đã xảy ra thực tế: curl bị cắt khi dữ liệu có dấu `'`.
- Nhân viên dán curl vào **Postman** (Import → Raw text). Cách escape `'\''` mà `format curl1` đang làm chỉ dùng cho bash, nên không áp dụng được.

**Cách sửa:** trong WF-13 `Override Visa Type1`, sau `JSON.stringify(body)`, thay mọi `'` bằng `'`. Đây là cách viết dấu `'` hợp lệ trong JSON: Postman và server đọc ra đúng `'`, mà chuỗi curl không còn dấu nháy đơn nào làm vỡ. Không cần sửa WF-20.

**Kỳ vọng**

- [ ] Sửa tạm một giá trị trong curl TC-01 cho có dấu `'` (ví dụ địa chỉ `O'Brien`). Import vào Postman không lỗi, và gửi đi thì server nhận đúng `O'Brien`.
- [ ] Body của TC-01, TC-02, TC-03, TC-05 (sau khi đọc thành JSON) giống hệt bản `before`.

**Hiện tại (2026-11-20):** Đạt.

- Hồ sơ thật TC-02 có `inviterDistrictPinyin = "Hua'an Xian"`.
  - Curl `before` chứa dấu `'` trần giữa body, nên lệnh bị cắt.
  - Curl `after-A` chứa `Hua'an Xian`, không còn dấu `'` trần. Đọc JSON ra vẫn đúng `Hua'an Xian`.
- Ngoài các trường do AI đọc, body của 4 hồ sơ giống bản `before` (xem A2).
- Postman: import curl TC-02 `after-A` không lỗi, body hiển thị `"Hua'an Xian"`. Python đọc JSON (cùng cách FastAPI đọc body) ra đúng `Hua'an Xian`. **Đạt.**
- Nên xem thêm: lần gửi tới, kiểm tra trường địa chỉ người mời trên bản nháp COVA hiển thị `Hua'an Xian`.

**Rủi ro:** gần như không có, vì `'` và `'` là cùng một giá trị khi đọc JSON.
**Rollback:** bỏ đoạn thay thế trong `Override Visa Type1`.

---

### A2 — Retry cho các node gọi dịch vụ ngoài

**Ban đầu:** các node sau không có retry (export 2026-11-20). Chỉ một lỗi tạm thời là cả job hỏng, chạy lại phải trả tiền AI lại từ đầu.

| Loại                      | Số node | Node                                                                                                                                                                                                                                                                                                                                                   |
| ------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| AI đọc ảnh (gpt-4.1-mini) | 12      | 04C `Extract Family` · 04D-School `QDDH - Extract Issuing School EDU` · 04E `Analyze Payer1` · 04F `Lay Du Lieu Tu Ho Chieu1` · 04G `Lay thong tin Work` · 04H `Lay thong tin Edu` · 04I `AI OCR Inviter ID1`, `AI OCR Inviter Relative` · 06 `Build Passport Curl` · 07 `Analyze image` · 07B `Detect Document Bounds` · 09 `Extract Old China Visa1` |
| AI sửa ảnh (gpt-image-2)  | 2       | 04I `White Background1` · 08 `Edit Portrait1`                                                                                                                                                                                                                                                                                                          |
| AI xử lý text             | 6       | 04D-School `Extract School Information`, `XNH - Extract School Information1`, `XJW - Extract School Information1` · 04D-Special `Basic LLM Chain`, `Basic LLM Chain4` · INFO `Information Extractor`                                                                                                                                                   |
| Google Vision             | 3       | 04D-School `Extract School OCR`, `XNH - Extract OCR1`, `XJW - Extract OCR1`                                                                                                                                                                                                                                                                            |
| Upload R2                 | 12      | 04E `Upload under` · 04I `Upload Relationship1`, `Upload Inviter ID1`, `Upload Signature1`, `Upload Invitation Letter1`, `Upload Inviter Relative` · 06 `Upload R2 By Server` · 07B `Upload Cu Tru` · 09 `Upload China Visa1` · 10 `Upload Forgein Visa1` · 11 `Upload Blank`, `Upload Blank3`                                                         |
| Server tạo PDF            | 3       | 02 `Convert PDF To Images1` · 07B `Convert HTML String To Binary` · COMMON `Create Merged PDF1`                                                                                                                                                                                                                                                        |

**An toàn khi retry upload:** đã kiểm tra `api/r2_image.py:165-170`. Key được tạo từ `folder` và `filename`, nên retry ghi đè đúng file cũ nếu tên file cố định.

Khi retry, n8n tính lại biểu thức của node. Có 4 node đặt tên file bằng `Math.random()`: WF-07B `Upload Cu Tru`, WF-10 `Upload Forgein Visa1`, WF-11 `Upload Blank` và `Upload Blank3`. Nếu lần upload đầu thực ra đã thành công nhưng mất phản hồi (timeout), retry sẽ tạo thêm một file trùng với tên khác, và `/run` sẽ upload cả hai lên COVA. **Vì vậy 4 node này chưa bật retry.** Sẽ làm ở E4, sau khi đổi sang tên file cố định.

Các node 04I dùng `Math.random()` chỉ khi không có `working_filename` hoặc `source_filename`, nên vẫn bật retry.

**Kỳ vọng**

- [ ] Cấu hình: AI đọc ảnh, AI xử lý text, Vision, upload, tạo PDF thử tối đa 3 lần, cách nhau 3 giây. AI sửa ảnh thử tối đa 2 lần, cách nhau 5 giây.
- [ ] Chạy 6 hồ sơ của mục 2: `request_body` không đổi so với lần chạy trước.
- [ ] Thử lỗi: đặt sai API key OpenAI tạm thời, chạy 1 hồ sơ. Execution hiển thị node đã thử lại đủ số lần rồi mới báo lỗi, và lỗi được gửi lên Telegram.
- [ ] Thời gian chạy khi không có lỗi không tăng quá 10%.

**Hiện tại (2026-11-20):** Đạt.
- Thử lỗi: gắn credential sai cho WF-06 `Build Passport Curl`. Execution WF-06 lỗi sau **6,47 giây**, khớp với 3 lần thử và 2 lần chờ 3 giây. Bản cũ không có retry thì lỗi gần như ngay. Tin báo lỗi tới Telegram (sau khi sửa A4).
- Thời gian chạy khi không có lỗi: bạn xác nhận không thay đổi.
- So body 4 hồ sơ: không có khác biệt do patch (chi tiết bên dưới).

So body `before` với `after-A`, sau khi đọc thành JSON:

| Hồ sơ | Kết quả | Khác biệt |
|---|---|---|
| TC-01 | giống hệt (24 trường) | — |
| TC-02 | 1 khác biệt | `old_visaType`: `"L"` → không có |
| TC-03 | 2 khác biệt | `old_issuePlace`: `FUJIAN` → `PHUC KIEN`; `fatherBirthDate`: `1979-00-00` → `1979-01-01` |
| TC-05 | giống hệt (41 trường) | — |

Cả 3 khác biệt đều là trường do AI đọc: WF-09 `Extract Old China Visa1` và WF-04C `Extract Family`. A2 chỉ bật retry cho các node này, không đổi prompt hay code xử lý. Vì vậy đây là do AI mỗi lần đọc ra một khác, không phải do patch. Tuy nhiên đây là rủi ro nghiệp vụ, đã ghi thành G1 ở mục 5.

**Rủi ro:** retry gpt-image-2 tốn tiền, vì vậy chỉ thử 2 lần. `Edit Portrait1` đang để chạy tiếp khi lỗi, giữ nguyên cài đặt này.
**Rollback:** tắt "Retry On Fail" ở từng node.

---

### A3 — Telegram gửi curl và báo lỗi

**Ban đầu:** `Send Curl1` và `Send Error1` (WF-20) không có retry và không có cách xử lý khi lỗi. Nếu Telegram lỗi thì WF-13 lỗi và WF14 không chạy. Bốn node gửi ảnh khác đã có retry và chạy tiếp khi lỗi.

**Kỳ vọng**

- [ ] Hai node có retry 3 lần và chạy tiếp khi lỗi, giống 4 node gửi ảnh.
- [ ] TC-01 vẫn nhận được curl như cũ.

**Hiện tại (2026-11-20):** Đạt. Cả 4 hồ sơ đều nhận được curl như trước. Hai node có cùng cấu hình retry và onError với 4 node gửi ảnh đang chạy ổn. Chưa gặp lần Telegram lỗi thật nào để thấy retry chạy, nên khi gặp sẽ ghi thêm vào nhật ký.

**Rollback:** tắt retry và onError.

---

### A4 — Node báo lỗi của WF01-GENERAL bị hỏng (phát hiện khi thử retry, 2026-11-20)

**Ban đầu**
- WF01-GENERAL `Build Error Notification1` dòng 3: `const ctx = $("Validate Input").first().json;`. Trong workflow không có node tên `Validate Input`, chỉ có `Validate Input1`.
- Khi có lỗi, chính node báo lỗi này lỗi theo, với thông báo `Cannot assign to read only property 'name' of object 'Error: Referenced node doesn't exist'` (n8n 2.25.7).
- Hệ quả: lỗi ở bất kỳ đâu từ WF-02 tới WF-13, hoặc lỗi tải thư mục, đều **không có tin báo lên Telegram**. Lỗi chỉ thấy được khi mở n8n.

**Cách sửa:** đổi `$("Validate Input")` thành `$("Validate Input1")`. Chỉ sửa một dòng.

**Kỳ vọng**
- [ ] Chạy lại bài thử retry (credential sai ở WF-06 `Build Passport Curl`). Telegram nhận được tin "❌ LỖI XỬ LÝ HỒ SƠ", có Job, Folder, Visa và nội dung lỗi 401.
- [ ] Execution của WF01-GENERAL kết thúc ở `Mark Execution Failed1` với cùng nội dung lỗi.

**Hiện tại (2026-11-20):** Đạt.
- Đã sửa trực tiếp trên n8n, chạy TC-01 với credential sai. Telegram nhận được: `❌ LỖI XỬ LÝ HỒ SƠ | Job: job-hxxzb1h2 | Folder: XXX/ | Visa: L15 | Bước: Call PDF & Image Preprocessing'1 | Lỗi: Authorization failed - please check your credentials`.
- Hạn chế còn lại: "Bước" chỉ cho biết node của WF01-GENERAL, không cho biết lỗi xảy ra ở workflow con và node nào (lần này là WF-06 `Build Passport Curl`). Ghi thành E5.
- Đã export lại WF01-GENERAL lúc 11:27. So với bản sao lưu: chỉ khác đúng dòng 3 của `Build Error Notification1`, các node và connections khác giữ nguyên.

**Rollback:** không cần, vì bản cũ vốn không chạy được.

---

### B1 — Lưu trữ thư mục gốc 7 ngày thay vì xoá ngay

**Ban đầu**

- WF14 `DELETE` gọi `POST /r2/images/delete` với `{prefix: source_prefix}` ngay sau khi WF-13 gửi curl. Đây là xoá vĩnh viễn.
- `/run` không cần thư mục gốc: nó tải thư mục theo số hộ chiếu (`utils/upload_file.py: ensure_data_folder_downloaded`). Nhưng khi curl hỏng hoặc AI đọc sai, không chạy lại n8n được vì file gốc đã mất.

**Kỳ vọng**

- [ ] Python có thêm endpoint chuyển thư mục: copy toàn bộ prefix nguồn sang prefix đích, so số file và tổng dung lượng, khớp thì mới xoá nguồn. Endpoint chỉ gọi được từ VPS (theo C1).
- [ ] WF14 chuyển `<source_prefix>` sang `_archive/<YYYY-MM-DD_HHMMSS>/<source_prefix>`. Có cả giờ trong đường dẫn để chạy nhiều lần trong ngày không ghi đè lên nhau.
- [ ] Mỗi bucket (`visa-data-phong`, `tai`, `hai`…) có quy tắc Cloudflare R2 Lifecycle: xoá object trong prefix `_archive/` sau 30 ngày (đổi từ 7 ngày, 2026-12-21).
- [ ] Chạy TC-01: thư mục gốc không còn, `_archive/<ngày>/<source_prefix>` có đủ số file như trước.
- [ ] Chuyển lỗi giữa chừng (số file không khớp) thì thư mục nguồn không bị xoá và có báo lỗi lên Telegram.

**Hiện tại (2026-11-20):** đã viết code, chờ triển khai và test.
- Python: thêm `api/r2_archive.py` và endpoint `POST /r2/folders/archive {prefix}` trong `server.py`. Endpoint copy toàn bộ sang `_archive/<YYYY-MM-DD_HHMMSS>/<prefix>`, so số file và tổng dung lượng, khớp mới xoá nguồn. Từ chối khi prefix rỗng, prefix đã nằm trong `_archive/`, hoặc thư mục đích đã có file.
- Unit test: `tests/test_r2_archive.py`, 7/7 đạt (R2 giả lập trong bộ nhớ). Đã kiểm tra thư mục có tên trùng phần đầu (`L15 - AB/` so với `L15 - A/`) không bị đụng tới.
- n8n: `n8n-flow/patched-B/WF14_-_Clear_File_gnqcu6RCLLvFanYw.json`, node `DELETE` đổi tên thành `ARCHIVE` và gọi endpoint mới. Bản gốc lưu ở `backup-2026-11-20-before-B/`.
- WF14 không bật retry, vì chuyển thư mục không chạy lại an toàn được: lần đầu đã chuyển xong mà mất phản hồi thì lần sau báo `source_not_found`. Nếu lỗi, tin báo lỗi sẽ tới Telegram (nhờ A4).

**Rủi ro:** tốn dung lượng R2 trong 7 ngày (ít). Endpoint mới thuộc nâng cấp hệ thống nên áp dụng cả 2 miền.
**Rollback:** cho WF14 gọi lại `/r2/images/delete`.

---

### B2 — Quy trình chạy lại hồ sơ

**Ban đầu:** không có quy trình. Thư mục gốc đã bị xoá nên không chạy lại được. Nếu chạy lại khi thư mục `<số hộ chiếu>/` của lần trước vẫn còn trên R2, file cũ có thể lẫn với file mới. Ví dụ: lần trước AI xếp nhầm một tài liệu vào loại X, lần sau xếp đúng loại Y, nhưng file loại X vẫn nằm đó và `/run` vẫn lấy.

**Kỳ vọng: quy trình sau khi xong B1**

| Bước | Việc                                                                                                                                                | Ai, ở đâu |
| ---- | --------------------------------------------------------------------------------------------------------------------------------------------------- | --------- |
| 1    | Lấy `source_prefix` và số hộ chiếu từ tin curl Telegram của hồ sơ                                                                                   | nhân viên |
| 2    | **Xoá thư mục `<số hộ chiếu>/` trên R2** (bucket của người chạy)                                                                                    | WF-15     |
| 3    | Chuyển `_archive/<ngày>/<source_prefix>` về lại `<source_prefix>`                                                                                   | WF-15     |
| 4    | Chạy lại WF-01 với cùng cấu hình                                                                                                                    | nhân viên |
| 5    | Chạy curl mới. `/run` dùng lại bản nháp COVA cũ (`step_03_draft_person.py` tìm theo tên) và xoá các file đã upload trước khi upload lại (`step_07`) | nhân viên |

- **Nếu hồ sơ lỗi trước WF-13:** thư mục gốc chưa bị chuyển đi, nên chỉ cần làm bước 2 và 4.
- **Thư mục tạm trên máy server không cần dọn tay:** `flows/run_flow.py:272` gọi `cleanup_data_folder()` sau mỗi lần `/run`.

Tiêu chí:

- [ ] Có WF-15 "Rerun Prepare", nhập `api_port`, `source_prefix`, số hộ chiếu và `confirm`, rồi làm bước 2 và 3. Chạy tay như WF-01. Đổi sang form sẽ làm cùng D1.
- [ ] WF-15 từ chối chạy khi số hộ chiếu rỗng hoặc sai định dạng (chỉ nhận 6–12 chữ hoa và số, để không xoá nhầm thư mục khác), khi không có gì để khôi phục, và khi thư mục gốc lẫn bản lưu trữ cùng tồn tại.
- [ ] Mặc định `confirm = false` là chạy thử: chỉ báo số file sẽ xoá và sẽ khôi phục, không thay đổi gì. Phải đặt `confirm = true` mới thực hiện. Kết quả xem ở node `Ket qua` trong n8n, không gửi Telegram vì nhân viên đang chạy tay.
- [ ] Thử với TC-01: chạy lần 1, chạy lại theo quy trình. `request_body` hai lần giống nhau, COVA không sinh bản nháp thứ hai.

**Đã xác nhận (2026-11-20):** thư mục đầu ra trên R2 có tên đúng bằng số hộ chiếu.

**Hiện tại (2026-11-20):** đã viết code, chờ triển khai và test.
- Python: endpoint `POST /r2/folders/restore {prefix, passport_number, confirm}`. Tìm bản lưu trữ mới nhất của thư mục, xoá `<số hộ chiếu>/` (có dấu `/` cuối nên `C1234567/` không đụng tới `C12345678/`), rồi chuyển bản lưu trữ về chỗ cũ. Nếu thư mục gốc vẫn còn (hồ sơ lỗi trước WF-13) thì chỉ xoá thư mục đầu ra. Đã có unit test cho các trường hợp này.
- n8n: `n8n-flow/patched-B/WF-15_Rerun_Prepare.json` là workflow mới gồm 4 node: Start → `Nhap thong tin` → `Restore` → `Ket qua`. Đã chạy thử node `Ket qua` bằng Node với dữ liệu mẫu.

---

### C1 — Hạn chế truy cập server

**Ban đầu**

- `server.py` chạy trên `0.0.0.0`, không có xác thực. Ai trên internet cũng gọi được `/run`, `/r2/images/get`, `/r2/folders/download` (tải zip hộ chiếu), `/r2/images/delete`, `/agency/reassign`…
- **n8n chạy trên Railway** (xác nhận 2026-11-20), server chạy trên VPS `160.250.5.191`. n8n gọi server qua internet, IP của Railway thay đổi.
- Nhân viên chạy curl `/run` từ máy của họ, IP cũng thay đổi.
- Vì vậy không chặn theo IP được. Bản thiết kế đầu (`patched-C`, đổi sang `127.0.0.1`) đã bỏ, chưa từng được import.

**Thiết kế:** mọi lời gọi từ ngoài VPS phải kèm header `X-Api-Key`. n8n và curl của nhân viên dùng chung một khoá, lưu ở biến `VISA_API_KEY` trên Railway và trong `.env` của server. Gọi từ chính VPS (`127.0.0.1`, ví dụ script đồng bộ trạng thái) không cần khoá. `/health` mở cho tất cả.

**Kỳ vọng**

- [ ] Railway có biến `VISA_API_KEY`. `.env` của cả 3 instance có `VISA_API_KEY` cùng giá trị và `ACCESS_GUARD=log`.
- [ ] Import `patched-C2`. Chạy TC-01: hồ sơ chạy bình thường, curl trên Telegram có `-H "X-Api-Key: …"`, Postman import và gửi được.
- [ ] Chạy chế độ `log` 1–2 ngày. Log server không còn dòng `access_guard` từ n8n. Các dòng còn lại là lời gọi từ nơi khác; xem xét từng cái, cái nào hợp lệ (ví dụ link duyệt email `/han-approval/*`) thì thêm vào `ACCESS_PUBLIC_PATHS`.
- [ ] Bật `ACCESS_GUARD=enforce`. Từ máy ngoài, không có khoá: `/r2/folders/download` và `/r2/images/delete` trả 401. Có khoá: chạy bình thường. 4 hồ sơ của mục 2 chạy bình thường.

**Hiện tại (2026-11-20):** đã viết code, chờ triển khai.
- Python: `utils/access_guard.py` cùng middleware trong `server.py`. Cấu hình bằng biến môi trường:
  - `ACCESS_GUARD` = `off` (mặc định) / `log` / `enforce`
  - `VISA_API_KEY`
  - `ACCESS_PUBLIC_PATHS` (mặc định `/health`)
  - `ACCESS_KEY_PATHS` (mặc định `/`, tức mọi đường dẫn)
  - `ACCESS_LOCAL_IPS` (mặc định `127.0.0.1,::1`)
- `tests/test_access_guard.py`: 12 test. Cùng test lưu trữ là 19/19 đạt.
- n8n: `n8n-flow/patched-C2/`, 16 workflow, 23 node; bản gốc ở `backup-2026-11-20-before-C/`.
  - 20 node HTTP gọi server được thêm header `X-Api-Key = {{ $env.VISA_API_KEY }}`. IP giữ nguyên.
  - WF-03 `Match Files To Items1` (tải file bằng code) gửi kèm cùng header.
  - WF-13 `Override Visa Type1` và WF-20 `format curl1` thêm `-H "X-Api-Key: …"` vào curl.
  - Đã chạy thử bằng Node.

**Rủi ro**
- Nếu có workflow n8n khác (không nằm trong bản export) cũng gọi server, khi bật `enforce` nó sẽ bị chặn. Chế độ `log` dùng để tìm ra các workflow này trước.
- Khoá nằm trong tin curl Telegram, nên ai đọc được nhóm chat là có khoá. Chấp nhận được, vì nhóm chat vốn đã có toàn bộ dữ liệu hồ sơ.

**Rollback:** đặt `ACCESS_GUARD=off` rồi khởi động lại server. Các node n8n gửi thêm header cũng không ảnh hưởng gì khi tắt.

---

### C2 — Token Telegram ra biến Railway, gửi thêm vào nhóm của chủ

**Ban đầu**
- Token bot viết cứng trong `generate-id` của từng bản WF-01, và trong biểu thức dự phòng của WF-20 (`Send Curl1`, `Send Error1`). Chat dự phòng là `728598263`.
- Các node gửi ảnh của WF-20 dùng token của **item đầu tiên** cho cả lô.

**Mô hình (bạn xác nhận 2026-11-20)**
- Có 3 nhà: `HAI` (cổng 10000), `PHONG` (20000), `TAI` (30000).
- **Mỗi người**, cả nhân viên lẫn chủ, có **1 bot và 1 nhóm cho mỗi nhà**.
- Nhân viên S chạy hồ sơ ở nhà H: bot S-H gửi vào nhóm S-H, đồng thời bot của chủ cho nhà H gửi một bản vào nhóm của chủ cho nhà H. Mỗi nhóm nhận đủ số ảnh.

**Biến Railway**
- `TELE_PEOPLE` (vd `BAO,HANG,PHONG,ADMIN`), `TELE_HOUSES=HAI,PHONG,TAI`, `TELE_OWNER=ADMIN`
- `TELE_<NGƯỜI>_<NHÀ>_TOKEN` và `TELE_<NGƯỜI>_<NHÀ>_CHAT` cho mỗi người và mỗi nhà
- `TELE_FALLBACK_TOKEN` và `TELE_FALLBACK_CHAT` cho lỗi không xác định được ai chạy

**Cách sửa** (`n8n-flow/patched-C2C3/`, dựng trên `patched-C2` nên vẫn giữ khoá API)
- WF-01: node 2 chỉ ghi `staff` và `house`. Bỏ `chat_token`, `chat_id`, `r2_public_url`.
- WF01-GENERAL `Validate Input1`: lấy bot và nhóm của người chạy, cùng bot và nhóm của chủ cho nhà đó, từ biến Railway. Thiếu biến thì báo rõ tên biến còn thiếu. Bản WF-01 cũ (còn token và chat) vẫn chạy được: dò ra người và nhà qua token hoặc chat.
- WF-20: thêm node `Route To Groups` trước Switch, nhân mỗi tin thành bản cho nhóm người chạy và bản cho nhóm của chủ. Chủ tự chạy thì chỉ gửi 1 lần. 6 node Send dùng `tg_token` và `tg_chat` của từng tin.

**Kỳ vọng**
- [x] Chạy thử bằng Node: nhân viên ở từng nhà, WF-01 cũ, gửi curl, chủ tự chạy, lỗi không rõ người chạy, thiếu biến. Kết quả đúng bot, đúng nhóm. Không còn token, `728598263` hay r2.dev trong các node.
- [ ] Nhân viên chạy TC-01: mọi ảnh, curl và lỗi có mặt ở nhóm của nhân viên (bot của họ) và nhóm của chủ cho nhà đó (bot của chủ).

**Hiện tại:** đã sửa, chờ triển khai.

---

### C3 — r2.dev công khai

**Ban đầu:** WF01-GENERAL bắt buộc phải có `r2_public_url`, nhưng không node nào dùng giá trị này. Server không có `R2_PUBLIC_BASE` (bạn xác nhận 2026-11-20).

**Cách sửa**
- `Validate Input1` bỏ `r2_public_url` khỏi danh sách trường bắt buộc.
- WF-01 bỏ dòng `r2_public_url`.
- Trên Cloudflare, tắt Public Development URL (r2.dev) của từng bucket.

**Kỳ vọng**
- [ ] Đã tắt r2.dev trên mọi bucket. TC-01 chạy bình thường.

**Hiện tại:** đã sửa phần n8n, chờ bạn tắt r2.dev trên Cloudflare.

---

### D1 — WF-01 nhập liệu bằng form

**Ban đầu:** mỗi hồ sơ, nhân viên sửa node 2 và `generate-id` (visa_type, relation, source_prefix…) theo thông tin nhận qua Zalo, rồi chạy tay. Có 3 bản WF-01 cho 3 người. Rủi ro: quên đổi giá trị của hồ sơ trước, sửa nhầm code, hai người sửa cùng lúc.

**Kỳ vọng**

- [ ] Một WF-01 duy nhất chạy bằng Form Trigger có đăng nhập. Form có: người chạy (dropdown), visa_type (dropdown), relation (dropdown theo danh sách cho phép hiện có), source_prefix.
- [ ] Bucket, cổng, chat_id, token lấy từ bảng cấu hình theo người chạy.
- [ ] Tin Telegram đầu tiên in lại các giá trị đã nhập.
- [ ] Mỗi người chạy 1 hồ sơ: `request_body` giống cách chạy cũ.

**Hiện tại:** —

---

### E1, E2, E3

| ID  | Ban đầu                                                                                                                                                                            | Kỳ vọng                                                                             | Hiện tại |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- | -------- |
| E1  | Get Folder Name tính `ready` và `redis_status` nhưng node `Code in JavaScript` không dùng. Khi Redis chưa có dữ liệu, `folder_name` giữ giá trị cũ (chưa xác nhận bằng hồ sơ thật) | Không có dữ liệu hộ chiếu thì gắn cờ hoặc báo lỗi, không lặng lẽ upload sai thư mục | —        |
| E2  | WF-11 `Upload Blank` và `Upload Blank3` chạy tiếp khi lỗi nhưng không gắn cờ                                                                                                       | Upload lỗi thì có cờ trong `validation` và có tin Telegram                          | —        |
| E4  | 4 node upload đặt tên file bằng `Math.random()` (07B `Upload Cu Tru`, 10 `Upload Forgein Visa1`, 11 `Upload Blank`, `Upload Blank3`), nên chưa bật retry được (xem A2)             | Tên file cố định theo thứ tự trang hoặc tên file gốc; sau đó bật retry 3 lần        | —        |
| E3  | `Apply Folder Context` lặp khoảng 9 lần; hàm tìm api_port có ở WF-13, WF-20 và WF14; WF-04D School có 3 nhánh y hệt nhau                                                           | Gom về chỗ dùng chung; `request_body` của 6 hồ sơ không đổi                         | —        |

### W1 — Trang web nhập liệu `/web` (thay node 2 của WF-01 và WF-15)

**Ban đầu:** mỗi hồ sơ, nhân viên sửa code node 2 trong WF-01 của mình (9 bản: người × nhà) rồi chạy tay. Muốn chạy lại thì sửa WF-15 bằng tay.

**Bạn chốt (2026-11-20)**
- Trang chạy trong server Python ở instance 10000.
- Mỗi người 1 tài khoản, chọn nhà trong form.
- Thư mục R2 gõ tay.
- Gửi xong chỉ báo "đã gửi", kết quả xem qua Telegram.
- Có tab chạy lại hồ sơ.
- Loại visa gồm `L, M, Q1, Q2, F, X1, X2, S2` và một ô số ngày.
- Tạm dùng HTTP trong nội bộ.

**Cách làm**
- DB: bảng `web_users` (mật khẩu băm pbkdf2, `api_key` riêng). Script `scripts/web_user.py` để thêm, khoá, mở tài khoản.
- `services/web_portal.py`:
  - Kiểm tra form: L bắt buộc 15 hoặc 30; X1 lớn hơn 180; X2 từ 1 đến 180; M và F chỉ nhận 15, 30 hoặc 90; Q1 và Q2 bắt buộc chọn quan hệ.
  - Ghép `visa_type` = mã loại + số ngày (`L30`, `Q2180`).
  - Dựng payload giống node 2 của WF-01, trong đó `staff` lấy từ tài khoản, không lấy từ trình duyệt.
  - Gọi webhook n8n kèm `VISA_API_KEY`.
  - Chạy lại: gọi `/r2/folders/restore` của instance ứng với nhà, qua `127.0.0.1`.
- `server.py`: `GET /web`, `POST /web/login` (khoá 10 phút sau 5 lần sai), `GET /web/me`, `POST /web/start`, `POST /web/rerun`. Lớp chặn truy cập mở `/web`; các thao tác tự kiểm tra khoá riêng của người dùng.
- `web/index.html`: một trang, không thư viện ngoài, dùng được trên điện thoại.
- n8n: workflow mới `WF-00 Web Start` (Webhook `POST /webhook/visa-start` → kiểm tra `X-Api-Key` → trả `{ok, job_id}` → gọi WF01-GENERAL), file ở `n8n-flow/patched-web/`.

**Kỳ vọng**
- [x] Unit test: 14 test cho form, payload, mật khẩu và endpoint. Cùng các test cũ là 34/34 đạt. Mã JavaScript của trang và của WF-00 đã chạy thử.
- [ ] Mỗi nhân viên đăng nhập, gửi 1 hồ sơ. Telegram nhận đúng như khi chạy bằng WF-01.
- [ ] Tab chạy lại: Kiểm tra rồi Thực hiện với một hồ sơ đã chạy xong.
- [ ] Sai mật khẩu 5 lần thì bị khoá 10 phút. Gọi `/web/start` mà không có khoá thì trả 401.

**Bổ sung (2026-11-20): tải thư mục lên và theo dõi tiến độ**
- Tải thư mục: chọn thư mục trên máy, trang tự điền tên thư mục R2. Khi bấm Gửi, trang hỏi `/web/folder-stat`; nếu thư mục trên R2 đã có file thì hỏi lại trước khi tải thêm. Tải mỗi lúc 3 file qua `/web/upload`. Server chuyển tiếp sang `/r2/images` của instance ứng với nhà, giữ nguyên đường dẫn và tên file gốc, kể cả tên có dấu. Thêm `/r2/folders/stat` (`api_stat_r2_folder`).
- Tiến độ: bảng `web_jobs`. n8n báo về `/web/progress` (khoá chung) ở các mốc:
  - `files_loaded`: WF01-GENERAL, sau `Assign Document IDs1`
  - `classifying`: WF-04, ngay sau trigger
  - `processing`: WF-04, sau `Merge2`
  - `building`: WF-12, ngay sau trigger
  - `done`: WF-13, sau khi gửi Telegram
  - `error`: WF01-GENERAL `Build Error Notification1` và WF-13 `Skip1`
- Trang hỏi `/web/job/<id>` mỗi 3 giây, đồng hồ đếm giây chạy liên tục. Tải lại trang vẫn theo dõi tiếp được.
- 7 node n8n mới chạy song song với luồng chính: chỉ chạy một lần, lỗi thì bỏ qua, không đổi node nào có sẵn. File ở `n8n-flow/patched-progress/` (WF01-GENERAL, WF-04, WF-12, WF-13), bản gốc ở `backup-2026-11-20-before-progress/`.
- Test: 41/41 đạt (gồm luồng tiến độ, tải file, quyền xem job). Đã thử các biểu thức của node báo tiến độ bằng Node.

**Bổ sung (2026-11-20): quan hệ rõ ràng và chạy curl trên web**
- Quan hệ: thay danh sách cũ (`spouse` → "VO CHONG"…) bằng nhãn có giới tính và chiều mời, kèm ví dụ: `CHONG` (chồng mời vợ), `VO` (vợ mời chồng), `BO`, `ME`, `CON TRAI`, `CON GAI`, `CON RE`, `CON DAU`, `BO VO`, `ME VO`, `BO CHONG`, `ME CHONG`, `ANH TRAI`, `CHI GAI`, `EM TRAI`, `EM GAI`, `ONG/BA NOI/NGOAI`, `CHAU NOI/NGOAI`, `HO HANG`. Với S2 thêm `CHONG SAP CUOI` và `VO SAP CUOI`, đưa lên đầu danh sách. Mọi nhãn đều có trong bảng tiếng Trung của server (`INVITER_RELATION_ZH_SOUTH`), trừ `HO HANG` (vẫn gửi nguyên như trước). Ô quan hệ là ô gõ để lọc, không phân biệt dấu ("chong" ra "Chồng — chồng mời vợ").
- WF-12 `5. Companion / Special / Visit1`: ngoài các khoá cũ của WF-01, nhận thêm nhãn viết hoa không dấu do web gửi và dùng nguyên vào curl. Sửa trên bản `patched-progress`, nên vẫn giữ node báo tiến độ.
- Tab "Chạy curl": dán curl → trang đọc cổng và JSON (hiểu cả `'`, `'''` và lệnh nhiều dòng) → sửa JSON → Chạy. Server gọi `/run` của instance theo cổng, luôn qua `127.0.0.1`, không dùng địa chỉ máy trong curl. Trang hiện đồng hồ trong lúc chạy và kết quả trả về.
- Test 44/44 đạt.

**Hiện tại (2026-11-20):** đã code, chờ triển khai.

---

### W2 — Thống kê số bộ cho admin

**Ban đầu:** `visa_registrations` không ghi ai làm hồ sơ. Curl `/run` (WF-13) chỉ có `agency_code`, `is_vip`, `source_prefix`. `web_jobs` có người làm nhưng chỉ cho hồ sơ khởi chạy từ web, không nối được với bản ghi hồ sơ, và n8n chạy xong chưa chắc `/run` đã chạy. Mỗi nhà một DB, nên không có chỗ nào xem chung được.

**Bạn chốt (2026-11-20)**
- Một bộ tính **một lần**, cho **người chạy đầu tiên**. Chạy lại cùng `first_applyid` không đổi người, không tính thêm.
- Ngày của bộ là ngày tạo bản ghi (`created_at`, giờ Việt Nam).
- "Quản lý hồ sơ" tạm thời chỉ cần xem, tìm và lọc.

**Cách làm**
- Cột mới `visa_registrations.staff_code` và `job_id`. Người đã ghi thì giữ nguyên (`set_visa_registration_owner`, và `create_visa_registration` khi gặp bản ghi đã có).
- `staff` chỉ có ở WF01-GENERAL (`Validate Input1`), không đi xuống các workflow con; còn `job_id` thì đi tới WF-13. Nên không kéo `staff` qua các workflow, mà nối qua `job_id`:
  - **WF01-GENERAL** `Progress: files`: gửi thêm `staff`, `house`, `visa_type`, `source_prefix`. Server tạo dòng `web_jobs` cho cả lần chạy từ WF-01 (`username` rỗng; lần chạy từ web thì giữ dòng cũ).
  - **WF-13** `Build API Request Body1`: thêm `job_id` vào body curl.
  - `/run`: người làm = `staff_code` của `job_id` trong `web_jobs`; không tìm thấy thì lấy `staff` trong body.
- `/web/run` (tab Chạy curl): curl nào chưa có `staff` thì thêm người đang đăng nhập. Dùng cho curl cũ (chưa có `job_id`).
- Bản sửa: `n8n-flow/patched-W2/`, bản gốc (export 19:24) ở `backup-2026-11-20-before-W2/`. Chỉ 2 node đổi, connections giữ nguyên; đã chạy thử cả 2 bằng Node.
- Curl cũ chạy bằng Postman (không có `job_id`, không có `staff`) thì hồ sơ hiện "Không rõ".
- `database/crud/admin_report.py`: đếm theo ngày × người × nhà (tổng, nháp, đang xử lý, đã duyệt, từ chối/huỷ), danh sách hồ sơ có phân trang. Đọc **mọi nhà**, chỉ đọc.
- Endpoint `GET /web/admin/options`, `/web/admin/stats`, `/web/admin/records`, chỉ tài khoản `staff_code = ADMIN` (người khác nhận 403).
- Tab **Quản trị** trên `/web` (chỉ hiện với ADMIN):
  - Lọc từ ngày, đến ngày, người, nhà, loại visa; nút nhanh Hôm nay / Hôm qua / 7 ngày / Tháng này / Tháng trước.
  - Ô số tổng, bảng theo người (bấm vào một người để lọc theo người đó), bảng ngày × người.
  - Danh sách hồ sơ: tìm theo số hộ chiếu, tên, mã hồ sơ; lọc trạng thái; 50 dòng mỗi trang.
- Hồ sơ cũ không có người làm, hiện "Không rõ", lọc được riêng.

**Kỳ vọng**
- [x] Unit test (`tests/test_house_db.py`, `test_web_portal.py`): chỉ ADMIN vào được, bộ lọc ngày/người/nhà/loại/tìm kiếm, người chạy đầu được giữ, tra người làm theo `job_id`, WF-01 đăng ký job qua `/web/progress`. 68/68 đạt.
- [ ] Sau khi import `patched-W2`: mỗi nhân viên chạy 1 hồ sơ từ web và 1 từ WF-01, chạy curl bằng Postman. Tab Quản trị hiện đúng người, đúng nhà, đúng ngày.
- [ ] Chạy lại một hồ sơ đã có bằng tài khoản khác: số bộ không tăng, người làm không đổi.
- [x] Tài khoản nhân viên (từ 2026-12-03): có tab Quản trị, chỉ xem và lọc hồ sơ của mình; server luôn ép `staff` = mã của tài khoản ở `/web/admin/options`, `/stats`, `/records`. Nhân viên bấm được Đồng bộ và Nhập token của từng nhà (đồng bộ cả nhà như ADMIN), kết quả chỉ trả hồ sơ của họ. Biểu đồ, lời lãi, danh sách không tìm thấy / xoá vẫn trả 403 (`tests/test_house_db.py`, `test_admin_sync.py`).

**Triển khai:** Python (cùng bước 1 của W3) trước, rồi import 2 file trong `n8n-flow/patched-W2/`. Nếu import n8n trước, server cũ bỏ qua các trường mới, không lỗi.

**Hiện tại (2026-11-20):** đã triển khai (server, `patched-W2` gồm WF01-GENERAL, WF-13, WF-_Extracted_INFO). Chờ chạy các bài test ở trên.

---

### W3 — Gộp 3 DB về 1 DB

**Ban đầu** (env thật bạn đưa, 2026-11-20): cùng một Postgres trên VPS, mỗi nhà một DB:

| Nhà | Cổng | DB | Miền | Dùng riêng |
|---|---|---|---|---|
| HAI | 10000 | `visa_db` | Bắc | `web_users`, `web_jobs` (trang web chạy ở đây) |
| PHONG | 20000 | `visa_db_phong` | Bắc | IMAP duyệt HAN (`han_approval_jobs`) |
| TAI | 30000 | `visa_db_tai` | Nam | Sheet đại lý (`agencies`) |

Các việc chạy nền (sync trạng thái, duyệt HAN, sheet đại lý, xoá theo hộ chiếu) đọc toàn bộ bảng, dùng token và tài khoản của nhà đó.

**Bạn chốt:** gộp về 1 DB, mỗi dòng có mã nhà. `agencies` tách theo nhà (chỉ miền Nam dùng thật).

**Cách làm**
- `database/house.py`: nhà của instance lấy từ `HOUSE` trong `.env`; không có thì theo `PORT` (10000 HAI, 20000 PHONG, 30000 TAI).
- Cột `house` trong `visa_registrations`, `han_approval_jobs`, `agencies`. `agencies` đổi khoá duy nhất từ `code` sang `(house, code)`; MB và CHUNG được tạo cho từng nhà khi server khởi động.
- **Mọi hàm** trong `database/crud/visa_registration.py`, `agency.py`, `approval_print_job.py` tự lọc `house = <nhà của instance>`. Chỗ gọi không phải tự lọc nên không quên được. Test kiểm tra từng hàm đều có điều kiện nhà. Ghi đè bản ghi của nhà khác (trùng `first_applyid`) bị từ chối.
- Khi khởi động, các dòng chưa có nhà được gán cho nhà của instance, **chỉ khi** bảng chưa có dòng của nhà khác (tức DB vẫn là DB riêng). Trong DB chung thì không gán.
- `scripts/merge_databases.py`:
  - Đọc 3 DB nguồn (chỉ đọc, không sửa).
  - Báo lỗi và dừng nếu trùng `first_applyid`, `application_code`, `han_code`, `username`, `api_key`, `job_id` giữa các nhà.
  - Chép vào DB đích trong một transaction, cấp id mới, map lại `agency_id` theo mã đại lý.
  - So số dòng theo từng nhà giữa nguồn và đích.
  - Mặc định chạy thử rồi huỷ; thêm `--apply` mới ghi.

**Các bước triển khai** (làm theo thứ tự)
1. `git pull` code mới, khởi động lại cả 3 instance. Thêm `HOUSE=HAI`, `HOUSE=PHONG`, `HOUSE=TAI` vào 3 file `.env` (không thêm thì lấy theo `PORT`). Lúc này mỗi nhà vẫn dùng DB riêng, các dòng cũ được gán nhà.
2. Tạo DB đích trống: dùng `--create` ở bước 3 (script tự tạo `visa_main` nếu chưa có).
3. Chạy thử: `$env:ENV_FILE = ".env"; python scripts\merge_databases.py --target visa_main --create`. Mọi dòng `[check]` phải `OK`.
4. **Dừng cả 3 instance** (để không có hồ sơ mới ghi vào DB cũ trong lúc gộp), rồi chạy lại lệnh ở bước 3 kèm `--apply`.
5. Đổi `POSTGRES_DB=visa_main` trong cả 3 file `.env`, khởi động lại.
6. Giữ 3 DB cũ ít nhất 2 tuần để quay lại nếu cần: chỉ cần đổi `POSTGRES_DB` về DB cũ, nhưng hồ sơ phát sinh sau bước 5 sẽ chỉ có trong `visa_main`.

**Kỳ vọng**
- [x] Unit test: mọi hàm CRUD đều lọc theo nhà; khởi động không gán nhầm dòng của nhà khác; script phát hiện mã trùng giữa các nhà. 66/66 đạt. SQL đã chạy qua bộ parser của Postgres (`pglast`). Chưa chạy trên Postgres thật vì máy này không có.
- [x] Bước 3 trên VPS: mọi dòng `[check]` OK (gộp với `--han-keep HAI`, bạn báo 2026-11-20).
- [ ] Sau bước 5: sync trạng thái của mỗi nhà chỉ chạy hồ sơ của nhà đó (log `[sync_draft] loaded status=draft count=...` bằng số trước khi gộp).
- [ ] PHONG duyệt HAN, TAI ghi sheet đại lý vẫn chạy như cũ.
- [ ] Tab Quản trị thấy hồ sơ của cả 3 nhà.

**Hiện tại (2026-11-20):** đã gộp vào `visa_main` (bạn báo OK). Chờ kiểm tra sync, HAN, sheet đại lý và tab Quản trị sau khi gộp.

---

### F1 — Dựng VPS mới

**Ban đầu:** n8n cài trực tiếp trên VPS. Server Python cài bằng `scripts/install_tasks.ps1`. Chưa có tài liệu đầy đủ để dựng VPS mới: cài n8n, Redis, Postgres, import workflow, credential, biến môi trường, Word.

**Kỳ vọng:** sẽ chi tiết sau đợt C (C1 đã đổi cách n8n gọi server). Mục tiêu là dựng xong VPS mới theo một danh sách kiểm tra mà không phải hỏi ai.

**Hiện tại:** —

---

### G1 — AI đọc cùng một giấy tờ mỗi lần ra kết quả khác (phát hiện khi test đợt A)

**Ban đầu:** chạy cùng một hồ sơ hai lần, 3/4 trường hợp các trường do AI đọc ra khác nhau:

| Hồ sơ | Trường | Lần 1 | Lần 2 | Rủi ro |
|---|---|---|---|---|
| TC-02 | `old_visaType` | `L` | không có | Có `haveChinaVisaFlag = true` mà thiếu loại visa cũ |
| TC-03 | `old_issuePlace` | `FUJIAN` | `PHUC KIEN` | Cùng một nơi cấp nhưng lúc tiếng Anh, lúc tiếng Việt không dấu |
| TC-03 | `fatherBirthDate` | `1979-00-00` | `1979-01-01` | Giấy tờ có thể chỉ ghi năm. Một lần để `00-00`, một lần tự điền `01-01` |

**Quyết định của bạn (2026-11-20), áp dụng cả 2 miền:**
1. Nơi cấp ở Trung Quốc ghi pinyin (`FUJIAN`). Nơi cấp ở Việt Nam giữ tiếng Việt (`HA NOI`, `TP HO CHI MINH`, `DA NANG`).
2. Ngày sinh chỉ có năm, hoặc ngày/tháng ghi `00`, thì điền `yyyy-01-01`.
3. Thiếu `old_visaType` thì người duyệt tự điền, không chặn hồ sơ.

**Cách sửa** (bản gốc là `n8n-flow/patched-A/`, bản đã sửa ở `n8n-flow/patched-G1/`):
- WF-09 `Extract Old China Visa1`: prompt trước đây yêu cầu AI dịch mọi nơi cấp sang tiếng Việt, đó là lý do có `PHUC KIEN`. Nay nơi cấp ở Việt Nam giữ tiếng Việt; nơi cấp ở Trung Quốc giữ pinyin như in trên visa, không dịch.
- WF-09 `Parse China Visa Result1`: thêm bảng đổi tên Hán Việt sang pinyin cho khoảng 40 tỉnh và thành phố (`PHUC KIEN` → `FUJIAN`, `QUANG CHAU` → `GUANGZHOU`…), để vẫn đúng khi AI không theo prompt. Bỏ qua các tên trùng với tỉnh Việt Nam như `HA NAM` và `SON TAY`. Giữ mặc định `HA NOI` khi trống, đúng như yêu cầu trước đây.
- WF-04C `normal date`: ngày hoặc tháng `00` thì đổi thành `01`.

**Kỳ vọng**
- [ ] Đã chạy thử code bằng Node: `PHUC KIEN`, `Phúc Kiến`, `FUJIAN` → `FUJIAN`; `Quảng Châu` → `GUANGZHOU`; `HA NOI`, `TP HO CHI MINH`, `DA NANG` giữ nguyên; `00/00/1979`, `1979-00-00`, `1979` → `1979-01-01`; `05/03/1979` → `1979-03-05`.
- [ ] Chạy TC-03 hai lần: `old_issuePlace = FUJIAN` cả hai lần, `fatherBirthDate = 1979-01-01` cả hai lần.
- [ ] Chạy TC-02: `old_issuePlace = TP HO CHI MINH` giữ nguyên.
- [ ] TC-01 và TC-05: body giống bản `before`, trừ các trường AI đọc.

**Hiện tại (2026-11-20):** đã sửa, đã chạy thử code bằng Node (tiêu chí đầu đạt), chờ import và chạy hồ sơ thật. Chỉ 3 node trên bị đổi, connections giữ nguyên.

---

### G2 — Giấy 停留 bị nhận là visa cũ (phát hiện khi test G1, 2026-11-20)

**Ban đầu**
- Hồ sơ có 2 tem: một visa L thật (MRZ `VLCHN…`, cấp tại 胡志明市 năm 2025) và một giấy **停留** (gia hạn lưu trú, cấp tại 福建 ngày 2026-08-11, số đỏ XXX, MRZ `VTCHN…`).
- Giấy 停留 có tiêu đề "中华人民共和国签证 / VISA", nên AI xếp vào `china_visa`. `Validate Classification` của WF-04 chỉ nhận `R<CHN` là giấy cư trú, còn mọi MRZ bắt đầu bằng `V` có `CHN` thì ép thành visa.
- Hệ quả: giấy 停留 thành "visa cũ" và được chọn vì có ngày cấp mới nhất. Telegram báo "ẢNH HỘ CHIẾU TRUNG QUỐC CŨ", nơi cấp ra `FUJIAN`. Theo quy ước, giấy này là giấy cư trú, chỉ dùng khi không có visa cũ.
- Logic giấy cư trú vẫn còn đầy đủ: WF-04 phân loại, WF-05 chuyển sang WF-09, WF-09 tách prompt và parse, `Pick Latest China Visa` ưu tiên visa và chỉ gắn thêm cờ giấy cư trú, WF-12 và Python xử lý tiếp. Chỉ có bước nhận diện giấy 停留 bị thiếu.

**Cách sửa** (`n8n-flow/patched-G2/`)
- WF-04 `Validate Classification`: MRZ bắt đầu bằng `VT` và có `CHN` thì luôn là `china_residence_permit`. Kiểm tra này chạy trước nhánh `V` → visa.
- WF-04 `Build Classification Prompt`: STEP 0 thêm mô tả giấy 停留 (MRZ `VT…`, dải loại ghi 停留, các ô Entries/Valid for Entry/Duration là N/A, ghi chú "Permitted to stay until").
- WF-09 `Extract Old China Visa1`: prompt giấy cư trú nói rõ có cả giấy 停留; `validUntil` lấy từ ghi chú "本次允许停留至…". File WF-09 này đã gồm cả phần sửa của G1.

**Kỳ vọng**
- [x] Chạy thử bằng Node: `VTCHN…` (AI nói visa hoặc unknown) → `china_residence_permit`; `VLCHN…`, `V<CHN` → `china_visa` như cũ; `R<CHN` → giấy cư trú; `P<VNM` → hộ chiếu; `VTKOR` không bị đổi.
- [ ] Chạy lại hồ sơ này: Telegram báo "ẢNH GIẤY CƯ TRÚ TRUNG QUỐC" cho giấy 停留, số XXX. Visa cũ là L, số XXX, nơi cấp `TP HO CHI MINH`, ngày cấp 2025-01-15.

**Hiện tại:** —

---

### W4 — Khai nhiều thư mục liên tiếp, hàng chờ curl (ghi 2026-11-24, chưa làm)

**Ban đầu:** mỗi lần chỉ làm được 1 hồ sơ:
1. Tab **Khởi chạy hồ sơ** (phần 1): chọn / kéo 1 thư mục → Gửi → chờ n8n chạy xong → có curl, trang tự chuyển curl sang tab **Chạy curl**.
2. Tab **Chạy curl** (phần 2): Đọc curl → Chạy → chờ kết quả.

Muốn làm thư mục tiếp theo phải chờ xong cả 2 phần. Nếu đang chạy curl mà một hồ sơ khác vừa có curl thì curl mới đè lên ô curl (hoặc phải hỏi ghi đè), dễ mất / lẫn.

**Đã chốt (2026-11-24):**
1. Phần 1 chạy **nối tiếp**, không song song.
2. Hàng chờ curl **riêng từng người** (theo tài khoản đăng nhập).
3. Mỗi thư mục là **một lần khai mới**: người dùng chọn nhà, loại visa, số ngày, quan hệ… riêng cho từng thư mục như hiện nay (không dùng lựa chọn chung). Khác hiện nay ở chỗ: không phải chờ phần 2 xong mới khai thư mục tiếp; curl có khi phần 2 đang bận thì **vào hàng chờ**.
4. Hàng chờ **lưu DB, dạng nháp** (tải lại trang, đổi máy vẫn còn), có **nút xoá**.

**Kỳ vọng:**
1. Tab **Khởi chạy hồ sơ**: thư mục trước đã chạy xong phần 1 (đã có curl) thì khai và Gửi được thư mục tiếp theo ngay, không chờ curl của thư mục trước chạy xong ở phần 2. Đang có thư mục chạy phần 1 thì thư mục mới **chờ tới lượt** (nối tiếp), trang báo rõ "đang chờ thư mục X".
2. Tab **Chạy curl**, khi một hồ sơ vừa có curl:
   - Ô curl trống và không có curl nào đang chạy → điền thẳng vào ô curl như hiện nay.
   - Đang chạy curl khác, hoặc ô curl đang có curl chưa chạy → **đưa vào hàng chờ** (list ở trên ô curl), không đè.
3. Hàng chờ:
   - Mỗi dòng: họ tên / thư mục, số hộ chiếu, loại visa, nhà, giờ có curl.
   - Bấm 1 dòng → curl vào ô curl (Đọc curl, hiện ảnh hộ chiếu / chân dung như hiện nay) và **bỏ khỏi hàng chờ**. Không tự chạy; người dùng bấm Chạy.
   - Nút **Xoá** từng dòng (có xác nhận).
   - Chỉ thấy hàng chờ của chính mình.
4. Lưu DB: bản ghi nháp theo người (có thể dùng `web_jobs`, đã có cột `curl`, thêm trạng thái "trong hàng chờ" / "đã lấy ra" / "đã xoá"). Tải lại trang hay đăng nhập máy khác vẫn thấy hàng chờ.
5. Luồng 1 thư mục hiện nay không đổi khi hàng chờ trống.

**Hiện tại:** —

---

## 6. Nhật ký

| Ngày       | ID    | Việc                                                                                                                                                                                                                                                                                                             | Hồ sơ test | Kết quả            | Ghi chú                                            |
| ---------- | ----- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------- | ------------------ | -------------------------------------------------- |
| 2026-11-20 | —     | Chụp mốc ban đầu (mục 1), lập file theo dõi                                                                                                                                                                                                                                                                      | —          | —                  |                                                    |
| 2026-11-20 | A1–A3 | Sửa trên export 09:04 (bạn xác nhận là bản mới nhất): 37 thay đổi trong 18 workflow. Bản gốc lưu ở `n8n-flow/backup-2026-11-20-before-A/`, bản đã sửa ở `n8n-flow/patched-A/`. Đã kiểm tra: chỉ các node trong danh sách bị đổi, connections giữ nguyên; code A1 chạy thử bằng Node, dữ liệu có `'` đọc lại khớp | chưa       | Chờ import và test | 4 node upload tên ngẫu nhiên chuyển sang E4        |
| 2026-11-20 | —     | Chốt bộ hồ sơ test: TC-01, 02, 03, 05. TC-04 và TC-06 bỏ qua vì chưa có hồ sơ                                                                                                                                                                                                                                    | —          | —                  | A1 đổi cách sửa sang `'` vì nhân viên dùng Postman |
| 2026-11-20 | A1–A3 | Đã import `patched-A`, chạy 4 hồ sơ trước và sau, so body | TC-01, 02, 03, 05 | A1 gần đạt; A2, A3 không thấy lỗi do patch | TC-02 có `Hua'an Xian` thật. Có 3 khác biệt do AI, ghi thành G1. Còn chờ: thử Postman, thử API key sai, thời gian chạy |
| 2026-11-20 | A2, A4 | Thử retry: gắn credential sai cho WF-06 `Build Passport Curl` | TC-01 | Lỗi đi tới WF01-GENERAL, nhưng `Build Error Notification1` hỏng | Phát hiện A4: gọi `$("Validate Input")` trong khi node tên `Validate Input1`, nên không có tin báo lỗi Telegram |
| 2026-11-20 | A4 | Sửa `$("Validate Input1")` trực tiếp trên n8n, chạy lại bài thử | TC-01 | Đạt: Telegram nhận được tin lỗi | Tin chưa ghi node gây lỗi → E5 |
| 2026-11-20 | A2, A3 | Đo retry: WF-06 lỗi sau 6,47 giây. Thời gian chạy bình thường không đổi | TC-01 | **Đạt. Đóng đợt A** (A1–A4) | Còn lại G1 chờ bạn quyết định nghiệp vụ |
| 2026-11-20 | G1 | Bạn quyết định: `old_issuePlace` dùng dạng `FUJIAN`; ngày sinh chỉ có năm điền `yyyy-01-01`; thiếu `old_visaType` thì người duyệt tự điền | — | — | Chưa sửa |
| 2026-11-20 | B1, B2 | Viết `api/r2_archive.py`, 2 endpoint, `tests/test_r2_archive.py` (7/7 đạt), `patched-B/` (WF14 sửa, WF-15 mới) | — | Chờ triển khai | Thứ tự triển khai: Python → quy tắc Lifecycle → import n8n |
| 2026-11-20 | G1 | Sửa WF-09 (prompt và bảng đổi tên nơi cấp) và WF-04C (ngày `00`) trên bản `patched-A`. Kết quả ở `patched-G1/` | — | Đã chạy thử bằng Node, chờ hồ sơ thật | Bạn quyết định áp dụng cả 2 miền |
| 2026-11-20 | G1, G2 | Bạn chạy G1: nơi cấp ra `FUJIAN`, đúng định dạng. Phát hiện G2: giấy 停留 bị nhận là visa cũ. Sửa WF-04 và WF-09, kết quả ở `patched-G2/` | hồ sơ có giấy 停留 | G1 đúng định dạng; G2 chờ test | WF-09 dùng bản trong `patched-G2/`, không dùng `patched-G1/` |
| 2026-11-20 | A, B, G1, G2 | Kiểm tra bản export 12:39: đủ các bản sửa A, B (gồm WF-15 mới), G1, G2 | — | Đã import | Bản export không có WF-01 phong và tai |
| 2026-11-20 | C1 | Viết `utils/access_guard.py` cùng middleware (10 test), `patched-C/` (23 node) | — | Chờ triển khai | Triển khai theo thứ tự: Python (mặc định off) → biến môi trường n8n và import → `log` → đọc log → `enforce` |
| 2026-11-20 | B1, B2, G1, G2 | Bạn triển khai và test | TC-03, hồ sơ có giấy 停留 | **Đạt** | Bạn báo "kết quả ok hết" |
| 2026-11-20 | C1 | Phát hiện n8n chạy trên Railway, không cùng VPS với server, nên cách chặn theo `127.0.0.1` không dùng được | — | **Không import `patched-C/`** | Thiết kế lại: n8n gửi `X-Api-Key` cho mọi lời gọi server |
| 2026-11-20 | C1 | Thiết kế lại cho Railway: dùng khoá `VISA_API_KEY` cho mọi lời gọi từ ngoài. Python 12 test; `patched-C2/` (23 node). Đã xoá `patched-C` | — | Chờ triển khai | Railway đã có `N8N_ENCRYPTION_KEY` và cho phép đọc biến môi trường, bạn đã restart thử thành công |
| 2026-11-20 | C2, C3 | Token Telegram chuyển ra biến Railway; mỗi tin gửi cả nhóm nhân viên và nhóm nhà của chủ; bỏ bắt buộc `r2_public_url`. Kết quả `patched-C2C3/` (dựng trên `patched-C2`) | — | Chờ triển khai | D1 bỏ, vì sẽ làm trang web nhập liệu sau cùng |
| 2026-11-20 | C2 | Làm lại theo mô hình mỗi người 1 bot và 1 nhóm cho mỗi nhà (HAI 10000, PHONG 20000, TAI 30000); bản sao cho chủ gửi bằng bot của chủ cho nhà đó | — | Chờ triển khai | Thay bản `patched-C2C3` trước, bản đó dựng theo kiểu bot theo nhà |
| 2026-11-20 | C2 | Đổi 10 bản WF-01 (BAO, HANG, LONG mỗi người 3 nhà, chưa có BAO-TAI; ADMIN nhà PHONG và TAI) sang `staff` và `house`; dò người và nhà theo bot trước, theo chat sau (chat của mỗi người giống nhau ở cả 3 nhà). Kết quả `patched-WF01/` (12 file), bản gốc ở `backup-2026-11-20-before-WF01/` | — | Chờ import | Danh sách biến điền sẵn ở `n8n-flow/railway-tele-vars.txt` (có token, xoá sau khi dán) |
| 2026-11-20 | C1, C2, C3 | Bạn đã import, bật `ACCESS_GUARD=enforce`, tắt r2.dev, kiểm tra Telegram | — | **Đạt. Đóng đợt C** | |
| 2026-11-20 | E1, E2, E4, E5 | Sửa trên export 15:31. Kết quả `patched-E/` (5 workflow, 6 node), bản gốc ở `backup-2026-11-20-before-E/`. **E5:** tin lỗi có link tới execution (biến `N8N_EDITOR_BASE_URL` hoặc `WEBHOOK_URL`, không có thì ghi Execution ID). **E1:** Get Folder Name dừng và báo rõ khi chưa có thư mục hộ chiếu, thay vì upload sai chỗ. **E4:** tên file cố định theo `document_id` (hoặc job và vị trí item) cho 4 node upload, rồi bật retry 3 lần. **E2:** WF-11 bỏ chế độ chạy tiếp khi lỗi, upload lỗi sau 3 lần thử thì dừng và báo lỗi | — | Chờ test | Đã chạy thử bằng Node: tên file giữ nguyên khi retry, link execution đúng, E1 báo lỗi khi thiếu Redis |
| 2026-11-20 | C2 (sửa lỗi) | Bạn báo: nhóm admin không nhận được curl (ảnh thì có). Nguyên nhân: WF-20 `format curl1` chỉ xử lý `$input.first()` và trả về 1 item, nên bản cho admin từ `Route To Groups` bị bỏ. Sửa thành xử lý mọi item. Kết quả `patched-curl-fix/` | Node: 2 item vào, ra 2 tin curl | Chờ import | Các node khác của WF-20 giữ nguyên |
| 2026-11-20 | E1, E2, E4, E5 | Bạn đã import `patched-E` và `patched-curl-fix`, test xong | — | **Đạt. Đóng đợt E** | |
| 2026-11-20 | E3 | Bỏ. Cụm `Has Folder Context?` + `Apply Folder Context` (7 chỗ trong WF-04E, WF-04I, WF-COMMON Merge) là tối ưu có chủ ý (PERF-D): WF-04 đọc Redis một lần rồi gắn sẵn `folder_ctx`, nên không phải gọi `Get Folder Name` kèm ảnh. Gom về một workflow con sẽ làm mất tối ưu này. Các chỗ lặp còn lại (XNH/XJW, `getText`, `safeParse`…) lợi ích nhỏ, n8n không cho dùng chung code | — | Bỏ | Không đề xuất lại |
| 2026-11-20 | W1 | Code trang `/web`: bảng `web_users`, `services/web_portal.py`, 5 endpoint, `web/index.html`, `scripts/web_user.py`, WF-00 Web Start (`n8n-flow/patched-web/`). 34/34 test đạt | — | Chờ triển khai | F1 để sau cùng |
| 2026-11-20 | W1 | Thêm tải thư mục lên R2 từ trang web, theo dõi tiến độ có đồng hồ (bảng `web_jobs`, 7 node báo tiến độ trong n8n) | — | Chờ triển khai | 41/41 test đạt |
| 2026-11-20 | W1 | Quan hệ có giới tính và chiều mời (ô gõ để lọc; S2 ưu tiên sắp cưới); WF-12 nhận nhãn từ web; tab "Chạy curl" kiểu Postman | — | Chờ triển khai | 44/44 test đạt |
| 2026-11-20 | W1 | Vùng kéo thả thư mục lớn, đổi màu khi rê file vào. Chạy xong, trang tự lấy curl (WF-13 `Progress: done` gửi kèm `curl`, lưu ở cột `web_jobs.curl`), chuyển sang tab "Chạy curl" và hiện thông báo. Tab curl không còn ô chọn nhà, lấy nhà theo cổng. Ô quan hệ chỉ lọc theo tên quan hệ, không theo câu ví dụ | — | Chờ triển khai | 44/44 test đạt; đã chạy thử bộ lọc thật |
| 2026-11-20 | W1 | Sửa lỗi web vẫn "Đang chạy" khi n8n đã báo lỗi: các node `Progress:` từng nằm dưới nhánh chính nên chạy sau cùng, hoặc không chạy vì `Mark Execution Failed1` dừng trước. Đã chuyển lên trên (`patched-progress/`). Trang không còn hiện `-1:-1`, có nhắc khi 15 phút chưa có cập nhật | hồ sơ X2 (PDF tên chữ Hán) | Web đã hiện lỗi và dừng | Lỗi PDF chữ Hán: bạn chọn không sửa |
| 2026-11-20 | W1 | Gọn giao diện tiến độ (chỉ các bước đã chạy tới; ô lỗi chỉ gồm Lỗi, Bước, link n8n; nhãn trạng thái; khung tiến độ chỉ ở tab Khởi chạy). Form to hơn (rộng 880px, chữ 17px, ô và nút lớn). Commit `67c0df6`, `63c90cf` | — | Chờ triển khai | |
| 2026-11-20 | — | Thêm mục 0 "Bàn giao" để làm tiếp ở session khác | — | — | |
| 2026-11-20 | W1, B2 | Chạy lại chỉ cần số hộ chiếu: WF14 gửi kèm `passport_number` (`patched-rerun/`, bản gốc ở `backup-2026-11-20-before-rerun/`); bản lưu trữ đặt tên `_archive/<giờ>__<SỐ HC>/<thư mục>/`; `/r2/folders/restore` để trống `prefix` thì tự tìm theo số hộ chiếu; tab web chỉ cần số hộ chiếu, tự dò 3 nhà. 49/49 test đạt | — | Chờ triển khai | Bản lưu trữ cũ vẫn chạy lại được bằng nhà và tên thư mục |
| 2026-11-20 | W2, W3 | Bạn yêu cầu: admin xem số bộ theo người và ngày; gộp DB về 1, có mã nhà. Bỏ qua F1. Env thật: HAI `visa_db`, PHONG `visa_db_phong`, TAI `visa_db_tai` (cùng Postgres). Bạn chốt: tính cho người chạy đầu; quản lý hồ sơ tạm chỉ xem, lọc; `agencies` tách theo nhà | — | — | |
| 2026-11-20 | W2, W3 | Code: cột `house`, `staff_code`, `job_id`; CRUD tự lọc theo nhà (`database/house.py`); `/run` lưu người làm; endpoint `/web/admin/*` và tab Quản trị; `scripts/merge_databases.py` | — | Chờ triển khai | |
| 2026-11-20 | W2 | Duyệt lại trên export 19:24 (bạn báo bản cũ). `staff` chỉ có ở WF01-GENERAL nên nối qua `job_id`: WF01-GENERAL `Progress: files` gửi `staff`, `house`; WF-13 thêm `job_id` vào curl; `/run` tra người làm theo `job_id`. Kết quả `patched-W2/`, bản gốc `backup-2026-11-20-before-W2/`. 68/68 test đạt | Node: body có `job_id`, progress có `staff` | Chờ triển khai | |
| 2026-11-20 | W3 | Chạy thử gộp: user Postgres không có quyền tạo DB (tạo `visa_main` bằng tài khoản `postgres`). 5 `han_code` có ở cả HAI và PHONG; bạn chọn giữ bản của HAI → thêm `--han-keep HAI` (chỉ bỏ bản PHONG trong DB đích, DB nguồn không đổi). Commit `b139261` | — | Chờ chạy thử lại | Mail duyệt HAN hiện chỉ PHONG cấu hình; HAI có các mã này nhiều khả năng do từng chạy với env của PHONG |
| 2026-11-20 | W2 | Bạn yêu cầu: curl luôn có `first_applyid` = `""`. WF-13 `Build API Request Body1` thêm `first_applyid: ""` ngay sau `authorization`, và đưa vào danh sách field lõi để `custom_curl_fields` không ghi đè. Sửa thẳng trên `patched-W2/` (chưa import) | Node: body có `first_applyid: ""`, `job_id` vẫn còn | Chờ import | Muốn cập nhật hồ sơ đã có thì điền tay trong curl |
| 2026-11-20 | W2 | Bạn yêu cầu: SĐT và email của người khai trong file INFO vào curl. WF-_Extracted_INFO: AI trích thêm `applicant.phone`, `applicant.email` (prompt cấm lấy SĐT/email của người thân, nơi làm việc, người mời…); `Build INFO Output` chỉ giữ số cho phone, email chữ thường, sai dạng thì để trống. WF-13: body luôn có `email: ""`; `Override Visa Type1` điền `phone`, `email` khi đọc được. Server: `/run` nhận `email`, đưa vào email của người khai ở SaveFamilyInfo (thay email tự sinh); không có hoặc sai dạng thì tự sinh như cũ. Tất cả ở `patched-W2/` (thêm file WF-_Extracted_INFO) | Node: 3 node chạy đúng; 19 ca `/run` không có email cho kết quả y hệt trước | Chờ triển khai | |
| 2026-11-20 | W2, W3 | Bạn báo: đã gộp DB (OK), đã cập nhật n8n (`patched-W2`) | — | Chờ test | Còn các bài test sau triển khai của W2 và W3 |
| 2026-11-20 | W4 | Nút "🔑 Lấy token" trên `/web` (bạn chọn Tampermonkey, cho tự điền mật khẩu): mở tab đăng nhập bio có mã phiên 15 phút; script Tampermonkey (`/web/visa-token.user.js`) tự điền tài khoản của nhà (`BIO_LOGIN_URL`, `BIO_USERNAME`, `BIO_PASSWORD` trong env của nhà), người dùng tự xác minh và đăng nhập, script bắt token (header Authorization, cookie `Admin-Token`, `token=` trên URL) gửi về; server kiểm tra bằng API online/list rồi mới lưu vào file token của nhà. Tab Chạy curl gợi ý lấy token khi lỗi có dấu hiệu token. 83 test đạt; đã giả lập script trên trang đăng nhập giả bằng Node | — | Chờ triển khai | Chưa thử trên trang bio thật: ô đăng nhập và nơi chứa token dựa theo curl bạn gửi |
| 2026-11-21 | W5 | Ảnh hộ chiếu chính và ảnh chân dung trên tab Chạy curl. Ảnh hộ chiếu: WF-06 đã lưu `<hộ chiếu>/passport.png`. Ảnh chân dung: WF-08 trước chỉ gửi Telegram, nay thêm node `Upload Portrait R2` lưu `<hộ chiếu>/anh_chan_dung/portrait.png` (nhánh phụ đặt trên nhánh chính, lỗi bỏ qua, thử 3 lần; thư mục con riêng để `/run` không lấy nhầm làm ảnh hộ chiếu). Kết quả `patched-portrait/`, bản gốc `backup-2026-11-21-before-portrait/`. Server `/web/case-image` đọc từ bucket của đúng nhà; trang hiện 2 ảnh sau khi Chạy, bấm ảnh để xem lớn, nút Tải về. 6 test mới đạt | — | Chờ triển khai | Hồ sơ chạy trước khi import WF-08 mới không có ảnh chân dung trên R2 |
| 2026-11-21 | S1 | Xoá R2 sau khi duyệt: trước chỉ xoá khi API trả "审核通过" trong đúng lượt đồng bộ đó (hồ sơ đã `approved` trong DB không bao giờ xoá lại, xoá lỗi thì không thử lại) và `delete_r2_folder` không bắt lỗi (R2 lỗi là dừng cả lượt đồng bộ, không ghi Sheet). Nay: cột `r2_deleted_at`; cuối mỗi lượt `cleanup_approved_r2()` lấy hồ sơ `status = approved` trong DB của nhà mình, chưa dọn, xoá thư mục R2 (số hộ chiếu), đánh dấu; lỗi thì ghi log, lượt sau thử lại; tối đa 200 hồ sơ mỗi lượt. Không xoá khi cùng hộ chiếu có hồ sơ mới hơn chưa xong. 4 test mới, tổng 93 đạt | — | Chờ triển khai | Lượt đầu sau khi deploy sẽ dọn dần các hồ sơ đã duyệt từ trước |
| 2026-11-21 | S2 | Miền Nam, curl L30 có đủ thông tin công ty nhưng COVA chỉ ghi "không có kinh nghiệm" + "CHUYEN GIA": quy tắc cũ (commit e933097, db48b99) chỉ cho visa M điền công ty, loại khác lấy chức vụ làm ghi chú. Bạn chốt: mọi loại visa miền Nam có `employer_name` thì điền đủ (công ty, địa chỉ, điện thoại, quản lý, chức vụ, thời gian), loại nghề luôn 713004; không có `employer_name` giữ cách cũ. `south_employer_work` mặc định bật. Visa du học (F, X) có hàm riêng, không đổi | Test với dữ liệu mẫu (giá trị giả) | Chờ triển khai | `work_type` trong curl vẫn chưa dùng ở đâu |
| 2026-11-22 | W2 | Trang thống kê `/web/stats` (ADMIN): hàng bộ lọc (khoảng ngày, nhà, **đại lý**, nhân viên, loại visa, trạng thái, VIP), ô số liệu (tổng, đạt, tỉ lệ đạt, từ chối/huỷ, đang xử lý, nháp, VIP), biểu đồ cột theo ngày, thanh ngang theo đại lý/visa/trạng thái/nhân viên/nhà (bấm để lọc), bảng hồ sơ. Lọc đại lý và VIP thêm vào bộ lọc báo cáo admin chung (cả tab Admin trong `/web`). Commit `4708676`, 76 test đạt | — | Chờ triển khai | Chưa xem trên trình duyệt thật |
| 2026-11-23 | W3 | (1) `/web/stats`: mọi biểu đồ chia theo nhà, mỗi nhà một màu cố định (HAI xanh, PHONG cam, TAI xanh ngọc) + chú thích; sửa lỗi biểu đồ thanh không vẽ (tham số tên `valueOf`). (2) Form `/web` với Q1/Q2/S2: thêm 2 ô SĐT người mời (bên Trung) và SĐT người được mời (bên Việt), bắt buộc → `inviter_phone`, `pay_mobile` → curl `inviterPhone`, `payMobile`, và `phone`. n8n: `n8n-flow/patched-phone/` (WF-00 Check Key & Build; WF01-GENERAL Validate Input1 + Filter Valid Files1; WF-12 node 5; WF-13 Build API Request Body1); không có số thì giữ chữ giữ chỗ cũ. Commit `e7d2290`, 77 test đạt | — | Chờ import n8n + triển khai | Chưa chạy hồ sơ Q/S thật để xem curl |
| 2026-11-23 | W4 | Lịch sử curl ở tab "Chạy curl": mỗi lần `/web/run` thành công lưu vào bảng `web_curl_history` (bỏ token), tự xoá sau 15 ngày. Khung bên phải: tìm, "Dùng lại", sao chép từng trường / cả curl; nhân viên thấy của mình, ADMIN thấy tất cả. Dùng lại khi đang có curl → hỏi ghi đè, bản cũ lưu nháp (trình duyệt), nút "↶ Lấy lại curl bị ghi đè" (đổi qua lại được); curl tự điền khi hồ sơ chạy xong cũng lưu nháp bản cũ. Commit `76f5705`, 79 test đạt | — | Chờ triển khai | Chưa xem trên trình duyệt thật |
| 2026-11-23 | W4b | Lịch sử curl: ô tick từng trường + "Chọn tất cả", nút "Dùng N trường đã chọn": đè trường trùng / thêm trường chưa có vào JSON curl bên trái (báo Đè / Thêm / Giống sẵn); chưa có curl bên trái thì tạo curl mới chỉ gồm các trường đó; bản trước khi đè lưu nháp (nút ↶ Lấy lại) | — | Chờ triển khai | Chưa xem trên trình duyệt thật |
| 2026-11-23 | W5 | (1) Lịch sử curl: ẩn trường `staff` (cùng `authorization`), không chọn/đè được. (2) Kiểm tra `n8n-flow/workflows` (bản 2026-11-23 10:49): WF-00, WF01-GENERAL, WF-12, WF-13 trùng đúng `patched-phone`. `first_applyid` chưa từng có trong body WF-13 (chỉ có trong WF-06 `application_data`), không phải do bản phone xoá → thêm `first_applyid: passportApplicationData.first_applyid ?? ""` vào body mặc định: `n8n-flow/patched-applyid/` (WF-13 Build API Request Body1, chỉ node này) | — | Chờ import WF-13 | Chưa chạy hồ sơ thật xem curl |
| 2026-11-23 | Q2-MN | (1) Q2 miền Nam: ô `mfa-015_3` (category thư mời `12025062617423948560682`) trước up file chứng minh quan hệ gộp → giờ up thư mời (3 chỗ có thư mời: thư mời _1, CCCD người mời _2, thư mời _3); `qcm_` vẫn ở CCCD người mời _3; file quan-he khác không còn up với Q2 miền Nam. (2) File `qthumoi_*`: n8n (`n8n-flow/patched-qthumoi/`: WF-04 Detect Processing Group + Check no under 18…, WF-04I Validate1 + Upload Invitation Letter1 + Mark Invitation Letter1) up lên `tham-than/thumoi/`; server: có qthumoi → dùng nó (gộp 1 PDF) cho 3 chỗ, thư template đổi tên `<tên>_backup.pdf` và đẩy R2. Commit `da3d8d6`, test mới `tests/test_south_q2_letter.py` 5 test đạt; 2 test cũ lỗi sẵn (`test_flow_snapshots`, `test_every_upload_folder_has_a_cova_slot`, lỗi y hệt trên code gốc) | — | Chờ import n8n + triển khai | Chưa chạy hồ sơ Q2 thật |
| 2026-11-24 | Q2-MB | Q2 miền Bắc dùng chung logic `qthumoi_*` của miền Nam: `UPLOAD_CONFIG["Q2"]["THU_MOI"]` = `_q2_letter(1)` (có qthumoi → gộp 1 PDF, không có → thư template); `Q2Visa` dùng `Q2InvitationLetter` (đổi tên từ `SouthQ2InvitationLetter`): có qthumoi thì thư template đổi tên `<tên>_backup.pdf` và đẩy R2. `sthumoi` vốn giống nhau 2 miền, không sửa. Hướng dẫn web ghi chung cho Q2 2 miền; Q1 chưa dùng qthumoi. Test `tests/test_south_q2_letter.py` 7 đạt | — | Cần n8n route `qthumoi_*` vào `tham-than/thumoi/` cho cả nhà miền Bắc | Chưa chạy hồ sơ Q2 thật |
| 2026-11-24 | QTHUMOI-n8n | Kiểm tra n8n `qthumoi_` cho miền Bắc: bản export mới (`n8n-flow/workflows/`, 2026-11-24) **đã có** (bản vá 23/11 đã import): WF-04 `Detect Processing Group` `/^[qs]thumoi/` → `visit_invitation_letter` (visit_visa_kind Q), IF `Check no under 18…` có `qthumoi`; WF-04I `Upload Invitation Letter1` / `Mark Invitation Letter1`: Q → `tham-than/thumoi/`, S → `tham-than/thu-moi/`. Không lọc theo nhà → chạy cho cả HAI, PHONG, TAI. Chạy thử code bằng node: qthumoi_1.jpg / QTHUMOI_2.pdf → tham-than/thumoi; sthumoi, qmoi, qkhac, thumoi (M) không đổi. Bản `n8n-flow/patched-qthumoi/` (làm trên export 20/11) chỉ khác ở ghi chú + kiểm tra thêm tên file — không cần import | — | Xong (n8n đã có) | Chưa chạy hồ sơ Q miền Bắc thật |
| 2026-11-23 | W6 | Form `/web`: ô "SĐT người khai" cho mọi loại visa (không bắt buộc) → curl `phone`; Q1/Q2/S2 ô này thành "SĐT người được mời" (bắt buộc, cũng là `payMobile`) + SĐT người mời. n8n `n8n-flow/patched-applicant-phone/` (đi tên `applicant_phone`): WF-00 Check Key & Build; WF01-GENERAL Validate Input1 + Filter Valid Files1; WF-12 node 8 (payload cuối); WF-13 Build API Request Body1 (`phone` ưu tiên số này; **đã gộp sẵn sửa `first_applyid`**, thay cho `patched-applyid`). Commit `a84af4c` | — | Chờ import n8n | Chưa chạy hồ sơ thật |
| 2026-11-23 | AG1 | Miền Nam: mỗi ngày (10 phút sau khi server khởi động, rồi 24h/lần) gom đại lý < 5 hồ sơ và 14 ngày không có hồ sơ mới về CHUNG: chuyển hồ sơ trong DB, dòng sang tab CHUNG với cột `note` = "Từ đại lý <MÃ> (<tên>)" (chỉ ghi dòng mới / ô trống), xoá tab cũ khi trống (còn dòng khác thì chỉ xoá dòng đã chuyển), xoá đại lý trong DB. Chạy tay: `POST /agency/merge-small` `{"dry_run": true}` để xem trước. Tắt: `AGENCY_MERGE_ENABLED=0`. `services/agency_merge.py`, 9 test, commit `54a7292` | — | Chờ triển khai | Chưa chạy với sheet thật |
| 2026-11-23 | W4c | Lịch sử curl: bỏ ô tick / nút dùng trường (W4b); "Xem JSON" hiện body đã lưu (ẩn authorization, staff) dạng JSON, bôi đen để copy tay. Ô JSON bên trái kiểm tra khi gõ/dán: trường trùng trong cùng object → báo "Trường bị trùng: x (dòng a, b)" và chặn Chạy / Định dạng lại | — | Chờ triển khai | Chưa xem trên trình duyệt thật |
| 2026-11-23 | H1 | HTTPS cho `/web` với domain DuckDNS miễn phí: `scripts/setup_https.ps1` (Caddy 2.8.4 tự xin/gia hạn chứng chỉ Let's Encrypt; domain chỉ mở `/web`, `/health`; task "VisaTool Caddy" chạy SYSTEM lúc khởi động; task "VisaTool DuckDNS" 30 phút/lần; mở tường lửa 80/443). `server.py` cố định `proxy_headers=True`, `forwarded_allow_ips="127.0.0.1"` để lớp chặn truy cập vẫn thấy IP thật sau proxy; `tests/test_https_proxy.py` (giả mạo `X-Forwarded-For` không qua được) | — | Chờ triển khai | Bạn tạo sub-domain + token ở duckdns.org; chưa chạy trên VPS thật |
| 2026-11-25 | W5b | Tab Chạy curl thêm ảnh **Visa cũ** (đúng visa curl lấy thông tin, theo `old_issueDate`) và **CT07** (PDF của WF-07B, nhiều trang ghép thành 1 ảnh). Để biết chính xác visa nào: WF-09 `Upload China Visa1` đặt tên visa hộ chiếu hiện tại `file_<ngày cấp>_<n>.png` (trước: `file_<n>.png`; không đọc được ngày, hoặc giấy cư trú, thì giữ tên cũ). Bản sửa `n8n-flow/patched-visa-date/` (chỉ tham số `filename` của node này), bản gốc (export 2026-11-25 15:25) ở `backup-2026-11-25-before-visa-date/`. Server: `web_portal.pick_old_visas` khớp `visa_cu_<ngày>_` / `file_<ngày>_`, không khớp thì lấy visa không có ngày | Node: biểu thức tên file | Chờ import WF-09 + triển khai | Hồ sơ cũ (tên `file_<n>`) có nhiều visa thì hiện ghép tất cả |
| 2026-11-25 | LOC1 | Lỗi địa danh người mời: `广西宁县明江镇…` (OCR thiếu 明) ra Bose / Tiandong Xian thay vì Chongzuo / Ningming Xian. Nguyên nhân: WF-COMMON Resolve China Division không khớp được 宁县 trong Quảng Tây → bước `AI Nearest` đoán sai. (1) n8n: `Match Locations` thêm `idCardFallback`: địa chỉ không ra huyện → huyện theo 6 số đầu CCCD nếu cùng tỉnh (và cùng thành phố nếu đã khớp), `match` = `id_card`, không gọi AI Nearest. Bản sửa `n8n-flow/patched-division-id/` (chỉ node này), bản gốc (export 2026-11-25 15:25) ở `backup-2026-11-25-before-division-id/`. (2) Server (commit `1045213`): mã COVA lấy theo địa chỉ chữ Hán (`utils/china_location.resolve_from_address`), pinyin chỉ bù phần thiếu, lệch thì ghi cảnh báo; địa chỉ thiếu chữ tên huyện được sửa theo CCCD (cả thư mời). Pinyin giữ đúng tên trong metadata COVA (Bose, GuangXi…), không đổi sang Baise | Node: 5 ca mẫu | Chờ import WF-COMMON + triển khai | Chưa kiểm tra cấp thị trấn (không có dữ liệu thị trấn) |
| 2026-12-06 | W6 | /web: tab **Người dùng** (chỉ ADMIN) để thêm tài khoản, sửa mã nhân viên / đặt lại mật khẩu, khoá / mở khoá, cấp key mới (đăng xuất người đó khỏi mọi máy). API `GET/POST /web/admin/users`, `POST /web/admin/users/{username}` (`server.py`), CRUD `list_web_users` / `create_web_user` / `update_web_user` (`database/crud/web_user.py`); không trả mật khẩu hay api key; ADMIN không tự khoá / tự bỏ quyền ADMIN được. `scripts/web_user.py` vẫn dùng được | — | Chờ triển khai | Test `test_admin_manages_users` (API, DB giả lập); SQL chưa chạy trên DB thật |
| 2026-12-07 | MKHAC | Visa M: giấy khác `mkhac_1..3` (cả 2 miền, như `lkhac_`). n8n: WF-02 `Switch1` (mkhac PDF chỉ tải lên), WF-04 `Detect Processing Group` (`[lm]khac` → `visit_other_document`, `visit_visa_kind` M), WF-04I `Upload Invitation Letter1` (L/M → `chung/khac`, tên dự phòng `mkhac_`) + chú thích `Mark Invitation Letter1`. Bản sửa `n8n-flow/patched-mkhac/`, bản gốc (export 2026-12-07 16:40) ở `backup-2026-12-07-before-mkhac/`. Server (`constants.py`): Bắc M `mkhac_` xếp cuối mfa-053 _2→_5 (chỉ lên nếu còn ô); Nam M mfa-130 _2→_4, giấy cư trú TQ dời _2 → _5. Web: kiểm tra file + hướng dẫn | Node: 4 tên mẫu, parity 138/138 | Chờ import WF-02, WF-04, WF-04I + triển khai | Chưa chạy hồ sơ thật |
| 2026-12-11 | STAR | /web tab Quản trị: **gắn sao** hồ sơ (☆/★ cột đầu "Danh sách hồ sơ", lọc "Chỉ hồ sơ gắn sao"). Sao riêng từng người (bảng `web_stars`, `database/crud/web_star.py`); nhân viên chỉ gắn được hồ sơ của mình, ADMIN gắn được mọi hồ sơ. Hồ sơ gắn sao đổi trạng thái (trigger `visa_status_changes` có sẵn, đẩy qua `/web/notices/stream`) → 1 popup chung liệt kê Nhà, Hộ chiếu, trạng thái cũ → mới; × / Đóng / Esc chỉ ẩn (nút ⭐ cạnh chuông mở lại, có số đếm), "Đã xem hết" mới xoá. Chỉ báo thay đổi **sau** lúc gắn sao. API `POST /web/stars/{id}`, `GET /web/stars/changes`, `POST /web/stars/seen`; `web/js/app/stars.js`, `web/css/app/stars.css` | — | Chờ triển khai | `tests/test_web_star.py` (DB giả lập); SQL chưa chạy trên DB thật, bảng tự tạo khi server khởi động |
| 2026-12-11 | R2DEL | /web tab mới **Xoá thư mục R2** (mọi tài khoản): chọn nhà + tên thư mục bất kỳ (trừ `_archive/`, không có `..`), số hộ chiếu tuỳ chọn (tên thư mục là số HC thì tự lấy). **Kiểm tra** (`POST /web/r2-delete/check`, đếm file trên instance của nhà) → chỉ khi có file mới bật nút **Xoá** (xác nhận) → `POST /web/r2-delete` gọi `/r2/folders/delete` của nhà (`api_delete_r2_folder`, từ chối thư mục trống / không có). Lịch sử `web_r2_deletes` (`database/crud/web_r2_delete.py`): người xoá, nhà, thư mục, số HC, số file; giữ **3 lần gần nhất mỗi số HC** (không có số HC thì theo nhà + thư mục). ADMIN xem lịch sử ngay trong tab (`GET /web/admin/r2-deletes`, tìm theo HC / thư mục / người) | — | Chờ triển khai | `tests/test_r2_delete.py` (R2 + DB giả lập); cần khởi động lại **cả 3 instance** (endpoint `/r2/folders/delete` chạy ở instance từng nhà) |
| 2026-12-11 | INFO1 | WF- Extracted INFO (info.pdf). (1) `work_to`: AI ghi "hiện tại / nay / đến nay / NOW / 至今" → trước đây đi nguyên chữ qua WF-12 tới server. Nay prompt bảo trả `NOW`, node `Build INFO Output` đổi `NOW` và các cách ghi đó thành **ngày hôm nay (giờ VN) yyyy-MM-dd**; `work_from_raw` / `work_to_raw` khác cũng chuẩn hoá về yyyy-MM-dd (không nhận ra thì giữ nguyên như cũ). (2) `ct08_province_city_code` (và địa chỉ người khai dùng làm fallback cho employer_address): prompt `Information Extractor` bắt buộc lấy **tạm trú** trước (tạm trú / nơi ở hiện tại / chỗ ở hiện nay), không có mới lấy **thường trú**; không lấy quê quán, nơi sinh, địa chỉ người thân / nơi làm việc. Bản sửa `n8n-flow/patched-info-addr/` (chỉ 2 node), bản gốc (export 2026-12-10 16:36, đã gồm patched-dates) ở `backup-2026-12-11-before-info-addr/` | Node: 10 ca work_from / work_to | Chờ import WF- Extracted INFO + test hồ sơ thật | CT08 từ WF-07 (giấy cư trú) vẫn được WF-12 ưu tiên hơn info.pdf; WF-04G (giấy tờ công việc) đã tự đổi `work_to` không đọc được ("hiện tại") thành hôm nay, không cần sửa. Dựng lại trên export 2026-12-11 15:37 (cùng versionId `bfe01520`) |
