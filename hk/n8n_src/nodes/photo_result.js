// WF-HK-17 "Photo Result": đã đổi sang JPEG và đẩy lên R2 (<prefix><tên>.jpg) -> báo về WF-HK-01.
const src = $('To Binary').all();
return $input.all().map((it, i) => {
  const f = src[i]?.json || {};
  const err = it.json.error ? `Không đổi được ảnh thẻ sang JPEG: ${String(it.json.error.message || it.json.error).slice(0, 200)}` : '';
  return {
    json: {
      name: err ? f.name : f.jpg_name,
      renamed_from: err ? '' : f.name,
      kind: 'photo',
      by: 'prefix',
      confidence: 1,
      data: err ? {} : { key: f.prefix + f.jpg_name },
      warnings: [],
      error: err,
    },
  };
});
