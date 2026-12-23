import hashlib
import json
import unittest

from core.training_live import decode
from core.agent_engine import (
    TRAIN_LIVE_TOOLS, PROFILE_AGENTS, dispatch, tool_schema,
)


def envelope(payload):
    raw = json.dumps(
        payload, sort_keys=True, separators=(",",":")
    ).encode()

    return json.dumps({
        "payload": payload,
        "schema_version": 1,
        "sha256": hashlib.sha256(raw).hexdigest(),
    }, sort_keys=True, separators=(",",":")).encode()


class TrainingLiveTests(unittest.TestCase):
    def setUp(self):
        self.payload = {
            "schema_version": 1,
            "generated_unix": 1000,
            "training_authority": False,
            "observation": {
                "state": "HISTORICAL",
                "live": False,
                "run_id": "synthetic",
                "metrics": {"optimizer_steps": 136},
            },
            "rates": {"eta_seconds": 10},
        }

    def test_historical(self):
        result = decode(envelope(self.payload),1000)
        self.assertEqual(result["optimizer_steps"],136)
        self.assertIsNone(result["eta_seconds"])
        self.assertFalse(result["live"])

    def test_stale_and_future(self):
        for now in (999,1031):
            with self.assertRaises(ValueError):
                decode(envelope(self.payload),now)

    def test_integrity(self):
        raw = envelope(self.payload).replace(b"136",b"137")
        with self.assertRaises(ValueError):
            decode(raw,1000)

    def test_authority(self):
        self.payload["training_authority"] = True
        with self.assertRaises(ValueError):
            decode(envelope(self.payload),1000)

    def test_unverified_live(self):
        self.payload["observation"].update(
            state="RUNNING_OBSERVED",live=True
        )
        with self.assertRaises(ValueError):
            decode(envelope(self.payload),1000)

    def test_verified_synthetic_live(self):
        o = self.payload["observation"]
        o.update(
            state="RUNNING_OBSERVED",live=True,
            source_verified=True,process_verified=True
        )
        o["metrics"].update(
            temporal_verified=True,metrics_fresh=True
        )
        result = decode(envelope(self.payload),1000)
        self.assertTrue(result["live"])
        self.assertEqual(result["eta_seconds"],10)

    def test_isolated_profile(self):
        self.assertEqual(
            PROFILE_AGENTS[TRAIN_LIVE_TOOLS],
            frozenset(("KUZ-MINI",))
        )
        name = TRAIN_LIVE_TOOLS[0]
        self.assertEqual(tool_schema(name)["function"]["name"],name)

        with self.assertRaises(ValueError):
            dispatch(name,"{}")

        with self.assertRaises(ValueError):
            dispatch(name,'{"run":"other"}',TRAIN_LIVE_TOOLS)
