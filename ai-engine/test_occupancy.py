"""Unit tests for occupancy state handling.

Run with:  python -m unittest test_occupancy -v
Uses only the standard library.
"""
import unittest

import numpy as np

from occupancy_filter import OccupancyFilter, RecentOccupancy
from run_video import find_occupied_bays

BAY_SQUARE = {"A01": (np.array([[100, 100], [200, 100], [200, 200], [100, 200]],
                               dtype=np.float32),
                      10000.0, 0.30)}


class TestOccupancyFilter(unittest.TestCase):
    """Pin the existing temporal behaviour; the grace change must not alter it."""

    def test_entering_confirms_after_three_samples(self):
        tracker = OccupancyFilter()
        self.assertIsNone(tracker.update(1))
        self.assertIsNone(tracker.update(1))
        self.assertEqual(tracker.update(1), "initial")
        self.assertEqual(tracker.stable, 1)

    def test_no_confirmation_before_three_samples(self):
        tracker = OccupancyFilter()
        self.assertIsNone(tracker.update(1))
        self.assertIsNone(tracker.update(1))
        self.assertIsNone(tracker.stable)

    def test_leaving_confirms_after_three_empty_samples(self):
        tracker = OccupancyFilter()
        for value in (1, 1, 1):
            tracker.update(value)
        self.assertIsNone(tracker.update(0))
        self.assertIsNone(tracker.update(0))
        self.assertEqual(tracker.update(0), "changed")
        self.assertEqual(tracker.stable, 0)

    def test_passing_vehicle_never_confirms(self):
        tracker = OccupancyFilter()
        for value in (1, 0, 1, 0, 1, 0, 1, 0):
            self.assertIsNone(tracker.update(value))
        self.assertIsNone(tracker.stable)

    def test_unreadable_frame_resets_candidate_but_keeps_stable(self):
        tracker = OccupancyFilter()
        for value in (1, 1, 1):
            tracker.update(value)
        self.assertEqual(tracker.stable, 1)
        tracker.update(None)
        self.assertEqual(tracker.stable, 1)
        self.assertIsNone(tracker.candidate)
        self.assertEqual(tracker.count, 0)
        self.assertIsNone(tracker.update(1))
        self.assertIsNone(tracker.update(1))
        self.assertEqual(tracker.update(1), None)  # already stable
        self.assertEqual(tracker.stable, 1)

    def test_invalid_value_rejected(self):
        with self.assertRaises(ValueError):
            OccupancyFilter().update("occupied")


class TestRecentOccupancy(unittest.TestCase):
    """The bounded manoeuvring allowance."""

    def test_entering_is_eligible_immediately(self):
        recent = RecentOccupancy(grace_samples=6)
        recent.update({"A01"})
        self.assertEqual(recent.eligible(), {"A01"})

    def test_grace_expires_after_configured_samples(self):
        recent = RecentOccupancy(grace_samples=3)
        recent.update({"A01"})           # sample 1
        for _ in range(3):               # samples 2-4: still within grace
            recent.update(set())
            self.assertEqual(recent.eligible(), {"A01"})
        recent.update(set())             # sample 5: 5 - 1 > 3
        self.assertEqual(recent.eligible(), set())

    def test_reentry_refreshes_the_window(self):
        recent = RecentOccupancy(grace_samples=2)
        recent.update({"A01"})
        recent.update(set())
        recent.update({"A01"})           # re-seen at sample 3
        recent.update(set())             # sample 4: 4 - 3 <= 2
        self.assertEqual(recent.eligible(), {"A01"})
        recent.update(set())             # sample 5: 5 - 3 <= 2, still covered
        self.assertEqual(recent.eligible(), {"A01"})
        recent.update(set())             # sample 6: 6 - 3 > 2, expired
        self.assertEqual(recent.eligible(), set())

    def test_bays_are_independent(self):
        recent = RecentOccupancy(grace_samples=0)
        recent.update({"A01"})
        recent.update({"A02"})
        self.assertEqual(recent.eligible(), {"A02"})

    def test_zero_grace_only_tracks_current_sample(self):
        recent = RecentOccupancy(grace_samples=0)
        recent.update({"A01"})
        self.assertEqual(recent.eligible(), {"A01"})
        recent.update(set())
        self.assertEqual(recent.eligible(), set())

    def test_invalid_grace_rejected(self):
        with self.assertRaises(ValueError):
            RecentOccupancy(grace_samples=-1)
        with self.assertRaises(ValueError):
            RecentOccupancy(grace_samples=2.5)


class TestManoeuvreEligibility(unittest.TestCase):
    """The strip-match fallback in find_occupied_bays must be grace-gated."""

    # Anchor lands 0.4 px below the bay's bottom edge: only the loose strip
    # (anchor +/- box-width/4, 1 px tall) still touches the bay.
    LEAVING_BOX = [120, 140, 180, 207.11]

    def test_leaving_vehicle_kept_while_bay_is_eligible(self):
        occupied = find_occupied_bays([self.LEAVING_BOX], BAY_SQUARE,
                                      previously_occupied={"A01"})
        self.assertEqual(occupied, {"A01"})

    def test_leaving_vehicle_released_once_grace_expires(self):
        occupied = find_occupied_bays([self.LEAVING_BOX], BAY_SQUARE,
                                      previously_occupied=set())
        self.assertEqual(occupied, set())

    def test_centered_vehicle_needs_no_eligibility(self):
        parked = [120, 110, 180, 190]  # anchor (150, 182) inside the bay
        occupied = find_occupied_bays([parked], BAY_SQUARE)
        self.assertEqual(occupied, {"A01"})


class TestBayConfidence(unittest.TestCase):
    """Per-bay confidence floors (iteration 4, adopted for L07-L09 at 0.20)."""

    # Anchor (150, 188) inside the bay, coverage 0.20 above the 0.05 floor.
    SPARSE_BOX = [140, 80, 160, 200]
    TWO_BAYS = {"A01": (np.array([[100, 100], [200, 100], [200, 200], [100, 200]],
                                 dtype=np.float32), 10000.0, 0.30),
                "A02": (np.array([[300, 100], [400, 100], [400, 200], [300, 200]],
                                 dtype=np.float32), 10000.0, 0.30)}

    def test_low_conf_detection_claims_a_floor_bay(self):
        occupied = find_occupied_bays([self.SPARSE_BOX], BAY_SQUARE,
                                      anchor_height=0.90, centered_coverage=0.05,
                                      bay_confidence={"A01": 0.20},
                                      confidences=[0.22])
        self.assertEqual(occupied, {"A01"})

    def test_low_conf_detection_cannot_claim_a_default_bay(self):
        box = [340, 80, 360, 200]  # anchored in A02, which keeps the 0.25 default
        occupied = find_occupied_bays([box], self.TWO_BAYS,
                                      anchor_height=0.90, centered_coverage=0.05,
                                      bay_confidence={"A01": 0.20},
                                      confidences=[0.22])
        self.assertEqual(occupied, set())

    def test_high_conf_detection_claims_a_default_bay(self):
        box = [340, 80, 360, 200]
        occupied = find_occupied_bays([box], self.TWO_BAYS,
                                      anchor_height=0.90, centered_coverage=0.05,
                                      bay_confidence={"A01": 0.20},
                                      confidences=[0.30])
        self.assertEqual(occupied, {"A02"})

    def test_bay_confidence_without_confidences_rejected(self):
        with self.assertRaises(ValueError):
            find_occupied_bays([self.SPARSE_BOX], BAY_SQUARE,
                               bay_confidence={"A01": 0.20})


class TestCenteredCoverage(unittest.TestCase):
    """A correctly anchored car with small box/bay overlap.

    Mirrors the measured B07/L-row false negatives: anchor inside the bay,
    coverage 0.20 below the 0.30 bay threshold.
    """

    # Tall thin box: anchor (150, 188) inside the bay, coverage 20/100 = 0.20.
    SPARSE_BOX = [140, 80, 160, 200]

    def test_full_threshold_rejects_low_coverage(self):
        occupied = find_occupied_bays([self.SPARSE_BOX], BAY_SQUARE)
        self.assertEqual(occupied, set())

    def test_centered_coverage_floor_accepts_it(self):
        occupied = find_occupied_bays([self.SPARSE_BOX], BAY_SQUARE,
                                      anchor_height=0.90, centered_coverage=0.05)
        self.assertEqual(occupied, {"A01"})

    def test_floor_does_not_help_an_uncentered_box(self):
        # Anchor outside the bay and not eligible: floor must not apply.
        outside = [300, 80, 320, 200]
        occupied = find_occupied_bays([outside], BAY_SQUARE, centered_coverage=0.05)
        self.assertEqual(occupied, set())


class TestPassingScenario(unittest.TestCase):
    """A vehicle crossing a bay for two samples: no confirmation, grace ends."""

    def test_passing_never_confirms_occupied(self):
        tracker = OccupancyFilter()
        recent = RecentOccupancy(grace_samples=6)
        raw = [1, 1] + [0] * 10          # two samples inside, then gone
        for value in raw:
            recent.update({"A01"} if value else set())
            tracker.update(value)
        # The bay settles as confirmed empty; the passing vehicle never
        # confirmed an occupied state, and its grace has fully expired.
        self.assertNotEqual(tracker.stable, 1)
        self.assertEqual(recent.eligible(), set())


class TestTemporaryMissScenario(unittest.TestCase):
    """Detection dropouts shorter than the grace period keep the bay eligible."""

    def test_short_dropout_stays_eligible(self):
        recent = RecentOccupancy(grace_samples=6)
        raw = [1, 1, 0, 0, 1, 1]         # two missed frames in the middle
        eligible_after = None
        for value in raw:
            recent.update({"A01"} if value else set())
            eligible_after = recent.eligible()
        self.assertEqual(eligible_after, {"A01"})

    def test_long_dropout_expires_eligibility(self):
        recent = RecentOccupancy(grace_samples=3)
        for value in [1, 1, 0, 0, 0, 0]:
            recent.update({"A01"} if value else set())
        self.assertEqual(recent.eligible(), set())


if __name__ == "__main__":
    unittest.main()
