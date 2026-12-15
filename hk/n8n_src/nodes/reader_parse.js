// WF-HK-1x "Parse Result": JSON AI -> dữ liệu chuẩn (HK_READERS[HK_GROUP].normalize). Bỏ trang ảnh, chỉ trả phần đọc được.
const src = $('Input From WF-HK-01').all();
return $input.all().map((it, i) => ({ json: hkReadResult(src[i]?.json || {}, HK_GROUP, it.json) }));
