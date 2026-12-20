"""STEP 10B foundation: validate a fixed historical public report; no network or deployment."""
import hashlib
import json
from datetime import datetime
from core.agent_engine import unique_object

STEP = "KUZAI-AGENTS-09B-MONITOR-FINAL-002"
PROJECT = "KUZAI-AGENTS"
KEYS = frozenset("AGENTS_ACTIVE APACHE_READ_PASS APACHE_WRITE_DENIED DB_PRIVATE_PASS MODEL_ACTIVE MONITOR_PASS PHP_PASS SCHEMA_PASS SNAPSHOT_FRESH TIMER_ACTIVE TIMER_ENABLED".split())
PRODUCER = "d1170f16e94dc790596b42899802413c1056eb2a8ce7e9edb281947aac11e2d3"
BLOB = "157413de5510773581f089ce68e1ff66445d987a"

def project(raw, producer):
    if type(raw) is not bytes or not 0 < len(raw) <= 8192:
        raise ValueError("Report size")
    if type(producer) is not bytes or not 0 < len(producer) <= 131072:
        raise ValueError("Producer size")
    if hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\x00" + raw).hexdigest() != BLOB:
        raise ValueError("Unapproved report blob")
    if hashlib.sha256(producer).hexdigest() != PRODUCER:
        raise ValueError("Producer mismatch")
    data = json.loads(raw, object_pairs_hook=unique_object)
    if type(data) is not dict or set(data) != {"metrics", "private_conversation_data_included", "producer_sha256", "project", "schema_version", "step_id", "timestamp_utc"}:
        raise ValueError("Report schema")
    if data["project"] != PROJECT or data["step_id"] != STEP or data["producer_sha256"] != PRODUCER or data["private_conversation_data_included"] is not False or type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("Report identity")
    stamp = datetime.fromisoformat(data["timestamp_utc"])
    if stamp.utcoffset() is None or stamp.utcoffset().total_seconds() != 0:
        raise ValueError("Timestamp")
    metrics = data["metrics"]
    if type(metrics) is not dict or set(metrics) != KEYS or any(type(v) is not int or v not in (0, 1) for v in metrics.values()):
        raise ValueError("Metric schema")
    return {"historical": True, "step_id": STEP, "timestamp_utc": data["timestamp_utc"], "metrics": metrics}
