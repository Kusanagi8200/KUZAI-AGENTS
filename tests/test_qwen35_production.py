"""CPU-only checks of the production profile and allowlist."""
import importlib.util
import unittest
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
