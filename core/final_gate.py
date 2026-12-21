"""Pure FINAL evidence gate; no publication or authorization side effects."""
from core.flow_contract import evaluate
from core.start_gate import REQUIRED

FINAL_REQUIRED = REQUIRED | frozenset(("final_preflight_pass", "github_receipt_verified",
    "youtube_receipt_verified", "linkedin_receipt_verified", "duplicates_absent",
    "receipts_match_release", "linkedin_header_verified"))

def final_preflight(observations, evidence):
    if type(evidence) is not dict or set(evidence) != FINAL_REQUIRED:
        return False
    if not all(type(value) is bool and value for value in evidence.values()):
        return False
    return evaluate("FINAL-DEV-FLOW", observations)

# Before publication, the destination receipts cannot yet be required.
# A trusted adapter must verify the START receipt, the exact final report,
# and whether publication can begin or resume without creating duplicates.
# This predicate grants no authorization by itself.
FINAL_PUBLICATION_REQUIRED = REQUIRED | frozenset((
    "start_receipt_verified", "final_report_verified",
    "publication_state_reconciled",
))

def final_publication_preflight(observations, evidence):
    """Check prerequisites before any FINAL publisher is invoked."""
    if type(evidence) is not dict or set(evidence) != FINAL_PUBLICATION_REQUIRED:
        return False
    if not all(type(value) is bool and value for value in evidence.values()):
        return False
    return evaluate("FINAL-DEV-FLOW", observations)
