"""Iteration 3, Task 5: temporal behaviour regression tests at 2 FPS.

Each sample is 0.5 s in production. Delays are asserted in both samples and
seconds so a behaviour change cannot slip through silently.

Run with:  python -m unittest test_temporal -v
"""
import unittest

import numpy as np

from occupancy_filter import OccupancyFilter, RecentOccupancy
from run_video import find_occupied_bays

SECONDS_PER_SAMPLE = 0.5


def bay_pair():
    """Two adjacent bays sharing a vertical edge, coverage threshold 0.30."""
    left = np.array([[100, 100], [200, 100], [200, 200], [100, 200]], dtype=np.float32)
    right = np.array([[200, 100], [300, 100], [300, 200], [200, 200]], dtype=np.float32)
    return {"L": (left, 10000.0, 0.30), "R": (right, 10000.0, 0.30)}


def box_over(bay_polygon, cx=None, width=80):
    """A vehicle box whose anchor sits inside the given bay."""
    x0, y0 = bay_polygon[0]
    x1, y1 = bay_polygon[2]
    cx = (x0 + x1) / 2 if cx is None else cx
    return [cx - width / 2, y0 - 40, cx + width / 2, y1 - 4]  # anchor ~ (cx, y1 - 0.05*h)


class TestEntering(unittest.TestCase):
    def test_confirmation_delay_is_three_samples(self):
        tracker = OccupancyFilter()
        events = [tracker.update(1) for _ in range(5)]
        self.assertEqual(events, [None, None, "initial", None, None])
        # Confirmed 2 sample intervals (1.0 s) after the first raw detection,
        # i.e. the 3rd consecutive sample at 2 FPS = 1.5 s from the first.
        self.assertEqual(events.index("initial"), 2)

    def test_release_delay_is_three_samples(self):
        tracker = OccupancyFilter()
        for _ in range(3):
            tracker.update(1)
        events = [tracker.update(0) for _ in range(5)]
        self.assertEqual(events, [None, None, "changed", None, None])


class TestPassing(unittest.TestCase):
    def test_single_sample_occupancy_never_confirms(self):
        tracker = OccupancyFilter()
        raw = [1, 0, 0, 1, 0, 0, 1, 0]
        events = [tracker.update(v) for v in raw]
        self.assertEqual([e for e in events if e], [])
        self.assertNotEqual(tracker.stable, 1)

    def test_two_sample_occupancy_never_confirms(self):
        tracker = OccupancyFilter()
        raw = [1, 1, 0, 0, 1, 1, 0, 0]
        events = [tracker.update(v) for v in raw]
        self.assertEqual([e for e in events if e], [])


class TestDropout(unittest.TestCase):
    def test_short_dropout_keeps_stable_state(self):
        """1-2 missed samples must not flip a confirmed bay."""
        tracker = OccupancyFilter()
        for _ in range(3):
            tracker.update(1)
        for value in (0, 1, 1, 1, 1):
            tracker.update(value)  # single missed sample in the middle
        self.assertEqual(tracker.stable, 1)

    def test_long_dropout_releases_after_three_empty_samples(self):
        """A >=3-sample detection loss releases the bay (measured, by design)."""
        tracker = OccupancyFilter()
        for _ in range(3):
            tracker.update(1)
        events = [tracker.update(0) for _ in range(3)]
        self.assertEqual(events[-1], "changed")
        self.assertEqual(tracker.stable, 0)
        # Release happens 1.0 s after the first empty sample.

    def test_unreadable_frames_hold_state_indefinitely(self):
        """Frames that cannot be decoded (None) never release a bay.

        Measured current behaviour: stable state persists with no bound; this
        pins it so any deliberate change must update this test.
        """
        tracker = OccupancyFilter()
        for _ in range(3):
            tracker.update(1)
        for _ in range(100):
            self.assertIsNone(tracker.update(None))
        self.assertEqual(tracker.stable, 1)


class TestManoeuvreAllowance(unittest.TestCase):
    GRACE = 6

    def test_allowance_expires_after_grace_samples(self):
        recent = RecentOccupancy(grace_samples=self.GRACE)
        recent.update({"L"})
        for step in range(1, self.GRACE + 1):
            recent.update(set())
            self.assertIn("L", recent.eligible(),
                          f"bay should stay eligible at sample +{step}")
        recent.update(set())
        self.assertNotIn("L", recent.eligible())
        # Expiry = 6 extra samples = 3.0 s after the last raw occupancy.

    def test_reentry_after_expiry_uses_anchor_path_only(self):
        """After grace expiry the strip path is closed; a re-parked vehicle
        whose anchor is inside the bay is still matched immediately."""
        bays = bay_pair()
        box = box_over(bays["L"][0])
        self.assertEqual(find_occupied_bays([box], bays, anchor_height=0.95), {"L"})
        # Anchor 0.4 px below the bay edge (a vehicle easing out): only the
        # grace-gated strip path can hold it.
        y1 = box[1]
        y2 = (200.4 - 0.05 * y1) / 0.95  # anchor lands at y = 200.4
        leaving = [box[0], y1, box[2], y2]
        self.assertEqual(find_occupied_bays([leaving], bays, previously_occupied={"L"}, anchor_height=0.95),
                         {"L"})
        self.assertEqual(find_occupied_bays([leaving], bays, previously_occupied=set(), anchor_height=0.95), set())


class TestAdjacentBays(unittest.TestCase):
    def test_two_adjacent_vehicles_stay_in_their_own_bays(self):
        bays = bay_pair()
        left_box = box_over(bays["L"][0], cx=150)
        right_box = box_over(bays["R"][0], cx=250)
        occupied = find_occupied_bays([left_box, right_box], bays, anchor_height=0.95)
        self.assertEqual(occupied, {"L", "R"})

    def test_vehicle_on_the_shared_boundary_picks_one_bay_only(self):
        bays = bay_pair()
        straddler = box_over(bays["L"][0], cx=200)  # anchor on the shared edge
        occupied = find_occupied_bays([straddler], bays, anchor_height=0.95)
        self.assertEqual(len(occupied), 1)


class TestPipelineDelays(unittest.TestCase):
    """End-to-end raw->filter->grace simulation, delays in seconds."""

    def test_entering_and_leaving_delays(self):
        tracker = OccupancyFilter()
        recent = RecentOccupancy(grace_samples=6)
        raw = ([1] * 4) + ([0] * 5)
        confirmed_at = released_at = None
        for i, value in enumerate(raw):
            recent.update({"L"} if value else set())
            event = tracker.update(value)
            if event == "initial":
                confirmed_at = i * SECONDS_PER_SAMPLE
            if event == "changed":
                released_at = i * SECONDS_PER_SAMPLE
        self.assertEqual(confirmed_at, 1.0)   # 3rd sample
        self.assertEqual(released_at, 3.0)    # 3rd empty sample (last occupied at 1.5 s)

    def test_no_false_transition_for_passing_vehicle(self):
        tracker = OccupancyFilter()
        recent = RecentOccupancy(grace_samples=6)
        transitions = 0
        for value in [1, 1, 0, 1, 0, 1, 1, 0, 0, 0, 0, 0]:
            recent.update({"L"} if value else set())
            if tracker.update(value):
                transitions += 1
        self.assertEqual(transitions, 1)  # initial empty confirmation only
        self.assertEqual(tracker.stable, 0)


if __name__ == "__main__":
    unittest.main()
