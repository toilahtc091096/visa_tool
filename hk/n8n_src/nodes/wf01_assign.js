// WF-HK-01 "Assign Kinds": loại cuối của mọi file (tiền tố > AI) + nhóm cho node Switch. Ghi chú gắn vào mọi item.
const { files, notes } = hkAssignKinds($input.all().map((it) => it.json));
return files.map((f) => ({ json: { ...f, notes } }));
