"""CPU-only checks of the production profile and allowlist."""
import importlib.util
import unittest
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, REPO / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

class Qwen35ProductionTests(unittest.TestCase):
    def test_profile_only_changes_context(self):
        install = load("install_qwen35_profile", "tools/install_qwen35_profile.py")
        trial = install.installed_args("/opt/llama-server", 65536)
        prod = install.installed_args("/opt/llama-server", 32768)
        self.assertEqual(len(trial), len(prod))
        self.assertEqual([i for i,(a,b) in enumerate(zip(trial, prod)) if a != b],
                         [trial.index("--ctx-size")+1])
        self.assertEqual(prod[prod.index("--host")+1], "127.0.0.1")
        self.assertEqual(prod[prod.index("--cache-type-k")+1], "q8_0")
        self.assertEqual(prod[prod.index("--cache-type-v")+1], "q8_0")
    def test_preserve_existing_dropins(self):
        install = load("install_qwen35_dropins", "tools/install_qwen35_profile.py")
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            metrics = directory / "90-kuzai-monitor-metrics.conf"
            override = directory / "override.conf"
            backup = directory / "override.conf.bak"
            target = directory / "zz-kuzai-agents-qwen35.conf"
            for p in (metrics, override, backup):
                p.write_text(p.name)
            loaded = f"{metrics} {override}"
            snapshot = install.snapshot_dropins(directory, target, loaded)
            self.assertEqual(set(snapshot), {metrics, override, backup})
            self.assertTrue(install.same_dropins(snapshot))
            override.write_text("changed")
            self.assertFalse(install.same_dropins(snapshot))
            target.write_text("existing")
            with self.assertRaisesRegex(RuntimeError, "TARGET_DROPIN_EXISTS"):
                install.snapshot_dropins(directory, target, loaded)

    def test_reject_external_dropin_or_wrong_priority(self):
        install = load("install_qwen35_priority", "tools/install_qwen35_profile.py")
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            target = directory / "zz-kuzai-agents-qwen35.conf"
            with self.assertRaisesRegex(RuntimeError, "DROPIN_PATHS_REVIEW"):
                install.snapshot_dropins(directory, target, "/other/override.conf")
            later = directory / "zzz.conf"
            later.write_text("existing")
            with self.assertRaisesRegex(RuntimeError, "DROPIN_PRIORITY_REVIEW"):
                install.snapshot_dropins(directory, target, str(later))

    def test_trial_argument_order(self):
        install = load("install_qwen35_trial", "tools/install_qwen35_profile.py")
        args = install.installed_args("/opt/llama-server", 65536)
        reordered = [args[0], *args[3:5], *args[1:3], *args[5:]]
        self.assertTrue(install.trial_matches(reordered))
        self.assertFalse(install.trial_matches(args + ["--unknown", "1"]))
        self.assertFalse(install.trial_matches(args + ["--ctx-size", "65536"]))

    def test_native_capacity_distinguishes_limit_and_early_stop(self):
        audit = load("qwen35_native_capacity", "tools/public-audits/qwen35_native_capacity.py")
        fixture = {"tokens_evaluated": 23000, "tokens_predicted": 8192,
                   "stop_type": "limit", "truncated": False}
        self.assertEqual(audit.assess(fixture, 23000)["CAPACITY_PASS"], 1)
        self.assertEqual(audit.assess(dict(fixture, tokens_predicted=7978, stop_type="eos"), 23000)["CAPACITY_PASS"], 0)
        self.assertEqual(audit.assess(dict(fixture, truncated=True), 23000)["CAPACITY_PASS"], 0)
        self.assertEqual(audit.assess(dict(fixture, tokens_evaluated=20000), 23000)["CAPACITY_PASS"], 0)
        self.assertEqual(audit.assess(dict(fixture, tokens_evaluated=22999), 23000)["CAPACITY_PASS"], 1)

    def test_capacity_contract(self):
        audit = load("qwen35_production", "tools/public-audits/qwen35_production.py")
        publisher = load("gogit_public_profile", "tools/gogit_public.py")
        self.assertEqual(audit.CONTEXT, 32768)
        self.assertEqual(audit.OUTPUT, 8192)
        self.assertLess(audit.TARGET + audit.OUTPUT + 256, audit.CONTEXT)
        self.assertEqual(audit.MODEL, "qwen3.5-9b-q4km")
        self.assertEqual(publisher.AUDITS["tools/public-audits/qwen35_production.py"]["OUTPUT_REQUESTED"], 8192)

if __name__ == "__main__":
    unittest.main()
