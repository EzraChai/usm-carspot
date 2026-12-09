"""API surface tests with a mocked monitor (scripted detections).

Verifies endpoint shapes, SSE event names, the additive alignment fields and
frontend compatibility, without running the real model.
"""
import asyncio
import json
import os
import tempfile
import time
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.services import ai_engine
from app.services import occupancy_monitor as om

from tests.test_monitor import (BOX_A01, make_test_config, make_video,
                                scripted_predict)

REAL_CONFIGS = ai_engine.CONFIGS_DIR
REAL_LOCATIONS = os.environ.get("LOCATIONS_CONFIG")


class ApiTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = Path(tempfile.mkdtemp())
        ai_engine.CONFIGS_DIR = self._tmp
        (self._tmp / "test-map.json").exists() or make_test_config(self._tmp)
        video = make_video(self._tmp / "clip.mp4", frames=50, fps=10)
        locations = [{"id": 1, "name": "Test lot", "video": str(video),
                      "map": "test-map.json"}]
        locations_file = self._tmp / "locations.json"
        locations_file.write_text(json.dumps(locations), encoding="utf-8")
        os.environ["LOCATIONS_CONFIG"] = str(locations_file)
        om._monitors.clear()
        # Import app lazily so env changes take effect.
        import importlib
        import app.main as main_module
        import app.services.locations as locations_module
        importlib.reload(locations_module)
        importlib.reload(main_module)
        self.client = TestClient(main_module.app)
        # Pre-register a scripted monitor so no real model runs.
        om.get_monitor(video, "test-map.json",
                       predict_fn=scripted_predict([[BOX_A01]] * 10))
        self.video = video

    def tearDown(self):
        ai_engine.CONFIGS_DIR = REAL_CONFIGS
        if REAL_LOCATIONS:
            os.environ["LOCATIONS_CONFIG"] = REAL_LOCATIONS
        else:
            os.environ.pop("LOCATIONS_CONFIG", None)
        om._monitors.clear()

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_locations_shape(self):
        response = self.client.get("/bays/locations")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn("locations", body)
        self.assertIn("maps", body)
        self.assertEqual(body["locations"][0]["map"], "test-map.json")

    def test_status_shape_and_masked_unknown(self):
        with self.client:
            response = self.client.get("/bays/1/status")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        # Fields the frontend relies on:
        self.assertIn("bays", body)
        self.assertIn("seconds", body)
        self.assertIn("location", body)
        self.assertEqual(body["bays"]["A03"], "unknown")  # masked
        self.assertEqual(body["bays"]["A01"], "occupied")
        # Additive alignment field (operators):
        self.assertIn("alignment", body)
        self.assertIn(body["alignment"]["status"],
                      ("aligned", "warning", "unreliable", "insufficient-evidence"))

    def test_sse_event_names_and_payloads(self):
        with self.client:
            with self.client.stream("GET", "/bays/1/events") as response:
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers["content-type"], "text/event-stream; charset=utf-8")
                raw = b""
                for chunk in response.iter_bytes():
                    raw += chunk
                    if b"event: done" in raw:
                        break
        text = raw.decode()
        self.assertIn("event: hello", text)
        self.assertIn("event: initial", text)
        self.assertIn("event: done", text)
        # Frontend payload contract: bay, status, seconds, event.
        for line in text.splitlines():
            if line.startswith("data: ") and '"bay"' in line:
                payload = json.loads(line[len("data: "):])
                self.assertIn(payload["event"], ("initial", "changed"))
                for key in ("bay", "status", "seconds"):
                    self.assertIn(key, payload)
        # Masked bays never emit occupancy events (they may appear in the
        # hello bay list, which is informational only).
        for line in text.splitlines():
            if line.startswith("data: ") and '"bay"' in line:
                self.assertNotEqual(json.loads(line[6:])["bay"], "A03")

    def test_unknown_location_returns_404(self):
        response = self.client.get("/bays/999/status")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
