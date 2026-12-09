"""Bridge and engine-configuration tests (no model needed)."""
import unittest
from pathlib import Path

from app.services import ai_engine


class TestBridge(unittest.TestCase):
    def test_engine_modules_imported(self):
        self.assertTrue(hasattr(ai_engine.run_video, "find_occupied_bays"))
        self.assertTrue(hasattr(ai_engine, "OccupancyFilter"))
        self.assertTrue(hasattr(ai_engine, "RecentOccupancy"))
        self.assertTrue(hasattr(ai_engine, "AlignmentMonitor"))

    def test_default_backend_is_torch(self):
        self.assertEqual(ai_engine.DEFAULT_BACKEND, "torch")

    def test_clip4_config_matches_validated_settings(self):
        config = ai_engine.load_engine_config(
            ai_engine.CONFIGS_DIR / "lot-clip4.json")
        self.assertEqual(len(config["bays"]), 23)
        self.assertEqual(config["anchor_height"], 0.95)
        self.assertEqual(config["centered_coverage"], 0.05)
        self.assertEqual(config["grace_samples"], 6)
        self.assertEqual(config["bay_confidence"], {"L07": 0.2, "L08": 0.2, "L09": 0.2})
        self.assertEqual(config["inference_confidence"], 0.2)
        self.assertEqual(config["masked_bays"],
                         {"B05", "B06", "B07", "L04", "L05", "L06", "L07", "L08", "L09"})

    def test_other_maps_keep_defaults(self):
        config = ai_engine.load_engine_config(ai_engine.CONFIGS_DIR / "bays-second.json")
        self.assertEqual(config["anchor_height"], 0.90)
        self.assertEqual(config["masked_bays"], set())
        self.assertEqual(config["inference_confidence"], 0.25)


class TestDetectorFacade(unittest.TestCase):
    def test_available_maps_lists_configs(self):
        maps = __import__("app.services.detector", fromlist=["available_maps"]).available_maps()
        self.assertIn("lot-clip4.json", maps)
        self.assertIn("bays-second.json", maps)

    def test_locations_module_uses_facade_root(self):
        from app.services.locations import PROJECT_ROOT
        self.assertEqual(PROJECT_ROOT, ai_engine.AI_ENGINE_DIR.parent)
        self.assertTrue((ai_engine.AI_ENGINE_DIR / "run_video.py").is_file())


if __name__ == "__main__":
    unittest.main()
