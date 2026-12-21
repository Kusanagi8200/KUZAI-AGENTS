"""Root FINAL pre-publication gate. Never publish or authorize on its own."""
import os
import subprocess
import time
from pathlib import Path
from core.start_authorization import authorized
from core.final_gate import final_publication_preflight
from tools.start_privileged_gate import read_authorization, exact_head, MINI
from tools.start_runtime_binding import collect_qualified, ROOT
from tools.final_provenance import collect

AUTH = Path("/etc/kuzai-agents/final-authorization.json")
PYTHON = Path("/root/Mini-Kuzai/.venv/bin/python")
COMMAND = "FINAL-DEV-FLOW"

def no_final_receipt(step):
    path = MINI / "automation/dev-flow/receipts" / (step + "-final.json")
    return not path.exists() and not path.is_symlink()

def publisher_preflight(step, provenance):
    # The existing reviewed publisher validates the specialized report and
    # queries the canonical GitHub discussion/comments. Never pass --publish.
    relative = provenance["report_path"]
    result = subprocess.run(
        [str(PYTHON), "-B", str(MINI / "tools/github_discussions_step.py"),
         "--step", step, "--action", "close", "--report", relative],
        cwd=MINI, timeout=120, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        return False
    values = {}
    for line in result.stdout.splitlines():
        key, sep, value = line.partition("=")
        if sep and key in {"TARGET","STEP","STEP_ID","MODE","DISCUSSION_URL",
                           "GOGIT_CLOSURE","PUBLICATION"}:
            if key in values:
                return False
            values[key] = value
    return (values.get("TARGET") == "Kusanagi8200/Mini-Kuzai"
            and values.get("STEP") == step
            and values.get("STEP_ID") == Path(relative).stem
            and values.get("MODE") == "DRY_RUN"
            and values.get("DISCUSSION_URL") == provenance["discussion_url"]
            and values.get("GOGIT_CLOSURE") in ("READY_TO_COMMENT","EXISTS_IDENTICAL")
            and values.get("PUBLICATION") == "DISABLED")

def check(step, digest, commit, clock=time.time):
    try:
        if os.geteuid() != 0:
            return False
        record = read_authorization(AUTH)
        if not authorized(record, step, digest, commit, int(clock()), command=COMMAND):
            return False
        if not no_final_receipt(step):
            return False
        provenance = collect(step, digest, commit)
        if provenance is None:
            return False
        evidence = collect_qualified(commit, COMMAND)
        if type(evidence) is not dict:
            return False
        if publisher_preflight(step, provenance) is not True:
            return False
        # Reject changes while collecting and reject replay after a receipt exists.
        if (read_authorization(AUTH) != record
                or not authorized(record, step, digest, commit, int(clock()), command=COMMAND)
                or collect(step, digest, commit) != provenance
                or not no_final_receipt(step)
                or not exact_head(ROOT, evidence["agents_sha"])):
            return False
        # These facts are derived from the checks above, not supplied by an agent.
        preconditions = dict(source_fresh=True, expected_commit=True, ci_success=True,
            sqlite_batch_match=True, monitor_batch_match=True, phase_authorized=True,
            scientific_scope_denied=True, start_receipt_verified=True,
            final_report_verified=True, publication_state_reconciled=True)
        return final_publication_preflight(evidence["observations"], preconditions)
    except Exception:
        return False
