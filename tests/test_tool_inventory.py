import unittest
from core.agent_engine import (
    TOOL_NAMES, CI_ADD_TOOLS, AUDIT_TOOLS, MINI_TOOLS,
    AgentEngine, dispatch, tool_schema,
)

class ToolInventoryTest(unittest.TestCase):
    def test_profiles(self):
        self.assertEqual(TOOL_NAMES, ("add_numbers", "multiply_numbers"))
        self.assertEqual(CI_ADD_TOOLS, ("add_numbers",))
        self.assertEqual(AUDIT_TOOLS, ("get_public_audit",))
        self.assertEqual(MINI_TOOLS, ("get_mini_kuzai_v86",))
        for profile in (TOOL_NAMES, CI_ADD_TOOLS, AUDIT_TOOLS, MINI_TOOLS):
            for name in profile:
                self.assertFalse(tool_schema(name)["function"]["parameters"]["additionalProperties"])
        with self.assertRaises(ValueError):
            AgentEngine(None, allowed_tools=AUDIT_TOOLS + MINI_TOOLS)

    def test_cross_profile_denial(self):
        for profile in (TOOL_NAMES, CI_ADD_TOOLS, AUDIT_TOOLS, MINI_TOOLS):
            for name in set(TOOL_NAMES + AUDIT_TOOLS + MINI_TOOLS) - set(profile):
                with self.assertRaises(ValueError):
                    dispatch(name, "{}", profile)
            with self.assertRaises(ValueError):
                dispatch("shell", "{}", profile)

    def test_arguments(self):
        for raw in ('{"a":1,"a":2,"b":3}', '{"a":true,"b":2}', '{"a":1000001,"b":2}', '{"a":1,"b":2,"path":"/"}'):
            with self.assertRaises(ValueError):
                dispatch("add_numbers", raw, CI_ADD_TOOLS)
        for profile in (AUDIT_TOOLS, MINI_TOOLS):
            with self.assertRaises(ValueError):
                dispatch(profile[0], '{"path":"/"}', profile)
        self.assertEqual(dispatch("add_numbers", '{"a":1,"b":2}', CI_ADD_TOOLS), 3)
