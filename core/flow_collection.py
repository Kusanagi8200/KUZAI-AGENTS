"""Collect bounded route evidence; never authorize a DEV-FLOW transition."""
from core.flow_contract import evaluate
from core.flow_monitor import match

ORDER = ("ci-status-audit", "gogit-audit", "science-audit")

def collect(phase, control, database, monitor, clock, sleep, ci_source):
    started = clock()
    before = ci_source()
    if type(before) is not dict or before.get("collection_status") != "OK":
        return None
    observations = {}
    for route in ORDER:
        result = control(route, timeout=150)
        if type(result) is not dict:
            return None
        row = {k: result.get(k) for k in ("accepted","answer_pass","requests","tools","batch_id")}
        if any(type(row[k]) is not int or row[k] != v for k,v in (("accepted",1),("answer_pass",1),("requests",2),("tools",1))):
            return None
        observations[route] = row
        if route == ORDER[0] and ci_source() != before:
            return None
    if not evaluate(phase, observations):
        return None
    if not match(phase, observations, database(), clock(), started):
        return None
    for attempt in range(20):
        if match(phase, observations, monitor(), clock(), started):
            if ci_source() != before:
                return None
            return observations
        if attempt < 19:
            sleep(1)
    return None
