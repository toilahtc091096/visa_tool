// WF-HK-01 "Validate Input": job từ WF-HK-00 + Telegram của người chạy và của chủ (cùng biến Railway như WF01-GENERAL).
// Thiếu biến Telegram thì vẫn chạy (chỉ không báo được lỗi qua Telegram).
const input = $input.first().json;
const missing = ['job_id', 'api_port', 'staff'].filter((k) => !String(input[k] ?? '').trim());
if (missing.length) throw new Error(`Missing required input fields: ${missing.join(', ')}`);

const envOf = (k) => { try { return String($env[k] || '').trim(); } catch (e) { return ''; } };
const withBot = (t) => { t = String(t || '').trim(); return t && !t.startsWith('bot') ? `bot${t}` : t; };
const OWNER = (envOf('TELE_OWNER') || 'ADMIN').toUpperCase();
const tele = (person, house) => ({
  token: withBot(envOf(`TELE_${person}_${house}_TOKEN`)),
  chat: envOf(`TELE_${person}_${house}_CHAT`),
});
const staff = String(input.staff).trim().toUpperCase();
const house = String(input.house || '').trim().toUpperCase();
const own = house ? tele(staff, house) : { token: '', chat: '' };
const admin = house ? tele(OWNER, house) : { token: '', chat: '' };

return [{
  json: {
    job_id: String(input.job_id).trim(),
    api_port: String(input.api_port).trim(),
    prefix: String(input.prefix || '').trim(),
    staff,
    house,
    chat_id: own.chat,
    chat_token: own.token,
    admin_chat_id: admin.chat,
    admin_chat_token: admin.token,
    requested_at: new Date().toISOString(),
  },
}];
