"""Guarded first deployment of the isolated synthetic runtime on FHC2."""
import argparse
import grp
import hashlib
import os
import pwd
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO))
from core.runtime_control import control
from tools.v87_maintenance_guard import require_legacy_runtime

ACCOUNT="kuzai-agents"
SERVICE="kuzai-agents.service"
CODE=Path("/opt/kuzai-agents")
STATE=Path("/var/lib/kuzai-agents")
RUN=Path("/run/kuzai-agents")
UNIT=Path("/etc/systemd/system")/SERVICE
CODE_FILES=("core/agent_engine.py","core/agent_telemetry.py","core/agent_stream.py",
            "tools/agent_runtime_daemon.py")
ACCOUNT_FILES=("/etc/passwd","/etc/group","/etc/shadow","/etc/gshadow","/etc/subuid","/etc/subgid")

def require(ok,reason):
    if not ok:
        raise RuntimeError(reason)

def run(*args,timeout=30):
    return subprocess.check_output(args,text=True,timeout=timeout).strip()

def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()

def account_absent():
    try:
        pwd.getpwnam(ACCOUNT)
        return False
    except KeyError:
        pass
    try:
        grp.getgrnam(ACCOUNT)
        return False
    except KeyError:
        return True

def wait_ready():
    end=time.monotonic()+25
    while time.monotonic()<end:
        try:
            r=control("health",timeout=2)
            if r.get("accepted")==1 and all(r.get(k)==1 for k in (
                "nonroot","no_new_privs","no_capabilities","root_hidden","code_readonly",
                "etc_readonly","credential_env_absent","state_private")):
                return
        except (OSError,ValueError):
            pass
        time.sleep(0.5)
    raise RuntimeError("RUNTIME_HEALTH_FAILED")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply",action="store_true",required=True)
    parser.parse_args()
    require(os.geteuid()==0 and socket.gethostname().split(".")[0]=="fhc2","WRONG_HOST")
    require(run("git","-C",str(REPO),"branch","--show-current")=="main","WRONG_BRANCH")
    require(not run("git","-C",str(REPO),"status","--porcelain","--untracked-files=all"),"DIRTY_REPO")
    require(run("git","-C",str(REPO),"rev-parse","HEAD")==run("git","-C",str(REPO),"rev-parse","origin/main"),"GIT_NOT_SYNCED")
    require_legacy_runtime(CODE)
    require(account_absent(),"RUNTIME_ACCOUNT_EXISTS")
    require(all(not p.exists() and not p.is_symlink() for p in (CODE,STATE,RUN,UNIT)),"RUNTIME_PATH_EXISTS")
    require(run("systemctl","show",SERVICE,"-p","LoadState","--value")=="not-found","RUNTIME_UNIT_EXISTS")
    require(run("systemctl","is-active","kuz-tensa.service")=="active","LLAMA_NOT_ACTIVE")
    require(Path("/usr/bin/python3").is_file() and Path("/usr/sbin/nologin").is_file(),"SYSTEM_PREREQUISITES")
    for p in (*CODE_FILES,"config/kuzai-agents.service"):
        src=REPO/p
        require(src.is_file() and src.resolve()==src,"INVALID_SOURCE")
        run("git","-C",str(REPO),"ls-files","--error-unmatch","--",p)

    root=Path("/root/KUZAI-AGENTS-backups")
    require(root.is_dir() and not root.is_symlink(),"BACKUP_ROOT_INVALID")
    backup=Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%d-%H%M%S")+"-07a-",dir=root))
    for name in ACCOUNT_FILES:
        p=Path(name)
        if p.exists():
            require(p.is_file() and not p.is_symlink(),"ACCOUNT_FILE_INVALID")
            dest=backup/p.name
            shutil.copy2(p,dest)
            require(sha(p)==sha(dest),"ACCOUNT_BACKUP_MISMATCH")
    manifest="".join(f"{sha(p)}  {p.name}\n" for p in sorted(backup.iterdir()))
    (backup/"SHA256SUMS").write_text(manifest)
    subprocess.run(["sha256sum","-c","SHA256SUMS"],cwd=backup,check=True,stdout=subprocess.DEVNULL)
    print("ACCOUNT_BACKUP=PASS",flush=True)
    print(f"BACKUP_PATH={backup}",flush=True)
    created_account=created_code=created_unit=False
    try:
        require(account_absent(),"ACCOUNT_CHANGED_DURING_PREFLIGHT")
        for p in backup.iterdir():
            if p.name!="SHA256SUMS":
                require(sha(Path("/etc")/p.name)==sha(p),"ACCOUNT_FILE_CHANGED")
        run("useradd","--system","--user-group","--home-dir",str(STATE),
            "--shell","/usr/sbin/nologin","--no-create-home",ACCOUNT)
        created_account=True
        account=pwd.getpwnam(ACCOUNT)
        require(account.pw_uid!=0 and account.pw_gid==grp.getgrnam(ACCOUNT).gr_gid
                and account.pw_shell=="/usr/sbin/nologin","ACCOUNT_VALIDATION_FAILED")
        CODE.mkdir(mode=0o755)
        created_code=True
        for p in CODE_FILES:
            dest=CODE/p
            dest.parent.mkdir(mode=0o755,exist_ok=True)
            shutil.copyfile(REPO/p,dest)
            dest.chmod(0o644)
            require(sha(dest)==sha(REPO/p),"DEPLOYMENT_HASH_MISMATCH")
        with UNIT.open("x") as stream:
            created_unit=True
            stream.write((REPO/"config/kuzai-agents.service").read_text())
        UNIT.chmod(0o644)
        require(sha(UNIT)==sha(REPO/"config/kuzai-agents.service"),"UNIT_HASH_MISMATCH")
        subprocess.run(["systemd-analyze","verify",str(UNIT)],check=True,timeout=30)
        run("systemctl","daemon-reload")
        run("systemctl","enable","--now",SERVICE,timeout=60)
        wait_ready()
        require(run("systemctl","is-enabled",SERVICE)=="enabled","ENABLEMENT_FAILED")
    except BaseException:
        print("INSTALLATION_STATUS=FAIL",flush=True)
        try:
            if created_unit:
                state=run("systemctl","show",SERVICE,"-p","LoadState","--value")
                if state!="not-found":
                    run("systemctl","stop",SERVICE,timeout=40)
                enabled=subprocess.run(["systemctl","is-enabled",SERVICE],capture_output=True,text=True,timeout=5)
                if enabled.stdout.strip()=="enabled":
                    run("systemctl","disable",SERVICE)
                UNIT.unlink()
                run("systemctl","daemon-reload")
            if created_code:
                shutil.rmtree(CODE)
            if created_account:
                if STATE.exists():
                    require(not STATE.is_symlink(),"STATE_SYMLINK_REVIEW")
                    shutil.move(str(STATE),str(backup/"recovered-state"))
                run("userdel",ACCOUNT)
                try:
                    grp.getgrnam(ACCOUNT)
                except KeyError:
                    pass
                else:
                    run("groupdel",ACCOUNT)
            print("ROLLBACK_STATUS=PASS",flush=True)
        except Exception:
            print("ROLLBACK_REQUIRES_MANUAL_REVIEW=1",flush=True)
        raise
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    print("RUNTIME_INSTALLATION=PASS")
    print("UNPRIVILEGED_ACCOUNT=PASS")
    print("DEPLOYMENT_HASHES=PASS")
    print("SYSTEMD_ENABLED=1")
    print("NEXT_ACTION=RUNTIME_SECURITY_AUDIT")

if __name__=="__main__":
    main()
