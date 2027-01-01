import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import agent_engine as engine
from tools import agent_runtime_daemon as daemon
from tools.export_v87_result import build_snapshot, publish
from test_v87_result import fixture


@unittest.skipUnless(os.geteuid() == 0, "Root ownership tests")
class V87DaemonTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

        source = self.root / "source"
        source.mkdir(mode=0o700)

        raw = json.dumps(fixture()).encode()
        digest = hashlib.sha256(raw).hexdigest()

        (source / "synthetic-result.json").write_bytes(raw)
        (source / "synthetic-result.sha256").write_text(
            f"{digest}  synthetic-result.json" + chr(10)
        )

        self.snapshot = build_snapshot(source)
        self.path = self.root / "v87-result.json"

        publish(self.snapshot, self.path)

        for target, attribute, value in (
            (engine, "V87_SNAPSHOT", self.path),
            (daemon, "DB", self.root / "agents.sqlite3"),
        ):
            patcher = patch.object(target, attribute, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def fake_transport(self, answer="808", wrong_tool=False):
        calls = []

        def transport(messages, tool_names, tool_choice):
            self.assertEqual(tool_names, engine.V87_TOOLS)
            calls.append(tool_choice)

            if len(calls) == 1:
                self.assertEqual(
                    tool_choice,
                    {
                        "type": "function",
                        "function": {"name": engine.V87_TOOLS[0]},
                    },
                )

                name = (
                    "get_public_audit"
                    if wrong_tool else engine.V87_TOOLS[0]
                )

                return {
                    "choices": [{
                        "finish_reason": "tool_calls",
                        "message": {
                            "role": "assistant",
                            "content": "",
                            "tool_calls": [{
                                "id": "v87-daemon-test",
                                "type": "function",
                                "function": {
                                    "name": name,
                                    "arguments": "{}",
                                },
                            }],
                        },
                    }],
                }

            self.assertEqual(len(calls), 2)
            self.assertEqual(tool_choice, "none")
            self.assertEqual(messages[-1]["role"], "tool")
            self.assertEqual(
                json.loads(messages[-1]["content"]),
                self.snapshot,
            )

            return {
                "choices": [{
                    "finish_reason": "stop",
                    "message": {
                        "role": "assistant",
                        "content": answer,
                    },
                }],
            }

        return transport

    def test_root_only(self):
        self.assertTrue(
            daemon.authorize(0, "v87-result-audit")
        )

        for uid in (1, 1000, 1001, 65534):
            self.assertFalse(
                daemon.authorize(uid, "v87-result-audit")
            )

        for command in (
            "v87-result-audit extra",
            "v87-result-audit\nhealth",
            "v87-result-audit /tmp/test",
        ):
            self.assertFalse(daemon.authorize(0, command))

    def test_success(self):
        with patch.object(
            daemon, "stream_request", self.fake_transport()
        ):
            result = daemon.v87_result_audit()

        self.assertEqual(result["accepted"], 1)
        self.assertEqual(result["answer_pass"], 1)
        self.assertEqual(result["requests"], 2)
        self.assertEqual(result["tools"], 1)
        self.assertRegex(result["batch_id"], r"^[a-f0-9]{32}$")

    def test_wrong_answer(self):
        with patch.object(
            daemon, "stream_request",
            self.fake_transport(answer="809"),
        ):
            result = daemon.v87_result_audit()

        self.assertEqual(result["answer_pass"], 0)


    def test_markdown_wrapped_answer_rejected(self):
        with patch.object(
            daemon, "stream_request", self.fake_transport(answer="**808**")
        ):
            result = daemon.v87_result_audit()

        self.assertEqual(result["accepted"], 1)
        self.assertEqual(result["answer_pass"], 0)

    def test_missing_snapshot(self):
        self.path.unlink()

        with patch.object(daemon, "stream_request") as transport:
            result = daemon.v87_result_audit()

        transport.assert_not_called()
        self.assertEqual(result["accepted"], 0)
        self.assertEqual(result["answer_pass"], 0)
        self.assertEqual(result["requests"], 0)

    def test_wrong_tool(self):
        with patch.object(
            daemon, "stream_request",
            self.fake_transport(wrong_tool=True),
        ):
            result = daemon.v87_result_audit()

        self.assertEqual(result["answer_pass"], 0)
        self.assertEqual(result["requests"], 1)

    def test_transport_failure(self):
        with patch.object(
            daemon, "stream_request",
            side_effect=OSError("Synthetic transport failure"),
        ):
            result = daemon.v87_result_audit()

        self.assertEqual(result["answer_pass"], 0)
        self.assertEqual(result["requests"], 1)


if __name__ == "__main__":
    unittest.main()
