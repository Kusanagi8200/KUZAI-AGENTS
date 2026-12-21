import contextlib
import importlib.util
import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch

class ScientificAuditExecutionTest(unittest.TestCase):
    def test_main(self):
        path=Path(__file__).resolve().parents[1]/"tools/public-audits/scientific_runtime.py"
        spec=importlib.util.spec_from_file_location("scientific_runtime_audit",path)
        m=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        data={"reports":{}}
        health=dict.fromkeys(("accepted","nonroot","no_new_privs","no_capabilities","root_hidden","code_readonly","credential_env_absent","state_private"),1)
        result={"accepted":1,"answer_pass":1,"requests":2,"tools":1,"batch_id":"test"}
        monitor={"generated_ms":1000,"tasks":[{"batch_id":"test","agent_id":"KUZ-MINI","tools":[{"tool_name":"get_mini_kuzai_scientific_history","status":"accepted"}]}]}
        out=io.StringIO()
        with patch.object(m,"pid",return_value=42), patch.object(m,"build",return_value=data), patch.object(m,"read_scientific_history",return_value=data), patch.object(m,"control",side_effect=[health,result]), patch.object(m.time,"time",return_value=1), patch.object(m.Path,"read_text",return_value=json.dumps(monitor)), contextlib.redirect_stdout(out):
            m.main()
        self.assertIn("QUALIFICATION_PASS=1",out.getvalue())
        self.assertIn("SNAPSHOT_PASS=1",out.getvalue())
