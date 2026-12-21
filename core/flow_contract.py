"""Pure acceptance contract for existing bounded DEV-FLOW observations.

No execution, authorization, network access or model calls.
"""
import re

ROUTES = ("gogit-audit", "science-audit", "ci-status-audit")
PHASES = ("START-DEV-FLOW", "FINAL-DEV-FLOW")

def evaluate(phase, observations):
    if phase not in PHASES:
        raise ValueError("Unknown phase")
    if type(observations) is not dict or set(observations) != set(ROUTES):
        return False
    batches = set()
    for route in ROUTES:
        row = observations[route]
        if type(row) is not dict:
            return False
        for key, expected in (("accepted", 1), ("answer_pass", 1), ("requests", 2), ("tools", 1)):
            if type(row.get(key)) is not int or row[key] != expected:
                return False
        batch = row.get("batch_id")
        if type(batch) is not str or re.fullmatch(r"[a-f0-9]{32}", batch) is None or batch in batches:
            return False
        batches.add(batch)
    return True
