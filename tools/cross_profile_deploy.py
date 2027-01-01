"""Guarded STEP 10E-04 deployment. Only FHC2 root may execute it."""
import argparse
from contextlib import closing
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time

REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO))
from core.git_transaction import require_synchronized, git
from core.runtime_control import control
from tools.v87_maintenance_guard import require_legacy_runtime
from tools.install_agent_runtime import CODE, CODE_FILES, SERVICE, require, run, sha, wait_ready
from tools.runtime_maintenance import BACKUPS, DB, backup_database, verify_restore, readonly, integrity
from tools.monitor_patch import upgrade_renderer

STEP="KUZAI-AGENTS-10E-CROSS-PROFILE-RUNTIME-001"
AUDIT="tools/public-audits/cross_profile_runtime.py"
PREVIOUS="697c046f4cf0e5243066b26eee2319c58a1df6f5"
MODEL="llama-server-a.service"
TIMER="kuzai-monitor-export.timer"
EXPORT="kuzai-monitor-export.service"
INDEX=Path("/var/www/html/KUZAI-MONITOR/index.php")
PHP=INDEX.parent/"app/agent_metrics.php"
CI=CODE/"github-ci-status.json"
MONITOR=Path("/opt/kuzai-monitor-export/monitor_export.py")
ENGINE=CODE/"core/agent_engine.py"
FILES=tuple(CODE/name for name in CODE_FILES)+(MONITOR,INDEX,PHP,CI)
CHANGED=(ENGINE,INDEX,PHP,CI)
UNITS=("kuzai-agents.service",EXPORT,TIMER)

def pid(service):
    return int(run("systemctl","show",service,"-p","MainPID","--value",timeout=10))

def no_tasks():
    with closing(readonly(DB)) as db:
        return db.execute("SELECT count(*) FROM tasks WHERE status='running'").fetchone()[0]==0

def safe_file(path):
    st=path.lstat()
    require(path.resolve()==path and stat.S_ISREG(st.st_mode) and st.st_uid==0
            and not st.st_mode & 0o022,"UNTRUSTED_DEPLOYED_FILE")
    return st

def old_blob(name):
    return subprocess.check_output(["git","-C",str(REPO),"show",PREVIOUS+":"+name],timeout=10)

def rel(path):
    return str(path.relative_to("/"))

def stage_bytes(dest, data):
    st=safe_file(dest)
    fd,name=tempfile.mkstemp(prefix=".10e-",dir=dest.parent)
    stage=Path(name)
    try:
        with os.fdopen(fd,"wb") as out:
            os.fchown(out.fileno(),st.st_uid,st.st_gid)
            os.fchmod(out.fileno(),stat.S_IMODE(st.st_mode))
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        require(stage.read_bytes()==data,"STAGE_MISMATCH")
        os.replace(stage,dest)
        require(dest.read_bytes()==data,"INSTALL_MISMATCH")
    finally:
        stage.unlink(missing_ok=True)

def manifest(folder):
    names=[rel(p) for p in FILES]+["agents.sqlite3","receipt.json"]
    return "".join(sha(folder/name)+"  "+name+"\n" for name in sorted(names))

def verify_backup(folder):
    require(folder.parent==BACKUPS and folder.resolve()==folder and folder.is_dir()
            and folder.stat().st_uid==0 and stat.S_IMODE(folder.stat().st_mode)==0o700,
            "UNTRUSTED_BACKUP")
    for p in (folder/"SHA256SUMS",folder/"receipt.json",folder/"agents.sqlite3",
              *(folder/rel(f) for f in FILES)):
        require(p.resolve()==p and p.is_file() and p.stat().st_uid==0,"INVALID_BACKUP_FILE")
    require((folder/"SHA256SUMS").read_text()==manifest(folder),"BACKUP_HASH_FAILED")
    receipt=json.loads((folder/"receipt.json").read_text())
    require(re.fullmatch(r"[a-f0-9]{40}",receipt["commit"]) is not None and receipt["model_pid"]>0,
            "BACKUP_RECEIPT_MISMATCH")
    return receipt

def backup(model,patched):
    folder=Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%d-%H%M%S")+"-10e-",dir=BACKUPS))
    for path in FILES:
        safe_file(path)
        target=folder/rel(path)
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(path,target)
        require(sha(target)==sha(path),"COPY_HASH_FAILED")
    digest=backup_database(DB,folder/"agents.sqlite3")
    import hashlib
    receipt={"commit":git("rev-parse","HEAD"),"model_pid":model,
             "index_sha256":hashlib.sha256(patched).hexdigest()}
    (folder/"receipt.json").write_text(json.dumps(receipt,sort_keys=True))
    (folder/"SHA256SUMS").write_text(manifest(folder))
    verify_backup(folder)
    verify_restore(folder/"agents.sqlite3",folder,digest)
    return folder

def preflight(approved):
    require_legacy_runtime(CODE)
    require(os.geteuid()==0 and os.getegid()==0 and socket.gethostname().split(".")[0]=="fhc2","WRONG_HOST")
    require(re.fullmatch(r"[a-f0-9]{40}",approved) is not None,"INVALID_APPROVED_COMMIT")
    require_synchronized()
    require(git("rev-parse","HEAD")==approved,"UNAPPROVED_HEAD")
    for ext in (".json",".txt"):
        require(not (REPO/"reports/assistant-results/history"/(STEP+ext)).exists(),"REPORT_EXISTS")
    for unit in (MODEL,SERVICE,"apache2.service",TIMER):
        require(run("systemctl","is-active",unit)=="active","SERVICE_NOT_ACTIVE")
    for name in UNITS:
        require(sha(REPO/"config"/name)==sha(Path("/etc/systemd/system")/name),"UNIT_MISMATCH")
    require(BACKUPS.resolve()==BACKUPS and BACKUPS.is_dir() and BACKUPS.stat().st_uid==0
            and not BACKUPS.stat().st_mode & 0o022,"INVALID_BACKUP_ROOT")
    require(DB.resolve()==DB and DB.is_file() and stat.S_IMODE(DB.stat().st_mode)==0o600
            and integrity(DB) and no_tasks(),"DATABASE_NOT_READY")
    wait_ready()
    for path in FILES:
        safe_file(path)
    for name in CODE_FILES:
        require((CODE/name).read_bytes()==old_blob(name),"INSTALLED_RUNTIME_NOT_EXPECTED_BASE")
    require(MONITOR.read_bytes()==(REPO/"tools/monitor_export.py").read_bytes(),"EXPORTER_MISMATCH")
    from core.agent_engine import read_public_audit, read_mini_kuzai, read_gogit_monitor, read_scientific_history
    for reader in (read_public_audit,read_mini_kuzai,read_gogit_monitor,read_scientific_history):
        reader()
    for flag,path,expected in (("-r","/var/lib/kuzai-monitor-export/snapshot.json",0),
                               ("-w","/var/lib/kuzai-monitor-export",1),
                               ("-r",str(DB),1),("-w",str(DB),1)):
        require(subprocess.run(["runuser","-u","www-data","--","test",flag,path],
                               timeout=5).returncode==expected,"APACHE_ISOLATION_FAILED")
    require(b"<title>KUZAI-MONITOR</title>" in subprocess.check_output(
        ["curl","-fsS","--max-time","10","http://127.0.0.1/KUZAI-MONITOR/"],timeout=15),
        "MONITOR_HTTP_FAILED")
    require(PHP.read_bytes()==old_blob("monitor/agent_metrics.php"),"PHP_NOT_EXPECTED_BASE")
    patched=upgrade_renderer(INDEX.read_bytes(),old_blob("monitor/agent_render.js"),
                             (REPO/"monitor/agent_render.js").read_bytes())
    # PHP lint on the actual target host before modifying any installed file.
    run("php","-l",str(REPO/"monitor/agent_metrics.php"))
    model=pid(MODEL)
    require(model>0 and pid(SERVICE)>0,"INVALID_PID")
    return model,patched

def rollback(folder):
    require_legacy_runtime(CODE)
    receipt=verify_backup(folder)
    # Never restore the live database: preserve all telemetry, including failures.
    # A timed-out control request may still be running; do not interrupt it.
    # A failed startup can be rolled back too. Never interrupt an active task.
    require(no_tasks(),"ROLLBACK_BUSY_STOP_MANUALLY_AFTER_TASK")
    run("systemctl","stop",SERVICE,timeout=40)
    require(no_tasks(),"ROLLBACK_ACTIVE_TASK_RACE")
    for path in CHANGED:
        stage_bytes(path,(folder/rel(path)).read_bytes())
    run("systemctl","start",SERVICE,timeout=45)
    wait_ready()
    require(pid(MODEL)==receipt["model_pid"],"MODEL_CHANGED")
    for path in CHANGED:
        require(sha(path)==sha(folder/rel(path)),"ROLLBACK_HASH_FAILED")
    print("ROLLBACK=PASS",flush=True)

def deploy(approved):
    model,patched=preflight(approved)
    folder=backup(model,patched)
    print("DEPLOYMENT_BACKUP="+str(folder),flush=True)
    print("BACKUP_INTEGRITY=PASS\nISOLATED_RESTORE=PASS",flush=True)
    # Refuse changes that arrived during the backup.
    for path in FILES:
        require(sha(path)==sha(folder/rel(path)),"DEPLOYED_FILE_CHANGED")
    require(no_tasks() and pid(MODEL)==model,"PREDEPLOYMENT_RACE")
    changed=False
    stopped=False
    try:
        stopped=True
        run("systemctl","stop",SERVICE,timeout=40)
        require(no_tasks(),"ACTIVE_TASK_RACE")
        changed=True
        stage_bytes(ENGINE,(REPO/"core/agent_engine.py").read_bytes())
        stage_bytes(PHP,(REPO/"monitor/agent_metrics.php").read_bytes())
        stage_bytes(INDEX,patched)
        run("php","-l",str(INDEX))
        run("php","-l",str(PHP))
        run("systemctl","start",SERVICE,timeout=45)
        stopped=False
        wait_ready()
        require(pid(MODEL)==model,"MODEL_CHANGED")
        # Manual anonymous acquisition only, before CI status qualification.
        subprocess.run([sys.executable,"-B",str(REPO/"tools/export_ci_status.py")],check=True,timeout=90)
        env=dict(os.environ,KUZAI_10E_BACKUP=str(folder))
        subprocess.run([sys.executable,"-B",str(REPO/"tools/gogit_publish.py"),"--step",STEP,
                        "--audit",AUDIT,"--publish"],env=env,check=True,timeout=1250)
        data=json.loads((REPO/"reports/assistant-results/history"/(STEP+".json")).read_text())
        from tools.gogit_public import AUDITS
        require(data["step_id"]==STEP and set(data["metrics"])==set(AUDITS[AUDIT])
                and all(type(v) is int and v==1 for v in data["metrics"].values()),"QUALIFICATION_FAILED")
        require(pid(MODEL)==model,"MODEL_CHANGED")
        require_synchronized()
        print("DEPLOYMENT_STATUS=PASS",flush=True)
    except BaseException:
        print("DEPLOYMENT_STATUS=FAIL",flush=True)
        if stopped:
            # Restore files before restarting the stopped service.
            require(no_tasks(),"ROLLBACK_BUSY_STOP_MANUALLY_AFTER_TASK")
            if changed:
                verify_backup(folder)
                for path in CHANGED:
                    stage_bytes(path,(folder/rel(path)).read_bytes())
            run("systemctl","start",SERVICE,timeout=45)
            wait_ready()
            print("ROLLBACK=PASS",flush=True)
        elif changed:
            rollback(folder)
        raise

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--approved")
    mode.add_argument("--rollback",type=Path)
    args=parser.parse_args()
    require(os.geteuid()==0 and socket.gethostname().split(".")[0]=="fhc2","WRONG_HOST")
    require_legacy_runtime(CODE)
    # Fixed local root-only lock, unrelated to GOGIT publisher lock.
    lock=os.open("/run/kuzai-10e-deploy.lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
    try:
        st=os.fstat(lock)
        require(stat.S_ISREG(st.st_mode) and st.st_uid==0 and stat.S_IMODE(st.st_mode)==0o600,"INVALID_LOCK")
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.rollback is not None:
            rollback(args.rollback)
        else:
            deploy(args.approved)
    finally:
        os.close(lock)

if __name__=="__main__":
    main()
