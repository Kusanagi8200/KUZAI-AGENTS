import hashlib
import json
import os
import pathlib
import re
import socket
import sqlite3
import subprocess
import sys
import time

from contextlib import closing

P = pathlib.Path
REPO = P("/root/GitHub-KUZAI-AGENTS/KUZAI-AGENTS")
sys.path.insert(0, str(REPO))

from tools import v87_runtime_migration as m
from tools import v87_runtime_transaction as t
from tools.install_agent_runtime import wait_ready
from tools.runtime_maintenance import backup_database, verify_restore
from tools.monitor_patch import upgrade_renderer
from core.runtime_control import control

SERVICE = "kuzai-agents.service"
MODEL = "kuz-tensa.service"

DB = P("/var/lib/kuzai-agents/agents.sqlite3")
CODE = P("/opt/kuzai-agents")
MONITOR = P("/var/www/html/KUZAI-MONITOR")

BASE = "797a990a52361c5b9b2d4912d2ec90c606f987f4"

TARGETS = {
    **{"runtime/" + name: CODE / name for name in m.FILES},
    "monitor/exporter": P("/opt/kuzai-monitor-export/monitor_export.py"),
    "monitor/php": MONITOR / "app/agent_metrics.php",
    "monitor/index": MONITOR / "index.php",
}


def need(ok, label):
    if not ok:
        raise RuntimeError(label)


def run(*args, timeout=60):
    return subprocess.check_output(args, timeout=timeout)


def pid(unit):
    return int(run(
        "systemctl", "show", unit,
        "-p", "MainPID", "--value"
    ).strip())


def active(unit):
    return subprocess.run(
        ["systemctl", "is-active", "--quiet", unit],
        timeout=10
    ).returncode == 0


def db_connect():
    return sqlite3.connect(
        DB.as_uri() + "?mode=ro", uri=True, timeout=5
    )


def no_tasks():
    with closing(db_connect()) as c:
        return c.execute(
            "SELECT count(*) FROM tasks WHERE status='running'"
        ).fetchone()[0] == 0


def db_integrity():
    with closing(db_connect()) as c:
        return c.execute("PRAGMA integrity_check").fetchall() == [("ok",)]



def large_monitor_scope(path):
    path = P(path)

    if path == P("/var/www/html/KUZAI-MONITOR/index.php"):
        return True

    if (
        path.name == "index"
        and path.parent.name == "monitor"
        and path.parent.parent.name in ("before", "after")
    ):
        root = path.parent.parent.parent

        return (
            root.parent == P("/root/KUZAI-AGENTS-backups")
            and "-V87-06B-" in root.name
        )

    return False


def read_payload(path):
    path = P(path)

    if not large_monitor_scope(path):
        return m.read_file(path)

    import stat

    limit = 64 * 1024 * 1024

    m.safe_directory(path.parent)

    fd = os.open(
        path,
        os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    )

    with os.fdopen(fd, "rb") as handle:
        before = os.fstat(handle.fileno())

        need(stat.S_ISREG(before.st_mode), "MONITOR_NOT_REGULAR")
        need(before.st_uid == 0, "MONITOR_OWNER")
        need(not before.st_mode & 0o022, "MONITOR_PERMISSIONS")
        need(before.st_size <= limit, "MONITOR_SIZE_LIMIT")

        data = handle.read(limit + 1)

        after = os.fstat(handle.fileno())

        need(
            len(data) == before.st_size and len(data) <= limit,
            "MONITOR_SIZE_CHANGED"
        )

        for field in (
            "st_size", "st_mtime_ns", "st_ctime_ns",
            "st_uid", "st_gid", "st_mode", "st_ino", "st_dev"
        ):
            need(
                getattr(before, field) == getattr(after, field),
                "MONITOR_FILE_CHANGED"
            )

    return data, stat.S_IMODE(before.st_mode), before.st_gid


def write_payload(path, data, mode=0o644, gid=0):
    path = P(path)

    if not large_monitor_scope(path):
        return m.atomic_write(path, data, mode, gid)

    import tempfile

    need(len(data) <= 64 * 1024 * 1024, "MONITOR_SIZE_LIMIT")

    m.safe_directory(path.parent)

    need(not path.is_symlink(), "MONITOR_TARGET_SYMLINK")

    if path.exists():
        read_payload(path)

    fd, name = tempfile.mkstemp(
        prefix=".v87-monitor-",
        dir=path.parent
    )

    temp = P(name)

    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fchown(handle.fileno(), 0, gid)
            os.fchmod(handle.fileno(), mode)
            os.fsync(handle.fileno())

        os.replace(temp, path)
        m.sync_directory(path.parent)

        need(
            read_payload(path) == (data, mode, gid),
            "MONITOR_WRITE_VERIFICATION"
        )

    finally:
        temp.unlink(missing_ok=True)


def current(path):
    m.safe_directory(path.parent)
    need(not path.is_symlink(), "TARGET_SYMLINK")

    if not path.exists():
        return {"present": False}

    raw, mode, gid = read_payload(path)

    return {
        "present": True,
        "sha256": m.sha(raw),
        "mode": mode,
        "gid": gid,
    }


def save_json(path, value):
    m.atomic_write(
        path,
        json.dumps(value, sort_keys=True).encode() + b"\n",
        0o600
    )


def state(folder, value=None):
    path = folder / "state.json"

    if value is not None:
        save_json(path, {"state": value})

    return json.loads(m.read_file(path)[0])["state"]


def blob(name):
    return run("git", "-C", str(REPO), "show", BASE + ":" + name)


def read_plan(folder):
    raw = m.read_file(folder / "plan.json")[0]
    digest = m.read_file(folder / "plan.sha256")[0]

    need(
        digest == (m.sha(raw) + "\n").encode(),
        "PLAN_INTEGRITY"
    )

    plan = json.loads(raw)

    need(set(plan["files"]) == set(TARGETS), "PLAN_SCOPE")

    for key, entry in plan["files"].items():
        for phase in ("before", "after"):
            meta = entry[phase]

            if meta["present"]:
                data = read_payload(folder / phase / key)[0]
                need(m.sha(data) == meta["sha256"], "BACKUP_HASH")

    return plan


def prepare(folder, package, digest):
    need(active(SERVICE) and active(MODEL), "SERVICE_NOT_READY")
    need(no_tasks() and db_integrity(), "DATABASE_NOT_READY")

    wait_ready()

    expected, payload, _ = t.verify_package(package, digest)

    for name in m.FILES:
        need(current(CODE / name) == expected[name], "BASELINE_CHANGED")

    exporter = TARGETS["monitor/exporter"].read_bytes()
    php = TARGETS["monitor/php"].read_bytes()
    index = read_payload(TARGETS["monitor/index"])[0]

    need(exporter == blob("tools/monitor_export.py"), "EXPORTER_BASELINE")
    need(php == blob("monitor/agent_metrics.php"), "PHP_BASELINE")

    prepared = {
        **{"runtime/" + name: payload[name] for name in m.FILES},
        "monitor/exporter": (REPO / "tools/monitor_export.py").read_bytes(),
        "monitor/php": (REPO / "monitor/agent_metrics.php").read_bytes(),
        "monitor/index": upgrade_renderer(
            index,
            blob("monitor/agent_render.js"),
            (REPO / "monitor/agent_render.js").read_bytes()
        ),
    }

    plan = {"model_pid": pid(MODEL), "files": {}}

    for key, dest in TARGETS.items():
        before = current(dest)
        new = prepared[key]

        after = {
            "present": True,
            "sha256": m.sha(new),
            "mode": before["mode"] if before["present"] else 0o644,
            "gid": before["gid"] if before["present"] else 0,
        }

        for phase, data in (
            ("before", read_payload(dest)[0] if before["present"] else None),
            ("after", new),
        ):
            if data is not None:
                target = folder / phase / key
                target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                write_payload(target, data, 0o600)

        plan["files"][key] = {
            "before": before,
            "after": after,
        }

    digest_db = backup_database(DB, folder / "agents.sqlite3")

    verify_restore(folder / "agents.sqlite3", folder, digest_db)

    m.atomic_write(
        folder / "agents.sqlite3.sha256",
        (digest_db + "\n").encode(), 0o600
    )

    save_json(folder / "plan.json", plan)

    raw = m.read_file(folder / "plan.json")[0]

    m.atomic_write(
        folder / "plan.sha256",
        (m.sha(raw) + "\n").encode(), 0o600
    )

    read_plan(folder)

    state(folder, "PREPARED")

    print("PRODUCTION_FILES_PREPARED=10", flush=True)
    print("SQLITE_BACKUP=PASS", flush=True)
    print("PRODUCTION_BACKUP_INTEGRITY=PASS", flush=True)


def install(folder, key, meta, phase):
    dest = TARGETS[key]

    if meta["present"]:
        data = read_payload(folder / phase / key)[0]

        need(m.sha(data) == meta["sha256"], "STAGED_HASH")

        write_payload(dest, data, meta["mode"], meta["gid"])

    elif dest.exists():
        m.read_file(dest)
        dest.unlink()
        m.sync_directory(dest.parent)

    need(current(dest) == meta, "FINAL_FILE_MISMATCH")


def ensure_model(plan):
    need(
        active(MODEL) and pid(MODEL) == plan["model_pid"],
        "EXTENSA_CHANGED"
    )


def recover(folder):
    phase = state(folder)

    if phase in ("PREPARED", "COMMITTED", "ROLLED_BACK"):
        return

    plan = read_plan(folder)

    for key, dest in TARGETS.items():
        entry = plan["files"][key]
        need(
            current(dest) in (entry["before"], entry["after"]),
            "UNKNOWN_RUNTIME_CHANGE"
        )

    state(folder, "ROLLING_BACK")

    if active(SERVICE):
        deadline = time.monotonic() + 120

        while not no_tasks() and time.monotonic() < deadline:
            time.sleep(2)

        need(no_tasks(), "ROLLBACK_BUSY")

        run("systemctl", "stop", SERVICE, timeout=40)

    for key, entry in plan["files"].items():
        install(folder, key, entry["before"], "before")

    run("systemctl", "start", SERVICE, timeout=45)
    wait_ready()

    need(db_integrity(), "ROLLBACK_DATABASE")

    state(folder, "ROLLED_BACK")

    print("PRODUCTION_ROLLBACK=PASS", flush=True)
    print("AGENTS_RESTORED=PASS", flush=True)


def qualify_monitor(batch):
    deadline = time.monotonic() + 45
    php = (
        'require "/var/www/html/KUZAI-MONITOR/app/agent_metrics.php";'
        'echo json_encode(collectAgentMetrics(),JSON_THROW_ON_ERROR);'
    )

    while time.monotonic() < deadline:
        try:
            raw = run(
                "runuser", "-u", "www-data", "--",
                "php", "-r", php, timeout=8
            )

            result = json.loads(raw)

            if result.get("available"):
                tasks = [
                    task for task in result["snapshot"]["tasks"]
                    if task["batch_id"] == batch
                ]

                if len(tasks) == 1:
                    task = tasks[0]

                    if (
                        task["agent_id"] == "KUZ-MINI"
                        and task["status"] == "success"
                        and len(task["requests"]) == 2
                        and len(task["tools"]) == 1
                        and task["tools"][0]["tool_name"] ==
                            "get_mini_kuzai_v87_result"
                        and task["tools"][0]["status"] == "accepted"
                    ):
                        return

        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            pass

        time.sleep(2)

    raise RuntimeError("MONITOR_V87_QUALIFICATION_FAILED")


def apply(folder):
    plan = read_plan(folder)

    need(state(folder) == "PREPARED", "INVALID_TRANSACTION_STATE")
    ensure_model(plan)

    for key, dest in TARGETS.items():
        need(
            current(dest) == plan["files"][key]["before"],
            "PREDEPLOYMENT_CHANGED"
        )

    need(no_tasks() and db_integrity(), "TASKS_OR_DB_NOT_READY")

    state(folder, "APPLYING")

    run("systemctl", "stop", SERVICE, timeout=40)

    need(not active(SERVICE) and pid(SERVICE) == 0, "STOP_FAILED")
    need(no_tasks(), "TASK_STARTED_DURING_STOP")

    for key, entry in plan["files"].items():
        install(folder, key, entry["after"], "after")

    run("php", "-l", str(TARGETS["monitor/php"]))
    run("php", "-l", str(TARGETS["monitor/index"]))

    run("systemctl", "start", SERVICE, timeout=45)
    wait_ready()

    ensure_model(plan)

    for attempt in range(1, 4):
        result = control("v87-result-audit", timeout=120)

        print(
            "V87_AUDIT_ATTEMPT=" + str(attempt),
            flush=True
        )

        if (
            result.get("accepted") == 1
            and result.get("answer_pass") == 1
            and result.get("requests") == 2
            and result.get("tools") == 1
        ):
            break

        need(no_tasks(), "AUDIT_STILL_RUNNING")

    else:
        raise RuntimeError("V87_AGENT_AUDIT_FAILED")

    batch = result.get("batch_id", "")

    need(
        re.fullmatch(r"[a-f0-9]{32}", batch) is not None,
        "INVALID_BATCH"
    )

    qualify_monitor(batch)

    run(
        "curl", "-fsS", "--max-time", "10",
        "-o", "/dev/null",
        "http://127.0.0.1/KUZAI-MONITOR/"
    )

    need(db_integrity() and no_tasks(), "FINAL_DATABASE")

    ensure_model(plan)

    for key, entry in plan["files"].items():
        need(current(TARGETS[key]) == entry["after"], "FINAL_FILE_HASH")

    state(folder, "COMMITTED")

    print("V87_LIVE_AGENT_AUDIT=PASS", flush=True)
    print("V87_MONITOR_BATCH=PASS", flush=True)
    print("MONITOR_HTTP=PASS", flush=True)
    print("DATABASE_INTEGRITY=PASS", flush=True)
    print("EXTENSA_PID_UNCHANGED=PASS", flush=True)
    print("PRODUCTION_TRANSACTION=PASS", flush=True)


def main():
    need(os.geteuid() == 0, "ROOT_REQUIRED")
    need(socket.gethostname().split(".")[0] == "fhc2", "WRONG_HOST")

    action = sys.argv[1]
    folder = m.safe_directory(P(sys.argv[2]))

    need(
        folder.parent == P("/root/KUZAI-AGENTS-backups")
        and "-V87-06B-" in folder.name,
        "INVALID_BACKUP_LOCATION"
    )

    if action == "prepare":
        prepare(folder, P(sys.argv[3]), sys.argv[4])
    elif action == "apply":
        try:
            apply(folder)
        except BaseException:
            recover(folder)
            raise
    elif action == "recover":
        recover(folder)
    else:
        raise RuntimeError("INVALID_ACTION")


if __name__ == "__main__":
    main()
