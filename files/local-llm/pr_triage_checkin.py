#!/usr/bin/env python3
"""Mac check-in for the n8n triage queue. Advisory only; fails open.

Every failure path exits 0 and does nothing: no n8n, no model server, low
battery, memory pressure, another run in progress. n8n owns the queue, leases
and validation; this client only claims, infers, pre-validates and submits.

  checkin.py                     # normal run (launchd)
  checkin.py --dry-run JOB.json  # infer on a local job file, print, no n8n
"""
import fcntl, json, os, re, socket, subprocess, sys, threading, time, urllib.request
from pathlib import Path

N8N = os.environ.get("TRIAGE_N8N_URL", "")  # triage webhook base URL
OLLAMA = os.environ.get("TRIAGE_OLLAMA_URL", "http://127.0.0.1:11434")
MODEL = os.environ.get("TRIAGE_MODEL", "qwen3.6:35b-a3b")
KEYCHAIN_SERVICE = "pr-triage-n8n"
MAX_JOBS, BUDGET_S, INFER_TIMEOUT_S, HEARTBEAT_S = 3, 25 * 60, 8 * 60, 5 * 60
MIN_BATTERY, MIN_FREE_MEM_PCT = 40, 25
LOG = Path.home() / "Library/Logs/pr-triage/checkin.log"
LOCK = Path.home() / "Library/Caches/pr-triage.lock"

# Mirrors n8n's validateModelResult (fluxcd apps/tools/n8n/triage/rules.js).
# A result n8n would reject is not sent; a reason n8n would keep is not dropped.
VERDICTS = ("low", "review", "block")
BODY_KEYS = ("job_id", "lease_token", "head_sha", "model", "model_digest",
             "verdict", "confidence", "reasons", "summary")
REASON_CODE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_REASONS, CODE_MAX, EVIDENCE_MIN, EVIDENCE_MAX, SUMMARY_MAX = 3, 40, 12, 2000, 600
DIGEST = re.compile(r"^[0-9a-f]{64}$")
# JavaScript's \s and String.prototype.trim() whitespace, which differs from
# Python's (no \x1c-\x1f or \x85; adds U+FEFF).
JS_WS = "\t\n\v\f\r \U000000a0\U00001680\U00002000-\U0000200a\U00002028\U00002029\U0000202f\U0000205f\U00003000\U0000feff"

SYSTEM = """You review one dependency-update PR for a home Kubernetes GitOps repo. Advisory only; a human merges.
Deterministic rule findings are included; do not contradict a rule marked blocked.
Reply with ONLY JSON: {"verdict":"low|review|block","confidence":0.0-1.0,
"reasons":[{"code":"kebab-case","evidence":"<exact quote copied from the payload>"}],"summary":"<=600 chars"}
Evidence rules: give at most 3 reasons. Each evidence string must be ONE complete line or sentence copied character-for-character from the payload, keeping backticks, markdown and arrows exactly as written. Never shorten with '...', never paraphrase, never join lines. If unsure, choose review."""
# Not sent: Ollama's MLX runner rejects "format" (501). Kept as the shape n8n validates.
SCHEMA = {"type": "object", "required": ["verdict", "confidence", "reasons", "summary"],
          "properties": {"verdict": {"enum": ["low", "review", "block"]}, "confidence": {"type": "number"},
                         "reasons": {"type": "array", "items": {"type": "object", "required": ["code", "evidence"],
                                     "properties": {"code": {"type": "string"}, "evidence": {"type": "string"}}}},
                         "summary": {"type": "string"}}}


def log(msg):
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        if LOG.exists() and LOG.stat().st_size > 5_000_000:
            LOG.write_text("")
        with LOG.open("a") as f:
            f.write(time.strftime("%Y-%m-%dT%H:%M:%S ") + msg + "\n")
    except Exception:
        pass


def http(method, url, body=None, token=None, timeout=10):
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, json.dumps(body).encode() if body is not None else None, h, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def sh(*a):
    return subprocess.run(a, capture_output=True, text=True, timeout=10).stdout


def preflight():
    batt = sh("pmset", "-g", "batt")
    if "Battery Power" in batt:
        m = re.search(r"(\d+)%", batt)
        if m and int(m.group(1)) < MIN_BATTERY:
            return "battery low", None
    tags = http("GET", OLLAMA + "/api/tags", timeout=3)
    model = next((m for m in tags.get("models", []) if m["name"] == MODEL), None)
    if not model:
        return "model not present locally", None
    if "cloud" in MODEL or model.get("remote_host") or model.get("remote_model"):
        return "refusing a cloud/remote model", None
    loaded = any(m["name"] == MODEL for m in http("GET", OLLAMA + "/api/ps", timeout=3).get("models", []))
    free = sh("sysctl", "-n", "kern.memorystatus_level").strip()
    if not loaded and free.isdigit() and int(free) < MIN_FREE_MEM_PCT:
        return "memory pressure (free %s%%)" % free, None
    digest = str(model.get("digest", "")).removeprefix("sha256:")
    if not DIGEST.match(digest):
        return "model digest is not 64 hex", None
    return None, digest


def extract_json(s):
    """Parse a JSON object from model text (fences/prose tolerated). None if absent."""
    s = re.sub(r"^```(?:json)?|```$", "", s.strip(), flags=re.M).strip()
    try:
        return json.loads(s)
    except ValueError:
        pass
    start = s.find("{")
    while start != -1:
        depth = 0
        for i in range(start, len(s)):
            depth += {"{": 1, "}": -1}.get(s[i], 0)
            if depth == 0:
                try:
                    return json.loads(s[start:i + 1])
                except ValueError:
                    break
        start = s.find("{", start + 1)
    return None


def infer(payload_text):
    body = {"model": MODEL, "stream": False, "think": False, "keep_alive": "10m",
            "options": {"temperature": 0, "num_ctx": 32768},
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": payload_text}]}
    d = http("POST", OLLAMA + "/api/chat", body, timeout=INFER_TIMEOUT_S)
    out = extract_json(d.get("message", {}).get("content", ""))
    return out if isinstance(out, dict) else {}


def js_len(s):
    """String length as JavaScript counts it (UTF-16 code units)."""
    return len(s.encode("utf-16-le")) // 2


def js_slice(s, n):
    """The longest prefix of s no longer than n UTF-16 code units."""
    out, used = [], 0
    for ch in s:
        used += 2 if ord(ch) > 0xFFFF else 1
        if used > n:
            break
        out.append(ch)
    return "".join(out)


def norm_md(s):
    """n8n's normMd: applied to both evidence and payload."""
    s = "" if s is None else str(s)
    s = re.sub("&#8203;|&#x200b;|\U0000200b", "", s, flags=re.I)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"[`*|>#]", " ", s)
    s = s.replace("\U00002192", "->")
    return re.sub("[%s]+" % JS_WS, " ", s).strip(" ").lower()


def norm_code(code):
    """A reason code in n8n's kebab-case form, or "" if nothing usable is left.

    The model often answers with rule IDs or prose ("R6 keyword hit"), which
    n8n would reject. Lower-case it, turn each run of other characters into
    one "-", trim "-" from both ends, then cut to CODE_MAX and trim again.
    """
    if not isinstance(code, str):
        return ""
    code = re.sub(r"[^a-z0-9]+", "-", code.lower()).strip("-")
    return code[:CODE_MAX].rstrip("-")


def keep_reason(r, hay):
    """True when n8n would keep this reason (with its code normalised)."""
    if not isinstance(r, dict):
        return False
    code, ev = norm_code(r.get("code")), r.get("evidence")
    if not (code and js_len(code) <= CODE_MAX and REASON_CODE.match(code)):
        return False
    if not (isinstance(ev, str) and js_len(ev) <= EVIDENCE_MAX):
        return False
    if "..." in ev or "\U00002026" in ev:
        return False
    n = norm_md(ev)
    return js_len(n) >= EVIDENCE_MIN and n in hay


def prevalidate(out, payload_text):
    """The model's verdict fields as n8n will accept them, or None."""
    if not isinstance(out, dict) or out.get("verdict") not in VERDICTS:
        return None
    hay = norm_md(payload_text)
    reasons = out.get("reasons")
    reasons = [{"code": norm_code(r["code"]), "evidence": r["evidence"]}
               for r in (reasons if isinstance(reasons, list) else []) if keep_reason(r, hay)][:MAX_REASONS]
    if not reasons:
        return None
    try:
        conf = float(out.get("confidence", 0))
    except (TypeError, ValueError):
        return None
    if conf != conf or conf in (float("inf"), float("-inf")):
        return None
    summary = out.get("summary", "")
    return {"verdict": out["verdict"], "confidence": max(0.0, min(1.0, conf)), "reasons": reasons,
            "summary": js_slice(summary if isinstance(summary, str) else str(summary), SUMMARY_MAX)}


def result_body(job, lease, digest, out):
    """The /result body: exactly BODY_KEYS, nothing else."""
    body = {"job_id": job["id"], "lease_token": lease, "head_sha": job["head_sha"],
            "model": MODEL, "model_digest": digest}
    body.update(out)
    return {k: body[k] for k in BODY_KEYS}


def payload_text(job):
    p = job["payload"]
    return p if isinstance(p, str) else json.dumps(p, indent=1)


def heartbeat(token, lease, stop):
    while not stop.wait(HEARTBEAT_S):
        try:
            http("POST", N8N + "/heartbeat", {"lease_token": lease}, token, timeout=10)
        except Exception as e:
            log("heartbeat failed: %s" % e)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--dry-run":
        job = json.loads(Path(sys.argv[2]).read_text())
        txt = payload_text(job)
        print(json.dumps(prevalidate(infer(txt), txt), indent=1))
        return
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    lockf = LOCK.open("w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return
    if not N8N:
        return
    start = time.time()
    try:
        skip, digest = preflight()
    except Exception as e:
        log("skip: model server unreachable (%s)" % e)
        return
    if skip:
        log("skip: " + skip)
        return
    try:
        token = sh("security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-w").strip()
        if not token:
            log("skip: no token in Keychain")
            return
        claim = http("POST", N8N + "/claim", {"device": socket.gethostname(), "max": MAX_JOBS}, token, timeout=8)
    except Exception as e:
        log("skip: n8n unreachable (%s)" % e)
        return
    jobs, lease = claim.get("jobs", []), claim.get("lease_token")
    if not jobs:
        return
    caff = subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
    stop = threading.Event()
    threading.Thread(target=heartbeat, args=(token, lease, stop), daemon=True).start()
    try:
        for job in jobs:
            if time.time() - start > BUDGET_S - INFER_TIMEOUT_S:
                log("budget spent; leaving %s to lease expiry" % job["id"])
                break
            txt = payload_text(job)
            t = time.time()
            try:
                raw = infer(txt)
                if raw.get("verdict") not in VERDICTS:
                    raw = infer(txt)
                out = prevalidate(raw, txt)
            except Exception as e:
                log("job %s inference failed: %s" % (job["id"], e))
                continue
            if out is None:
                log("job %s: no valid verdict/evidence; not submitted" % job["id"])
                continue
            try:
                res = http("POST", N8N + "/result", result_body(job, lease, digest, out), token, timeout=15)
                res = res if isinstance(res, dict) else {}
                log("job %s pr %s -> %s (%.0fs) accepted=%s reason=%s" % (
                    job["id"], job.get("pr"), out["verdict"], time.time() - t, res.get("accepted"), res.get("reason")))
            except Exception as e:
                log("job %s submit failed: %s" % (job["id"], e))
    finally:
        stop.set()
        caff.terminate()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log("unexpected: %r" % e)
    sys.exit(0)
