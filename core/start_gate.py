"""Pure START preflight gate; never executes or authorizes a workflow."""
from core.flow_contract import evaluate

REQUIRED = frozenset(("source_fresh", "expected_commit", "ci_success",
                      "sqlite_batch_match", "monitor_batch_match",
                      "phase_authorized", "scientific_scope_denied"))

def start_preflight(observations, evidence):
    if type(evidence) is not dict or set(evidence) != REQUIRED:
        return False
    if not all(type(value) is bool and value for value in evidence.values()):
        return False
    return evaluate("START-DEV-FLOW", observations)
