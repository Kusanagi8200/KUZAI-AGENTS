"""Bounded local agent loop; explicit per-run tool allowlists, no shell or arbitrary file access."""
import hashlib
import json
import math
import os
import re
import stat
from pathlib import Path
import time
import urllib.request
from core.agent_telemetry import now_ms, uid
from core.training_live import read_live
from tools.export_v87_result import read_snapshot as read_v87_snapshot

MODEL = "qwen4-35b-a3b"
URL = "http://127.0.0.1:8087/v1/chat/completions"
MAX_TURNS = 4
MAX_OUTPUT = 512
MAX_RESPONSE = 1_048_576
MAX_INTEGER = 1_000_000
TOOL_NAMES = ("add_numbers", "multiply_numbers")
CI_ADD_TOOLS = ("add_numbers",)
CI_STATUS_TOOLS = ("get_github_ci_status",)
CI_STATUS_SNAPSHOT = Path("/opt/kuzai-agents/github-ci-status.json")
CI_STATUS_MAX_BYTES = 32768
CI_STATUS_MAX_AGE = 300
CI_STATUS_MAX_INT = 2**53 - 1
CI_STATUS_SPECS = (
    ("AGENTS_CPU_MAIN", 461501780, "push"),
    ("AGENTS_CPU_PR", 461501780, "pull_request"),
    ("AGENTS_PROVENANCE_PR", 461807972, "pull_request"),
    ("MINI_DOCS_PR", 461771729, "pull_request"),
    ("MINI_PUBLIC_CPU_PR", 452207833, "pull_request"),
)
CI_STATUSES = frozenset(("queued", "in_progress", "waiting", "requested", "pending", "completed"))
CI_CONCLUSIONS = frozenset(("success", "failure", "cancelled", "timed_out", "action_required",
                            "neutral", "skipped", "stale", "startup_failure"))
AUDIT_TOOLS = ("get_public_audit",)
GOGIT_TOOLS = ("get_gogit_monitor",)
GOGIT_SNAPSHOT = Path("/opt/kuzai-agents/gogit-monitor.json")
GOGIT_KEYS = frozenset("AGENTS_ACTIVE APACHE_READ_PASS APACHE_WRITE_DENIED DB_PRIVATE_PASS MODEL_ACTIVE MONITOR_PASS PHP_PASS SCHEMA_PASS SNAPSHOT_FRESH TIMER_ACTIVE TIMER_ENABLED".split())
SCIENCE_TOOLS = ("get_mini_kuzai_scientific_history",)
SCIENCE_SNAPSHOT = Path("/opt/kuzai-agents/scientific-history.json")
SCIENCE_SHA256 = "06ea4beb5684fa8db0a5d2b6f4fd9ab9dfaf6b79049735c60429714a7190b23c"
TRAIN_STATUS_TOOLS = ("get_kuzai_train_status",)
TRAIN_LIVE_TOOLS = ("get_kuzai_train_live",)
TRAIN_STATUS_SNAPSHOT = Path("/opt/kuzai-agents/kuzai-train-status.json")
TRAIN_STATUS_SHA256 = "e00d506059467a1ee8b7cfaa7cd42304362cbbd2a72f2c9525d27e561286bde9"
TRAIN_STATUS_EXPECTED = {
    "schema_version": 1,
    "project": "KUZAI-TRAIN",
    "historical": True,
    "live_training_state": "UNKNOWN",
    "live_resource_state": "UNKNOWN",
    "provenance": {
        "runtime_step": "KUZAI-TRAIN-03-RUNTIME-QUALIFICATION-001",
        "contract_step": "KUZAI-TRAIN-04-RESOURCE-TELEMETRY-CONTRACT-001",
        "receipt_qualification_step": "KUZAI-TRAIN-04B-SYNC-RECEIPT-001",
        "receipt_publication_commit": "129eb0a3349846d9f1504b8cfa5a3a9f381694a4",
        "receipt_source_commit": "f46d7f573fa6aa2f323bde5544bf5907b0de2186",
        "agents_source_commit": "61273ea9dc699cd24c1071a0c28b36f168265da5"
    },
    "qualification": {
        "cuda_synthetic_probe_pass": 1,
        "bf16_synthetic_probe_pass": 1,
        "resource_telemetry_fixture_pass": 1,
        "sync_receipt_pass": 1,
        "cpu_tests_passed": 91,
        "historical_gpu_total_mib": 8151,
        "historical_gpu_free_mib": 1667,
        "training_started_in_technical_step": 0,
        "v87_started_in_technical_step": 0
    }
}
V87_TOOLS = ("get_mini_kuzai_v87_result",)
V87_SNAPSHOT = Path("/opt/kuzai-agents/v87-result.json")
MINI_TOOLS = ("get_mini_kuzai_v86",)
MINI_SNAPSHOT = Path("/opt/kuzai-agents/mini-kuzai-v86.json")
MINI_KEYS = frozenset({"TRAIN_RECORDS","VALIDATION_RECORDS","V86_HOSTED_REPLICAS_PASS",
    "V86_CONTROLLED_SCIENTIFIC_VALIDATION_PASS","TRAINING_AUTHORIZED","TRAINING_STARTED",
    "BLIND_ACCESS","CHECKPOINT_ACCESS","RAW_DATA_PUBLISHED","SEMANTIC_VALIDATION_COMPLETE",
    "V86_PEAK_MEMORY_OBSERVATION_AVAILABLE"})
MINI_ZERO = MINI_KEYS - {"TRAIN_RECORDS","VALIDATION_RECORDS","V86_HOSTED_REPLICAS_PASS","V86_CONTROLLED_SCIENTIFIC_VALIDATION_PASS"}
SNAPSHOT = Path("/opt/kuzai-agents/public-audit.json")
AUDIT_KEYS = frozenset({"PERSISTED_SUCCESS_TASKS","REQUESTS","TOOLS","RECOVERY_PASS","SERIALIZATION_PASS","LIVE_DB_INTEGRITY"})

# The shared arithmetic profile is retained for the root-only synthetic
# qualification of KUZ-AUDIT and KUZ-CI. All other profiles bind one identity.
PROFILE_AGENTS = {
    TOOL_NAMES: frozenset(("KUZ-AUDIT", "KUZ-CI")),
    CI_ADD_TOOLS: frozenset(("KUZ-CI",)),
    AUDIT_TOOLS: frozenset(("KUZ-AUDIT",)),
    MINI_TOOLS: frozenset(("KUZ-MINI",)),
    V87_TOOLS: frozenset(("KUZ-MINI",)),
    GOGIT_TOOLS: frozenset(("KUZ-AUDIT",)),
    SCIENCE_TOOLS: frozenset(("KUZ-MINI",)),
    TRAIN_STATUS_TOOLS: frozenset(("KUZ-MINI",)),
    TRAIN_LIVE_TOOLS: frozenset(("KUZ-MINI",)),
    CI_STATUS_TOOLS: frozenset(("KUZ-CI",)),
}

def checked_profile(allowed_tools):
    if type(allowed_tools) not in (tuple, list) or any(type(name) is not str for name in allowed_tools):
        raise ValueError("Unapproved tool profile")
    profile = tuple(allowed_tools)
    if profile not in PROFILE_AGENTS:
        raise ValueError("Unapproved tool profile")
    return profile

def validate_snapshot(data):
    if type(data) is not dict or set(data)!=AUDIT_KEYS:
        raise ValueError("Invalid snapshot keys")
    if any(type(v) is not int or not 0<=v<=1_000_000 for v in data.values()):
        raise ValueError("Invalid snapshot values")
    if any(data[k]!=1 for k in ("RECOVERY_PASS","SERIALIZATION_PASS","LIVE_DB_INTEGRITY")):
        raise ValueError("Snapshot acceptance failed")
    return data

def validate_mini_snapshot(data):
    if type(data) is not dict or set(data)!=MINI_KEYS or any(type(v) is not int or not 0<=v<=1_000_000 for v in data.values()):
        raise ValueError("Invalid Mini-Kuzai snapshot")
    if any(data[k]!=0 for k in MINI_ZERO) or data["V86_CONTROLLED_SCIENTIFIC_VALIDATION_PASS"]!=1:
        raise ValueError("Mini-Kuzai scope mismatch")
    if any(data[k]<=0 for k in ("TRAIN_RECORDS","VALIDATION_RECORDS","V86_HOSTED_REPLICAS_PASS")):
        raise ValueError("Mini-Kuzai invalid counts")
    return data

def read_snapshot(path,validator):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        st=os.fstat(stream.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_uid!=0 or st.st_mode & 0o022 or not 0<st.st_size<=4096:
            raise ValueError("Untrusted snapshot")
        data=stream.read(4097)
        after=os.fstat(stream.fileno())
        if len(data)!=st.st_size or any(getattr(after,k)!=getattr(st,k) for k in
                ("st_size","st_mtime_ns","st_ctime_ns","st_uid","st_gid","st_mode")):
            raise ValueError("Snapshot changed during read")
    try:
        return validator(json.loads(data.decode("utf-8"),object_pairs_hook=unique_object,
                                    parse_constant=invalid_ci_constant))
    except RecursionError as exc:
        raise ValueError("Invalid snapshot JSON") from exc

def read_public_audit():
    return read_snapshot(SNAPSHOT,validate_snapshot)

def read_v87_result():
    return read_v87_snapshot(V87_SNAPSHOT)


def read_mini_kuzai():
    return read_snapshot(MINI_SNAPSHOT,validate_mini_snapshot)

def validate_gogit_snapshot(data):
    if type(data) is not dict or set(data) != {"historical","step_id","timestamp_utc","metrics"}:
        raise ValueError("GOGIT schema")
    if data["historical"] is not True or data["step_id"] != "KUZAI-AGENTS-09B-MONITOR-FINAL-002" or data["timestamp_utc"] != "2026-12-20T21:18:30.287682+00:00":
        raise ValueError("GOGIT identity")
    metrics = data["metrics"]
    if type(metrics) is not dict or set(metrics) != GOGIT_KEYS or any(type(v) is not int or v not in (0,1) for v in metrics.values()):
        raise ValueError("GOGIT metrics")
    return data

def read_gogit_monitor():
    return read_snapshot(GOGIT_SNAPSHOT,validate_gogit_snapshot)

def read_scientific_history():
    fd=os.open(SCIENCE_SNAPSHOT,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        st=os.fstat(stream.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_uid!=0 or st.st_gid!=0 or stat.S_IMODE(st.st_mode)!=0o644 or not 0<st.st_size<=32768:
            raise ValueError("Untrusted scientific snapshot")
        raw=stream.read(32769)
    if len(raw)>32768 or hashlib.sha256(raw).hexdigest()!=SCIENCE_SHA256:
        raise ValueError("Scientific snapshot digest mismatch")
    data=json.loads(raw,object_pairs_hook=unique_object)
    if type(data) is not dict or set(data)!={"schema_version","historical","provenance_links_verified","reports"} or type(data["schema_version"]) is not int or data["schema_version"]!=1 or data["historical"] is not True or data["provenance_links_verified"] is not True or type(data["reports"]) is not dict or len(data["reports"])!=5:
        raise ValueError("Scientific snapshot schema mismatch")
    return data

def validate_train_status(data):
    if (type(data) is not dict or data != TRAIN_STATUS_EXPECTED
            or type(data["schema_version"]) is not int
            or data["historical"] is not True
            or type(data["qualification"]) is not dict
            or any(type(v) is not int for v in data["qualification"].values())):
        raise ValueError("KUZAI-TRAIN historical snapshot mismatch")
    return data


def read_train_status():
    parent = os.open(TRAIN_STATUS_SNAPSHOT.parent,
                     os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        directory = os.fstat(parent)
        if directory.st_uid != 0 or directory.st_gid != 0 or directory.st_mode & 0o022:
            raise ValueError("Untrusted KUZAI-TRAIN snapshot directory")
        fd = os.open(TRAIN_STATUS_SNAPSHOT.name,
                     os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC, dir_fd=parent)
        with os.fdopen(fd, "rb") as stream:
            st = os.fstat(stream.fileno())
            if (not stat.S_ISREG(st.st_mode) or st.st_uid != 0 or st.st_gid != 0
                    or stat.S_IMODE(st.st_mode) != 0o644 or not 0 < st.st_size <= 4096):
                raise ValueError("Untrusted KUZAI-TRAIN snapshot")
            raw = stream.read(4097)
            after = os.fstat(stream.fileno())
            if len(raw) != st.st_size or any(getattr(after,k) != getattr(st,k) for k in
                    ("st_size","st_mtime_ns","st_ctime_ns","st_uid","st_gid","st_mode")):
                raise ValueError("KUZAI-TRAIN snapshot changed")
    finally:
        os.close(parent)
    if hashlib.sha256(raw).hexdigest() != TRAIN_STATUS_SHA256:
        raise ValueError("KUZAI-TRAIN snapshot digest mismatch")
    return validate_train_status(json.loads(raw, object_pairs_hook=unique_object,
                                            parse_constant=invalid_ci_constant))


def ci_need(ok):
    if not ok:
        raise ValueError("Invalid CI status snapshot")


def ci_integer(value, low=1):
    ci_need(type(value) is int and low <= value <= CI_STATUS_MAX_INT)
    return value


def ci_classification(status, conclusion):
    if status == "completed":
        return "PASS" if conclusion == "success" else "NON_PASS" if conclusion in CI_CONCLUSIONS else "UNKNOWN"
    if status in CI_STATUSES and conclusion is None:
        return "PENDING"
    return "UNKNOWN"


def ci_empty_observation(key, workflow, event):
    return {"key": key, "workflow_id": workflow, "event": event, "run_id": None,
            "run_attempt": None, "head_sha": None, "created_at": None, "updated_at": None,
            "status": None, "conclusion": None, "classification": "UNKNOWN"}


def validate_ci_status_snapshot(data, now):
    """Shared bounded schema; no collector, network or filesystem dependency."""
    ci_integer(now, 0)
    ci_need(type(data) is dict and set(data) == {"schema_version", "generated_at", "collection_status", "observations"})
    ci_need(type(data["schema_version"]) is int and data["schema_version"] == 1)
    generated = ci_integer(data["generated_at"], 0)
    ci_need(0 <= now - generated <= CI_STATUS_MAX_AGE and data["collection_status"] in ("OK", "ERROR"))
    rows = data["observations"]
    ci_need(type(rows) is list and len(rows) == len(CI_STATUS_SPECS))
    for row, spec in zip(rows, CI_STATUS_SPECS):
        baseline = ci_empty_observation(*spec)
        ci_need(type(row) is dict and set(row) == set(baseline))
        ci_need(row["key"] == baseline["key"] and type(row["workflow_id"]) is int
                and row["workflow_id"] == baseline["workflow_id"] and row["event"] == baseline["event"])
        if row["run_id"] is None or data["collection_status"] == "ERROR":
            ci_need(row == baseline)
            continue
        ci_integer(row["run_id"])
        ci_integer(row["run_attempt"])
        ci_need(type(row["head_sha"]) is str and re.fullmatch(r"[0-9a-f]{40}", row["head_sha"]))
        ci_need(0 <= ci_integer(row["created_at"], 0) <= ci_integer(row["updated_at"], 0) <= generated)
        ci_need(row["status"] is None or type(row["status"]) is str and row["status"] in CI_STATUSES)
        ci_need(row["conclusion"] is None or type(row["conclusion"]) is str and row["conclusion"] in CI_CONCLUSIONS)
        ci_need(row["classification"] == ci_classification(row["status"], row["conclusion"]))
    return data


def invalid_ci_constant(_):
    raise ValueError("Invalid JSON constant")


def read_github_ci_status():
    # Fixed path only; protect both directory and file against symlinks.
    parent = os.open(CI_STATUS_SNAPSHOT.parent, os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        directory = os.fstat(parent)
        ci_need(stat.S_ISDIR(directory.st_mode) and directory.st_uid == 0 and not directory.st_mode & 0o022)
        fd = os.open(CI_STATUS_SNAPSHOT.name, os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC, dir_fd=parent)
        with os.fdopen(fd, "rb") as stream:
            st = os.fstat(stream.fileno())
            ci_need(stat.S_ISREG(st.st_mode) and st.st_uid == 0 and st.st_gid == 0
                    and stat.S_IMODE(st.st_mode) == 0o644 and 0 < st.st_size <= CI_STATUS_MAX_BYTES)
            raw = stream.read(CI_STATUS_MAX_BYTES + 1)
            after = os.fstat(stream.fileno())
            ci_need(len(raw) == st.st_size and after.st_size == st.st_size
                    and after.st_mtime_ns == st.st_mtime_ns
                    and after.st_uid == st.st_uid and after.st_gid == st.st_gid
                    and after.st_mode == st.st_mode)
    finally:
        os.close(parent)
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=invalid_ci_constant)
    except RecursionError as exc:
        raise ValueError("Invalid CI status snapshot") from exc
    validate_ci_status_snapshot(data, int(time.time()))
    ci_need(data["collection_status"] == "OK")
    return data


def tool_schema(name):
    if name in V87_TOOLS:
        return {
            "type": "function",
            "function": {
                "name": name,
                "description": (
                    "Read the verified historical V87 synthetic GPU "
                    "qualification snapshot. Not scientific training, "
                    "not live GPU state, and not authorization. "
                    "No arguments or control."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "required": [],
                    "additionalProperties": False,
                },
            },
        }
    if name in TRAIN_LIVE_TOOLS:
        return {"type":"function","function":{
            "name":name,
            "description":"Read fresh verified training telemetry. Historical is not live. No arguments or control.",
            "parameters":{"type":"object","properties":{},
                          "required":[],"additionalProperties":False}}}
    if name in TRAIN_STATUS_TOOLS:
        return {"type":"function","function":{"name":name,"description":"Read pinned historical KUZAI-TRAIN technical qualification and sync receipt. Live training and GPU states UNKNOWN. No arguments, refresh, control or authorization.","parameters":{"type":"object","properties":{},"required":[],"additionalProperties":False}}}
    if name in CI_STATUS_TOOLS:
        return {"type":"function","function":{"name":name,"description":"Read five fixed observed public CI status entries; not current HEAD or authorization. UNKNOWN is not PASS. No arguments or refresh.","parameters":{"type":"object","properties":{},"required":[],"additionalProperties":False}}}
    if name in SCIENCE_TOOLS:
        return {"type":"function","function":{"name":name,"description":"Read five pinned historical scientific reports V84-V86; V85 technical only, not current state. No arguments.","parameters":{"type":"object","properties":{},"required":[],"additionalProperties":False}}}

    if name in GOGIT_TOOLS:
        return {"type":"function","function":{"name":name,"description":"Read pinned historical monitor qualification, not live state. No arguments.","parameters":{"type":"object","properties":{},"required":[],"additionalProperties":False}}}

    if name in AUDIT_TOOLS+MINI_TOOLS:
        description = ("Read the approved historical KUZAI-AGENTS runtime audit counters." if name in AUDIT_TOOLS else
                       "Read the historical Mini-Kuzai V86 controlled TRAIN/VALIDATION numerical report, not current project state.")
        return {"type":"function","function":{"name":name,
            "description":description+" No arguments.",
            "parameters":{"type":"object","properties":{},"required":[],"additionalProperties":False}}}
    if name not in TOOL_NAMES:
        raise ValueError("Unknown schema")
    return {"type":"function", "function":{
        "name":name, "description": "Add two integers" if name == "add_numbers" else "Multiply two integers",
        "parameters":{"type":"object", "properties":{k:{"type":"integer","minimum":-MAX_INTEGER,"maximum":MAX_INTEGER} for k in ("a","b")},
                      "required":["a","b"],"additionalProperties":False}}}

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result

def dispatch(name, raw, allowed_tools=TOOL_NAMES):
    allowed_tools = checked_profile(allowed_tools)
    if type(name) is not str or name not in allowed_tools or not isinstance(raw, str) or len(raw) > 1024:
        raise ValueError("Tool rejected")
    try:
        args = json.loads(raw, object_pairs_hook=unique_object, parse_constant=invalid_ci_constant)
    except RecursionError as exc:
        raise ValueError("Invalid tool arguments") from exc
    if name in V87_TOOLS:
        if allowed_tools != V87_TOOLS or type(args) is not dict or args:
            raise ValueError("V87 requires isolated profile and empty arguments")
        return json.dumps(read_v87_result(), sort_keys=True)
    if name in TRAIN_LIVE_TOOLS:
        if tuple(allowed_tools) != TRAIN_LIVE_TOOLS or type(args) is not dict or args:
            raise ValueError("Training live tool requires isolated profile and empty arguments")
        return json.dumps(read_live(),sort_keys=True)
    if name in TRAIN_STATUS_TOOLS:
        if tuple(allowed_tools) != TRAIN_STATUS_TOOLS or type(args) is not dict or args:
            raise ValueError("KUZAI-TRAIN tool accepts only its isolated profile and empty arguments")
        return json.dumps(read_train_status(),sort_keys=True)
    if name in CI_STATUS_TOOLS:
        if tuple(allowed_tools) != CI_STATUS_TOOLS or type(args) is not dict or args:
            raise ValueError("CI status tool accepts only its isolated profile and empty arguments")
        return json.dumps(read_github_ci_status(),sort_keys=True)
    if name in SCIENCE_TOOLS:
        if type(args) is not dict or args:
            raise ValueError("Scientific tool accepts no arguments")
        return json.dumps(read_scientific_history(),sort_keys=True)
    if name in GOGIT_TOOLS:
        if type(args) is not dict or args:
            raise ValueError("GOGIT tool accepts no arguments")
        return json.dumps(read_gogit_monitor(),sort_keys=True)
    if name in AUDIT_TOOLS+MINI_TOOLS:
        if type(args) is not dict or args:
            raise ValueError("Audit tool accepts no arguments")
        return json.dumps(read_public_audit() if name in AUDIT_TOOLS else read_mini_kuzai(),sort_keys=True)
    if type(args) is not dict or set(args) != {"a","b"}:
        raise ValueError("Arguments rejected")
    if any(type(v) is not int or abs(v) > MAX_INTEGER for v in args.values()):
        raise ValueError("Arguments rejected")
    a,b = args["a"],args["b"]
    return a+b if name == "add_numbers" else a*b

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def request(messages, tool_names=TOOL_NAMES):
    data = json.dumps({"model":MODEL, "messages":messages,
        "tools":[tool_schema(n) for n in tool_names], "temperature":0, "max_tokens":MAX_OUTPUT,
        "chat_template_kwargs":{"enable_thinking":False}, "stream":False}).encode()
    req = urllib.request.Request(URL,data=data,headers={"Content-Type":"application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req, timeout=15) as response:
        raw = response.read(MAX_RESPONSE+1)
    if len(raw) > MAX_RESPONSE:
        raise ValueError("Response too large")
    return json.loads(raw, object_pairs_hook=unique_object)

def usage_from(result):
    usage = result.get("usage")
    if not isinstance(usage,dict):
        return None
    p,c = usage.get("prompt_tokens"),usage.get("completion_tokens")
    if type(p) is not int or type(c) is not int or not (0 <= p <= 32768 and 0 <= c <= MAX_OUTPUT and p+c <= 32768):
        return None
    total=usage.get("total_tokens",p+c)
    return (p,c,total) if type(total) is int and total == p+c else None

def timing_from(result):
    timing = result.get("timings")
    if not isinstance(timing,dict):
        return None
    def rate(k):
        v=timing.get(k)
        return float(v) if type(v) in (float,int) and 0 <= v <= 1_000_000 and math.isfinite(v) else None
    return (rate("prompt_per_second"),rate("predicted_per_second"))

class AgentEngine:
    def __init__(self, telemetry, transport=request, batch_id=None, allowed_tools=TOOL_NAMES):
        self.telemetry = telemetry
        self.batch_id = batch_id
        self.allowed_tools=checked_profile(allowed_tools)
        self.transport = (lambda messages: request(messages, tool_names=self.allowed_tools)) if transport is request else transport

    def run(self, agent_id, instruction, prompt):
        if any(not isinstance(s,str) or not s or len(s)>4096 for s in (instruction,prompt)):
            raise ValueError("Prompt bound exceeded")
        if type(agent_id) is not str or agent_id not in PROFILE_AGENTS[self.allowed_tools]:
            raise ValueError("Agent identity denied for tool profile")
        task = self.telemetry.start_task(agent_id,self.batch_id)
        success = False
        messages = [{"role":"system","content":instruction},{"role":"user","content":prompt}]
        seen = set()
        try:
            for turn in range(1,MAX_TURNS+1):
                rid = uid()
                started, tick, cpu = now_ms(),time.monotonic_ns(),time.process_time_ns()
                result = None
                ok = False
                finish = None
                try:
                    result = self.transport(messages)
                    choices = result["choices"]
                    if not isinstance(choices,list) or len(choices)!=1:
                        raise ValueError("Invalid response")
                    choice = choices[0]
                    msg = choice["message"]
                    if not isinstance(msg,dict) or msg.get("role") != "assistant":
                        raise ValueError("Invalid assistant response")
                    finish = choice.get("finish_reason")
                    content = msg.get("content") or ""
                    calls = msg.get("tool_calls") or []
                    if not isinstance(content,str) or len(content)>65536 or not isinstance(calls,list):
                        raise ValueError("Invalid message")
                    if (calls and finish != "tool_calls") or (not calls and finish != "stop"):
                        raise ValueError("Invalid finish")
                    ok = True
                finally:
                    self.telemetry.record_request(rid,task,turn,started,
                        max(0,(time.monotonic_ns()-tick)//1_000_000),
                        max(0,(time.process_time_ns()-cpu)//1_000_000),ok,
                        usage_from(result) if isinstance(result,dict) else None,
                        timing_from(result) if isinstance(result,dict) else None,finish,
                        result.get('_stream_metrics') if isinstance(result,dict) else
                        ({} if getattr(self.transport,'transport_kind',None)=='sse' else None))
                if not calls:
                    if not content.strip():
                        raise ValueError("Empty final response")
                    success = True
                    return content.strip()
                if turn == MAX_TURNS or len(calls)!=1:
                    raise ValueError("Tool turn limit or multiple calls")
                call = calls[0]
                name = "UNKNOWN"
                accepted = False
                start_tool, tick_tool = now_ms(),time.monotonic_ns()
                try:
                    if not isinstance(call,dict) or call.get("type")!="function":
                        raise ValueError("Invalid tool call")
                    call_id = call.get("id")
                    if not isinstance(call_id,str) or not 1<=len(call_id)<=128 or call_id in seen:
                        raise ValueError("Invalid or repeated call ID")
                    fn=call["function"]
                    name=fn["name"]
                    raw=fn["arguments"]
                    value=dispatch(name,raw,self.allowed_tools)
                    seen.add(call_id)
                    accepted=True
                finally:
                    self.telemetry.record_tool(rid,name if isinstance(name,str) else "UNKNOWN",
                        start_tool,max(0,(time.monotonic_ns()-tick_tool)//1_000_000),accepted)
                messages.extend([{"role":"assistant","content":content,"tool_calls":[
                    {"id":call_id,"type":"function","function":{"name":name,"arguments":raw}}]},
                    {"role":"tool","tool_call_id":call_id,"content":str(value)}])
            raise ValueError("Turn limit")
        finally:
            self.telemetry.finish_task(task,success)
