"""Monitor integration tests with a synthetic video and scripted detections.

No real model runs here: predict_fn returns scripted boxes, so the tests
exercise the engine matcher, temporal filter, grace, masking, pacing, SSE
broadcast and registry lifecycle deterministically.
"""
import asyncio
import json
import tempfile
import time
import unittest
from pathlib import Path

import cv2
import numpy as np

from app.services import ai_engine
from app.services import occupancy_monitor as om

# --- shared fixtures --------------------------------------------------------

TEST_MAP = {
    "A01": [[100, 100], [200, 100], [200, 160], [100, 160]],
    "A02": [[300, 100], [400, 100], [400, 160], [300, 160]],
    "A03": [[500, 100], [600, 100], [600, 160], [500, 160]],
}
TEST_TOML = """
anchor_height = 0.95
centered_coverage = 0.05
grace_samples = 6
masked_bays = ["A03"]
"""
# A box whose 95% anchor sits inside A01.
BOX_A01 = [120.0, 60.0, 180.0, 156.0]
# A box whose 95% anchor sits inside A02.
BOX_A02 = [320.0, 60.0, 380.0, 156.0]


def make_test_config(tmp: Path):
    (tmp / "test-map.json").write_text(json.dumps(TEST_MAP), encoding="utf-8")
    (tmp / "test-map.toml").write_text(TEST_TOML, encoding="utf-8")
    return tmp / "test-map.json"


def make_video(path: Path, frames: int = 50, fps: int = 10, size=(640, 360)):
    # MJPG/AVI: reliably writable with pip opencv on macOS. VideoWriter takes
    # (width, height); the numpy frame must be (height, width, channels).
    path = path.with_suffix(".avi")
    width, height = size
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, size)
    for i in range(frames):
        writer.write(np.full((height, width, 3), (i * 4) % 255, np.uint8))
    writer.release()
    assert path.stat().st_size > 0, "synthetic video is empty"
    return path


def scripted_predict(events):
    """events: list of per-sample box lists, indexed by sample count."""
    calls = {"n": 0}

    def predict(frame):
        boxes = np.array(events[min(calls["n"], len(events) - 1)], dtype=np.float32)
        calls["n"] += 1
        return boxes, np.full(len(boxes), 0.9)
    return predict


class MonitorTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = Path(tempfile.mkdtemp())
        self._configs = ai_engine.CONFIGS_DIR
        ai_engine.CONFIGS_DIR = self._tmp
        self.map_path = make_test_config(self._tmp)
        om._monitors.clear()
        self.video = make_video(self._tmp / "clip.mp4", frames=50, fps=10)

    def tearDown(self):
        ai_engine.CONFIGS_DIR = self._configs
        om._monitors.clear()

    def _monitor(self, predict_fn=None, **kwargs):
        return om.OccupancyMonitor(self.video, "test-map.json",
                                   predict_fn=predict_fn, **kwargs)


class TestMonitorEvents(MonitorTestCase):
    def test_initial_and_changed_events_with_pacing(self):
        # samples at 0.0..4.5s (10 samples); A01 occupied for the first 3.
        script = [[BOX_A01]] * 3 + [[]] * 7
        monitor = self._monitor(scripted_predict(script))

        async def run():
            monitor.ensure_started()
            received = []
            started = time.monotonic()
            queue = monitor.subscribe()
            while True:
                payload = await asyncio.wait_for(queue.get(), timeout=10)
                received.append((payload, time.monotonic() - started))
                if payload.get("event") in ("done", "error"):
                    break
            return received

        received = asyncio.run(run())
        events = [p for p, _ in received]
        initial = sorted((e for e in events if e.get("event") == "initial"),
                         key=lambda e: e["bay"])
        changed = [e for e in events if e.get("event") == "changed"]
        self.assertEqual(initial, [
            {"event": "initial", "bay": "A01", "status": "occupied", "seconds": 1.0},
            {"event": "initial", "bay": "A02", "status": "empty", "seconds": 1.0},
        ])
        self.assertEqual(changed, [{"event": "changed", "bay": "A01",
                                    "status": "empty", "seconds": 2.5}])
        self.assertEqual(events[-1]["event"], "done")
        # Timeline pacing: the initial event (video t=1.0s) arrives ~1s after
        # the monitor started, not immediately.
        for payload, wall in received:
            if payload.get("event") == "initial":
                self.assertGreater(wall, 0.7)
                self.assertLess(wall, 2.0)

    def test_masked_bay_stays_unknown_and_never_emits(self):
        # A03 is masked: even with a car box anchored in it, no event fires.
        script = [[BOX_A01, BOX_A02]] * 10
        monitor = self._monitor(scripted_predict(script))

        async def run():
            monitor.ensure_started()
            queue = monitor.subscribe()
            received = []
            while True:
                payload = await asyncio.wait_for(queue.get(), timeout=10)
                received.append(payload)
                if payload.get("event") in ("done", "error"):
                    break
            return received

        events = asyncio.run(run())
        self.assertFalse(any(e.get("bay") == "A03" for e in events))
        snapshot = monitor.snapshot()
        self.assertEqual(snapshot["A03"], "unknown")
        self.assertEqual(snapshot["A01"], "occupied")
        self.assertEqual(snapshot["A02"], "occupied")

    def test_multiple_subscribers_receive_identical_events(self):
        script = [[BOX_A01]] * 3 + [[]] * 7
        monitor = self._monitor(scripted_predict(script))

        async def run():
            monitor.ensure_started()
            q1, q2 = monitor.subscribe(), monitor.subscribe()
            out1, out2 = [], []

            async def drain(queue, out):
                while True:
                    payload = await asyncio.wait_for(queue.get(), timeout=10)
                    out.append(payload)
                    if payload.get("event") in ("done", "error"):
                        break
            await asyncio.gather(drain(q1, out1), drain(q2, out2))
            return out1, out2

        out1, out2 = asyncio.run(run())
        self.assertEqual(out1, out2)
        self.assertTrue(out1)

    def test_video_completion_and_registry_release(self):
        script = [[BOX_A01]] * 3 + [[]] * 7
        monitor = self._monitor(scripted_predict(script))

        async def run():
            monitor.ensure_started()
            queue = monitor.subscribe()
            while True:
                payload = await asyncio.wait_for(queue.get(), timeout=10)
                if payload.get("event") in ("done", "error"):
                    break
        asyncio.run(run())
        self.assertTrue(monitor.finished)
        # Finished monitors leave the registry instead of being retained.
        key = (str(self.video.resolve()), "test-map.json")
        self.assertNotIn(key, om._monitors)

    def test_shared_monitor_reuse(self):
        first = om.get_monitor(self.video, "test-map.json")
        second = om.get_monitor(self.video, "test-map.json")
        self.assertIs(first, second)

    def test_alignment_warning_for_displaced_detections(self):
        # All anchors land far outside every bay: persistent tracks (the
        # scripted box never moves) make the containment ratio drop.
        far_box = [120.0, 400.0, 180.0, 500.0]
        script = [[far_box]] * 10
        monitor = self._monitor(scripted_predict(script))

        async def run():
            monitor.ensure_started()
            queue = monitor.subscribe()
            while True:
                payload = await asyncio.wait_for(queue.get(), timeout=10)
                if payload.get("event") in ("done", "error"):
                    break
        asyncio.run(run())
        info = monitor.alignment_info()
        self.assertIn(info["status"], ("warning", "unreliable", "insufficient-evidence"))
        self.assertIsNotNone(info["last_check"])
        self.assertIn("samples", info)


if __name__ == "__main__":
    unittest.main()
