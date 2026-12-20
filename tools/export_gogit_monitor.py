"""Explicit root-side export; no network, no daemon credentials."""
import hashlib
import json
import os
import stat
import tempfile
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.gogit_projection import project, STEP
from core.agent_engine import validate_gogit_snapshot

DEST = Path("/opt/kuzai-agents/gogit-monitor.json")

def bounded(path, limit):
    with path.open("rb") as f:
        data=f.read(limit+1)
    if len(data)>limit:
        raise ValueError("Input too large")
    return data

def publish(data, dest):
    raw=(json.dumps(validate_gogit_snapshot(data),sort_keys=True)+"\n").encode()
    fd,name=tempfile.mkstemp(prefix=".gogit-",dir=dest.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            os.fchmod(f.fileno(),0o644)
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name,dest)
        dfd=os.open(dest.parent,os.O_DIRECTORY|os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    finally:
        Path(name).unlink(missing_ok=True)

def main():
    if os.geteuid()!=0 or DEST.parent.resolve()!=DEST.parent:
        raise RuntimeError("Root and canonical destination required")
    st=DEST.parent.stat()
    if st.st_uid!=0 or st.st_mode & 0o022:
        raise RuntimeError("Unsafe destination directory")
    data=project(bounded(ROOT/"reports/assistant-results/history"/(STEP+".json"),8192),bounded(ROOT/"tools/public-audits/monitor_final.py",131072))
    if DEST.exists() or DEST.is_symlink():
        if DEST.is_symlink() or not stat.S_ISREG(DEST.stat().st_mode) or DEST.stat().st_uid!=0 or DEST.stat().st_mode & 0o022:
            raise RuntimeError("Unsafe existing snapshot")
        if bounded(DEST,4096)==(json.dumps(data,sort_keys=True)+"\n").encode():
            print("EXPORT_STATUS=UNCHANGED")
            return
        raise RuntimeError("Existing snapshot differs; verified backup and explicit review required")
    publish(data,DEST)
    print("EXPORT_STATUS=PASS")

if __name__=="__main__":
    main()
