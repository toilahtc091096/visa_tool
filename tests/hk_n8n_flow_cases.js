// Chạy code các node Code của WF-HK-* đã sinh (scripts/hk_build_n8n.py) với $input / $() giả, đi hết 1 luồng.
// Chạy: node tests/hk_n8n_flow_cases.js <thư mục patched-hk>   (tests/test_hk_n8n.py gọi file này)
'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');

const dir = process.argv[2] || path.join(__dirname, '..', 'n8n-flow', 'patched-hk');
const wfs = {};
for (const f of fs.readdirSync(dir).filter((x) => x.endsWith('.json'))) {
  const w = JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8'));
  wfs[w.name] = w;
}
const codeOf = (wf, node) => {
  const n = wfs[wf].nodes.find((x) => x.name === node);
  assert.ok(n, `${wf}: thiếu node ${node}`);
  return n.parameters.jsCode;
};
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
const items = (arr) => arr.map((json) => ({ json }));

/** Chạy 1 node Code: input = item[], refs = {tên node: item[]} cho $('...'). */
async function run(wf, node, input, refs = {}, env = {}) {
  const fn = new AsyncFunction('$input', '$', '$env', '$prevNode', '$execution', 'Buffer', codeOf(wf, node));
  const $input = { all: () => input, first: () => input[0] };
  const $ = (name) => {
    if (!refs[name]) throw new Error(`ref thiếu: ${name}`);
    return { all: () => refs[name], first: () => refs[name][0] };
  };
  const helpers = { prepareBinaryData: async (buf, name) => ({ data: buf.toString('base64'), fileName: name }) };
  return fn.call({ helpers }, $input, $, env, { name: 'Get AI Input' }, { id: '42' }, Buffer);
}
const chat = (obj) => ({ choices: [{ message: { content: JSON.stringify(obj) } }] });

let passed = 0;
const failures = [];
async function test(name, fn) {
  try { await fn(); passed++; } catch (e) { failures.push(`${name}: ${e.stack.split('\n').slice(0, 3).join(' | ')}`); }
}

(async () => {
  await test('WF-HK-00: khoá + job_id', async () => {
    const body = { job_id: 'hk-abcd1234', staff: 'bao', house: 'hai', api_port: '10000', prefix: 'hk_jobs/hk-abcd1234/', files: 7 };
    const ok = await run('WF-HK-00 Web Start', 'Check Key & Build', items([{ headers: { 'x-api-key': 'k' }, body }]), {}, { VISA_API_KEY: 'k' });
    assert.deepStrictEqual([ok[0].json.staff, ok[0].json.house], ['BAO', 'HAI']);
    await assert.rejects(run('WF-HK-00 Web Start', 'Check Key & Build', items([{ headers: { 'x-api-key': 'x' }, body }]), {}, { VISA_API_KEY: 'k' }), /Unauthorized/);
    await assert.rejects(run('WF-HK-00 Web Start', 'Check Key & Build', items([{ headers: { 'x-api-key': 'k' }, body: { ...body, job_id: '../x' } }]), {}, { VISA_API_KEY: 'k' }), /job_id/);
  });

  await test('WF-HK-01 + đọc: cả luồng', async () => {
    const W = 'WF-HK-01 Classify';
    const env = { TELE_BAO_HAI_TOKEN: 't1', TELE_BAO_HAI_CHAT: 'c1', TELE_ADMIN_HAI_TOKEN: 't2', TELE_ADMIN_HAI_CHAT: 'c2' };
    const v = await run(W, 'Validate Input', items([{ job_id: 'hk-abcd1234', staff: 'BAO', house: 'HAI', api_port: '10000', prefix: 'p/' }]), {}, env);
    assert.deepStrictEqual([v[0].json.chat_token, v[0].json.admin_chat_id], ['bott1', 'c2']);
    const ai = { prefix: 'hk_jobs/hk-abcd1234/', classify_pages: 2, files: [
      { index: 0, name: 'anh_the.png', kind: 'photo', needs: 'photo', pages: [], original: 'iVBO', error: '' },
      { index: 1, name: 'chu_ky.png', kind: 'signature', needs: 'none', pages: [], error: '' },
      { index: 2, name: 'IMG_1.jpg', kind: '', needs: 'classify', pages: ['P1'], error: '' },
      { index: 3, name: 'IMG_2.pdf', kind: '', needs: 'classify', pages: ['A', 'B', 'C'], error: '' },
      { index: 4, name: 've.pdf', kind: 've', needs: 'none', pages: [], error: '' },
    ] };
    const split = await run(W, 'Split Files', items([ai]), { 'Validate Input': v });
    assert.strictEqual(split.length, 5);
    const toClassify = split.filter((i) => i.json.needs === 'classify');
    const reqs = await run(W, 'Build Classify Request', toClassify);
    assert.strictEqual(reqs[1].json.openai_body.messages[0].content.length, 3);       // prompt + 2 trang đầu
    const parsed = await run(W, 'Parse Classification',
      [{ json: chat({ kind: 'passport', confidence: 0.97 }) }, { json: { error: { message: 'timeout' } } }],
      { 'Need Classify?': toClassify });
    assert.strictEqual(parsed[0].json.ai.kind, 'passport');
    assert.ok(/AI phân loại lỗi: timeout/.test(parsed[1].json.ai.error));
    const merged = [...parsed, ...split.filter((i) => i.json.needs !== 'classify')];
    const assigned = await run(W, 'Assign Kinds', merged);
    const group = Object.fromEntries(assigned.map((i) => [i.json.name, i.json.group]));
    assert.deepStrictEqual(group, { 'IMG_1.jpg': 'passport', 'IMG_2.pdf': 'none', 'anh_the.png': 'photo', 'chu_ky.png': 'none', 've.pdf': 'none' });

    // đọc hộ chiếu
    const pp = assigned.filter((i) => i.json.group === 'passport');
    const R = 'WF-HK-10 Passport';
    const preq = await run(R, 'Build Requests', pp);
    assert.ok(preq[0].json.openai_body.messages[0].content[0].text.includes('hộ chiếu'));
    const pres = await run(R, 'Parse Result', [{ json: chat({ surname: 'Nguyễn', given_names: 'Văn A', sex: 'M', dob: '01/02/1990', passport_no: 'C0000000', passport_expiry: '01/01/2034' }) }], { 'Input From WF-HK-01': pp });
    assert.deepStrictEqual([pres[0].json.name, pres[0].json.by, pres[0].json.data.surname], ['IMG_1.jpg', 'ai', 'NGUYEN']);
    assert.strictEqual(pres[0].json.pages, undefined);                                     // không trả lại ảnh
    // ảnh thẻ
    const ph = assigned.filter((i) => i.json.group === 'photo');
    const bin = await run('WF-HK-17 Photo JPEG', 'To Binary', ph);
    assert.deepStrictEqual([bin[0].json.jpg_name, bin[0].binary.data.fileName], ['anh_the.jpg', 'anh_the.png']);
    const phr = await run('WF-HK-17 Photo JPEG', 'Photo Result', [{ json: { ok: true } }], { 'To Binary': bin });
    assert.deepStrictEqual([phr[0].json.name, phr[0].json.renamed_from, phr[0].json.data.key], ['anh_the.jpg', 'anh_the.png', 'hk_jobs/hk-abcd1234/anh_the.jpg']);
    const phe = await run('WF-HK-17 Photo JPEG', 'Photo Result', [{ json: { error: { message: '400' } } }], { 'To Binary': bin });
    assert.ok(/Không đổi được/.test(phe[0].json.error));

    // gom kết quả
    const none = assigned.filter((i) => i.json.group === 'none');
    const result = await run(W, 'Build Result', [...pres, ...phr, ...none], { 'Validate Input': v, 'Assign Kinds': assigned });
    const body = result[0].json.body;
    assert.strictEqual(result[0].json.job_id, 'hk-abcd1234');
    assert.deepStrictEqual(body.files.map((f) => [f.name, f.kind]).sort(),
      [['IMG_1.jpg', 'passport'], ['IMG_2.pdf', 'khac'], ['anh_the.jpg', 'photo'], ['chu_ky.png', 'signature'], ['ve.pdf', 've']]);
    assert.ok(body.files.find((f) => f.name === 'IMG_2.pdf').error.includes('timeout'));
    assert.ok(!JSON.stringify(body).includes('"pages"'));
  });

  await test('Build Error', async () => {
    const r = await run('WF-HK-01 Classify', 'Build Error', items([{ error: { message: 'HTTP 502', httpCode: 502 } }]),
      { 'Validate Input': items([{ job_id: 'hk-1', api_port: '20000', chat_id: 'c', chat_token: 't', staff: 'BAO', house: 'PHONG' }]) });
    assert.strictEqual(r[0].json.notification_type, 'error');
    assert.strictEqual(r[0].json.api_port, '20000');
    assert.ok(r[0].json.web_message.startsWith('Get AI Input: HTTP 502'));
    assert.ok(r[0].json.error.message.includes('LỖI ĐỌC HỒ SƠ HỒNG KÔNG'));
  });

  if (failures.length) {
    console.log(failures.join('\n'));
    console.log(`${passed} passed, ${failures.length} failed`);
    process.exit(1);
  }
  console.log(`${passed} passed`);
})();
