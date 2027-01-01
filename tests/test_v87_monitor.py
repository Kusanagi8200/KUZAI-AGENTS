import json
import tempfile
import unittest

from pathlib import Path

from core.agent_telemetry import Telemetry
from tools.monitor_export import snapshot
from test_monitor_semantics import php_decode, render


class V87MonitorTest(unittest.TestCase):

    def test_v87_metadata_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "agents.sqlite3"

            with Telemetry(db) as t:
                task = t.start_task("KUZ-MINI", "a" * 32)
                t.record_request(
                    "request-v87", task, 1, 100, 50, 2,
                    True, (3, 4, 7), (20.0, 12.0),
                    stream={"ttft_ms": 4, "first_visible_ms": 5}
                )
                t.record_tool(
                    "request-v87",
                    "get_mini_kuzai_v87_result",
                    110, 1, True
                )
                t.finish_task(task, True)

            data = snapshot(db)

            self.assertEqual(
                data["tasks"][0]["tools"][0]["tool_name"],
                "get_mini_kuzai_v87_result"
            )

            decoded = php_decode(
                json.dumps(data).encode(), data["generated_ms"]
            )

            self.assertTrue(decoded["available"])

            cards = dict(render(decoded))

            self.assertIn(
                "Historical synthetic GPU qualification",
                cards["KUZ-MINI / latest tools"]
            )
            self.assertIn(
                "not scientific training",
                cards["KUZ-MINI / latest tools"]
            )


if __name__ == "__main__":
    unittest.main()
