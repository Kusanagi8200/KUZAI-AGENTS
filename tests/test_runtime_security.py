import importlib.util
import unittest
import socket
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
        for command in ("health","selftest","network-probe","project-audit","mini-audit","orchestrate"):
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

    def test_canary_rebind(self):
        audit=load("tools/public-audits/agent_runtime_isolation.py","runtime_audit_test")
        with socket.socket() as reserve:
            reserve.bind(("127.0.0.2",0))
            port=reserve.getsockname()[1]
        for _ in range(3):
            m=audit.local_canary(lambda:True,port)
            self.assertEqual(m["CANARY_BIND_PASS"],1)
            self.assertEqual(m["LOOPBACK_CANARY_CONTROL_PASS"],1)
            self.assertEqual(m["CANARY_BIND_ERRNO"],0)
            self.assertEqual(m["NETWORK_RESTRICTION_PASS"],1)

    def test_canary_bind_conflict(self):
        audit=load("tools/public-audits/agent_runtime_isolation.py","runtime_audit_conflict")
        with socket.socket() as listener:
            listener.bind(("127.0.0.2",0))
            listener.listen(1)
            m=audit.local_canary(lambda:True,listener.getsockname()[1])
            self.assertEqual(m["CANARY_BIND_PASS"],0)
            self.assertGreater(m["CANARY_BIND_ERRNO"],0)
            self.assertEqual(m["NETWORK_RESTRICTION_PASS"],0)

    def test_deploy_allowlist(self):
        installer=load("tools/install_agent_runtime.py","runtime_installer_test")
        self.assertEqual(set(installer.CODE_FILES),{"core/agent_engine.py","core/agent_telemetry.py",
            "core/agent_stream.py","tools/agent_runtime_daemon.py"})
        self.assertEqual(str(installer.CODE),"/opt/kuzai-agents")
        self.assertEqual(str(installer.STATE),"/var/lib/kuzai-agents")

if __name__=="__main__":
    unittest.main()
