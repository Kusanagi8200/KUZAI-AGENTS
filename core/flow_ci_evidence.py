"""Exact commit CI evidence, not publication authorization."""
import re
from core.agent_engine import validate_ci_status_snapshot

def exact_ci(snapshot, now, expected):
    """Require a validated fresh snapshot and every explicitly required run."""
    try:
        if type(expected) is not dict or not expected:
            return False
        if any(type(k) is not str or type(v) is not str or
               re.fullmatch(r"[0-9a-f]{40}", v) is None for k,v in expected.items()):
            return False
        validate_ci_status_snapshot(snapshot, now)
        if snapshot["collection_status"] != "OK":
            return False
        rows = {r["key"]: r for r in snapshot["observations"]}
        return all(k in rows and rows[k]["head_sha"] == sha and
                   rows[k]["status"] == "completed" and
                   rows[k]["conclusion"] == "success" and
                   rows[k]["run_id"] is not None
                   for k,sha in expected.items())
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        return False
