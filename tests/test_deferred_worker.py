import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

from core.deferred_queue import DeferredQueue
from tools.deferred_worker import tick, worker_lock, live_ci_ready


class FakeTransport:
    def __init__(self):
        self.calls = []
        self.receipts = {}

    def execute(self, route, job_id):
        self.calls.append((route, job_id))
        receipt = {
            "accepted": 1, "answer_pass": 1,
            "requests": 2, "tools": 1, "batch_id": job_id
        }
        self.receipts[job_id] = receipt
        return receipt

    def receipt(self, job_id):
        return self.receipts.get(
            job_id, {"deferred_state": "MISSING"}
        )


class WorkerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.queue = DeferredQueue(self.directory / "queue.sqlite3")
        self.addCleanup(self.queue.db.close)
        self.transport = FakeTransport()
        self.batch = "a" * 32

    def step(self, ready=True, ci=True, pause=False):
        return tick(
            self.queue, self.transport,
            lambda: ready, lambda: ci, lambda: pause
        )["status"]

    def test_idle_without_probe(self):
        def forbidden():
            raise AssertionError("Unexpected readiness probe")

        result = tick(
            self.queue, self.transport,
            forbidden, forbidden, lambda: False
        )
        self.assertEqual(result["status"], "IDLE")

    def test_unavailable(self):
        self.queue.enqueue(self.batch)
        self.assertEqual(self.step(ready=False), "DEFERRED")
        self.assertEqual(self.transport.calls, [])
        self.assertTrue(all(
            j["attempts"] == 0 for j in self.queue.jobs(self.batch)
        ))

    def test_paused(self):
        self.queue.enqueue(self.batch)
        self.assertEqual(self.step(pause=True), "PAUSED")
        self.assertEqual(self.transport.calls, [])

    def test_one_job_per_tick(self):
        self.queue.enqueue(self.batch)

        for count in range(1, 4):
            self.assertEqual(self.step(), "SUCCEEDED")
            self.assertEqual(len(self.transport.calls), count)

        self.assertEqual(self.step(), "IDLE")

    def test_ci_gate(self):
        self.queue.enqueue(self.batch)
        self.step()
        self.step()

        self.assertEqual(self.step(ci=False), "CI_DEFERRED")
        self.assertEqual(len(self.transport.calls), 2)
        self.assertEqual(self.queue.jobs(self.batch)[2]["attempts"], 0)

    def test_recover_receipt(self):
        self.queue.enqueue(self.batch)
        job = self.queue.claim()

        self.transport.execute(job["route"], job["job_id"])

        self.assertEqual(self.step(), "SUCCEEDED")
        self.assertEqual(self.queue.jobs(self.batch)[0]["status"], "SUCCEEDED")
        self.assertEqual(len(self.transport.calls), 2)
        self.assertEqual(len({j for _, j in self.transport.calls}), 2)

    def test_unknown_receipt_blocks(self):
        self.queue.enqueue(self.batch)
        self.queue.claim()

        self.assertEqual(self.step(), "REVIEW_REQUIRED")
        self.assertEqual(self.transport.calls, [])

    def test_lock(self):
        with worker_lock(self.directory):
            self.assertEqual(self.step(), "BUSY")

    def test_expected_head(self):
        self.queue.enqueue(self.batch)
        self.assertIsNone(self.queue.claim("f" * 32))
        self.assertEqual(self.queue.jobs(self.batch)[0]["attempts"], 0)

    def test_ci_refresh_backoff(self):
        with patch(
            "core.agent_engine.read_github_ci_status",
            side_effect=ValueError
        ), patch(
            "tools.deferred_worker.subprocess.run",
            return_value=SimpleNamespace(returncode=1)
        ) as refresh:
            self.assertFalse(live_ci_ready(self.directory))
            self.assertFalse(live_ci_ready(self.directory))
            self.assertEqual(refresh.call_count, 1)
