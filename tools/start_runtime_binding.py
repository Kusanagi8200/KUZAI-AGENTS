"""START runtime binding; not installed as a production entrypoint."""
import importlib.util
import os
import socket
import time
from pathlib import Path
from tools.start_privileged_gate import check, exact_head, git, MINI

ROOT = Path(__file__).resolve().parents[1]

def runtime_qualify(commit):
    if os.geteuid() != 0 or socket.gethostname().split(".")[0] != "fhc2":
        return False
    agents = git(ROOT, "rev-parse", "HEAD").strip().decode("ascii")
    if not exact_head(ROOT, agents) or not exact_head(MINI, commit):
        return False
    spec = importlib.util.spec_from_file_location(
        "start_runtime_audit", ROOT / "tools/public-audits/step12_start_runtime.py")
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    return (audit.qualify() is True and exact_head(ROOT, agents)
            and exact_head(MINI, commit))

def evaluate_request(step, digest, commit):
    return check(step, digest, commit, time.time, runtime_qualify)
