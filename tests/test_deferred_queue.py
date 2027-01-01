"""CPU-only qualification. Extensa is never contacted."""

import os
import signal
import tempfile
import unittest

from pathlib import Path
from core.deferred_queue import DeferredQueue, ROUTES

BATCH = "a" * 32


def receipt(job_id, passed=1):
    return {
        "accepted": 1,
        "answer_pass": passed,
        "requests": 2,
        "tools": 1,
        "batch_id": job_id,
    }


class DeferredQueueTest(unittest.TestCase):

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)

        self.path = Path(temp.name) / "deferred.sqlite3"

    def test_three_agent_batch(self):
        with DeferredQueue(self.path) as q:
            jobs = q.enqueue(BATCH)
            self.assertEqual(len(jobs), 3)
            self.assertEqual(
                [job["agent"] for job in jobs], list(ROUTES)
            )

    def test_idempotent_enqueue(self):
        with DeferredQueue(self.path) as q:
            first = q.enqueue(BATCH)
            second = q.enqueue(BATCH)
            self.assertEqual(first, second)

    def test_engine_unavailable(self):
        with DeferredQueue(self.path) as q:
            q.enqueue(BATCH)

            def forbidden(*args):
                self.fail("Engine called while unavailable")

            result = q.run_one(lambda: False, forbidden)

            self.assertEqual(result["status"], "DEFERRED")

            self.assertTrue(all(
                job["attempts"] == 0 and job["status"] == "QUEUED"
                for job in q.jobs(BATCH)
            ))

    def test_recovery_after_engine_available(self):
        called = []

        with DeferredQueue(self.path) as q:
            q.enqueue(BATCH)
            q.run_one(lambda: False, lambda *_: self.fail())

        with DeferredQueue(self.path) as q:

            def execute(route, job_id):
                called.append(route)
                return receipt(job_id)

            for _ in range(3):
                result = q.run_one(lambda: True, execute)
                self.assertEqual(result["status"], "SUCCEEDED")

            self.assertEqual(called, list(ROUTES.values()))

            self.assertTrue(all(
                job["attempts"] == 1 for job in q.jobs(BATCH)
            ))

            q.run_one(lambda: True, lambda *_: self.fail())

    def test_worker_lock(self):
        with DeferredQueue(self.path) as q:
            q.enqueue(BATCH)

            with q.worker_lock():
                result = q.run_one(
                    lambda: True, lambda *_: self.fail()
                )

            self.assertEqual(result["status"], "BUSY")

    def test_negative_receipt(self):
        with DeferredQueue(self.path) as q:
            q.enqueue(BATCH)

            result = q.run_one(
                lambda: True,
                lambda route, job_id: receipt(job_id, 0)
            )

            self.assertEqual(result["status"], "FAILED")

    def test_wrong_receipt_identity(self):
        with DeferredQueue(self.path) as q:
            q.enqueue(BATCH)

            result = q.run_one(
                lambda: True,
                lambda route, job_id: receipt("b" * 32)
            )

            self.assertEqual(result["status"], "REVIEW_REQUIRED")

    def test_uncertain_dispatch_and_reconciliation(self):
        with DeferredQueue(self.path) as q:
            q.enqueue(BATCH)

            def broken(*args):
                raise TimeoutError()

            result = q.run_one(lambda: True, broken)

            job_id = result["job_id"]

            self.assertEqual(result["status"], "REVIEW_REQUIRED")

            self.assertEqual(
                q.reconcile(job_id, receipt(job_id)),
                "SUCCEEDED"
            )

            self.assertEqual(q.jobs(BATCH)[0]["attempts"], 1)

    def test_sigkill_recovery_without_replay(self):
        with DeferredQueue(self.path) as q:
            first = q.enqueue(BATCH)[0]["job_id"]

        pid = os.fork()

        if pid == 0:
            with DeferredQueue(self.path) as q:

                def crash(*args):
                    os.kill(os.getpid(), signal.SIGKILL)

                q.run_one(lambda: True, crash)

            os._exit(1)

        _, status = os.waitpid(pid, 0)

        self.assertTrue(os.WIFSIGNALED(status))
        self.assertEqual(os.WTERMSIG(status), signal.SIGKILL)

        with DeferredQueue(self.path) as q:
            self.assertEqual(q.recover_interrupted(), 1)
            self.assertEqual(q.recover_interrupted(), 0)

            self.assertEqual(
                q.jobs(BATCH)[0]["status"], "REVIEW_REQUIRED"
            )

            executed = []

            def execute(route, job_id):
                executed.append(job_id)
                return receipt(job_id)

            q.run_one(lambda: True, execute)
            q.run_one(lambda: True, execute)

            self.assertNotIn(first, executed)
            self.assertEqual(len(executed), 2)

            self.assertEqual(
                q.reconcile(first, receipt(first)),
                "SUCCEEDED"
            )

    def test_bad_batch_id(self):
        with DeferredQueue(self.path) as q:
            with self.assertRaises(ValueError):
                q.enqueue("arbitrary-command")


if __name__ == "__main__":
    unittest.main()
