// WF-HK-17 "To Binary": ảnh thẻ không phải JPEG (server gửi bản gốc base64) -> binary cho node Edit Image.
const out = [];
const items = $input.all();
for (let i = 0; i < items.length; i++) {
  const f = items[i].json;
  if (!f.original) throw new Error(`Thiếu ảnh gốc của ${f.name}`);
  const bin = await this.helpers.prepareBinaryData(Buffer.from(f.original, 'base64'), f.name);
  out.push({
    json: { name: f.name, prefix: f.prefix, api_port: f.api_port, jpg_name: String(f.name).replace(/\.[^.]+$/, '') + '.jpg' },
    binary: { data: bin },
    pairedItem: { item: i },
  });
}
return out;
