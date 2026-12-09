"""Unit tests for the camera drift monitor (drift_check.AlignmentMonitor).

Run with:  python -m unittest test_drift -v
Synthetic geometry only; real-recording results are in FINDINGS.md.
"""
import unittest

import numpy as np

from drift_check import AlignmentMonitor


def make_bays(count=4, x0=0, y0=0, w=100, h=60, gap=20):
    bays = {}
    for i in range(count):
        x = x0 + i * (w + gap)
        polygon = np.array([[x, y0], [x + w, y0], [x + w, y0 + h], [x, y0 + h]],
                           dtype=np.float32)
        bays[f"P{i:02d}"] = (polygon, float(w * h), 0.30)
    return bays


def boxes_for_bays(bays, samples=30, seconds_step=0.5, conf=0.9, jitter=2.0):
    """One parked vehicle per bay, slight per-sample jitter, 30 samples."""
    rng = np.random.default_rng(7)
    out = []
    for s in range(samples):
        seconds = s * seconds_step
        boxes, confs = [], []
        for polygon, _area, _minimum in bays.values():
            x0, y0 = polygon[0]
            x1, y1 = polygon[2]
            jx, jy = rng.uniform(-jitter, jitter, 2)
            cx, cy = (x0 + x1) / 2 + jx, (y0 + y1) / 2 + jy
            boxes.append([cx - 20, cy - 15, cx + 20, cy + 15 + jy])
            confs.append(conf)
        out.append((seconds, np.array(boxes, dtype=float), np.array(confs, dtype=float)))
    return out


class TestStatuses(unittest.TestCase):
    def test_aligned(self):
        bays = make_bays(count=6)
        monitor = AlignmentMonitor(bays, anchor_height=0.95)
        for seconds, boxes, confs in boxes_for_bays(bays):
            monitor.observe(seconds, boxes, confs)
        result = monitor.status()
        self.assertEqual(result["status"], "aligned")
        self.assertEqual(result["tracks_in_bay"], 6)

    def test_shifted_camera_gives_zero_ratio(self):
        # Camera shifted +60 px in x: every anchor lands between two bays.
        bays = make_bays(count=6)
        shifted = {k: (v[0] + np.array([60, 0], np.float32), v[1], v[2])
                   for k, v in bays.items()}
        monitor = AlignmentMonitor(bays, anchor_height=0.95)
        for seconds, boxes, confs in boxes_for_bays(shifted):
            monitor.observe(seconds, boxes, confs)
        result = monitor.status()
        self.assertEqual(result["status"], "unreliable")
        self.assertEqual(result["ratio"], 0.0)

    def test_insufficient_evidence(self):
        bays = make_bays()
        monitor = AlignmentMonitor(bays)
        monitor.observe(0.0, np.array([[10, 10, 50, 50]], float), np.array([0.9]))
        result = monitor.status()
        self.assertEqual(result["status"], "insufficient-evidence")

    def test_warning_threshold_boundary(self):
        bays = make_bays(count=5)
        # 3 of 5 persistent vehicles in bays = ratio 0.60 exactly -> warning.
        shifted = {k: (v[0] + np.array([60, 0], np.float32), v[1], v[2])
                   for k, v in list(bays.items())[3:]}
        merged = {**{k: v for k, v in list(bays.items())[:3]}, **shifted}
        monitor = AlignmentMonitor(bays, anchor_height=0.95)
        for seconds, boxes, confs in boxes_for_bays(merged):
            monitor.observe(seconds, boxes, confs)
        result = monitor.status()
        self.assertEqual(result["status"], "warning")
        self.assertEqual(result["ratio"], 0.6)


class TestHorizontalShiftDetection(unittest.TestCase):
    """The iteration-3 blind spot: pure horizontal drift where containment
    stays high because every car lands in an adjacent bay of the same row."""

    def test_offcenter_horizontal_shift_is_flagged(self):
        """Shift +90 px: cars land inside the adjacent bay (containment stays
        aligned) but off-centre - the identity metric must flag it."""
        bays = make_bays(count=6)
        shifted = {k: (v[0] + np.array([90, 0], np.float32), v[1], v[2])
                   for k, v in bays.items()}
        monitor = AlignmentMonitor(bays, anchor_height=0.95)
        for seconds, boxes, confs in boxes_for_bays(shifted):
            monitor.observe(seconds, boxes, confs)
        result = monitor.status()
        self.assertEqual(result["containment_status"], "aligned")  # the blind spot
        self.assertNotEqual(result["status"], "aligned")
        self.assertGreaterEqual(abs(result.get("identity_mean_offset", 0)), 0.15)

    def test_centered_cars_have_small_identity_offset(self):
        bays = make_bays(count=6)
        monitor = AlignmentMonitor(bays, anchor_height=0.95)
        for seconds, boxes, confs in boxes_for_bays(bays):
            monitor.observe(seconds, boxes, confs)
        result = monitor.status()
        self.assertLess(abs(result["identity_mean_offset"]), 0.15)
        self.assertEqual(result["status"], "aligned")


class TestFalseWarningResistance(unittest.TestCase):
    def test_passing_vehicles_not_counted(self):
        """A vehicle crossing for 2 samples must not become a persistent track."""
        bays = make_bays(count=5)
        parked = boxes_for_bays({k: v for k, v in list(bays.items())[:5]}, samples=30)
        monitor = AlignmentMonitor(bays)
        for seconds, boxes, confs in parked:
            if seconds in (5.0, 5.5):  # a car drives through an unmapped lane
                boxes = np.vstack([boxes, [[900, 500, 960, 540]]])
                confs = np.append(confs, 0.9)
            monitor.observe(seconds, boxes, confs)
        result = monitor.status()
        self.assertEqual(result["tracks_near_map"], 5)
        self.assertEqual(result["status"], "aligned")

    def test_vehicles_far_outside_map_excluded(self):
        """Persistent vehicles beyond the hull margin must leave the ratio alone."""
        bays = make_bays(count=2)
        outside = {k: (v[0] + np.array([1500, 900], np.float32), v[1], v[2])
                   for k, v in bays.items()}
        monitor = AlignmentMonitor(bays)
        for seconds, boxes, confs in boxes_for_bays(outside, samples=30):
            monitor.observe(seconds, boxes, confs)
        result = monitor.status()
        self.assertEqual(result["tracks_near_map"], 0)
        self.assertEqual(result["status"], "insufficient-evidence")


if __name__ == "__main__":
    unittest.main()
