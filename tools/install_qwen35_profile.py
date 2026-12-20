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
DROP = DROP_DIR / "zz-kuzai-agents-qwen35.conf"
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

def snapshot_dropins(directory, target, loaded):
    """Only accept local, ordinary files; do not overwrite existing overrides."""
    require(not directory.is_symlink() and (not directory.exists() or directory.is_dir()), "DROPIN_DIR_INVALID")
    require(not target.exists() and not target.is_symlink(), "TARGET_DROPIN_EXISTS")
    paths = sorted(directory.iterdir()) if directory.exists() else []
    require(all(p.is_file() and not p.is_symlink()
                and re.fullmatch(r"[A-Za-z0-9_.-]+", p.name) for p in paths), "DROPIN_FILE_REVIEW")
    active = {str(p) for p in paths if p.suffix == ".conf"}
    require(set(loaded.split()) == active, "DROPIN_PATHS_REVIEW")
    require(all(p.name < target.name for p in paths if p.suffix == ".conf"), "DROPIN_PRIORITY_REVIEW")
    return {p: sha(p) for p in paths}

def same_dropins(snapshot):
    return all(p.is_file() and not p.is_symlink() and sha(p) == digest
               for p, digest in snapshot.items())

def trial_matches(args):
    expected = installed_args(args[0], 65536)
    # Accept a different ordering of the same known flags, never unknown flags.
    def parse(values):
        flags = {}
        i = 1
        while i < len(values):
            k = values[i]
            if k in flags or not k.startswith("--"):
                return None
            if k == "--jinja":
                flags[k] = True
                i += 1
            elif i+1 < len(values) and not values[i+1].startswith("--"):
                flags[k] = values[i+1]
                i += 2
            else:
                return None
        return flags
    return parse(args) == parse(expected)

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
    snapshot = snapshot_dropins(DROP_DIR, DROP, prop("DropInPaths"))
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
    require(trial_matches(args), "FOREGROUND_PROFILE_CHANGED")
    require(Path(args[0]).resolve(strict=True) == binary, "BINARY_IDENTITY_FAILED")
    pidfd = os.pidfd_open(pid)
    backup = None
    directory_created = False
    file_created = False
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
        (backup / "dropins").mkdir()
        for p, digest in snapshot.items():
            copy = backup / "dropins" / p.name
            shutil.copy2(p, copy)
            require(sha(copy) == digest, "BACKUP_DROPIN_MISMATCH")
        require(same_dropins(snapshot), "DROPINS_CHANGED_DURING_BACKUP")
        files = sorted(p for p in backup.rglob("*") if p.is_file())
        manifest = "".join(f"{sha(p)}  {p.relative_to(backup)}\n" for p in files)
        (backup / "SHA256SUMS").write_text(manifest)
        subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=backup, check=True, stdout=subprocess.DEVNULL)
        print("BACKUP_STATUS=PASS", flush=True)
        print(f"BACKUP_PATH={backup}", flush=True)
        require(snapshot_dropins(DROP_DIR, DROP, prop("DropInPaths")) == snapshot, "DROPINS_CHANGED")
        if not DROP_DIR.exists():
            DROP_DIR.mkdir(mode=0o755)
            directory_created = True
        new_args = installed_args(binary, 32768)
        # Preserve metrics even if an earlier ExecStart enabled it explicitly.
        help_text = subprocess.run([str(binary), "--help"], stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, timeout=30, check=True).stdout
        require(re.search(r"(?m)(?:^|\s)--metrics(?:\s|,|$)", help_text), "METRICS_OPTION_MISSING")
        new_args.append("--metrics")
        with DROP.open("x") as f:
            file_created = True
            f.write("[Service]\nExecStart=\nExecStart=" + " ".join(new_args) + "\n")
        subprocess.run(["systemd-analyze", "verify", str(UNIT)], check=True, timeout=30)
        run("systemctl", "daemon-reload")
        effective_paths = prop("DropInPaths").split()
        require(effective_paths and effective_paths[-1] == str(DROP), "DROPIN_NOT_EFFECTIVE_LAST")
        require(set(effective_paths) == {str(p) for p in snapshot if p.suffix == ".conf"} | {str(DROP)}, "DROPIN_SET_CHANGED")
        effective_exec = prop("ExecStart")
        expected_exec = "argv[]=" + " ".join(new_args) + " ;"
        require(effective_exec.count("argv[]=") == 1 and expected_exec in effective_exec, "EXECSTART_NOT_EFFECTIVE")
        require(same_dropins(snapshot), "EXISTING_DROPIN_INTEGRITY_FAILED")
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
        require(argv(newpid) == new_args, "NEW_PROCESS_PROFILE_MISMATCH")
        require(same_dropins(snapshot), "EXISTING_DROPIN_INTEGRITY_FAILED")
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                "http://127.0.0.1:8080/metrics", timeout=5) as response:
            require(response.status == 200 and bool(response.read(4096)), "METRICS_ENDPOINT_FAILED")
        require(prop("UnitFileState") == "enabled", "BOOT_ENABLEMENT_CHANGED")
    except BaseException:
        print("SWITCH_STATUS=FAIL", flush=True)
        # A failed switch restores the original unit; no destructive overwrite.
        try:
            if interrupted:
                run("systemctl", "stop", SERVICE, timeout=90)
            if file_created:
                DROP.unlink()
            if directory_created:
                DROP_DIR.rmdir()
            if file_created or directory_created:
                run("systemctl", "daemon-reload")
            require(same_dropins(snapshot), "EXISTING_DROPIN_INTEGRITY_FAILED")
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
    print("EXISTING_DROPINS_PRESERVED=1")
    print("METRICS_ENDPOINT_PASS=1")
    print("NEXT_ACTION=PRODUCTION_GOGIT_ACCEPTANCE")

if __name__ == "__main__":
    main()
