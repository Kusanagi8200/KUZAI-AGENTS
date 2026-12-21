"""Read-only FINAL Git provenance; not live receipt or publication authorization."""
import hashlib
import json
import re
import subprocess
from datetime import datetime
from tools.start_privileged_gate import MINI, exact_head
from core.flow_receipt_source import unique

SHA = r"[0-9a-f]{40}"
DIGEST = r"[0-9a-f]{64}"
STEP = r"V(?:[7-9][0-9]|[1-9][0-9]{2})"
LIMIT = 65536

def matches(pattern, value):
    return type(value) is str and re.fullmatch(pattern, value) is not None

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def from_json(raw):
    if type(raw) is not bytes or not 0 < len(raw) <= LIMIT:
        raise ValueError("Invalid object size")
    result = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if type(result) is not dict:
        raise ValueError("Expected object")
    return result

def schema(doc):
    return type(doc.get("schema_version")) is int and doc["schema_version"] == 1

def git(*args):
    return subprocess.check_output(["/usr/bin/git", "-C", str(MINI), *args], timeout=15)

def read_blob(commit, path):
    if not matches(SHA, commit) or not matches(r"[a-zA-Z0-9_./-]+", path):
        raise ValueError("Invalid Git locator")
    entry = git("ls-tree", commit, "--", path)
    expected = re.fullmatch(rb"100644 blob ([0-9a-f]{40})\t" + re.escape(path.encode()) + rb"\n", entry)
    if expected is None:
        raise ValueError("Expected regular committed file")
    blob = expected.group(1).decode()
    length = int(git("cat-file", "-s", blob))
    if not 0 < length <= LIMIT:
        raise ValueError("Invalid blob size")
    raw = git("cat-file", "blob", blob)
    if len(raw) != length or hashlib.sha1(b"blob " + str(length).encode() + b"\0" + raw).hexdigest() != blob:
        raise ValueError("Git blob integrity failure")
    return raw

def ancestor(before, after):
    return subprocess.run(["/usr/bin/git", "-C", str(MINI), "merge-base",
                           "--is-ancestor", before, after], timeout=15,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0

def collect(step, request_digest, commit, *, read=read_blob, is_ancestor=ancestor,
            head=lambda sha: exact_head(MINI, sha)):
    """Return bounded provenance facts or None; never infer verified live publication."""
    try:
        if not (matches(STEP, step) and matches(DIGEST, request_digest) and matches(SHA, commit)):
            return None
        if head(commit) is not True:
            return None
        base = "automation/dev-flow/"
        req = from_json(raw := read(commit, base + "requests/" + step + "-final.json"))
        if not schema(req) or set(req) != {"schema_version", "command", "step", "report"}:
            return None
        if digest(raw) != request_digest or req["command"] != "FINAL-DEV-FLOW" or req["step"] != step:
            return None
        report_path = req["report"]
        if not matches(r"reports/assistant-results/history/PHASE03-SMOLTALK-" + step + r"-[A-Z0-9-]+\.json", report_path):
            return None
        receipt = from_json(read(commit, base + "receipts/" + step + "-start.json"))
        fields = {"schema_version","command","step","source_commit","request_sha256",
                  "github_url","published_at_utc","status"}
        if not schema(receipt) or set(receipt) != fields:
            return None
        source = receipt["source_commit"]
        if not (receipt["step"] == step and receipt["command"] == "START-DEV-FLOW"
                and receipt["status"] == "PUBLISHED" and matches(SHA, source)
                and matches(DIGEST, receipt["request_sha256"])
                and matches(r"https://github\.com/Kusanagi8200/Mini-Kuzai/discussions/[1-9][0-9]*", receipt["github_url"])):
            return None
        stamp = datetime.fromisoformat(receipt["published_at_utc"])
        if stamp.tzinfo is None or stamp.utcoffset() is None or stamp.utcoffset().total_seconds() != 0:
            return None
        if source == commit or is_ancestor(source, commit) is not True:
            return None
        start_path = base + "requests/" + step + "-start.json"
        start = read(source, start_path)
        doc = from_json(start)
        if not schema(doc) or doc != {"schema_version":1,"command":"START-DEV-FLOW","step":step}:
            return None
        if digest(start) != receipt["request_sha256"] or start != read(commit, start_path):
            return None
        report = from_json(report_raw := read(commit, report_path))
        editorial = from_json(read(commit, base + "editorial/" + step + "-final.json"))
        if not schema(editorial) or editorial.get("step") != step or editorial.get("report") != report_path or editorial.get("report_sha256") != digest(report_raw):
            return None
        if not (report.get("step_id") + ".json" == report_path.rsplit("/", 1)[1]
                and report.get("project") == "Mini-Kuzai" and report.get("phase") == "03"
                and report.get("status") == "PUBLIC_AGGREGATE_REVIEW_ONLY"
                and report.get("private_conversation_data_included") is False
                and report.get("training_authorized") is False
                and report.get("semantic_validation_complete") is False):
            return None
        metrics = report["metrics"]
        evidence = editorial["evidence"]
        if type(metrics) is not dict or type(evidence) is not dict or not evidence:
            return None
        if any(not matches(r"[A-Z][A-Z0-9_]*", k) or type(v) is not int or v < 0 for k,v in metrics.items()):
            return None
        if any(type(v) is not int or metrics.get(k) != v for k,v in evidence.items()):
            return None
        if any(type(metrics.get(k)) is not int or metrics[k] != 0 for k in ("TRAINING_STARTED","TRAINING_AUTHORIZED","SEMANTIC_VALIDATION_COMPLETE")):
            return None
        blind = [v for k,v in metrics.items() if k.endswith("_BLIND_ACCESS")]
        if not blind or any(v != 0 for v in blind):
            return None
        if not any(k.startswith(step+"_") and k.endswith("_PASS") and v == 1 for k,v in metrics.items()):
            return None
        # Provenance only: specialized scientific/technical report validation,
        # live destination reconciliation and operator authorization remain separate.
        if head(commit) is not True:
            return None
        return {"source_commit":commit,"request_sha256":request_digest,
                "start_source_commit":source,"report_sha256":digest(report_raw),
                "report_path":report_path,"discussion_url":receipt["github_url"]}
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError,
            RecursionError, subprocess.SubprocessError):
        return None
