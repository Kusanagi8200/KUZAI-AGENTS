"""Pure validation of a root-side START authorization; no publication."""
import re

FIELDS = frozenset(("schema_version", "command", "step", "request_sha256",
                    "source_commit", "issued_at", "expires_at",
                    "training", "blind_access"))

def authorized(record, step, digest, commit, now, *, command="START-DEV-FLOW"):
    if command not in ("START-DEV-FLOW", "FINAL-DEV-FLOW"):
        return False
    if type(record) is not dict or set(record) != FIELDS:
        return False
    if type(record["schema_version"]) is not int or record["schema_version"] != 1:
        return False
    for value, pattern in ((step, r"V(?:[7-9][0-9]|[1-9][0-9]{2})"),
                           (digest, r"[0-9a-f]{64}"), (commit, r"[0-9a-f]{40}")):
        if type(value) is not str or not re.fullmatch(pattern, value):
            return False
    if (record["command"] != command or record["step"] != step
            or record["request_sha256"] != digest or record["source_commit"] != commit
            or record["training"] is not False or record["blind_access"] is not False):
        return False
    issued, expires = record["issued_at"], record["expires_at"]
    return (all(type(v) is int for v in (issued, expires, now))
            and 0 <= issued <= now < expires and 0 < expires - issued <= 900)
