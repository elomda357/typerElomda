import os
from pathlib import Path
import unittest
from src.bridge import Electron


@unittest.skipUnless(
    os.getenv("TEST_ELECTRON"), "set TEST_ELECTRON to a standalone Electron binary"
)
class BridgeTests(unittest.TestCase):
    def test_private_session(self):
        path = Path(__file__).with_name("electron") / "smoke.js"
        with Electron(
            os.environ["TEST_ELECTRON"], timeout=12, args=(str(path),)
        ) as bridge:
            report = bridge.probe()
            self.assertEqual(report["canvasCount"], 1)
            self.assertEqual(report["scheme"], "file:")
            self.assertEqual(set(report["leads"].values()), {"not exposed on window"})
        self.assertIsNotNone(bridge.proc.poll())
        self.assertFalse(Path(bridge.work.name).exists())
