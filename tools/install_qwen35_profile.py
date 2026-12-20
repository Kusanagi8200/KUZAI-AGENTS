"""Explicit FHC2 migration from the foreground trial to the existing systemd unit."""
import argparse
import hashlib
import json
import os
import re
import select
import shutil
import signal
import socket
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SERVICE = "llama-server-a.service"
UNIT = Path("/etc/systemd/system") / SERVICE
DROP_DIR = UNIT.with_name(SERVICE + ".d")
DROP = DROP_DIR / "99-kuzai-agents-qwen35.conf"
MODEL = Path("/opt/llm/models/Qwen3.5-9B-Q4_K_M.gguf")
DIGEST = "cd76ec205963b3b33350093e6904d9de16c4e666fd104e1f632d25c7f15f2a13"
ALIAS = "qwen3.5-9b-q4km"

def require(ok, label):
    if not ok:
        raise RuntimeError(label)

def run(*args, timeout=30):
    return subprocess.check_output(args, text=True, timeout=timeout).strip()

def prop(key):
    return run("systemctl", "show", SERVICE, "-p", key, "--value")

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def argv(pid):
    return Path(f"/proc/{pid}/cmdline").read_bytes().decode().strip("\0").split("\0")

def installed_args(binary, context):
    return [str(binary), "--model", str(MODEL), "--alias", ALIAS, "--host",
            "127.0.0.1", "--port", "8080", "--ctx-size", str(context),
            "--n-gpu-layers", "99", "--parallel", "1", "--flash-attn", "on",
            "--cache-type-k", "q8_0", "--cache-type-v", "q8_0", "--jinja"]

def ready():
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def get(path):
        with opener.open("http://127.0.0.1:8080" + path, timeout=3) as r:
            return json.load(r)
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        try:
            if (prop("ActiveState") == "active" and get("/health").get("status") == "ok"
                and any(x.get("id") == ALIAS for x in get("/v1/models")["data"])
                and get("/props")["default_generation_settings"]["n_ctx"] == 32768):
                return
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            pass
        time.sleep(2)
    raise RuntimeError("NEW_SERVICE_READINESS_FAILED")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", required=True)
    parser.parse_args()
    require(os.geteuid() == 0 and socket.gethostname().split(".")[0] == "fhc2", "WRONG_HOST")
    require(run("git", "-C", str(REPO), "branch", "--show-current") == "main", "WRONG_BRANCH")
    require(not run("git", "-C", str(REPO), "status", "--porcelain", "--untracked-files=all"), "DIRTY_REPO")
    require(prop("ActiveState") == "inactive" and prop("UnitFileState") == "enabled", "OLD_SERVICE_STATE_CHANGED")
    require(prop("FragmentPath") == str(UNIT) and UNIT.is_file() and not UNIT.is_symlink(), "UNIT_PATH_CHANGED")
    require(not prop("DropInPaths") and not DROP_DIR.exists() and not DROP_DIR.is_symlink(), "EXISTING_DROPINS_REVIEW")
    require(prop("Type") in ("simple", "exec"), "UNIT_TYPE_REVIEW")
    require(MODEL.is_file() and not MODEL.is_symlink() and MODEL.stat().st_size == 5627044256
            and sha(MODEL) == DIGEST, "MODEL_INTEGRITY_FAILED")
    candidates = []
    for p in Path("/proc").iterdir():
        if p.name.isdigit():
            try:
                a = argv(p.name)
                if Path(a[0]).name == "llama-server":
                    candidates.append((int(p.name), a))
            except (OSError, UnicodeError, IndexError):
                pass
    require(len(candidates) == 1, "LLAMA_PROCESS_NOT_UNIQUE")
    pid, args = candidates[0]
    binary = Path(f"/proc/{pid}/exe").resolve(strict=True)
    require(binary.is_file() and os.access(binary, os.X_OK), "BINARY_NOT_EXECUTABLE")
    require(re.fullmatch(r"/[A-Za-z0-9_./-]+", str(binary)), "BINARY_PATH_REVIEW")
    expected = installed_args(args[0], 65536)
    require(args == expected, "FOREGROUND_PROFILE_CHANGED")
    require(Path(args[0]).resolve(strict=True) == binary, "BINARY_IDENTITY_FAILED")
    pidfd = os.pidfd_open(pid)
    backup = None
    created = False
    interrupted = False
    try:
        # Keep the original unit and effective contents outside Git, root only.
        root = Path("/root/KUZAI-AGENTS-backups")
        require(root.is_dir() and not root.is_symlink(), "BACKUP_ROOT_INVALID")
        backup = Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%d-%H%M%S") + "-05n-", dir=root))
        shutil.copy2(UNIT, backup / "service.conf")
        require(sha(UNIT) == sha(backup / "service.conf"), "BACKUP_UNIT_MISMATCH")
        (backup / "effective-unit.txt").write_text(run("systemctl", "cat", SERVICE) + "\n")
        (backup / "foreground-argv.json").write_text(json.dumps(args) + "\n")
        files = sorted(backup.iterdir())
        manifest = "".join(f"{sha(p)}  {p.name}\n" for p in files)
        (backup / "SHA256SUMS").write_text(manifest)
        subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=backup, check=True, stdout=subprocess.DEVNULL)
        print("BACKUP_STATUS=PASS", flush=True)
        print(f"BACKUP_PATH={backup}", flush=True)
        DROP_DIR.mkdir(mode=0o755)
        created = True
        with DROP.open("x") as f:
            f.write("[Service]\nExecStart=\nExecStart=" + " ".join(installed_args(binary, 32768)) + "\n")
        subprocess.run(["systemd-analyze", "verify", str(UNIT)], check=True, timeout=30)
        run("systemctl", "daemon-reload")
        require(str(DROP) in prop("DropInPaths"), "DROPIN_NOT_LOADED")
        require(prop("ActiveState") == "inactive", "OLD_SERVICE_STATE_CHANGED")
        require(argv(pid) == args, "FOREGROUND_CHANGED")
        interrupted = True
        signal.pidfd_send_signal(pidfd, signal.SIGTERM)
        poll = select.poll()
        poll.register(pidfd, select.POLLIN)
        require(bool(poll.poll(60000)), "FOREGROUND_STOP_TIMEOUT")
        run("systemctl", "start", SERVICE, timeout=180)
        ready()
        newpid = int(prop("MainPID"))
        require(argv(newpid) == installed_args(binary, 32768), "NEW_PROCESS_PROFILE_MISMATCH")
        require(prop("UnitFileState") == "enabled", "BOOT_ENABLEMENT_CHANGED")
    except BaseException:
        print("SWITCH_STATUS=FAIL", flush=True)
        # A failed switch restores the original unit; no destructive overwrite.
        try:
            if interrupted:
                run("systemctl", "stop", SERVICE, timeout=90)
            if created:
                DROP.unlink(missing_ok=True)
                DROP_DIR.rmdir()
                run("systemctl", "daemon-reload")
            if interrupted:
                poll = select.poll()
                poll.register(pidfd, select.POLLIN)
                require(bool(poll.poll(1000)), "FOREGROUND_STILL_RUNNING")
                run("systemctl", "start", SERVICE, timeout=180)
                require(prop("ActiveState") == "active", "OLD_SERVICE_RESTORE_FAILED")
                print("ROLLBACK_SERVICE_ACTIVE=1", flush=True)
            print("ROLLBACK_CONFIG=PASS", flush=True)
        except Exception:
            print("ROLLBACK_REQUIRES_MANUAL_REVIEW=1", flush=True)
        raise
    finally:
        os.close(pidfd)
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    print("SWITCH_STATUS=PASS")
    print("SYSTEMD_ACTIVE=1")
    print("SYSTEMD_ENABLED=1")
    print("CONTEXT_TOKENS=32768")
    print("KV_Q8=1")
    print("NEXT_ACTION=PRODUCTION_GOGIT_ACCEPTANCE")

if __name__ == "__main__":
    main()
