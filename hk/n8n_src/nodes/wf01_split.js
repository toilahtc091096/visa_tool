// WF-HK-01 "Split Files": /hk/jobs/{id}/ai-input -> 1 item mỗi file (trang ảnh JPEG base64 do server dựng sẵn).
const ctx = $('Validate Input').first().json;
const res = $input.first().json;
const files = Array.isArray(res.files) ? res.files : [];
if (!files.length) throw new Error('Job không có file nào (ai-input trống)');

return files.map((f) => ({
  json: {
    ...f,
    job_id: ctx.job_id,
    api_port: ctx.api_port,
    prefix: res.prefix || ctx.prefix,
    classify_pages: Number(res.classify_pages) || 2,
  },
}));
