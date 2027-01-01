"""Guarded FHC2 runtime maintenance; no llama.cpp configuration changes."""
import argparse
from contextlib import closing
import hashlib
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO))
from tools.install_agent_runtime import CODE, CODE_FILES, SERVICE, UNIT, wait_ready, require, run, sha
from core.runtime_control import control
from tools.v87_maintenance_guard import require_legacy_runtime

DB=Path("/var/lib/kuzai-agents/agents.sqlite3")
BACKUPS=Path("/root/KUZAI-AGENTS-backups")
RECOVERY_BATCH=hashlib.sha256(b"KUZAI-AGENTS-07B-RECOVERY-001").hexdigest()[:32]

def readonly(path):
    return sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=5)

def integrity(path):
    with readonly(path) as db:
        return db.execute("PRAGMA integrity_check").fetchall()==[("ok",)]

def backup_database(source,dest):
    require(not dest.exists() and not dest.is_symlink(),"BACKUP_TARGET_EXISTS")
    fd=os.open(dest,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    os.close(fd)
    with closing(readonly(source)) as src, closing(sqlite3.connect(dest)) as out:
        src.backup(out)
    require(integrity(dest),"BACKUP_SQLITE_INTEGRITY_FAILED")
    return sha(dest)

def verify_restore(source,folder,digest):
    require(sha(source)==digest,"BACKUP_SHA_CHANGED")
    with tempfile.TemporaryDirectory(prefix="restore-check-",dir=folder) as d:
        target=Path(d)/"restored.sqlite3"
        shutil.copy2(source,target)
        require(sha(target)==digest and integrity(target),"RESTORE_CHECK_FAILED")
        with readonly(target) as db:
            return tuple(db.execute("SELECT count(*) FROM "+table).fetchone()[0]
                         for table in ("tasks","requests","tool_events"))

def new_backup():
    require(BACKUPS.is_dir() and not BACKUPS.is_symlink(),"BACKUP_ROOT_INVALID")
    folder=Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%d-%H%M%S")+"-07b-",dir=BACKUPS))
    digest=backup_database(DB,folder/"agents.sqlite3")
    (folder/"SHA256SUMS").write_text(digest+"  agents.sqlite3\n")
    counts=verify_restore(folder/"agents.sqlite3",folder,digest)
    print("BACKUP_INTEGRITY=PASS",flush=True)
    print("ISOLATED_RESTORE=PASS",flush=True)
    print(f"BACKUP_PATH={folder}",flush=True)
    print(f"BACKUP_TASKS={counts[0]}",flush=True)
    return folder

def verified_files():
    require_legacy_runtime(CODE)
    for name in CODE_FILES:
        src,dest=REPO/name,CODE/name
        require(src.is_file() and src.resolve()==src,"INVALID_SOURCE")
        run("git","-C",str(REPO),"ls-files","--error-unmatch","--",name)
        require(dest.is_file() and dest.resolve()==dest and dest.stat().st_uid==0
                and dest.stat().st_mode & 0o022==0,"INVALID_DEPLOYED_FILE")
    require(UNIT.is_file() and not UNIT.is_symlink() and sha(UNIT)==sha(REPO/"config/kuzai-agents.service"),
            "UNIT_CHANGE_REQUIRES_REVIEW")
    return [name for name in CODE_FILES if sha(REPO/name)!=sha(CODE/name)]

def atomic_copy(src,dest):
    fd,name=tempfile.mkstemp(prefix=".kuzai-update-",dir=dest.parent)
    tmp=Path(name)
    try:
        with os.fdopen(fd,"wb") as stream,src.open("rb") as source:
            shutil.copyfileobj(source,stream)
            stream.flush()
            os.fsync(stream.fileno())
        tmp.chmod(0o644)
        require(sha(tmp)==sha(src),"UPDATE_STAGE_HASH_FAILED")
        os.replace(tmp,dest)
        require(sha(dest)==sha(src),"UPDATE_FINAL_HASH_FAILED")
    finally:
        tmp.unlink(missing_ok=True)

def update():
    changed=verified_files()
    if not changed:
        print("UPDATE_STATUS=NO_CHANGE")
        return
    with readonly(DB) as db:
        require(db.execute("SELECT count(*) FROM tasks WHERE status='running'").fetchone()[0]==0,"ACTIVE_TASKS")
    folder=new_backup()
    for name in changed:
        target=folder/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(CODE/name,target)
        require(sha(target)==sha(CODE/name),"CODE_BACKUP_FAILED")
    old={name:sha(folder/name) for name in changed}
    run("systemctl","stop",SERVICE,timeout=40)
    try:
        for name in changed:
            atomic_copy(REPO/name,CODE/name)
        wait_start()
        require(not verified_files(),"DEPLOYMENT_HASH_MISMATCH")
    except BaseException:
        run("systemctl","stop",SERVICE,timeout=40)
        for name in changed:
            require(sha(folder/name)==old[name],"ROLLBACK_BACKUP_CHANGED")
            atomic_copy(folder/name,CODE/name)
        wait_start()
        print("CODE_ROLLBACK=PASS")
        raise
    print("UPDATE_STATUS=PASS")

def wait_start():
    run("systemctl","start",SERVICE,timeout=45)
    wait_ready()

def recover():
    require(not verified_files(),"UPDATE_REQUIRED_BEFORE_RECOVERY")
    with readonly(DB) as db:
        require(db.execute("SELECT count(*) FROM tasks WHERE status='running'").fetchone()[0]==0,"ACTIVE_TASKS")
        require(db.execute("SELECT count(*) FROM tasks WHERE batch_id=?",(RECOVERY_BATCH,)).fetchone()[0]==0,"RECOVERY_CANARY_EXISTS")
    folder=new_backup()
    # Do not interrupt a real inference. Only synthesize a durable abandoned task.
    run("systemctl","stop",SERVICE,timeout=40)
    try:
        with readonly(DB) as db:
            require(db.execute("SELECT count(*) FROM tasks WHERE status='running'").fetchone()[0]==0,"ACTIVE_TASK_RACE")
        code=("import sys; sys.path.insert(0,'/opt/kuzai-agents'); "
              "from core.agent_telemetry import Telemetry; "
              "t=Telemetry('/var/lib/kuzai-agents/agents.sqlite3'); "
              "t.start_task('KUZ-AUDIT',sys.argv[1]); t.db.close()")
        run("runuser","-u","kuzai-agents","--","env","-i","/usr/bin/python3","-I","-B","-c",code,RECOVERY_BATCH)
        with readonly(DB) as db:
            require(db.execute("SELECT status FROM tasks WHERE batch_id=?",(RECOVERY_BATCH,)).fetchall()==[("running",)],"CANARY_NOT_RUNNING")
    finally:
        wait_start()
    with readonly(DB) as db:
        require(db.execute("SELECT status,finished_ms IS NOT NULL FROM tasks WHERE batch_id=?",(RECOVERY_BATCH,)).fetchall()==[("error",1)],"RECOVERY_FAILED")
        require(db.execute("SELECT count(*) FROM requests JOIN tasks USING(task_id) WHERE batch_id=?",(RECOVERY_BATCH,)).fetchone()[0]==0,"CANARY_EXECUTED")
    require(integrity(DB),"LIVE_DB_INTEGRITY_FAILED")
    print("RECOVERY_CANARY=PASS")
    print("RECOVERY_TEST=PASS")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify",action="store_true")
    mode.add_argument("--apply-update",action="store_true")
    mode.add_argument("--recovery-test",action="store_true")
    args=parser.parse_args()
    require(os.geteuid()==0 and socket.gethostname().split(".")[0]=="fhc2","WRONG_HOST")
    require(run("git","-C",str(REPO),"branch","--show-current")=="main","WRONG_BRANCH")
    require(not run("git","-C",str(REPO),"status","--porcelain","--untracked-files=all"),"DIRTY_REPO")
    require(run("git","-C",str(REPO),"rev-parse","HEAD")==run("git","-C",str(REPO),"rev-parse","origin/main"),"GIT_NOT_SYNCED")
    require_legacy_runtime(CODE)
    pid=run("systemctl","show","kuz-tensa.service","-p","MainPID","--value")
    require(int(pid)>0,"LLAMA_NOT_ACTIVE")
    require(control("health").get("accepted")==1,"RUNTIME_NOT_READY")
    require(DB.is_file() and not DB.is_symlink() and DB.stat().st_mode & 0o777==0o600,"INVALID_DB")
    if args.verify:
        require(not verified_files(),"UPDATE_REQUIRED")
        print("DEPLOYMENT_VERIFY=PASS")
    elif args.apply_update:
        update()
    else:
        recover()
    require(run("systemctl","show","kuz-tensa.service","-p","MainPID","--value")==pid,"LLAMA_PID_CHANGED")

if __name__=="__main__":
    main()
