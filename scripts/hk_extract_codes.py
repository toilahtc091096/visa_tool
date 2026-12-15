"""Build the Hong Kong (ImmD form ID 1003A) code tables and the blank form from HAR recordings.

Usage (from the repo root):
    python scripts/hk_extract_codes.py
    python scripts/hk_extract_codes.py --session-har <file.har> --form-har <file.har>

Inputs (gitignored, they hold customer data):
    resources/hongkong/hk_session_captcha.har  page load with every file (main.*.js, the visitor chunk, i18n)
    resources/hongkong/hk_step1_form.har       Step 1 filled by hand (drawFormA request)

Outputs (committed, no customer data):
    hk/codes/immd_codes.json              dropdown / radio codes, labels, max lengths
    hk/templates/form1003A_blank.json     drawFormA body with every value cleared

Run again when ImmD ships a new front end (new main.*.js hash or appVer).
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SESSION_HAR = ROOT / "resources" / "hongkong" / "hk_session_captcha.har"
DEFAULT_FORM_HAR = ROOT / "resources" / "hongkong" / "hk_step1_form.har"
CODES_OUT = ROOT / "hk" / "codes" / "immd_codes.json"
BLANK_OUT = ROOT / "hk" / "templates" / "form1003A_blank.json"

# Angular module holding the visitor form (1003A) template, inside a lazy chunk.
VISITOR_TEMPLATE_MARKER = "visitor.TITLE"
VISITOR_FIELD_MARKER = 'id="visitCountries1"'

# Dropdown component -> its code lists, as used by the 1003A template.
DROPDOWNS = {
    "nat-domicile-drop-down": "nationality / compCountries1..8",
    "nat-entry-drop-down": "visitCountries1..3",
    "td-type-drop-down": "travelDocType",
}

# Values kept in the blank form: constants of the form, not applicant data.
BLANK_KEEP_KEYS = {"appType", "appVer", "partyRole", "lang", "flowType", "option4", "saveVer", "addrFmt", "langInd"}


# --- HAR -------------------------------------------------------------------

def load_entries(har_path: Path) -> list[dict]:
    with open(har_path, encoding="utf-8-sig") as f:
        return json.load(f)["log"]["entries"]


def response_text(entry: dict) -> str:
    content = entry["response"].get("content", {})
    text = content.get("text") or ""
    if content.get("encoding") == "base64":
        return base64.b64decode(text).decode("utf-8", errors="replace")
    return text


def find_script(entries: list[dict], predicate) -> tuple[str, str]:
    for e in entries:
        url = e["request"]["url"]
        if not re.search(r"\.js(\?|$)", url):
            continue
        text = response_text(e)
        if text and predicate(url, text):
            return url, text
    raise SystemExit("script not found in HAR: record it with the 'All' filter and 'Disable cache' ticked")


def i18n_tables(entries: list[dict]) -> dict:
    """Every assets/i18n/<group>/en-US.json merged into one dict."""
    merged: dict = {}
    for e in entries:
        if "/assets/i18n/" in e["request"]["url"] and e["request"]["url"].endswith("/en-US.json"):
            text = response_text(e).lstrip("﻿")
            if text:
                deep_merge(merged, json.loads(text))
    return merged


def deep_merge(into: dict, other: dict) -> None:
    for k, v in other.items():
        if isinstance(v, dict) and isinstance(into.get(k), dict):
            deep_merge(into[k], v)
        else:
            into.setdefault(k, v)


def translate(i18n: dict, key: str) -> str:
    node = i18n
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return ""
        node = node[part]
    return node.strip() if isinstance(node, str) else ""


# --- JS literals -----------------------------------------------------------

_JS_STRING = r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''
_JS_VALUE = _JS_STRING + r"|!0|!1|true|false|null|-?\d+(?:\.\d+)?"
_ITEM_START = re.compile(r"\{")
_FIELD = re.compile(r"(\w+):(" + _JS_VALUE + r")")
# (code key, name key) per list type
_CODE_KEYS = (("natCd", "natDesc"), ("tdType", "tdTypeDesc"), ("cdKey", "cdDesc"), ("selectType", "selectTypeDesc"))


_JS_ESCAPE = re.compile(r"\\(u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|.)", re.S)
_SIMPLE_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}


def js_string(literal: str) -> str:
    """Value of a JS string literal ('...' or "...")."""
    def unescape(m: re.Match) -> str:
        esc = m.group(1)
        if esc[0] in "ux" and len(esc) > 1:
            return chr(int(esc[1:], 16))
        return _SIMPLE_ESCAPES.get(esc, esc)
    return _JS_ESCAPE.sub(unescape, literal[1:-1])


def js_value(literal: str):
    if literal[0] in "\"'":
        return js_string(literal)
    return {"!0": True, "!1": False, "true": True, "false": False, "null": None}.get(literal, literal)


def parse_en_list(js: str, start: int) -> list[tuple[str, str]]:
    """(code, name) of each flat object in the array opening at js[start] == '['."""
    items, pos = [], start + 1
    while js[pos] != "]":
        if not _ITEM_START.match(js, pos):
            raise ValueError(f"unexpected JS at {pos}: {js[pos:pos + 80]!r}")
        pos += 1
        fields = {}
        while js[pos] != "}":
            m = _FIELD.match(js, pos)
            if not m:
                raise ValueError(f"unexpected JS at {pos}: {js[pos:pos + 80]!r}")
            fields[m.group(1)] = js_value(m.group(2))
            pos = m.end()
            if js[pos] == ",":
                pos += 1
        pos += 1
        if js[pos] == ",":
            pos += 1
        for code_key, name_key in _CODE_KEYS:
            if code_key in fields:
                items.append((str(fields[code_key]).strip(), str(fields.get(name_key, "")).strip()))
                break
    return items


def component_lists(main_js: str, selector: str) -> dict[str, list[tuple[str, str]]]:
    """The {"en-US": [...]} lists set in the constructor of one Angular component."""
    end = main_js.find(f'selector:"{selector}"')
    if end < 0:
        raise SystemExit(f"component {selector} not found in main.js")
    begin = main_js.rfind('selector:"', 0, end)
    segment_start = begin if begin >= 0 else 0
    lists = {}
    for m in re.finditer(r'this\.(\w+)=\{"en-US":\[', main_js[segment_start:end]):
        name = m.group(1)
        lists[name] = parse_en_list(main_js, segment_start + m.end() - 1)
    return lists


def code_list(items: list[tuple[str, str]]) -> list[dict]:
    seen, out = set(), []
    for code, name in items:
        if code and code not in seen:
            seen.add(code)
            out.append({"code": code, "name": name})
    return out


# --- visitor template ------------------------------------------------------

def visitor_template(chunk_js: str) -> str:
    field = chunk_js.find(VISITOR_FIELD_MARKER)
    start = chunk_js.rfind(":function(", 0, field)
    start = chunk_js.rfind(",", 0, start)
    nxt = re.compile(r",[\w$]{4}:function\(").search(chunk_js, field)
    raw = chunk_js[start:nxt.start() if nxt else len(chunk_js)]
    return raw.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\'", "'").replace('\\"', '"')


def template_radios(tpl: str, i18n: dict) -> dict:
    radios: dict[str, list[dict]] = {}
    for m in re.finditer(r"<input\b([^>]*type=\"radio\"[^>]*)>(.*?)</label>", tpl, re.S):
        attrs, after = m.group(1), m.group(2)
        name = re.search(r'formControlName="(\w+)"', attrs) or re.search(r'name="(\w+)"', attrs)
        value = re.search(r'value="([^"]*)"', attrs)
        if not (name and value):
            continue
        key = re.search(r"\{\{'([\w.]+)' \| translate\}\}", after)
        label = translate(i18n, key.group(1)) if key else ""
        options = radios.setdefault(name.group(1), [])
        if all(o["value"] != value.group(1) for o in options):
            options.append({"value": value.group(1), "label": label})
    return radios


def template_static_selects(tpl: str, i18n: dict) -> dict:
    selects = {}
    for m in re.finditer(r"<select\b([^>]*)>(.*?)</select>", tpl, re.S):
        name = re.search(r'formControlName="(\w+)"', m.group(1))
        if not name or name.group(1) in selects:
            continue
        options = []
        for o in re.finditer(r"<option[^>]*value=['\"]([^'\"{]*)['\"][^>]*>(.*?)</option>", m.group(2), re.S):
            if o.group(1) in ("", "-1", "00", "0000"):   # placeholders; day/month/year lists are built in code
                continue
            key = re.search(r"\{\{'([\w.]+)' \| translate\}\}", o.group(2))
            label = translate(i18n, key.group(1)) if key else o.group(2).strip()
            options.append({"value": o.group(1), "label": label})
        if options:
            selects[name.group(1)] = options
    return selects


def template_maxlength(tpl: str) -> dict:
    lengths = {}
    for tag in re.findall(r"<(?:input|textarea)\b[^>]*>", tpl, re.S):
        name = re.search(r'formControlName="(\w+)"', tag)
        size = re.search(r'maxlength="(\d+)"', tag)
        if name and size:
            lengths[name.group(1)] = int(size.group(1))
    return dict(sorted(lengths.items()))


def template_dropdown_fields(tpl: str) -> dict:
    fields: dict[str, list[str]] = {}
    for comp, field in re.findall(r"<([a-z0-9-]+-drop-down)\b[^>]*?inputFormControlName\]=\"'(\w+)'", tpl, re.S):
        fields.setdefault(comp, [])
        if field not in fields[comp]:
            fields[comp].append(field)
    return fields


# --- blank form ------------------------------------------------------------

def blank_value(key: str, value):
    if isinstance(value, dict):
        return {k: blank_value(k, v) for k, v in value.items()}
    if isinstance(value, list):
        return []
    if key in BLANK_KEEP_KEYS or value is None:
        return value
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return 0
    return ""


def blank_form(form_entries: list[dict]) -> dict:
    for e in form_entries:
        if "/pnv/visit/drawFormA" in e["request"]["url"]:
            return blank_value("", json.loads(e["request"]["postData"]["text"]))
    raise SystemExit("drawFormA request not found in the form HAR")


def leftover_values(node, path="") -> list[str]:
    """Paths still holding a non-empty string outside the kept keys (should be none)."""
    found = []
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(v, (dict, list)):
                found += leftover_values(v, f"{path}.{k}")
            elif isinstance(v, str) and v and k not in BLANK_KEEP_KEYS:
                found.append(f"{path}.{k}")
    return found


# --- main ------------------------------------------------------------------

def build(session_har: Path, form_har: Path) -> tuple[dict, dict]:
    entries = load_entries(session_har)
    main_url, main_js = find_script(entries, lambda u, t: "/main." in u and 'selector:"nat-entry-drop-down"' in t)
    chunk_url, chunk_js = find_script(entries, lambda u, t: VISITOR_TEMPLATE_MARKER in t and VISITOR_FIELD_MARKER in t)
    i18n = i18n_tables(entries)
    tpl = visitor_template(chunk_js)

    domicile = component_lists(main_js, "nat-domicile-drop-down")
    entry = component_lists(main_js, "nat-entry-drop-down")
    td_type = component_lists(main_js, "td-type-drop-down")

    form = blank_form(load_entries(form_har))
    leftovers = leftover_values(form)
    if leftovers:
        raise SystemExit(f"blank form still has values: {leftovers[:10]}")

    codes = {
        "meta": {
            "source_main_js": main_url.rsplit("/", 1)[-1],
            "source_visitor_chunk": chunk_url.rsplit("/", 1)[-1],
            "app_ver": form.get("appVer", ""),
            "app_type": form.get("appType", ""),
            "extracted_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "dropdown_fields": template_dropdown_fields(tpl),
            "note": "Generated by scripts/hk_extract_codes.py. TWP = Mainland China, TWN = Taiwan.",
        },
        "nationality": code_list(domicile["natCds"]),
        "visit_countries": code_list(entry.get("domicilesChinese", []) + entry.get("domiciles", []) + entry["natCds"]),
        "companion_countries": code_list(domicile.get("domicilesChinese", []) + domicile.get("domiciles", []) + domicile["natCds"]),
        "travel_doc_types": code_list(td_type["tdTypes"]),
        "radios": template_radios(tpl, i18n),
        "selects": template_static_selects(tpl, i18n),
        "maxlength": template_maxlength(tpl),
    }
    return codes, form


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--session-har", type=Path, default=DEFAULT_SESSION_HAR)
    parser.add_argument("--form-har", type=Path, default=DEFAULT_FORM_HAR)
    args = parser.parse_args(argv)
    codes, form = build(args.session_har, args.form_har)
    write_json(CODES_OUT, codes)
    write_json(BLANK_OUT, form)
    print(f"{CODES_OUT.relative_to(ROOT)}: nationality {len(codes['nationality'])}, "
          f"visit_countries {len(codes['visit_countries'])}, travel_doc_types {len(codes['travel_doc_types'])}, "
          f"radios {len(codes['radios'])}, selects {len(codes['selects'])}, maxlength {len(codes['maxlength'])}")
    print(f"{BLANK_OUT.relative_to(ROOT)}: form1003A keys {len(form.get('form1003A', {}))}, appVer {form.get('appVer')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
