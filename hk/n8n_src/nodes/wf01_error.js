// WF-HK-01 "Build Error": mọi lỗi của luồng HK về 1 chỗ -> web (/hk/jobs/{id}/progress step=error) + Telegram (WF-20 type error).
let ctx = {};
try { ctx = $('Validate Input').first().json; } catch (e) {}
let sourceNode = '';
try { sourceNode = $prevNode.name; } catch (e) {}

function describeError(e, depth = 0) {
  if (e == null || depth > 3) return '';
  if (typeof e === 'string') return e;
  if (typeof e !== 'object') return String(e);
  const parts = [];
  if (e.message) parts.push(e.message);
  if (e.description && e.description !== e.message) parts.push(e.description);
  if (e.httpCode || e.status || e.statusCode) parts.push(`HTTP ${e.httpCode || e.status || e.statusCode}`);
  if (e.node?.name) parts.push(`node: ${e.node.name}`);
  if (e.cause) { const inner = describeError(e.cause, depth + 1); if (inner) parts.push(`cause: ${inner}`); }
  if (parts.length) return parts.join(' | ');
  try { return JSON.stringify(e).slice(0, 800); } catch (x) { return String(e); }
}

const execId = (() => { try { return String($execution.id || ''); } catch (e) { return ''; } })();
const first = $input.first()?.json || {};
const reason = describeError(first.error) || describeError(first.message) || 'Lỗi không xác định';
const text = [
  '❌ LỖI ĐỌC HỒ SƠ HỒNG KÔNG',
  `Job: ${ctx.job_id || ''}`,
  sourceNode ? `Bước: ${sourceNode}` : '',
  `Lỗi: ${reason}`,
  execId ? `Execution ID: ${execId} (WF-HK-01)` : '',
  `Thời gian: ${new Date().toLocaleString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' })}`,
].filter(Boolean).join('\n').slice(0, 3900);

return [{
  json: {
    notification_type: 'error',
    job_id: ctx.job_id || '',
    api_port: ctx.api_port || '10000',
    chat_id: ctx.chat_id || '',
    chat_token: ctx.chat_token || '',
    staff: ctx.staff || '',
    house: ctx.house || '',
    admin_chat_id: ctx.admin_chat_id || '',
    admin_chat_token: ctx.admin_chat_token || '',
    web_message: `${sourceNode ? sourceNode + ': ' : ''}${reason}`.slice(0, 900),
    error: { message: text },
  },
}];
