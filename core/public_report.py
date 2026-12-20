"""KUZAI-AGENTS public report generator."""

import hashlib
import json
from datetime import datetime, timezone

from core.public_metrics import validate_step, numeric_metrics


def build_report(step, raw, allowed, producer):
    validate_step(step)
    metrics = numeric_metrics(raw, allowed)

    return {
        "schema_version": 1,
        "project": "KUZAI-AGENTS",
        "step_id": step,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "producer_sha256": hashlib.sha256(producer).hexdigest(),
        "metrics": metrics,
        "private_conversation_data_included": False,
    }


def serialize_report(report):
    return json.dumps(
        report,
        indent=2,
        sort_keys=True,
        ensure_ascii=True,
        allow_nan=False,
    ) + "\n"
