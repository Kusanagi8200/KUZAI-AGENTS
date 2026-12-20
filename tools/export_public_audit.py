"""Export only allowlisted historical public counters to the isolated runtime."""
import argparse
import json
import os
import socket
import sys
import tempfile
import time
from pathlib import Path

REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO))
from core.agent_engine import AUDIT_KEYS,SNAPSHOT,validate_snapshot,unique_object
from tools.runtime_maintenance import atomic_copy,BACKUPS,sha,require,run

SOURCE="reports/assistant-results/history/KUZAI-AGENTS-07B-HARDENING-001.json"
PRODUCER="tools/public-audits/agent_runtime_hardening.py"

def snapshot_from_repo():
    raw=run("git","-C",str(REPO),"show","HEAD:"+SOURCE)
    report=json.loads(raw,object_pairs_hook=unique_object)
    require(report.get("project")=="KUZAI-AGENTS" and report.get("step_id")=="KUZAI-AGENTS-07B-HARDENING-001"
            and report.get("private_conversation_data_included") is False,"SOURCE_REPORT_INVALID")
    require(report.get("producer_sha256")==sha(REPO/PRODUCER),"SOURCE_PRODUCER_MISMATCH")
    return validate_snapshot({k:report["metrics"][k] for k in AUDIT_KEYS})

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply",action="store_true",required=True)
    parser.parse_args()
    require(os.geteuid()==0 and socket.gethostname().split(".")[0]=="fhc2","WRONG_HOST")
    require(run("git","-C",str(REPO),"branch","--show-current")=="main","WRONG_BRANCH")
    require(not run("git","-C",str(REPO),"status","--porcelain","--untracked-files=all"),"DIRTY_REPO")
    require(run("git","-C",str(REPO),"rev-parse","HEAD")==run("git","-C",str(REPO),"rev-parse","origin/main"),"GIT_NOT_SYNCED")
    require(SNAPSHOT.parent.is_dir() and not SNAPSHOT.parent.is_symlink() and SNAPSHOT.parent.stat().st_uid==0
            and not SNAPSHOT.parent.stat().st_mode & 0o022,"DESTINATION_UNSAFE")
    require(not SNAPSHOT.is_symlink(),"DESTINATION_SYMLINK")
    require(BACKUPS.is_dir() and not BACKUPS.is_symlink(),"BACKUP_ROOT_INVALID")
    snapshot=snapshot_from_repo()
    folder=Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%d-%H%M%S")+"-08a-public-",dir=BACKUPS))
    if SNAPSHOT.exists():
        require(SNAPSHOT.is_file() and SNAPSHOT.stat().st_uid==0,"DESTINATION_INVALID")
        previous=folder/"previous.json"
        previous.write_bytes(SNAPSHOT.read_bytes())
        require(sha(previous)==sha(SNAPSHOT),"SNAPSHOT_BACKUP_FAILED")
        (folder/"previous.sha256").write_text(sha(previous)+"  previous.json\n")
    staged=folder/"approved.json"
    staged.write_text(json.dumps(snapshot,sort_keys=True)+"\n")
    atomic_copy(staged,SNAPSHOT)
    require(sha(staged)==sha(SNAPSHOT),"SNAPSHOT_DEPLOYMENT_FAILED")
    print("PUBLIC_SNAPSHOT=PASS")
    print("PUBLIC_NUMERIC_FIELDS=6")
    print("SOURCE_PROVENANCE=PASS")

if __name__=="__main__":
    main()
