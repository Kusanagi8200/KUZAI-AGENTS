"""Protected authorization acquisition and exact request provenance."""
import hashlib
import json
import os
import stat
import subprocess
from pathlib import Path
from core.start_authorization import authorized

AUTH = Path("/etc/kuzai-agents/start-authorization.json")
MINI = Path("/root/GitHub-Mini-Kuzai/Mini-Kuzai")

def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate key")
        result[key] = value
    return result

def read_authorization(path=AUTH):
    # Reject symlinks and writable ancestors, including the authorization directory.
    for parent in path.parents:
        st = parent.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid != 0 or st.st_mode & 0o022:
            raise ValueError("Unsafe authorization directory")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as handle:
        st = os.fstat(handle.fileno())
        if (not stat.S_ISREG(st.st_mode) or st.st_uid != 0
                or stat.S_IMODE(st.st_mode) != 0o600 or st.st_nlink != 1
                or not 0 < st.st_size <= 4096):
            raise ValueError("Unsafe authorization file")
        raw = handle.read(4097)
        if len(raw) != st.st_size:
            raise ValueError("Authorization changed")
    return json.loads(raw, object_pairs_hook=unique)

def git(root, *args):
    return subprocess.check_output(["/usr/bin/git", "-C", str(root), *args], timeout=15)

def exact_head(root, commit):
    names = {MINI: "Mini-Kuzai", Path(__file__).resolve().parents[1]: "KUZAI-AGENTS"}
    name = names.get(root)
    if name is None:
        return False
    urls = {f"https://github.com/Kusanagi8200/{name}{suffix}".encode()
            for suffix in ("", ".git")}
    urls.add(f"git@github.com:Kusanagi8200/{name}.git".encode())
    if git(root, "remote", "get-url", "--all", "origin").strip() not in urls:
        return False
    return (git(root, "branch", "--show-current") == b"main\n"
            and not git(root, "status", "--porcelain")
            and git(root, "rev-parse", "HEAD").strip().decode("ascii") == commit
            and git(root, "ls-remote", "origin", "refs/heads/main").split()
                == [commit.encode("ascii"), b"refs/heads/main"])

def request_matches(step, digest, commit, root=MINI):
    rel = "automation/dev-flow/requests/" + step + "-start.json"
    receipt = root / "automation/dev-flow/receipts" / (step + "-start.json")
    if receipt.exists() or receipt.is_symlink():
        return False
    entry = git(root, "ls-tree", commit, "--", rel)
    if not entry.startswith(b"100644 blob ") and not entry.startswith(b"100755 blob "):
        return False
    raw = git(root, "show", commit + ":" + rel)
    if not 0 < len(raw) <= 4096 or hashlib.sha256(raw).hexdigest() != digest:
        return False
    data = json.loads(raw, object_pairs_hook=unique)
    return (type(data) is dict and type(data.get("schema_version")) is int
            and data == {"schema_version": 1, "command": "START-DEV-FLOW", "step": step}
            and exact_head(root, commit))

def check(step, digest, commit, clock, qualify):
    try:
        if os.geteuid() != 0:
            return False
        record = read_authorization()
        if not authorized(record, step, digest, commit, int(clock())):
            return False
        if not request_matches(step, digest, commit):
            return False
        if qualify(commit) is not True:
            return False
        return (read_authorization() == record
                and authorized(record, step, digest, commit, int(clock()))
                and request_matches(step, digest, commit))
    except Exception:
        return False
