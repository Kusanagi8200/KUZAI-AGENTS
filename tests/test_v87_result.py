import copy
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from core.v87_result import decode, read_result, validate


def fixture():
    return {
        "step_id": "V87-C-004A-INTEGRATED-CUDA",
        "synthetic_data_only": True,
        "scientific_training_started": False,
        "dataset_accessed": False,
        "blind_access": False,
        "checkpoint_writes": 0,
        "gpu_free_before_workers_mib": 7705,
        "results": {
            "INFER": {
                "init_alloc_mib": 5,
                "peak_alloc_mib": 53,
                "peak_reserved_mib": 58,
                "sampled_gpu_delta_mib": 194,
                "synthetic_optimizer_steps": 0,
            },
            "TRAIN": {
                "init_alloc_mib": 5,
                "peak_alloc_mib": 638,
                "peak_reserved_mib": 664,
                "sampled_gpu_delta_mib": 808,
                "synthetic_optimizer_steps": 2,
            },
        },
    }


class ValidationTests(unittest.TestCase):

    def test_valid(self):
        data = fixture()
        self.assertEqual(validate(data), data)

    def test_unknown_root_field(self):
        data = fixture()
        data["unexpected"] = 1
        with self.assertRaises(ValueError):
            validate(data)

    def test_missing_field(self):
        data = fixture()
        del data["checkpoint_writes"]
        with self.assertRaises(ValueError):
            validate(data)

    def test_scope_rejected(self):
        for field in (
            "scientific_training_started",
            "dataset_accessed",
            "blind_access",
        ):
            with self.subTest(field=field):
                data = fixture()
                data[field] = True
                with self.assertRaises(ValueError):
                    validate(data)

    def test_non_synthetic_rejected(self):
        data = fixture()
        data["synthetic_data_only"] = False
        with self.assertRaises(ValueError):
            validate(data)

    def test_wrong_step(self):
        data = fixture()
        data["step_id"] = "UNEXPECTED"
        with self.assertRaises(ValueError):
            validate(data)

    def test_boolean_integer_rejected(self):
        data = fixture()
        data["checkpoint_writes"] = False
        with self.assertRaises(ValueError):
            validate(data)

    def test_checkpoint_write_rejected(self):
        data = fixture()
        data["checkpoint_writes"] = 1
        with self.assertRaises(ValueError):
            validate(data)

    def test_invalid_steps(self):
        data = fixture()
        data["results"]["TRAIN"]["synthetic_optimizer_steps"] = 3
        with self.assertRaises(ValueError):
            validate(data)

    def test_invalid_allocator_order(self):
        data = fixture()
        data["results"]["TRAIN"]["peak_alloc_mib"] = 700
        with self.assertRaises(ValueError):
            validate(data)

    def test_invalid_vram_budget(self):
        data = fixture()
        data["results"]["TRAIN"]["sampled_gpu_delta_mib"] = 8000
        with self.assertRaises(ValueError):
            validate(data)

    def test_invalid_numeric_types(self):
        for value in (True, -1, 1.5, "808", None):
            with self.subTest(value=value):
                data = fixture()
                data["results"]["TRAIN"]["sampled_gpu_delta_mib"] = value
                with self.assertRaises(ValueError):
                    validate(data)

    def test_duplicate_json_field(self):
        with self.assertRaises(ValueError):
            decode(b'{"x":1,"x":2}')

    def test_invalid_constant(self):
        with self.assertRaises(ValueError):
            decode(b'{"x":NaN}')

    def test_oversized_input(self):
        with self.assertRaises(ValueError):
            decode(b" " * 16385)


@unittest.skipUnless(os.geteuid() == 0, "Root ownership tests")
class FileTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

        self.source = self.root / "synthetic-result.json"
        self.checksum = self.root / "synthetic-result.sha256"

        self.raw = json.dumps(fixture()).encode()
        self.source.write_bytes(self.raw)
        self.source.chmod(0o644)

        self.digest = hashlib.sha256(self.raw).hexdigest()

        self.checksum.write_text(
            f"{self.digest}  synthetic-result.json\n"
        )
        self.checksum.chmod(0o644)

    def test_valid_file(self):
        data, digest = read_result(self.root)
        self.assertEqual(data, fixture())
        self.assertEqual(digest, self.digest)

    def test_corruption(self):
        self.source.write_bytes(self.raw + b" ")
        with self.assertRaises(ValueError):
            read_result(self.root)

    def test_bad_checksum_format(self):
        self.checksum.write_text("invalid")
        with self.assertRaises(ValueError):
            read_result(self.root)

    def test_writable_source(self):
        self.source.chmod(0o666)
        with self.assertRaises(ValueError):
            read_result(self.root)

    def test_source_symlink(self):
        target = self.root / "target.json"
        self.source.rename(target)
        self.source.symlink_to(target)
        with self.assertRaises((OSError, ValueError)):
            read_result(self.root)

    def test_checksum_symlink(self):
        target = self.root / "target.sha256"
        self.checksum.rename(target)
        self.checksum.symlink_to(target)
        with self.assertRaises((OSError, ValueError)):
            read_result(self.root)

    def test_directory_symlink(self):
        with tempfile.TemporaryDirectory() as outer:
            link = Path(outer) / "link"
            link.symlink_to(self.root, target_is_directory=True)
            with self.assertRaises(ValueError):
                read_result(link)


if __name__ == "__main__":
    unittest.main()
