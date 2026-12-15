# web/ — trang `/web`, `/web/stats`, `/web/huong-dan`

Không có bước build, không thư viện ngoài. HTML chỉ chứa markup; CSS và JS nằm trong `css/`, `js/`.

## Cách chia: theo chức năng

Mỗi chức năng của trang có **1 file JS + 1 file CSS cùng tên** (khi chức năng đó có CSS riêng).
Sửa chức năng nào thì mở đúng file đó; review chỉ thấy diff của chức năng đó.

```
web/
  index.html            markup trang /web (form, tab, popup)
  stats.html            markup trang /web/stats
  guide.html            markup trang /web/huong-dan (server thay __HOUSES__)
  hk.html               markup trang /web/hk (visa Hồng Kông; route ở hk/web_routes.py, xem docs/hk_spec.md)
  bundles.json          thứ tự ghép js/app.js và css/app.css
  css/
    guide.css           hướng dẫn file (popup + trang riêng)
    guide-page.css      chỉ trang /web/huong-dan
    stats.css           chỉ trang /web/stats
    app/*.css           trang /web, theo chức năng (xem bundles.json)
  js/
    theme.js            Sáng / Tối / Theo máy, nạp trong <head> của cả 3 trang
    guide.js            nội dung hướng dẫn (xem HUONGDAN.md)
    file_check.js       kiểm tra thư mục trước khi tải lên (cũng chạy trong test Node)
    guide-page.js       chỉ trang /web/huong-dan
    stats.js            chỉ trang /web/stats
    hk.js               chỉ trang /web/hk (css/hk.css)
    hk_file_check.js    /web/hk: luật tên file + form hỏi khách HK (cũng chạy trong test Node, tests/hk_file_check_cases.js)
    hk_new.js           /web/hk: thẻ "Hồ sơ mới" (thả thư mục + hỏi khách)
    app/*.js            trang /web, theo chức năng (xem bundles.json)
```

### `js/app/` (trang `/web`)

| File | Chức năng |
| --- | --- |
| `core.js` | Dùng chung: `$`, `api()`, `ls` (localStorage), `ask()` hộp xác nhận, `toast()`, `render()` sau đăng nhập |
| `notices.js` | Chuông: hồ sơ ở trạng thái cần báo |
| `todos.js` | Nhắc việc |
| `form.js` | Form bắt đầu, câu tóm tắt, ô chọn quan hệ |
| `upload.js` | Chọn / tải thư mục, kiểm tra thư mục |
| `request-image.js` | Ảnh yêu cầu ban đầu trên form bắt đầu |
| `bio-token.js` | Lấy token bio, token từng nhà |
| `progress.js` | Theo dõi tiến độ job |
| `auth.js` | Đăng nhập, đăng xuất, chuyển tab |
| `table-sort.js` | Sắp xếp bảng trên trình duyệt |
| `admin-records.js`, `admin-profit.js`, `admin-users.js`, `admin-sync.js` | Tab Quản trị, Lời lãi, Người dùng, đồng bộ trạng thái |
| `stars.js` | Gắn sao hồ sơ (tab Quản trị), popup khi hồ sơ gắn sao đổi trạng thái |
| `curl-run.js`, `curl-json.js` | Tab Chạy curl: dán, sửa JSON theo nhóm, chạy |
| `case-images.js`, `image-viewer.js` | Ảnh hồ sơ từ R2, khung xem ảnh lớn |
| `curl-history.js`, `curl-failed.js` | Lịch sử curl, curl lỗi (ADMIN) |
| `rerun.js` | Chạy lại hồ sơ |
| `r2-delete.js` | Tab Xoá thư mục R2 (kiểm tra → xoá), lịch sử xoá (ADMIN) |
| `commitment.js` | Tab Cam kết: chọn mẫu, điền biến, ảnh chữ ký → PDF. Mẫu và các ô khai báo ở `generate_file/commitment.py` |
| `main.js` | Khởi động trang — luôn là file cuối |

### `css/app/`

`base` (biến màu, khung, ô nhập, tab) · `progress` · `form` · `curl` · `data` (bộ lọc, ô số liệu, bảng, phân trang dùng chung) ·
`admin` · `dialog` · `case-images` · `run-status` (chip token, thanh chạy curl) · `notices` (chuông, nhắc việc, nút hướng dẫn) · `stars` (gắn sao, popup) · `r2-delete` (nút xoá đỏ, lịch sử xoá) · `commitment` (tab Cam kết).

## Quy tắc

1. **Trình duyệt nhận 1 file.** Server ghép các file trong `bundles.json` thành `/web/js/app.js` và `/web/css/app.css`
   (mỗi phần có dòng `/* ===== js/app/x.js ===== */` để tìm trong DevTools). Vì là 1 script, hàm khai báo ở file nào
   cũng dùng được ở file khác như khi code còn nằm trong `index.html`.
2. **Thứ tự trong `bundles.json` có ý nghĩa.**
   - JS: code chạy ngay khi tải (không nằm trong hàm) chỉ được dùng `const` / `let` của file **phía trên**.
     Gọi hàm (`function x()`) thì ở đâu cũng được. `core.js` đầu tiên, `main.js` cuối cùng.
   - CSS: file sau thắng file trước khi cùng độ ưu tiên — giữ thứ tự khi thêm/bớt.
3. **Thêm file mới:** tạo trong `js/app/` hoặc `css/app/` (tên chữ thường, `-`), rồi thêm vào `bundles.json`.
   Không cần sửa `index.html` hay `server.py`.
4. Tên toàn cục dùng chung giữa các file (không có module). Không khai báo lại `const`/`let` trùng tên ở file khác,
   kể cả với `guide.js` và `file_check.js` (nạp trước `app.js`).
5. Không dùng `onclick="..."` trong HTML; gắn sự kiện trong JS.

## Kiểm tra sau khi sửa

- `python -m unittest tests.test_web_portal tests.test_file_check` — mọi file trang nạp đều trả 200,
  `app.js` ghép xong vẫn đúng cú pháp (`node --check`).
- Mở trang và xem Console (cách chạy server cục bộ: `HUONGDAN.md` mục "Kiểm tra sau khi sửa").
