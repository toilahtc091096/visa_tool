// ---------- paste a curl, edit the JSON, run it (Postman-like) ----------
const PORT_HOUSE = { 10000: "HAI", 20000: "PHONG", 30000: "TAI" };

// Shell-like split: handles '...' (with ''' inside), "..." with \-escapes, and line continuations.
function shellWords(s) {
  s = s.replace(/\\\r?\n/g, " ");
  const out = [];
  let cur = null,
    i = 0;
  const push = () => {
    if (cur !== null) out.push(cur);
    cur = null;
  };
  while (i < s.length) {
    const c = s[i];
    if (/\s/.test(c)) {
      push();
      i++;
      continue;
    }
    cur = cur ?? "";
    if (c === "'") {
      const j = s.indexOf("'", i + 1);
      if (j < 0) throw new Error("Thiếu dấu ' đóng");
      cur += s.slice(i + 1, j);
      i = j + 1;
    } else if (c === '"') {
      i++;
      while (i < s.length && s[i] !== '"') {
        if (s[i] === "\\" && i + 1 < s.length) {
          cur += s[i + 1];
          i += 2;
        } else cur += s[i++];
      }
      if (s[i] !== '"') throw new Error('Thiếu dấu " đóng');
      i++;
    } else if (c === "\\" && i + 1 < s.length) {
      cur += s[i + 1];
      i += 2;
    } else {
      cur += c;
      i++;
    }
  }
  push();
  return out;
}

function parseCurl(text) {
  const w = shellWords(text.trim());
  if (!w.length || w[0] !== "curl")
    throw new Error("Không phải lệnh curl");
  let url = "",
    data = null;
  for (let i = 1; i < w.length; i++) {
    const a = w[i];
    if (["-d", "--data", "--data-raw", "--data-binary"].includes(a))
      data = w[++i];
    else if (
      ["-H", "--header", "-X", "--request", "-m", "--max-time"].includes(
        a,
      )
    )
      i++;
    else if (/^https?:\/\//.test(a)) url = a;
  }
  if (!url) throw new Error("Không thấy địa chỉ http trong curl");
  if (data == null)
    throw new Error("Không thấy phần -d '{...}' trong curl");
  const port = (url.match(/^https?:\/\/[^/:]+:(\d+)/) || [])[1] || "";
  if (!/\/run(\?|$)/.test(url)) throw new Error("Curl không gọi /run");
  let body;
  try {
    body = JSON.parse(data);
  } catch (e) {
    throw new Error("JSON trong curl bị lỗi: " + e.message);
  }
  return { port, body };
}

let curlPort = "";
function loadCurl(text, message) {
  replaceCurl(text);
  $("tabCurl").click();
  $("parseBtn").click();
  window.scrollTo({ top: 0, behavior: "smooth" });
  toast(message);
}
$("curlText").addEventListener("input", () => {
  $("curlEdit").classList.add("hidden");
  curlPort = "";
  clearCaseImages();
  clearReqView();
});

$("parseBtn").onclick = () => {
  clear($("curlMsg"));
  $("curlResult").classList.add("hidden");
  try {
    const { port, body } = parseCurl($("curlText").value);
    const house = PORT_HOUSE[port];
    if (!house)
      throw new Error(`Cổng ${port || "(không có)"} không thuộc nhà nào`);
    curlPort = port;
    setHistHouse(house);
    $("curlHouseInfo").textContent = `Nhà ${house} (cổng ${port})`;
    $("curlBody").value = groupedJson(body);
    $("curlBodyInfo").textContent =
      `${Object.keys(body).length} trường` +
      (body.passportNumber ? ` · hộ chiếu ${body.passportNumber}` : "");
    $("curlBody").classList.remove("bad");
    clear($("curlBodyErr"));
    $("curlBodyErr").classList.add("hidden");
    $("curlEdit").classList.remove("hidden");
    fillAuthorization(house, port);
    showCaseImages(
      house,
      String(body.passportNumber || "").trim(),
      body.old_issueDate,
      body.visa_type,
    ); // already on R2: no need to wait for Chạy
    showReqView(
      String(body.job_id || "").trim(),
      String(body.passportNumber || "").trim(),
    );
    applyCurlOverrides(
      port,
      String(body.passportNumber || "").trim(),
      String(body.job_id || "").trim(),
    );
  } catch (e) {
    show($("curlMsg"), e.message, false);
    $("curlEdit").classList.add("hidden");
    clearCaseImages();
  }
};

// Start form "Số tháng" / "Nhập cảnh" of the job this curl belongs to (by job_id, else passport):
// written over apply_visa_validity / entries_type (n8n is not changed: it sends its own values).
const ENTRIES_LABEL = { S: "1 lần", D: "2 lần", M: "nhiều lần" };
async function applyCurlOverrides(port, passport, jobId) {
  if (!passport && !jobId) return;
  let r;
  try {
    r = await api(
      `/web/curl-overrides?passport=${encodeURIComponent(passport)}&job_id=${encodeURIComponent(jobId)}`,
    );
  } catch (e) {
    return; // nothing found / no DB: the curl stays as it is
  }
  const ov = (r && r.overrides) || {};
  if (!Object.keys(ov).length || curlPort !== port) return;
  let body;
  try {
    body = JSON.parse($("curlBody").value);
  } catch (e) {
    return;
  }
  if (String(body.passportNumber || "").trim() !== passport) return; // another curl was read meanwhile
  const done = [];
  if (ov.apply_visa_validity !== undefined) {
    if (String(body.apply_visa_validity ?? "") !== String(ov.apply_visa_validity))
      done.push(`số tháng ${body.apply_visa_validity ?? "(trống)"} → ${ov.apply_visa_validity}`);
    body.apply_visa_validity = ov.apply_visa_validity;
  }
  if (ov.entries_type) {
    if (String(body.entries_type || "") !== ov.entries_type)
      done.push(`nhập cảnh ${ENTRIES_LABEL[body.entries_type] || body.entries_type || "(trống)"} → ${ENTRIES_LABEL[ov.entries_type]}`);
    body.entries_type = ov.entries_type;
  }
  if (!done.length) return; // the curl already has these values
  $("curlBody").value = groupedJson(body);
  $("curlBodyInfo").textContent += ` · ghi đè theo form khởi chạy: ${done.join(", ")}`;
  toast(`Đã ghi đè theo form khởi chạy: ${done.join(", ")}`);
}

// Curl from n8n has "authorization": "" (the server uses the house's stored token): show that token in the JSON.
async function fillAuthorization(house, port) {
  let body;
  try {
    body = JSON.parse($("curlBody").value);
  } catch (e) {
    return;
  }
  if (String(body.authorization || "").trim()) return;
  try {
    const token = await currentToken(house);
    if (!token || curlPort !== port) return; // another curl was read meanwhile
    body = JSON.parse($("curlBody").value);
    if (String(body.authorization || "").trim()) return; // edited meanwhile
    body.authorization = token;
    $("curlBody").value = groupedJson(body);
    $("curlBodyInfo").textContent +=
      ` · authorization: token hiện tại của nhà ${house}`;
  } catch (e) {
    /* not fatal: the server uses the stored token anyway */
  }
}

// Same key twice in one JSON object (e.g. a field pasted from the history that the body
// already has): JSON.parse keeps the last one silently, so find them and say where.
function duplicateKeys(text) {
  const stack = []; // {obj: true, keys: Map(key -> [lines]), expectKey} | {obj: false}
  const dupes = [];
  let line = 1;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === "\n") {
      line++;
      continue;
    }
    const top = stack[stack.length - 1];
    if (c === "{")
      stack.push({ obj: true, keys: new Map(), expectKey: true });
    else if (c === "[") stack.push({ obj: false });
    else if (c === "}" || c === "]") {
      const done = stack.pop();
      if (done && done.obj)
        for (const [k, lines] of done.keys)
          if (lines.length > 1) dupes.push({ key: k, lines });
    } else if (c === ",") {
      if (top && top.obj) top.expectKey = true;
    } else if (c === '"') {
      let j = i + 1,
        s = "";
      while (j < text.length && text[j] !== '"') {
        if (text[j] === "\\") {
          s += text[j + 1] || "";
          j += 2;
        } else {
          if (text[j] === "\n") line++;
          s += text[j++];
        }
      }
      if (top && top.obj && top.expectKey) {
        if (!top.keys.has(s)) top.keys.set(s, []);
        top.keys.get(s).push(line);
        top.expectKey = false;
      }
      i = j;
    }
  }
  return dupes.sort((a, b) => a.lines[0] - b.lines[0]);
}
