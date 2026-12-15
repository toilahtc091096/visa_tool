// WF-HK-01 "Parse Classification": ghép kết quả AI (theo thứ tự) vào file. AI lỗi -> file mang lỗi, luồng vẫn chạy tiếp.
const src = $('Need Classify?').all(0);
return $input.all().map((it, i) => {
  const f = src[i]?.json || {};
  let ai;
  if (it.json.error) {
    ai = { kind: 'khac', confidence: 0, error: `AI phân loại lỗi: ${String(it.json.error.message || it.json.error).slice(0, 200)}` };
  } else {
    try {
      const j = hkParseJson(hkAiText(it.json));
      ai = { kind: String(j.kind || ''), confidence: Number(j.confidence) || 0, note: String(j.note || '').slice(0, 200) };
    } catch (e) {
      ai = { kind: 'khac', confidence: 0, error: e.message.slice(0, 200) };
    }
  }
  return { json: { ...f, ai } };
});
