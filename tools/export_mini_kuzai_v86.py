"""Export only approved Mini-Kuzai V86 historical numerical counters."""
import argparse
import hashlib
import subprocess
import json
import os
import socket
import sys
import tempfile
import time
from pathlib import Path

REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO))
from core.agent_engine import MINI_KEYS,MINI_SNAPSHOT as SNAPSHOT,validate_mini_snapshot,unique_object
from tools.runtime_maintenance import atomic_copy,BACKUPS,sha,require,run

MINI=Path("/root/GitHub-Mini-Kuzai/Mini-Kuzai")
SOURCE="reports/assistant-results/history/PHASE03-SMOLTALK-V86-CONTROLLED-SCIENTIFIC-REVIEW-001.json"
SOURCE_BLOB="8c94fcf9588035b165286c06e13fec2b175d6513"
PRODUCER="tools/v86_scientific_aggregate.py"
PRODUCER_HASH="92288d123c12f3f60648475bf65562e78c9973bc24b5fe42bf7c03f76cf4cfba"

def snapshot_from_repo():
    require(MINI.is_dir() and MINI.resolve()==MINI,"MINI_REPO_INVALID")
    require(run("git","-C",str(MINI),"remote","get-url","origin") in
        ("https://github.com/Kusanagi8200/Mini-Kuzai.git","https://github.com/Kusanagi8200/Mini-Kuzai","git@github.com:Kusanagi8200/Mini-Kuzai.git"),"MINI_ORIGIN_INVALID")
    require(run("git","-C",str(MINI),"branch","--show-current")=="main","MINI_BRANCH_INVALID")
    head=run("git","-C",str(MINI),"rev-parse","HEAD")
    require(run("git","-C",str(MINI),"rev-parse",head+":"+SOURCE)==SOURCE_BLOB,"SOURCE_BLOB_MISMATCH")
    raw=run("git","-C",str(MINI),"show",head+":"+SOURCE)
    report=json.loads(raw,object_pairs_hook=unique_object)
    require(report.get("project")=="Mini-Kuzai" and report.get("step_id")=="PHASE03-SMOLTALK-V86-CONTROLLED-SCIENTIFIC-REVIEW-001"
            and report.get("step_status")=="PASS" and report.get("private_conversation_data_included") is False,"SOURCE_REPORT_INVALID")
    raw_producer=subprocess.check_output(["git","-C",str(MINI),"show",head+":"+PRODUCER],timeout=30)
    require(report.get("producer_sha256")==PRODUCER_HASH==hashlib.sha256(raw_producer).hexdigest(),"SOURCE_PRODUCER_MISMATCH")
    return validate_mini_snapshot({k:report["metrics"][k] for k in MINI_KEYS})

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
    folder=Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%d-%H%M%S")+"-08c-mini-",dir=BACKUPS))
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
    print("PUBLIC_NUMERIC_FIELDS=11")
    print("SOURCE_PROVENANCE=PASS")

if __name__=="__main__":
    main()
