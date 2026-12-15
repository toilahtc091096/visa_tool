// WF-HK-01 "Build Classify Request": file chưa đặt tên -> request OpenAI (vài trang đầu). Node HTTP sau gửi 5 file/lượt.
const prompt = hkClassifyPrompt();
return $input.all().map((it, i) => ({
  json: { openai_body: hkOpenAiBody(prompt, (it.json.pages || []).slice(0, it.json.classify_pages || 2)) },
  pairedItem: { item: i },
}));
