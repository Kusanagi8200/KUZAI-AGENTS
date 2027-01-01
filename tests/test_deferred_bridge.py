
import os
import signal
import tempfile
import unittest
from pathlib import Path

from core.deferred_bridge import (
    DeferredTransport, ReceiptJournal, dispatch, parse,
)
from core.deferred_queue import DeferredQueue


class DeferredBridgeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "receipts.sqlite3"
        self.job = "a" * 32
        self.calls = []
        self.handlers = {
            route: self.handler(route)
            for route in (
                "gogit-audit", "v87-result-audit", "ci-status-audit"
            )
        }

    def handler(self, route):
        def run(job):
            self.calls.append((route, job))
            return {
                "accepted": 1, "answer_pass": 1,
                "requests": 2, "tools": 1, "batch_id": job,
            }
        return run

    def exchange(self, command, timeout=60):
        return dispatch(command, self.path, self.handlers)

    def test_strict_commands(self):
        self.assertIsNotNone(parse("defer-ci:" + self.job))
        for bad in (
            "defer-other:" + self.job,
            "defer-ci:bad",
            "defer-ci:" + self.job + "\n",
        ):
            self.assertIsNone(parse(bad))

    def test_idempotent_transport(self):
        t = DeferredTransport(self.exchange)
        first = t.execute("gogit-audit", self.job)
        self.assertEqual(first, t.execute("gogit-audit", self.job))
        self.assertEqual(first, t.receipt(self.job))
        self.assertEqual(len(self.calls), 1)

    def test_route_mismatch(self):
        t = DeferredTransport(self.exchange)
        t.execute("gogit-audit", self.job)
        result = t.execute("ci-status-audit", self.job)
        self.assertEqual(result["deferred_state"], "ROUTE_MISMATCH")
        self.assertEqual(len(self.calls), 1)

    def test_interrupted_handler(self):
        def failure(job):
            raise RuntimeError("Injected failure")

        self.handlers["gogit-audit"] = failure
        t = DeferredTransport(self.exchange)
        result = t.execute("gogit-audit", self.job)
        self.assertEqual(result["deferred_state"], "REVIEW_REQUIRED")
        self.handlers["gogit-audit"] = self.handler("gogit-audit")
        self.assertEqual(t.execute("gogit-audit", self.job), result)
        self.assertEqual(self.calls, [])

    @unittest.skipUnless(hasattr(os, "fork"), "Linux required")
    def test_sigkill_receipt_recovery(self):
        pid = os.fork()
        if pid == 0:
            try:
                def killed(job):
                    os.kill(os.getpid(), signal.SIGKILL)

                ReceiptJournal(self.path).execute_once(
                    "gogit-audit", self.job, killed
                )
            finally:
                os._exit(99)

        _, status = os.waitpid(pid, 0)
        self.assertTrue(os.WIFSIGNALED(status))
        self.assertEqual(os.WTERMSIG(status), signal.SIGKILL)

        t = DeferredTransport(self.exchange)
        self.assertEqual(
            t.receipt(self.job)["deferred_state"],
            "REVIEW_REQUIRED",
        )
        self.assertEqual(
            t.execute("gogit-audit", self.job)["deferred_state"],
            "REVIEW_REQUIRED",
        )
        self.assertEqual(self.calls, [])

    def test_wrong_receipt_identity(self):
        self.handlers["gogit-audit"] = lambda job: {
            "accepted": 1, "answer_pass": 1,
            "requests": 2, "tools": 1, "batch_id": "b" * 32,
        }
        t = DeferredTransport(self.exchange)
        self.assertEqual(
            t.execute("gogit-audit", self.job)["deferred_state"],
            "REVIEW_REQUIRED",
        )

    def test_negative_receipt(self):
        self.handlers["ci-status-audit"] = lambda job: {
            "accepted": 0, "answer_pass": 0,
            "requests": 0, "tools": 0,
        }
        t = DeferredTransport(self.exchange)
        result = t.execute("ci-status-audit", self.job)
        self.assertEqual(result["accepted"], 0)
        self.assertEqual(result["batch_id"], self.job)
        self.assertEqual(result, t.receipt(self.job))

    def test_three_agent_queue_transport(self):
        queue = DeferredQueue(
            Path(self.tmp.name) / "queue.sqlite3"
        )
        queue.enqueue("b" * 32)

        transport = DeferredTransport(self.exchange)

        for _ in range(3):
            queue.run_one(lambda: True, transport.execute)

        self.assertEqual(len(self.calls), 3)
        self.assertEqual(
            {route for route, _ in self.calls},
            set(self.handlers),
        )

        for _, job in self.calls:
            self.assertEqual(transport.receipt(job)["answer_pass"], 1)
