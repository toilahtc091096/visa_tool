// WF-HK-00 "Check Key & Build": gọi từ server /web/hk/jobs/{id}/start (hk/jobs.py start). Chỉ nhận khi X-Api-Key = VISA_API_KEY.
const item = $input.first().json;
const got = String(item.headers?.['x-api-key'] || '');
let expected = '';
try { expected = String($env.VISA_API_KEY || ''); } catch (e) {}
if (!expected || got !== expected) throw new Error('Unauthorized');

const b = item.body || {};
const missing = ['job_id', 'staff', 'api_port', 'prefix'].filter((k) => !String(b[k] ?? '').trim());
if (missing.length) throw new Error(`Thiếu trường: ${missing.join(', ')}`);
if (!/^hk-[a-z0-9]{8}$/.test(String(b.job_id))) throw new Error('job_id không hợp lệ');

return [{
  json: {
    job_id: String(b.job_id),
    staff: String(b.staff).toUpperCase(),
    house: String(b.house || '').toUpperCase(),
    api_port: String(b.api_port),
    prefix: String(b.prefix),
    files: Number(b.files) || 0,
  },
}];
