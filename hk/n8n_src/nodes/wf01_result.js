// WF-HK-01 "Build Result": gom kết quả các workflow đọc + file không cần đọc -> body /hk/jobs/{id}/result.
const ctx = $('Validate Input').first().json;
const assigned = $('Assign Kinds').all().map((it) => it.json);
const notes = assigned[0]?.notes || [];
const files = $input.all().map((it) => it.json).filter((f) => f && f.name);
return [{ json: { job_id: ctx.job_id, api_port: ctx.api_port, body: hkResultBody(files, notes) } }];
