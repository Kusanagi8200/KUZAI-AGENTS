"""Strict CI status projection. No network, runtime integration or credentials."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from core.agent_engine import (CI_STATUS_MAX_BYTES as MAX_BYTES, CI_STATUS_MAX_AGE as MAX_AGE,
    CI_STATUS_SPECS, CI_STATUSES as STATUS, CI_CONCLUSIONS as CONCLUSIONS,
    ci_integer as integer, ci_classification as classification,
    ci_empty_observation, validate_ci_status_snapshot as validate_snapshot)

ROOT = Path(__file__).resolve().parents[1]
REPOSITORIES = {"KUZAI-AGENTS": "Kusanagi8200/KUZAI-AGENTS",
                "Mini-Kuzai": "Kusanagi8200/Mini-Kuzai"}
SPECS = (
    ("AGENTS_CPU_MAIN", "KUZAI-AGENTS", 461501780, ".github/workflows/ci.yml", "push", "main"),
    ("AGENTS_CPU_PR", "KUZAI-AGENTS", 461501780, ".github/workflows/ci.yml", "pull_request", None),
    ("AGENTS_PROVENANCE_PR", "KUZAI-AGENTS", 461807972, ".github/workflows/scientific-provenance-cpu.yml", "pull_request", None),
    ("MINI_DOCS_PR", "Mini-Kuzai", 461771729, ".github/workflows/docs-cpu.yml", "pull_request", None),
    ("MINI_PUBLIC_CPU_PR", "Mini-Kuzai", 452207833, ".github/workflows/ci-public-cpu-matrix.yml", "pull_request", None),
)
TRANSPORT = {"method": "GET", "host": "api.github.com",
             "path_template": "/repos/{repository}/actions/runs", "per_page": 30,
             "pages": 1, "timeout_seconds": 10, "max_response_bytes": 1048576,
             "credentials": "none", "redirects": False}
FIELDS = ("key", "repository", "workflow_id", "workflow_path", "event", "head_branch")


def need(ok):
    if not ok:
        raise ValueError("CI status validation failed")


def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result)
        result[key] = value
    return result


def invalid_constant(_):
    raise ValueError("Invalid JSON constant")


def decode(raw, limit):
    need(type(raw) is bytes and 0 < len(raw) <= limit)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid_constant)


def verify_registry():
    data = decode((ROOT / "config/ci_status_registry.json").read_bytes(), MAX_BYTES)
    expected = {"schema_version": 1, "stage": "RUNTIME_PROFILE_IMPLEMENTED", "transport": TRANSPORT,
                "snapshot": {"max_age_seconds": MAX_AGE, "max_bytes": MAX_BYTES},
                "repositories": REPOSITORIES,
                "observations": [dict(zip(FIELDS, s)) for s in SPECS]}
    need(json.dumps(data, sort_keys=True) == json.dumps(expected, sort_keys=True))
    need(tuple((s[0], s[2], s[4]) for s in SPECS) == CI_STATUS_SPECS)


def stamp(value, now):
    need(type(value) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value))
    seconds = int(datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())
    need(0 <= seconds <= now)
    return seconds


def empty(spec):
    return ci_empty_observation(spec[0], spec[2], spec[4])


def candidate(run, spec, now):
    row = empty(spec)
    status, conclusion = run.get("status"), run.get("conclusion")
    need(type(status) is str and len(status) <= 64)
    need(conclusion is None or type(conclusion) is str and len(conclusion) <= 64)
    known_status = status if status in STATUS else None
    known_conclusion = conclusion if conclusion in CONCLUSIONS else None
    # An unexpected non-null conclusion must not turn a pending run into PENDING.
    category = classification(known_status, known_conclusion)
    if conclusion is not None and known_conclusion is None:
        known_status, category = None, "UNKNOWN"
    sha = run.get("head_sha")
    need(type(sha) is str and re.fullmatch(r"[0-9a-f]{40}", sha))
    created = stamp(run.get("created_at"), now)
    updated = stamp(run.get("updated_at"), now)
    need(created <= updated)
    row.update(run_id=integer(run.get("id")), run_attempt=integer(run.get("run_attempt")),
               head_sha=sha, created_at=created, updated_at=updated,
               status=known_status, conclusion=known_conclusion, classification=category)
    return row


def project(pages, now):
    integer(now, 0)
    need(type(pages) is dict and set(pages) == set(REPOSITORIES))
    rows = []
    for key, repository in REPOSITORIES.items():
        page = decode(pages[key], TRANSPORT["max_response_bytes"])
        need(type(page) is dict and type(page.get("workflow_runs")) is list)
        runs = page["workflow_runs"]
        need(len(runs) <= TRANSPORT["per_page"] and integer(page.get("total_count"), 0) >= len(runs))
        ids = set()
        for run in runs:
            need(type(run) is dict and type(run.get("repository")) is dict
                 and run["repository"].get("full_name") == repository)
            rid = integer(run.get("id"))
            need(rid not in ids)
            ids.add(rid)
            integer(run.get("workflow_id"))
            need(type(run.get("event")) is str and len(run["event"]) <= 64)
        for spec in (s for s in SPECS if s[1] == key):
            _, _, workflow, _, event, branch = spec
            selected = []
            for run in runs:
                if run["workflow_id"] != workflow or run["event"] != event:
                    continue
                if branch is not None and run.get("head_branch") != branch:
                    continue
                if branch is not None:
                    need(type(run.get("head_repository")) is dict
                         and run["head_repository"].get("full_name") == repository)
                selected.append(candidate(run, spec, now))
            rows.append(max(selected, key=lambda x: (x["created_at"], x["run_id"])) if selected else empty(spec))
    return {"schema_version": 1, "generated_at": now, "collection_status": "OK", "observations": rows}


def unavailable(now):
    integer(now, 0)
    return {"schema_version": 1, "generated_at": now, "collection_status": "ERROR",
            "observations": [empty(s) for s in SPECS]}


def encode(data, now):
    validate_snapshot(data, now)
    raw = (json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + chr(10)).encode("utf-8")
    need(len(raw) <= MAX_BYTES)
    return raw
