"""Read historical V86 receipts from pinned local Git objects, never working files."""
import hashlib
import json
import subprocess
from pathlib import Path
from core.flow_receipts import consistent

PINS = [["Mini-Kuzai","96e90f6110c844afd2ba2e52d57bb2a99d1230f0","automation/dev-flow/receipts/V86-final.json","bbc229acc4d0877773e5ac3c777afaf90a0eefc9"],["Mini-Kuzai_YOUTUBE","a85a13a8aeda98c214c517f8a524078eb89f85f4","automation/publication-receipts/V86-final.json","d31d38c0eb48df86465984bf110ac2686f3d14be"],["Mini-Kuzai_YOUTUBE","a85a13a8aeda98c214c517f8a524078eb89f85f4","reports/assistant-results/history/V86-FINAL-DEV-FLOW-AUTO-VERIFY-001.json","98942726792ceefa4fa7b0a48954a6fcc0d4587d"]]
ROOTS = {"Mini-Kuzai":Path("/root/GitHub-Mini-Kuzai/Mini-Kuzai"),
         "Mini-Kuzai_YOUTUBE":Path("/root/GitHub-Mini-Kuzai/Mini-Kuzai_YOUTUBE")}

def unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key]=value
    return result

def read_pinned(root,commit,path,blob):
    raw=subprocess.check_output(["git","-C",str(root),"show",commit+":"+path],timeout=10)
    if not 0<len(raw)<=65536:
        raise ValueError("Receipt size")
    if hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=blob:
        raise ValueError("Receipt blob mismatch")
    return json.loads(raw,object_pairs_hook=unique)

def historical_v86():
    try:
        docs=[read_pinned(ROOTS[repo],commit,path,blob) for repo,commit,path,blob in PINS]
        return consistent(*docs)
    except (OSError,ValueError,subprocess.SubprocessError):
        return False
