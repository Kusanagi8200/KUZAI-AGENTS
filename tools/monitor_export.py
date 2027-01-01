"""Bounded, metadata-only monitor snapshot. No control operations."""
import argparse
import json
import os
import sqlite3
import tempfile
import time
from pathlib import Path

AGENTS = ("KUZ-AUDIT", "KUZ-MINI", "KUZ-CI")
TOOLS = ("add_numbers", "multiply_numbers", "get_public_audit", "get_mini_kuzai_v86", "get_gogit_monitor", "get_mini_kuzai_scientific_history", "get_github_ci_status", "get_kuzai_train_status", "get_kuzai_train_live", "get_mini_kuzai_v87_result", "UNKNOWN")

def snapshot(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=5)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        tasks = []
        for agent in AGENTS:
            rows = db.execute("""SELECT task_id, batch_id, agent_id, created_ms, finished_ms, status
                FROM tasks WHERE agent_id=? ORDER BY created_ms DESC, task_id LIMIT 20""", (agent,))
            for row in rows:
                task = dict(row)
                task["requests"] = [dict(r) for r in db.execute("""SELECT turn, started_ms, elapsed_ms,
                    client_cpu_ms, status, prompt_tokens, completion_tokens, total_tokens,
                    effective_output_tokens_s, prompt_tokens_s, generation_tokens_s, ttft_ms,
                    first_visible_ms, transport FROM requests WHERE task_id=? ORDER BY turn LIMIT 32""",
                    (row["task_id"],))]
                task["tools"] = [dict(r) for r in db.execute("""SELECT r.turn, e.tool_name, e.elapsed_ms, e.status
                    FROM tool_events e JOIN requests r ON r.request_id=e.request_id
                    WHERE r.task_id=? ORDER BY e.started_ms LIMIT 64""", (row["task_id"],))]
                for tool in task["tools"]:
                    if tool["tool_name"] not in TOOLS:
                        tool["tool_name"] = "UNKNOWN"
                tasks.append(task)
        return {"schema_version": 1, "generated_ms": time.time_ns() // 1000000,
                "agents": list(AGENTS), "tasks": tasks, "history_limit_per_agent": 20}
    finally:
        db.close()

def publish(data, target):
    target = Path(target)
    parent = target.parent
    if parent.is_symlink() or not parent.is_dir():
        raise ValueError("Trusted output directory required")
    fd, tmp = tempfile.mkstemp(prefix=".snapshot-", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump(data, out, allow_nan=False, separators=(",", ":"))
            out.flush()
            os.fchmod(out.fileno(), 0o640)
            os.fsync(out.fileno())
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    publish(snapshot(args.db), args.output)

if __name__ == "__main__":
    main()
