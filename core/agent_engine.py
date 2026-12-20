"""Bounded local agent loop; explicit per-run tool allowlists, no shell or arbitrary file access."""
import hashlib
import json
import math
import os
import stat
from pathlib import Path
import time
import urllib.request
from core.agent_telemetry import now_ms, uid

MODEL = "qwen3.5-9b-q4km"
URL = "http://127.0.0.1:8080/v1/chat/completions"
MAX_TURNS = 4
MAX_OUTPUT = 512
MAX_RESPONSE = 1_048_576
MAX_INTEGER = 1_000_000
TOOL_NAMES = ("add_numbers", "multiply_numbers")
CI_ADD_TOOLS = ("add_numbers",)
AUDIT_TOOLS = ("get_public_audit",)
GOGIT_TOOLS = ("get_gogit_monitor",)
GOGIT_SNAPSHOT = Path("/opt/kuzai-agents/gogit-monitor.json")
GOGIT_KEYS = frozenset("AGENTS_ACTIVE APACHE_READ_PASS APACHE_WRITE_DENIED DB_PRIVATE_PASS MODEL_ACTIVE MONITOR_PASS PHP_PASS SCHEMA_PASS SNAPSHOT_FRESH TIMER_ACTIVE TIMER_ENABLED".split())
SCIENCE_TOOLS = ("get_mini_kuzai_scientific_history",)
SCIENCE_SNAPSHOT = Path("/opt/kuzai-agents/scientific-history.json")
SCIENCE_SHA256 = "06ea4beb5684fa8db0a5d2b6f4fd9ab9dfaf6b79049735c60429714a7190b23c"
MINI_TOOLS = ("get_mini_kuzai_v86",)
MINI_SNAPSHOT = Path("/opt/kuzai-agents/mini-kuzai-v86.json")
MINI_KEYS = frozenset({"TRAIN_RECORDS","VALIDATION_RECORDS","V86_HOSTED_REPLICAS_PASS",
    "V86_CONTROLLED_SCIENTIFIC_VALIDATION_PASS","TRAINING_AUTHORIZED","TRAINING_STARTED",
    "BLIND_ACCESS","CHECKPOINT_ACCESS","RAW_DATA_PUBLISHED","SEMANTIC_VALIDATION_COMPLETE",
    "V86_PEAK_MEMORY_OBSERVATION_AVAILABLE"})
MINI_ZERO = MINI_KEYS - {"TRAIN_RECORDS","VALIDATION_RECORDS","V86_HOSTED_REPLICAS_PASS","V86_CONTROLLED_SCIENTIFIC_VALIDATION_PASS"}
SNAPSHOT = Path("/opt/kuzai-agents/public-audit.json")
AUDIT_KEYS = frozenset({"PERSISTED_SUCCESS_TASKS","REQUESTS","TOOLS","RECOVERY_PASS","SERIALIZATION_PASS","LIVE_DB_INTEGRITY"})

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
    if len(data)>4096:
        raise ValueError("Snapshot exceeds limit")
    return validator(json.loads(data,object_pairs_hook=unique_object))

def read_public_audit():
    return read_snapshot(SNAPSHOT,validate_snapshot)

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

def tool_schema(name):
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
    if name not in allowed_tools or name not in TOOL_NAMES+AUDIT_TOOLS+MINI_TOOLS+GOGIT_TOOLS+SCIENCE_TOOLS or not isinstance(raw, str) or len(raw) > 1024:
        raise ValueError("Tool rejected")
    args = json.loads(raw, object_pairs_hook=unique_object)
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
        if tuple(allowed_tools) not in (TOOL_NAMES,AUDIT_TOOLS,MINI_TOOLS,CI_ADD_TOOLS,GOGIT_TOOLS,SCIENCE_TOOLS):
            raise ValueError('Unapproved tool profile')
        self.allowed_tools=tuple(allowed_tools)
        self.transport = (lambda messages: request(messages, tool_names=self.allowed_tools)) if transport is request else transport

    def run(self, agent_id, instruction, prompt):
        if any(not isinstance(s,str) or not s or len(s)>4096 for s in (instruction,prompt)):
            raise ValueError("Prompt bound exceeded")
        if self.allowed_tools == GOGIT_TOOLS and agent_id != "KUZ-AUDIT":
            raise ValueError("GOGIT identity denied")
        if self.allowed_tools == SCIENCE_TOOLS and agent_id != "KUZ-MINI":
            raise ValueError("Scientific identity denied")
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
