import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import agent_engine as engine
from core.agent_telemetry import Telemetry
from tools.export_v87_result import build_snapshot, publish
from test_v87_result import fixture


@unittest.skipUnless(os.geteuid() == 0, "Root ownership tests")
class V87EngineTests(unittest.TestCase):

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
            f"{digest}  synthetic-result.json\n"
        )

        self.snapshot = build_snapshot(source)
        self.path = self.root / "v87-result.json"

        publish(self.snapshot, self.path)

        self.patcher = patch.object(
            engine, "V87_SNAPSHOT", self.path
        )
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def test_profile(self):
        self.assertEqual(
            engine.PROFILE_AGENTS[engine.V87_TOOLS],
            frozenset(("KUZ-MINI",)),
        )

    def test_schema(self):
        schema = engine.tool_schema(engine.V87_TOOLS[0])
        parameters = schema["function"]["parameters"]

        self.assertEqual(parameters["properties"], {})
        self.assertEqual(parameters["required"], [])
        self.assertIs(parameters["additionalProperties"], False)

    def test_dispatch(self):
        result = engine.dispatch(
            engine.V87_TOOLS[0], "{}", engine.V87_TOOLS
        )
        self.assertEqual(json.loads(result), self.snapshot)

    def test_arguments_rejected(self):
        for raw in (
            '{"path":"/tmp/test"}',
            '{"x":1}',
            '[]',
            'null',
            'true',
            '{"x":1,"x":2}',
        ):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    engine.dispatch(
                        engine.V87_TOOLS[0], raw, engine.V87_TOOLS
                    )

    def test_other_profiles_rejected(self):
        for profile in engine.PROFILE_AGENTS:
            if profile != engine.V87_TOOLS:
                with self.subTest(profile=profile):
                    with self.assertRaises(ValueError):
                        engine.dispatch(
                            engine.V87_TOOLS[0], "{}", profile
                        )

    def test_mixed_profile_rejected(self):
        with self.assertRaises(ValueError):
            engine.checked_profile(
                engine.V87_TOOLS + engine.MINI_TOOLS
            )

    def test_other_agent_identities_rejected(self):
        with Telemetry(self.root / "telemetry.sqlite3") as telemetry:
            instance = engine.AgentEngine(
                telemetry,
                transport=lambda _: self.fail("Unexpected transport"),
                allowed_tools=engine.V87_TOOLS,
            )

            for identity in ("KUZ-AUDIT", "KUZ-CI"):
                with self.assertRaises(ValueError):
                    instance.run(identity, "Test", "Test")

            self.assertEqual(
                telemetry.db.execute(
                    "SELECT count(*) FROM tasks"
                ).fetchone()[0],
                0,
            )

    def test_missing_snapshot(self):
        self.path.unlink()

        with self.assertRaises(OSError):
            engine.dispatch(
                engine.V87_TOOLS[0], "{}", engine.V87_TOOLS
            )

    def test_corrupted_snapshot(self):
        self.path.write_bytes(b"{}")

        with self.assertRaises(ValueError):
            engine.dispatch(
                engine.V87_TOOLS[0], "{}", engine.V87_TOOLS
            )

    def test_engine_and_telemetry(self):
        calls = []

        def transport(messages):
            calls.append(len(messages))

            if len(calls) == 1:
                return {
                    "choices": [{
                        "finish_reason": "tool_calls",
                        "message": {
                            "role": "assistant",
                            "content": "",
                            "tool_calls": [{
                                "id": "v87-test-call",
                                "type": "function",
                                "function": {
                                    "name": engine.V87_TOOLS[0],
                                    "arguments": "{}",
                                },
                            }],
                        },
                    }],
                }

            self.assertEqual(len(calls), 2)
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
                        "content": "808",
                    },
                }],
            }

        with Telemetry(self.root / "telemetry.sqlite3") as telemetry:
            instance = engine.AgentEngine(
                telemetry,
                transport=transport,
                allowed_tools=engine.V87_TOOLS,
            )

            answer = instance.run(
                "KUZ-MINI",
                "Read synthetic V87 result.",
                "Return optimization GPU delta.",
            )

            self.assertEqual(answer, "808")

            self.assertEqual(
                telemetry.db.execute(
                    "SELECT agent_id,status FROM tasks"
                ).fetchall(),
                [("KUZ-MINI", "success")],
            )

            self.assertEqual(
                telemetry.db.execute(
                    "SELECT status FROM requests"
                ).fetchall(),
                [("ok",), ("ok",)],
            )

            self.assertEqual(
                telemetry.db.execute(
                    "SELECT tool_name,status FROM tool_events"
                ).fetchall(),
                [(engine.V87_TOOLS[0], "accepted")],
            )

        self.assertEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
