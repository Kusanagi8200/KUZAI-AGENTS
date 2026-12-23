"""Read-only FHC2 deployment readiness for KUZAI-TRAIN; no runtime changes."""
from contextlib import closing
import hashlib
import os
from pathlib import Path
import socket
import sqlite3
import stat
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from core.public_metrics import MARKER
from tools import export_kuzai_train_status as projection
from tools.monitor_patch import upgrade_renderer

BASE = "61273ea9dc699cd24c1071a0c28b36f168265da5"
SOURCE = "4eafe2904dc8fa51d0258ea0ebda563163a5b4f5"
TRAIN_HEAD = "de0d4c3050b4ed7739e109401417cc3705723cd9"
TRAIN = Path("/root/GitHub-KUZAI-TRAIN/KUZAI-TRAIN")
CODE = Path("/opt/kuzai-agents")
MONITOR = Path("/var/www/html/KUZAI-MONITOR")
INDEX = MONITOR / "index.php"
PHP = MONITOR / "app/agent_metrics.php"
EXPORTER = Path("/opt/kuzai-monitor-export/monitor_export.py")
DB = Path("/var/lib/kuzai-agents/agents.sqlite3")
AGENT = "kuzai-agents.service"
MODEL = "llama-server-a.service"
UNITS = (AGENT, MODEL, "apache2.service", "kuzai-monitor-export.timer")
OTHERS = ("core/agent_stream.py", "tools/agent_runtime_daemon.py")
FILES = {"AGENT_ENGINE_BASELINE_PASS": ("core/agent_engine.py", CODE / "core/agent_engine.py"),
         "AGENT_TELEMETRY_BASELINE_PASS": ("core/agent_telemetry.py", CODE / "core/agent_telemetry.py"),
         "MONITOR_EXPORTER_BASELINE_PASS": ("tools/monitor_export.py", EXPORTER),
         "MONITOR_PHP_BASELINE_PASS": ("monitor/agent_metrics.php", PHP)}
PROBE_KEYS = ("TRAIN_REPO_PASS", "SOURCE_BASELINE_PASS", "SERVICES_ACTIVE", "BACKUP_ROOTS_PASS", "SAFE_TARGETS_PASS", "AGENT_ENGINE_BASELINE_PASS", "AGENT_TELEMETRY_BASELINE_PASS", "AGENT_OTHER_CODE_BASELINE_PASS", "MONITOR_EXPORTER_BASELINE_PASS", "MONITOR_PHP_BASELINE_PASS", "MONITOR_RENDERER_BASELINE_PASS", "PHP_LINT_PASS", "DB_IDLE_PASS", "PROJECTION_PASS", "SNAPSHOT_TARGET_PASS")
ZEROS = ("TRAINING_STARTED", "V87_STARTED", "SERVICE_RESTARTED", "PRODUCTION_DEPLOYED")

def read(*args):
    return subprocess.check_output(args, timeout=5, stderr=subprocess.DEVNULL)

def git_blob(commit, name):
    return read("git", "-C", str(ROOT), "show", commit + ":" + name)

def safe(path, directory=False):
    st = path.lstat()
    match = stat.S_ISDIR if directory else stat.S_ISREG
    return path.resolve() == path and match(st.st_mode) and st.st_uid == 0 and not st.st_mode & 0o022

def same_base(name, dest):
    return safe(dest) and dest.read_bytes() == git_blob(BASE, name)

def renderer_pass():
    if not safe(INDEX):
        return False
    old = git_blob(BASE, "monitor/agent_render.js")
    new = git_blob(SOURCE, "monitor/agent_render.js")
    result = upgrade_renderer(INDEX.read_bytes(), old, new)
    return result.count(new) == 1

def train_repo_pass():
    def git(*args):
        return read("git", "-C", str(TRAIN), *args).strip()
    return (git("rev-parse", "--show-toplevel") == str(TRAIN).encode()
            and git("branch", "--show-current") == b"main"
            and git("rev-parse", "HEAD") == TRAIN_HEAD.encode()
            and git("status", "--porcelain") == b"")

def source_pass():
    names = [name for name, _ in FILES.values()] + list(OTHERS) + [
        "monitor/agent_render.js", "tools/export_kuzai_train_status.py"]
    return all((ROOT / name).read_bytes() == git_blob(SOURCE, name) for name in names)

def services_active():
    return all(read("systemctl", "is-active", unit).strip() == b"active" for unit in UNITS)

def pids():
    return tuple(int(read("systemctl", "show", unit, "-p", "MainPID", "--value")) for unit in (MODEL, AGENT))

def db_idle():
    st = DB.lstat()
    if DB.resolve() != DB or not stat.S_ISREG(st.st_mode) or stat.S_IMODE(st.st_mode) != 0o600:
        return False
    with closing(sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True, timeout=5)) as db:
        return db.execute("SELECT count(*) FROM tasks WHERE status='running'").fetchone()[0] == 0

def snapshot_target():
    dest = projection.DEST
    if not safe(dest.parent, directory=True) or dest.parent.stat().st_gid != 0:
        return False
    if not dest.exists() and not dest.is_symlink():
        return True
    return (safe(dest) and dest.stat().st_gid == 0 and stat.S_IMODE(dest.stat().st_mode) == 0o644
            and dest.stat().st_size <= 16384
            and hashlib.sha256(dest.read_bytes()).hexdigest() == projection.e.TRAIN_STATUS_SHA256)

def bool_probe(check):
    try:
        return int(bool(check()))
    except (OSError, ValueError, RuntimeError, sqlite3.Error, subprocess.SubprocessError):
        return 0

def collect(checks, pid_reader):
    if set(checks) != set(PROBE_KEYS):
        raise ValueError("Invalid probe registry")
    try:
        before = pid_reader()
    except (OSError, ValueError, subprocess.SubprocessError):
        before = ()
    metrics = {key: bool_probe(checks[key]) for key in PROBE_KEYS}
    metrics["MODEL_AGENT_PID_UNCHANGED"] = bool_probe(
        lambda: len(before) == 2 and min(before) > 0 and before == pid_reader())
    metrics["PREFLIGHT_PASS"] = int(all(metrics.values()))
    metrics.update({key: 0 for key in ZEROS})
    return metrics

def main():
    if os.geteuid() != 0 or socket.gethostname().split(".")[0] != "fhc2":
        raise RuntimeError("Wrong host or account")
    checks = {
        "TRAIN_REPO_PASS": train_repo_pass,
        "SOURCE_BASELINE_PASS": source_pass,
        "SERVICES_ACTIVE": services_active,
        "BACKUP_ROOTS_PASS": lambda: all(safe(Path(p), directory=True) for p in ("/root/KUZAI-AGENTS-backups", "/root/KUZAI-MONITOR-backups")),
        "SAFE_TARGETS_PASS": lambda: all(safe(p) and safe(p.parent, directory=True) for p in [INDEX, *[dest for _, dest in FILES.values()], *[CODE / n for n in OTHERS]]),
        **{key: lambda name=name, dest=dest: same_base(name, dest) for key, (name, dest) in FILES.items()},
        "AGENT_OTHER_CODE_BASELINE_PASS": lambda: all(same_base(n, CODE / n) for n in OTHERS),
        "MONITOR_RENDERER_BASELINE_PASS": renderer_pass,
        "PHP_LINT_PASS": lambda: all(read("php", "-l", str(p)) for p in (INDEX, PHP, ROOT / "monitor/agent_metrics.php")),
        "DB_IDLE_PASS": db_idle,
        "PROJECTION_PASS": lambda: bool(projection.snapshot_bytes(projection.build(projection.acquire))),
        "SNAPSHOT_TARGET_PASS": snapshot_target,
    }
    metrics = collect(checks, pids)
    print(MARKER)
    for key, value in sorted(metrics.items()):
        print(f"{key}={value}")

if __name__ == "__main__":
    main()
