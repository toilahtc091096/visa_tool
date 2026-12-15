// WF-HK-1x "Build Requests": mỗi file 1 request OpenAI với mọi trang ảnh; câu lệnh theo HK_GROUP (dòng đầu do script gắn).
const prompt = HK_READERS[HK_GROUP].prompt();
return $input.all().map((it, i) => ({
  json: { openai_body: hkOpenAiBody(prompt, it.json.pages || []) },
  pairedItem: { item: i },
}));
