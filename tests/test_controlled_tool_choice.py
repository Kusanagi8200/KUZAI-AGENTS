import json
import unittest
from unittest.mock import patch, MagicMock
from core.agent_stream import stream_request
from core.agent_engine import TRAIN_STATUS_TOOLS


class ControlledToolChoiceTests(unittest.TestCase):
    def payload(self, **kwargs):
        with patch("core.agent_stream.urllib.request.build_opener") as opener:
            with patch("core.agent_stream.read_stream", return_value={}):
                response = MagicMock()
                response.headers.get_content_type.return_value = "text/event-stream"
                opener.return_value.open.return_value.__enter__.return_value = response
                stream_request([{"role":"user","content":"test"}], **kwargs)
                req = opener.return_value.open.call_args.args[0]
                return json.loads(req.data)

    def test_default_unchanged(self):
        self.assertNotIn("tool_choice", self.payload())

    def test_named_tool(self):
        name = TRAIN_STATUS_TOOLS[0]
        choice = {"type":"function","function":{"name":name}}
        data = self.payload(tool_names=TRAIN_STATUS_TOOLS, tool_choice=choice)
        self.assertEqual(data["tool_choice"], choice)
        self.assertEqual(len(data["tools"]), 1)
        self.assertEqual(data["tools"][0]["function"]["name"], name)

    def test_second_turn_no_tool(self):
        data = self.payload(tool_names=TRAIN_STATUS_TOOLS, tool_choice="none")
        self.assertEqual(data["tool_choice"], "none")
        self.assertTrue(data["stream"])
