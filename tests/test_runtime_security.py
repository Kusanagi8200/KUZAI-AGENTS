import importlib.util
import unittest
from pathlib import Path

REPO=Path(__file__).resolve().parents[1]
def load(path,name):
    spec=importlib.util.spec_from_file_location(name,REPO/path)
    obj=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj

class RuntimeSecurityTests(unittest.TestCase):
    def test_control_allowlist(self):
        daemon=load("tools/agent_runtime_daemon.py","runtime_daemon_test")
        for command in ("health","selftest","network-probe"):
            self.assertTrue(daemon.authorize(0,command))
            self.assertFalse(daemon.authorize(1001,command))
        for command in ("shell","exec","selftest extra","", "health\nselftest"):
            self.assertFalse(daemon.authorize(0,command))

    def test_unit_restrictions(self):
        unit=(REPO/"config/kuzai-agents.service").read_text().splitlines()
        for option in ("User=kuzai-agents","Group=kuzai-agents","NoNewPrivileges=yes",
                       "ProtectHome=yes","ProtectSystem=strict","PrivateDevices=yes",
                       "CapabilityBoundingSet=","IPAddressDeny=any","IPAddressAllow=127.0.0.1/32",
                       "MemoryMax=512M","TasksMax=32","CPUQuota=100%","StateDirectoryMode=0700",
                       "RuntimeDirectoryMode=0700","UMask=0077"):
            self.assertIn(option,unit)
        self.assertNotIn("Wants=llama-server-a.service",unit)

    def test_deploy_allowlist(self):
        installer=load("tools/install_agent_runtime.py","runtime_installer_test")
        self.assertEqual(set(installer.CODE_FILES),{"core/agent_engine.py","core/agent_telemetry.py",
            "core/agent_stream.py","tools/agent_runtime_daemon.py"})
        self.assertEqual(str(installer.CODE),"/opt/kuzai-agents")
        self.assertEqual(str(installer.STATE),"/var/lib/kuzai-agents")

if __name__=="__main__":
    unittest.main()
