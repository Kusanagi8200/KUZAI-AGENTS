"""Root-side binding of fresh CI and local agent observations to a DEV-FLOW request."""
import importlib.util
import os
import socket
import subprocess
import time
from pathlib import Path
from tools.start_privileged_gate import check, exact_head, git, MINI

ROOT = Path(__file__).resolve().parents[1]

def refresh_ci():
    # The existing exporter verifies backups before replacing its snapshot.
    # It runs only within the trusted host boundary, after authorization.
    result = subprocess.run(
        ["/usr/bin/python3", "-I", "-B", str(ROOT / "tools/export_ci_status.py")],
        cwd=ROOT, timeout=100, capture_output=True, text=True, check=False)
    return (result.returncode == 0
            and result.stdout.splitlines().count("CI_STATUS_EXPORT=PASS") == 1)

def collect_qualified(commit, phase):
    if (phase not in ("START-DEV-FLOW", "FINAL-DEV-FLOW")
            or os.geteuid() != 0 or socket.gethostname().split(".")[0] != "fhc2"):
        return None
    agents = git(ROOT, "rev-parse", "HEAD").strip().decode("ascii")
    if not exact_head(ROOT, agents) or not exact_head(MINI, commit):
        return None
    if not refresh_ci():
        return None
    spec = importlib.util.spec_from_file_location(
        "step12_runtime_audit", ROOT / "tools/public-audits/step12_start_runtime.py")
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    evidence = audit.qualify(phase, return_evidence=True)
    if (type(evidence) is not dict or evidence.get("agents_sha") != agents
            or evidence.get("mini_sha") != commit
            or not exact_head(ROOT, agents) or not exact_head(MINI, commit)):
        return None
    return evidence

def runtime_qualify(commit):
    return collect_qualified(commit, "START-DEV-FLOW") is not None

def evaluate_request(step, digest, commit):
    return check(step, digest, commit, time.time, runtime_qualify)
