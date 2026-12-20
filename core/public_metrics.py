"""KUZAI-AGENTS public metrics validation."""

import re

MARKER = "##### SECTION RESULTS FOR ASSISTANT ######"
STEP_RE = re.compile(r"KUZAI-AGENTS-[A-Z0-9-]{1,100}")
METRIC_RE = re.compile(r"([A-Z][A-Z0-9_]{0,63})=([0-9]{1,9})")


def validate_step(step):
    if not STEP_RE.fullmatch(step):
        raise ValueError("Invalid STEP_ID")
    return step


def numeric_metrics(raw, allowed):
    if raw.count(MARKER) != 1:
        raise ValueError("Invalid results marker")
    metrics = {}
    for line in raw.split(MARKER, 1)[1].strip().splitlines():
        match = METRIC_RE.fullmatch(line.strip())
        if not match:
            raise ValueError("Invalid metric format")
        key, value = match.groups()
        if key not in allowed or key in metrics:
            raise ValueError("Unknown or duplicate metric")
        number = int(value)
        if number > allowed[key]:
            raise ValueError("Metric exceeds limit")
        metrics[key] = number
    if not metrics or set(metrics) != set(allowed):
        raise ValueError("Incomplete metric contract")
    return dict(sorted(metrics.items()))
