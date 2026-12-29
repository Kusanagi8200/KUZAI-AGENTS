"""Standalone FHC2 read-only public Actions collector; not an agent tool."""
import fcntl
import hashlib
import http.client
import os
import re
import signal
import socket
import ssl
import stat
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.ci_status_projection import (REPOSITORIES, TRANSPORT, MAX_BYTES, encode,
                                        need, project, unavailable, verify_registry)

DEST = Path("/opt/kuzai-agents/github-ci-status.json")
BACKUPS = Path("/root/KUZAI-AGENTS-backups")
CA_FILE = "/etc/ssl/certs/ca-certificates.crt"
HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": "KUZAI-AGENTS-CI-Status",
           "X-GitHub-Api-Version": "2022-11-28", "Accept-Encoding": "identity"}


def timed_out(_signum, _frame):
    raise TimeoutError("CI acquisition deadline")


def fetch(key, *, mini_sha=None, agents_pr=False):
    need(type(agents_pr) is bool)
    need(not agents_pr or (key == "KUZAI-AGENTS" and mini_sha is None))
    need(type(key) is str and key in REPOSITORIES)
    if mini_sha is not None:
        need(key == "Mini-Kuzai" and type(mini_sha) is str and re.fullmatch(r"[0-9a-f]{40}", mini_sha))
    timeout = TRANSPORT["timeout_seconds"]
    limit = TRANSPORT["max_response_bytes"]
    # Standalone Linux main thread only. Bound the total call as well as socket I/O.
    need(signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0))
    previous = signal.signal(signal.SIGALRM, timed_out)
    conn = None
    try:
        signal.setitimer(signal.ITIMER_REAL, timeout)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.load_verify_locations(cafile=CA_FILE)
        conn = http.client.HTTPSConnection(TRANSPORT["host"], port=443,
                                           timeout=timeout, context=context)
        path = "/repos/" + REPOSITORIES[key] + "/actions/runs?per_page=30&page=1"
        if mini_sha is not None:
            path = "/repos/" + REPOSITORIES[key] + "/actions/workflows/462838831/runs?branch=main&event=push&head_sha=" + mini_sha + "&per_page=30&page=1"
        elif key == "Mini-Kuzai" or agents_pr:
            path += "&event=pull_request"
        else:
            path += "&event=push&branch=main"
        conn.request("GET", path, headers=HEADERS.copy())
        response = conn.getresponse()
        need(response.status == 200)
        content_type = response.getheader("Content-Type", "").split(";", 1)[0].strip().lower()
        need(content_type in ("application/json", "application/vnd.github+json"))
        need(response.getheader("Content-Encoding", "identity").lower() == "identity")
        length = response.getheader("Content-Length")
        if length is not None:
            need(length.isascii() and length.isdecimal() and len(length) <= 8)
            need(0 < int(length) <= limit)
        raw = response.read(limit + 1)
        need(type(raw) is bytes and 0 < len(raw) <= limit)
        if length is not None:
            need(len(raw) == int(length))
        return raw
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
        if conn is not None:
            conn.close()


def protected_dir(path):
    need(path.is_absolute() and path.resolve() == path)
    st = path.stat()
    need(stat.S_ISDIR(st.st_mode) and st.st_uid == os.geteuid() and not st.st_mode & 0o022)


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_verified(path, raw):
    with path.open("xb") as out:
        os.fchmod(out.fileno(), 0o600)
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    need(path.read_bytes() == raw)


def backup_existing(dest, backup_root):
    if not dest.exists() and not dest.is_symlink():
        return None
    st = dest.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_uid == os.geteuid()
         and stat.S_IMODE(st.st_mode) == 0o644 and 0 < st.st_size <= MAX_BYTES)
    raw = dest.read_bytes()
    need(len(raw) == st.st_size)
    protected_dir(backup_root)
    backup = Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%d-%H%M%S") + "-10d-ci-", dir=backup_root))
    saved = backup / dest.name
    write_verified(saved, raw)
    digest = hashlib.sha256(raw).hexdigest()
    need(hashlib.sha256(saved.read_bytes()).hexdigest() == digest and dest.read_bytes() == raw)
    write_verified(backup / "SHA256SUMS", (digest + "  " + dest.name + chr(10)).encode("ascii"))
    sync_dir(backup)
    sync_dir(backup_root)
    return backup


def publish(data, dest, backup_root, now):
    raw = encode(data, now)
    protected_dir(dest.parent)
    backup = backup_existing(dest, backup_root)
    fd, name = tempfile.mkstemp(prefix=".github-ci-status-", dir=dest.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            os.fchmod(stream.fileno(), 0o644)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        need(tmp.read_bytes() == raw)
        os.replace(tmp, dest)
        sync_dir(dest.parent)
        need(dest.read_bytes() == raw)
    finally:
        tmp.unlink(missing_ok=True)
    return backup


def collect(get=fetch, clock=time.time):
    verify_registry()
    try:
        pages = {key: get(key) for key in REPOSITORIES}
        pr_page = get("KUZAI-AGENTS", agents_pr=True)
        now = int(clock())
        data = project(pages, now)
        pr_data = project({**pages, "KUZAI-AGENTS": pr_page}, now)
        pr_rows = {r["key"]: r for r in pr_data["observations"]}
        selected = {"AGENTS_CPU_PR", "AGENTS_PROVENANCE_PR"}
        data["observations"] = [
            pr_rows[r["key"]] if r["key"] in selected else r
            for r in data["observations"]
        ]
        return data
    except (OSError, ValueError, http.client.HTTPException, RecursionError, OverflowError):
        # No previous observation is copied or time-refreshed.
        return unavailable(int(clock()))


def main():
    need(len(sys.argv) == 1 and os.geteuid() == 0 and os.getegid() == 0 and socket.gethostname().split(".")[0] == "fhc2")
    protected_dir(DEST.parent)
    protected_dir(BACKUPS)
    lock = DEST.parent / ".github-ci-status.lock"
    fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK, 0o600)
    try:
        st = os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and st.st_uid == 0 and stat.S_IMODE(st.st_mode) == 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        data = collect()
        backup = publish(data, DEST, BACKUPS, int(time.time()))
        print("##### SECTION RESULTS FOR ASSISTANT ######")
        print("STEP_ID=KUZAI-AGENTS-10D-CI-EXPORT-001")
        print("BACKUP_INTEGRITY=" + ("PASS" if backup else "NOT_REQUIRED"))
        if backup:
            print("BACKUP_PATH=" + str(backup))
        print("OBSERVATIONS=" + str(len(data["observations"])))
        print("UNKNOWN=" + str(sum(r["classification"] == "UNKNOWN" for r in data["observations"])))
        print("CI_STATUS_EXPORT=" + ("PASS" if data["collection_status"] == "OK" else "FAIL"))
        return 0 if data["collection_status"] == "OK" else 1
    finally:
        os.close(fd)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RecursionError, OverflowError):
        # Never log HTTP bodies, API errors, ambient state or request credentials.
        print("##### SECTION RESULTS FOR ASSISTANT ######")
        print("CI_STATUS_EXPORT=FAIL")
        sys.exit(1)
