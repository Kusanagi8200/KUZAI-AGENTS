"""Offline projection only; never executes scientific producers."""
import hashlib
import json
from pathlib import Path

REGISTRY=json.loads((Path(__file__).resolve().parents[1]/"config/scientific_history_registry.json").read_text())
def blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:
            raise ValueError("Duplicate key")
        out[k]=v
    return out
def project(step, raw, producer=None):
    entry=REGISTRY[step]
    if len(raw)>131072 or blob(raw)!=entry["blob"]:
        raise ValueError("Report identity mismatch")
    d=json.loads(raw,object_pairs_hook=unique)
    if d["step_id"]!=step or d["project"]!="Mini-Kuzai" or d["phase"]!="03" or d["private_conversation_data_included"] is not False:
        raise ValueError("Report scope mismatch")
    if entry["producer"]:
        if d["producer"]!=entry["producer"] or d["producer_sha256"]!=entry["producer_sha256"] or producer is None or len(producer)>131072 or hashlib.sha256(producer).hexdigest()!=entry["producer_sha256"]:
            raise ValueError("Producer identity mismatch")
    elif producer is not None:
        raise ValueError("Unexpected producer")
    m=d["metrics"]
    if sorted(m)!=entry["metrics"] or any(type(v) is not int or not 0<=v<=1000000000 for v in m.values()):
        raise ValueError("Metric schema mismatch")
    for k,v in m.items():
        if k.endswith(("BLIND_ACCESS","CHECKPOINT_ACCESS","TRAINING_STARTED","TRAINING_AUTHORIZED","RAW_DATA_PUBLISHED","EXTERNAL_POOL_ACCESS")) and v!=0:
            raise ValueError("Forbidden scope")
    return {"historical":True,"step_id":step,"report_sha256":hashlib.sha256(raw).hexdigest(),"producer_verified":entry["producer"] is not None,"metrics":m}
