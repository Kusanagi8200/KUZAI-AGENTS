"""Root-side technical CI projection; not an agent tool or authorization."""
import re
from tools.ci_status_projection import decode, candidate, need, TRANSPORT

SPEC = ("MINI_DEV_FLOW_MAIN", "Mini-Kuzai", 462838831,
        ".github/workflows/dev-flow-contract-cpu.yml", "push", "main")
REPOSITORY = "Kusanagi8200/Mini-Kuzai"

def exact_mini_proof(raw, expected_sha, now):
    """Reject missing, ambiguous or non-successful exact main commit evidence."""
    try:
        need(type(expected_sha) is str and re.fullmatch(r"[0-9a-f]{40}", expected_sha))
        page = decode(raw, TRANSPORT["max_response_bytes"])
        need(type(page) is dict and type(page.get("workflow_runs")) is list)
        runs = page["workflow_runs"]
        need(len(runs) <= TRANSPORT["per_page"])
        need(type(page.get("total_count")) is int and page["total_count"] == len(runs))
        selected = []
        for run in runs:
            need(type(run) is dict)
            if run.get("workflow_id") != SPEC[2] or run.get("head_sha") != expected_sha:
                raise ValueError("Unexpected run in exact query")
            need(run.get("event") == "push" and run.get("head_branch") == "main")
            need(run.get("path") == SPEC[3])
            for key in ("repository", "head_repository"):
                need(type(run.get(key)) is dict and run[key].get("full_name") == REPOSITORY)
            selected.append(candidate(run, SPEC, now))
        need(len(selected) == 1)
        row = selected[0]
        need(row["status"] == "completed" and row["conclusion"] == "success")
        return row
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
        return None
