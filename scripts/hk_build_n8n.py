"""Build the n8n workflows of the HK flow (docs/hk_spec.md 5, HK-F3) into n8n-flow/patched-hk/.

    python scripts/hk_build_n8n.py [--out DIR]

New workflows only (nothing of the China flow is changed):
  WF-HK-00 Web Start        webhook visa-hk-start (called by the server, hk/jobs.py start) -> WF-HK-01
  WF-HK-01 Classify         GET /hk/jobs/{id}/ai-input -> AI classifies files without prefix -> Switch by group
                            -> one reader workflow per kind of paper -> Merge -> POST /hk/jobs/{id}/result
  WF-HK-10..16 readers      passport (+ cv_), CCCD, CMCV, CMTC, flight, hotel, old visas: prompt (docs 5.1) + normalize
  WF-HK-17 Photo            anh_the not JPEG -> Edit Image -> JPEG -> R2 (/r2/images)

The code of every Code node = hk/n8n_src/hk_lib.js + hk/n8n_src/nodes/<node>.js (tested in Node:
tests/hk_n8n_lib_cases.js, tests/hk_n8n_flow_cases.js). Node ids are stable (uuid5), so a rebuild gives a small diff.
Import order on n8n: readers + photo, then WF-HK-01, then WF-HK-00 (the Call nodes point at the workflow ids below).
"""
from __future__ import annotations

import argparse
import json
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "hk" / "n8n_src"
OUT = ROOT / "n8n-flow" / "patched-hk"
WORKFLOWS = ROOT / "n8n-flow" / "workflows"
SERVER = "http://160.250.5.191"
WEBHOOK_PATH = "visa-hk-start"
WF20_ID, WF20_NAME = "V7kay5BbH88xyMf2", "WF-20 — Notification Service"
DEFAULT_OPENAI = {"openAiApi": {"id": "1M9yXBtGqqfHCDhA", "name": "OpenAI account"}}
KEY_HEADER = {"parameters": [{"name": "X-Api-Key", "value": "={{ $env.VISA_API_KEY }}"}]}
_NS = uuid.UUID("6b0f5c1e-4a52-4a5e-9d2c-6b6b8f0a0000")       # stable node ids

# name, workflow id (16 chars), group in hk_lib.js HK_GROUPS (readers only)
READERS = [
    ("WF-HK-10 Passport", "HkWf10Passport00", "passport"),
    ("WF-HK-11 CCCD", "HkWf11Cccd000000", "cccd"),
    ("WF-HK-12 CMCV", "HkWf12Cmcv000000", "income"),
    ("WF-HK-13 CMTC", "HkWf13Cmtc000000", "deposit"),
    ("WF-HK-16 Old Visa", "HkWf16OldVisa000", "visa"),
    ("WF-HK-18 Leave", "HkWf18Leave00000", "leave"),
]
PHOTO = ("WF-HK-17 Photo JPEG", "HkWf17PhotoJpeg0")
WF00 = ("WF-HK-00 Web Start", "HkWf00WebStart00")
WF01 = ("WF-HK-01 Classify", "HkWf01Classify00")
# Switch outputs of WF-HK-01, same order as HK_GROUPS in hk_lib.js
GROUPS = [r[2] for r in READERS] + ["photo", "none"]


def openai_credentials() -> dict:
    """The OpenAI credential the China flow uses (WF-04 Classify Document), else the known default."""
    for f in WORKFLOWS.glob("*WF-04_Document_Classification*.json"):
        w = json.loads(f.read_text(encoding="utf-8-sig"))
        for n in w.get("nodes", []):
            if n.get("name") == "Classify Document" and n.get("credentials"):
                return n["credentials"]
    return DEFAULT_OPENAI


def lib_code(node_file: str, prelude: str = "") -> str:
    lib = (SRC / "hk_lib.js").read_text(encoding="utf-8")
    node = (SRC / "nodes" / node_file).read_text(encoding="utf-8")
    return f"{lib}\n// ===================== node =====================\n{prelude}{node}"


def plain_code(node_file: str) -> str:
    return (SRC / "nodes" / node_file).read_text(encoding="utf-8")


class Wf:
    def __init__(self, name: str, wf_id: str):
        assert len(wf_id) == 16 and wf_id.isalnum(), wf_id
        self.name, self.id = name, wf_id
        self.nodes: list[dict] = []
        self.connections: dict[str, dict] = {}

    def add(self, name: str, type_: str, version: float, params: dict, pos: tuple[int, int], **extra) -> str:
        node = {"parameters": params, "id": str(uuid.uuid5(_NS, f"{self.id}:{name}")), "name": name,
                "type": type_, "typeVersion": version, "position": list(pos), **extra}
        self.nodes.append(node)
        return name

    def code(self, name: str, js: str, pos, **extra) -> str:
        return self.add(name, "n8n-nodes-base.code", 2, {"jsCode": js}, pos, **extra)

    def link(self, src: str, dst: str, out: int = 0, inp: int = 0) -> None:
        outs = self.connections.setdefault(src, {"main": []})["main"]
        while len(outs) <= out:
            outs.append([])
        outs[out].append({"node": dst, "type": "main", "index": inp})

    def json(self) -> dict:
        names = {n["name"] for n in self.nodes}
        for src, v in self.connections.items():
            assert src in names, src
            for out in v["main"]:
                for c in out:
                    assert c["node"] in names, (src, c["node"])
        return {"name": self.name, "nodes": self.nodes, "connections": self.connections, "active": False,
                "settings": {"executionOrder": "v1", "binaryMode": "separate"}, "id": self.id, "pinData": {},
                "meta": None, "tags": []}


def http(url: str, method: str = "GET", body: str | None = None, **opts) -> dict:
    p = {"method": method, "url": url, "sendHeaders": True, "headerParameters": KEY_HEADER, "options": opts}
    if body is not None:
        p.update(sendBody=True, specifyBody="json", jsonBody=body)
    return p


def openai_http(cred: dict) -> tuple[dict, dict]:
    params = {"method": "POST", "url": "https://api.openai.com/v1/chat/completions", "authentication": "predefinedCredentialType",
              "nodeCredentialType": "openAiApi", "sendBody": True, "specifyBody": "json",
              "jsonBody": "={{ JSON.stringify($json.openai_body) }}",
              "options": {"batching": {"batch": {"batchSize": 5, "batchInterval": 0}}, "timeout": 120000}}
    return params, {"credentials": cred, "retryOnFail": True, "maxTries": 3, "onError": "continueRegularOutput"}


def call(wf_name: str, wf_id: str) -> dict:
    return {"workflowId": {"__rl": True, "value": wf_id, "mode": "list", "cachedResultUrl": f"/workflow/{wf_id}",
                           "cachedResultName": wf_name},
            "workflowInputs": {"mappingMode": "defineBelow", "value": {}, "matchingColumns": [], "schema": [],
                               "attemptToConvertTypes": False, "convertFieldsToString": True},
            "options": {}}


def bool_rule(expr: str, key: str | None = None) -> dict:
    rule = {"conditions": {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 3},
                           "conditions": [{"id": str(uuid.uuid5(_NS, expr)), "leftValue": f"={{{{ {expr} }}}}", "rightValue": "",
                                           "operator": {"type": "boolean", "operation": "true", "singleValue": True}}],
                           "combinator": "and"}}
    if key:
        rule.update(renameOutput=True, outputKey=key)
    return rule


def progress(job_expr: str, port_expr: str, body: str) -> dict:
    return http(f"={SERVER}:{{{{ {port_expr} }}}}/hk/jobs/{{{{ {job_expr} }}}}/progress", "POST", body, timeout=5000)


def trigger(w: Wf, name: str = "Input From WF-HK-01") -> str:
    return w.add(name, "n8n-nodes-base.executeWorkflowTrigger", 1.1, {"inputSource": "passthrough"}, (0, 0))


def build_reader(name: str, wf_id: str, group: str, cred: dict) -> dict:
    w = Wf(name, wf_id)
    t = trigger(w)
    prelude = f"const HK_GROUP = {json.dumps(group)};\n"
    b = w.code("Build Requests", lib_code("reader_request.js", prelude), (240, 0))
    params, extra = openai_http(cred)
    r = w.add("Read Document", "n8n-nodes-base.httpRequest", 4.2, params, (480, 0), **extra)
    p = w.code("Parse Result", lib_code("reader_parse.js", prelude), (720, 0))
    w.link(t, b)
    w.link(b, r)
    w.link(r, p)
    return w.json()


def build_photo() -> dict:
    w = Wf(*PHOTO)
    t = trigger(w)
    b = w.code("To Binary", plain_code("photo_binary.js"), (240, 0))
    c = w.add("Convert JPEG", "n8n-nodes-base.editImage", 1,
              {"operation": "resize", "width": 4000, "height": 4000, "resizeOption": "onlyIfLarger",
               "options": {"format": "jpeg", "quality": 92}}, (480, 0))
    up = {"method": "POST", "url": f"={SERVER}:{{{{ $json.api_port }}}}/r2/images", "sendHeaders": True,
          "headerParameters": KEY_HEADER, "sendBody": True, "contentType": "multipart-form-data",
          "bodyParameters": {"parameters": [
              {"name": "mode", "value": "upload"},
              {"name": "key", "value": "={{ $json.prefix + $json.jpg_name }}"},
              {"name": "content_type", "value": "image/jpeg"},
              {"parameterType": "formBinaryData", "name": "file", "inputDataFieldName": "data"}]},
          "options": {"timeout": 60000}}
    u = w.add("Upload JPEG", "n8n-nodes-base.httpRequest", 4.2, up, (720, 0),
              retryOnFail=True, maxTries=3, onError="continueRegularOutput")
    r = w.code("Photo Result", plain_code("photo_result.js"), (960, 0))
    w.link(t, b)
    w.link(b, c)
    w.link(c, u)
    w.link(u, r)
    return w.json()


def build_wf01(cred: dict) -> dict:
    w = Wf(*WF01)
    err = {"onError": "continueErrorOutput"}
    t = trigger(w, "WF-HK-01")
    v = w.code("Validate Input", plain_code("wf01_validate.js"), (240, 200), **err)
    ps = w.add("Progress: start", "n8n-nodes-base.httpRequest", 4.2,
               progress("$json.job_id", "$json.api_port", "={{ JSON.stringify({ step: 'n8n_started', message: 'n8n bắt đầu đọc file' }) }}"),
               (480, 0), executeOnce=True, onError="continueRegularOutput")
    g = w.add("Get AI Input", "n8n-nodes-base.httpRequest", 4.2,
              http(f"={SERVER}:{{{{ $json.api_port }}}}/hk/jobs/{{{{ $json.job_id }}}}/ai-input", timeout=300000), (480, 200), **err)
    s = w.code("Split Files", plain_code("wf01_split.js"), (720, 200), **err)
    n = w.add("Need Classify?", "n8n-nodes-base.if", 2.3, {**bool_rule("$json.needs === 'classify'"), "options": {}}, (960, 200))
    bc = w.code("Build Classify Request", lib_code("wf01_classify_request.js"), (1200, 100))
    params, extra = openai_http(cred)
    cd = w.add("Classify Document", "n8n-nodes-base.httpRequest", 4.2, params, (1440, 100), **extra)
    pc = w.code("Parse Classification", lib_code("wf01_parse_classify.js"), (1680, 100), **err)
    mk = w.add("Merge Kinds", "n8n-nodes-base.merge", 3.2, {}, (1920, 200))
    a = w.code("Assign Kinds", lib_code("wf01_assign.js"), (2160, 200), **err)
    pk = w.add("Progress: classified", "n8n-nodes-base.httpRequest", 4.2,
               progress("$json.job_id", "$json.api_port",
                        "={{ JSON.stringify({ step: 'classified', message: 'Đã phân loại ' + $input.all().length + ' file, đang đọc' }) }}"),
               (2400, 0), executeOnce=True, onError="continueRegularOutput")
    sw = w.add("Switch Group", "n8n-nodes-base.switch", 3.4,
               {"rules": {"values": [bool_rule(f"$json.group === '{grp}'", grp) for grp in GROUPS]}, "options": {}}, (2400, 300))
    mr = w.add("Merge Read", "n8n-nodes-base.merge", 3.2, {"numberInputs": len(GROUPS)}, (2880, 300))
    calls = [(r[0], r[1]) for r in READERS] + [PHOTO]
    for i, (wf_name, wf_id) in enumerate(calls):
        c = w.add(f"Call '{wf_name}'", "n8n-nodes-base.executeWorkflow", 1.3, call(wf_name, wf_id), (2640, 120 + i * 120), **err)
        w.link(sw, c, out=i)
        w.link(c, mr, inp=i)
    w.link(sw, mr, out=len(GROUPS) - 1, inp=len(GROUPS) - 1)            # "none": nothing to read
    br = w.code("Build Result", lib_code("wf01_result.js"), (3120, 300), **err)
    pr = w.add("Post Result", "n8n-nodes-base.httpRequest", 4.2,
               http(f"={SERVER}:{{{{ $json.api_port }}}}/hk/jobs/{{{{ $json.job_id }}}}/result", "POST",
                    "={{ JSON.stringify($json.body) }}", timeout=60000),
               (3360, 300), retryOnFail=True, maxTries=3, **err)
    # errors
    be = w.code("Build Error", plain_code("wf01_error.js"), (3360, 800))
    pe = w.add("Progress: error", "n8n-nodes-base.httpRequest", 4.2,
               progress("$json.job_id", "$json.api_port", "={{ JSON.stringify({ step: 'error', message: $json.web_message }) }}"),
               (3600, 700), onError="continueRegularOutput")
    se = w.add("Send Error To WF-20", "n8n-nodes-base.executeWorkflow", 1.3, call(WF20_NAME, WF20_ID), (3600, 900),
               onError="continueRegularOutput")
    mf = w.add("Mark Execution Failed", "n8n-nodes-base.stopAndError", 1,
               {"errorMessage": "={{ $('Build Error').first().json.web_message }}"}, (3840, 900))

    w.link(t, v)
    w.link(v, ps)                       # side branch first (above): runs before the main branch
    w.link(v, g)
    w.link(v, be, out=1)
    w.link(g, s)
    w.link(g, be, out=1)
    w.link(s, n)
    w.link(s, be, out=1)
    w.link(n, bc, out=0)
    w.link(n, mk, out=1, inp=1)
    w.link(bc, cd)
    w.link(cd, pc)
    w.link(pc, mk, inp=0)
    w.link(pc, be, out=1)
    w.link(mk, a)
    w.link(a, pk)
    w.link(a, sw)
    w.link(a, be, out=1)
    for name in [f"Call '{c[0]}'" for c in calls]:
        w.link(name, be, out=1)
    w.link(mr, br)
    w.link(br, pr)
    w.link(br, be, out=1)
    w.link(pr, be, out=1)
    w.link(be, pe)
    w.link(be, se)
    w.link(se, mf)
    return w.json()


def build_wf00() -> dict:
    w = Wf(*WF00)
    h = w.add("Webhook", "n8n-nodes-base.webhook", 2,
              {"httpMethod": "POST", "path": WEBHOOK_PATH, "responseMode": "responseNode", "options": {}}, (0, 0),
              webhookId=str(uuid.uuid5(_NS, "hk-webhook")))
    c = w.code("Check Key & Build", plain_code("wf00_check.js"), (240, 0))
    r = w.add("Respond OK", "n8n-nodes-base.respondToWebhook", 1.1,
              {"respondWith": "json", "responseBody": "={{ JSON.stringify({ ok: true, job_id: $json.job_id }) }}", "options": {}},
              (480, 0))
    k = w.add(f"Call '{WF01[0]}'", "n8n-nodes-base.executeWorkflow", 1.3, call(*WF01), (720, 0))
    w.link(h, c)
    w.link(c, r)
    w.link(r, k)
    return w.json()


def build_all() -> dict[str, dict]:
    cred = openai_credentials()
    out = {f"{wf_id}_{name.replace(' ', '_')}.json": build_reader(name, wf_id, grp, cred) for name, wf_id, grp in READERS}
    out[f"{PHOTO[1]}_{PHOTO[0].replace(' ', '_')}.json"] = build_photo()
    out[f"{WF01[1]}_{WF01[0].replace(' ', '_')}.json"] = build_wf01(cred)
    out[f"{WF00[1]}_{WF00[0].replace(' ', '_')}.json"] = build_wf00()
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, wf in build_all().items():
        (out / name).write_text(json.dumps(wf, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{out.name}/{name}  ({len(wf['nodes'])} nodes)")


if __name__ == "__main__":
    main()
