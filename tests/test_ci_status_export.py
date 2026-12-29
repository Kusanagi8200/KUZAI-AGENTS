"""CPU-only collector security and projection tests; never contacts GitHub."""
import hashlib
import json
import signal
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from tools import ci_status_projection as p
from tools import export_ci_status as e

NOW = 1767225600
CREATED = "2025-12-31T23:59:00Z"
UPDATED = "2025-12-31T23:59:30Z"


def run(rid, key="KUZAI-AGENTS", workflow=461501780, event="push", branch="main",
        status="completed", conclusion="success", created=CREATED):
    repo = {"full_name": p.REPOSITORIES[key]}
    return {"id": rid, "workflow_id": workflow, "event": event, "head_branch": branch,
            "status": status, "conclusion": conclusion, "created_at": created, "updated_at": UPDATED,
            "run_attempt": 1, "head_sha": "a" * 40, "repository": repo, "head_repository": repo,
            "actor": {"login": "PRIVATE_ACTOR"}, "display_title": "UNTRUSTED_TEXT",
            "logs_url": "https://example.invalid/SECRET"}


def page(*runs):
    return json.dumps({"total_count": len(runs), "workflow_runs": list(runs)}).encode()


def pages(*runs):
    return {"KUZAI-AGENTS": page(*runs), "Mini-Kuzai": page(
        run(10, "Mini-Kuzai", 461771729, "pull_request", "some-branch", conclusion="failure"),
        run(11, "Mini-Kuzai", 452207833, "pull_request", status="unsupported", conclusion=None))}


class ProjectionTest(unittest.TestCase):
    def test_select_latest_scope_and_minimize(self):
        data = p.project(pages(
            run(1), run(2, status="queued", conclusion=None, created=UPDATED),
            run(3, branch="other"), run(4, event="workflow_dispatch"),
            run(5, event="pull_request"), run(6, workflow=987654)), NOW)
        rows = {x["key"]: x for x in data["observations"]}
        self.assertEqual((rows["AGENTS_CPU_MAIN"]["run_id"], rows["AGENTS_CPU_MAIN"]["classification"]), (2, "PENDING"))
        self.assertEqual(rows["AGENTS_CPU_PR"]["classification"], "PASS")
        self.assertEqual(rows["AGENTS_PROVENANCE_PR"]["classification"], "UNKNOWN")
        self.assertIsNone(rows["AGENTS_PROVENANCE_PR"]["run_id"])
        self.assertEqual(rows["MINI_DOCS_PR"]["classification"], "NON_PASS")
        self.assertEqual(rows["MINI_PUBLIC_CPU_PR"]["classification"], "UNKNOWN")
        raw = p.encode(data, NOW)
        for forbidden in (b"PRIVATE_ACTOR", b"UNTRUSTED_TEXT", b"SECRET", b"some-branch", b"logs_url"):
            self.assertNotIn(forbidden, raw)

    def test_order_and_attempt(self):
        a, b = run(1), run(2)
        b["run_attempt"] = 2
        data = p.project(pages(b, a), NOW)
        self.assertEqual(data["observations"][0]["run_id"], 2)
        self.assertEqual(data["observations"][0]["run_attempt"], 2)

    def test_invalid_identity_type_time_and_size(self):
        for changed in (
            {"repository": {"full_name": "other/repo"}},
            {"head_repository": {"full_name": "other/repo"}},
            {"id": True}, {"head_sha": "not-a-sha"}, {"run_attempt": 0},
            {"created_at": "2026-01-02T00:00:00Z"},
            {"updated_at": "2025-01-01T00:00:00Z"},
        ):
            with self.subTest(changed=changed):
                r = run(1)
                r.update(changed)
                with self.assertRaises(ValueError):
                    p.project(pages(r), NOW)
        with self.assertRaises(ValueError):
            p.project(pages(run(1), run(1)), NOW)
        with self.assertRaises(ValueError):
            p.project(pages(*(run(i + 1) for i in range(31))), NOW)
        for bad in (b'{"total_count":0,"total_count":1,"workflow_runs":[]}', b'{"a":NaN}', b"x" * 1048577):
            with self.assertRaises(ValueError):
                p.project({**pages(), "KUZAI-AGENTS": bad}, NOW)

    def test_status_and_snapshot_fail_closed(self):
        for status, conclusion, expected in (
            ("completed", "success", "PASS"),
            ("completed", "cancelled", "NON_PASS"),
            ("completed", None, "UNKNOWN"),
            ("in_progress", None, "PENDING"),
            ("queued", "unexpected", "UNKNOWN"),
            ("unexpected", "success", "UNKNOWN"),
            ("in_progress", "success", "UNKNOWN"),
        ):
            with self.subTest(status=status, conclusion=conclusion):
                data = p.project(pages(run(1, status=status, conclusion=conclusion)), NOW)
                self.assertEqual(data["observations"][0]["classification"], expected)
                p.encode(data, NOW)
        data = p.project(pages(run(1)), NOW)
        for now in (NOW - 1, NOW + 301):
            with self.assertRaises(ValueError):
                p.validate_snapshot(data, now)
        data["observations"][0]["classification"] = "UNKNOWN"
        with self.assertRaises(ValueError):
            p.validate_snapshot(data, NOW)

    def test_separate_main_and_pr_windows(self):
        get = MagicMock(side_effect=[
            page(*(run(i) for i in range(1, 31))),
            pages()["Mini-Kuzai"],
            page(run(40, event="pull_request"),
                 run(41, workflow=461807972, event="pull_request"))
        ])
        result = e.collect(get, lambda: NOW)
        rows = {r["key"]: r for r in result["observations"]}
        self.assertEqual(rows["AGENTS_CPU_MAIN"]["run_id"], 30)
        self.assertEqual(rows["AGENTS_CPU_PR"]["run_id"], 40)
        self.assertEqual(rows["AGENTS_PROVENANCE_PR"]["run_id"], 41)
        self.assertEqual(get.call_count, 3)

    def test_failure_does_not_refresh_previous_pass(self):
        for exc in (TimeoutError(), ValueError(), OSError(), RecursionError()):
            with self.subTest(exc=type(exc).__name__):
                get = MagicMock(side_effect=[page(run(1)), exc])
                data = e.collect(get, lambda: NOW)
                self.assertEqual(data["collection_status"], "ERROR")
                self.assertTrue(all(x["classification"] == "UNKNOWN" and x["run_id"] is None
                                    for x in data["observations"]))
                p.encode(data, NOW)


class TransportTest(unittest.TestCase):
    def response(self, status=200, raw=b"{}", headers=None):
        response = MagicMock()
        response.status = status
        values = {"Content-Type": "application/json; charset=utf-8", **(headers or {})}
        response.getheader.side_effect = lambda name, default=None: values.get(name, default)
        response.read.return_value = raw
        return response

    def test_fixed_get_without_credentials(self):
        response = self.response()
        with patch.object(e.ssl, "SSLContext") as tls, patch.object(e.http.client, "HTTPSConnection") as ctor:
            conn = ctor.return_value
            conn.getresponse.return_value = response
            self.assertEqual(e.fetch("KUZAI-AGENTS"), b"{}")
            tls.assert_called_once_with(e.ssl.PROTOCOL_TLS_CLIENT)
            tls.return_value.load_verify_locations.assert_called_once_with(cafile=e.CA_FILE)
            self.assertEqual(ctor.call_args.args, ("api.github.com",))
            self.assertEqual(ctor.call_args.kwargs["port"], 443)
            self.assertEqual(ctor.call_args.kwargs["timeout"], 10)
            conn.request.assert_called_once_with("GET", "/repos/Kusanagi8200/KUZAI-AGENTS/actions/runs?per_page=30&page=1&event=push&branch=main",
                                                 headers=e.HEADERS)
            self.assertFalse({"authorization", "cookie", "proxy-authorization"} &
                             {k.lower() for k in conn.request.call_args.kwargs["headers"]})
            response.read.assert_called_once_with(1048577)
            conn.close.assert_called_once()
            with self.assertRaises(ValueError):
                e.fetch("https://example.invalid")
            self.assertEqual(ctor.call_count, 1)

    def test_agents_pr_scope(self):
        with patch.object(e.ssl, "SSLContext"), patch.object(e.http.client, "HTTPSConnection") as ctor:
            conn = ctor.return_value
            conn.getresponse.return_value = self.response()
            self.assertEqual(e.fetch("KUZAI-AGENTS", agents_pr=True), b"{}")
            conn.request.assert_called_once_with(
                "GET",
                "/repos/Kusanagi8200/KUZAI-AGENTS/actions/runs?per_page=30&page=1&event=pull_request",
                headers=e.HEADERS)

    def test_mini_pr_scope(self):
        with patch.object(e.ssl, "SSLContext"), patch.object(e.http.client, "HTTPSConnection") as ctor:
            conn = ctor.return_value
            conn.getresponse.return_value = self.response()
            self.assertEqual(e.fetch("Mini-Kuzai"), b"{}")
            conn.request.assert_called_once_with(
                "GET",
                "/repos/Kusanagi8200/Mini-Kuzai/actions/runs?per_page=30&page=1&event=pull_request",
                headers=e.HEADERS)

    def test_redirect_rate_limit_and_body_limits(self):
        cases = [self.response(status=x) for x in (301, 302, 307, 401, 403, 429, 500)]
        cases += [self.response(headers={"Content-Length": "1048577"}),
                  self.response(headers={"Content-Type": "text/html"}),
                  self.response(headers={"Content-Encoding": "gzip"}),
                  self.response(headers={"Content-Length": "1"}),
                  self.response(raw=b"x" * 1048577)]
        for response in cases:
            with self.subTest(status=response.status), patch.object(e.ssl, "SSLContext"), patch.object(e.http.client, "HTTPSConnection") as ctor:
                conn = ctor.return_value
                conn.getresponse.return_value = response
                with self.assertRaises(ValueError):
                    e.fetch("Mini-Kuzai")
                self.assertEqual(conn.request.call_count, 1)
                conn.close.assert_called_once()

    def test_timeout_cleans_up(self):
        with patch.object(e.ssl, "SSLContext"), patch.object(e.http.client, "HTTPSConnection") as ctor:
            conn = ctor.return_value
            conn.getresponse.side_effect = TimeoutError()
            with self.assertRaises(TimeoutError):
                e.fetch("Mini-Kuzai")
            conn.close.assert_called_once()
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL), (0.0, 0.0))


class AtomicPublishTest(unittest.TestCase):
    def test_verified_backup_and_failed_replace(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dest = root / "snapshot.json"
            backups = root / "backups"
            backups.mkdir()
            first = p.project(pages(run(1)), NOW)
            second = p.unavailable(NOW)
            self.assertIsNone(e.publish(first, dest, backups, NOW))
            old = dest.read_bytes()
            self.assertEqual(dest.stat().st_mode & 0o777, 0o644)
            with patch.object(e.os, "replace", side_effect=OSError("test")):
                with self.assertRaises(OSError):
                    e.publish(second, dest, backups, NOW)
            self.assertEqual(dest.read_bytes(), old)
            self.assertFalse(list(root.glob(".github-ci-status-*")))
            with patch.object(e, "write_verified", side_effect=OSError("backup test")):
                with self.assertRaises(OSError):
                    e.publish(second, dest, backups, NOW)
            self.assertEqual(dest.read_bytes(), old)
            backup = e.publish(second, dest, backups, NOW)
            self.assertEqual((backup / dest.name).read_bytes(), old)
            self.assertEqual((backup / "SHA256SUMS").read_text(),
                             hashlib.sha256(old).hexdigest() + "  " + dest.name + chr(10))
            self.assertEqual(json.loads(dest.read_bytes())["collection_status"], "ERROR")

    def test_symlink_and_insecure_mode_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.write_bytes(b"untouched")
            dest = root / "snapshot.json"
            dest.symlink_to(target)
            with self.assertRaises(ValueError):
                e.publish(p.unavailable(NOW), dest, root, NOW)
            self.assertEqual(target.read_bytes(), b"untouched")
            dest.unlink()
            dest.write_bytes(b"old")
            dest.chmod(0o666)
            with self.assertRaises(ValueError):
                e.publish(p.unavailable(NOW), dest, root, NOW)
            self.assertEqual(dest.read_bytes(), b"old")


if __name__ == "__main__":
    unittest.main()
