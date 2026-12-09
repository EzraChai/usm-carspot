"""Persistence tests on in-memory SQLite."""
import unittest
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models import BayState, CameraAlignment, LocationRecord, OccupancyEvent
from app.services import persistence


@dataclass(frozen=True)
class FakeLocation:
    id: int
    name: str
    video: Path
    map_name: str


class TestPersistence(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        persistence.init_db(self.engine)
        self.location = FakeLocation(1, "Test lot", Path("/tmp/v.mp4"), "m.json")

    def test_location_sync_insert_then_update(self):
        self.assertTrue(persistence.sync_location(self.engine, self.location))
        with Session(self.engine) as session:
            record = session.get(LocationRecord, 1)
            self.assertEqual(record.name, "Test lot")
        updated = FakeLocation(1, "Renamed", Path("/tmp/v2.mp4"), "m2.json")
        persistence.sync_location(self.engine, updated)
        with Session(self.engine) as session:
            record = session.get(LocationRecord, 1)
            self.assertEqual(record.name, "Renamed")
            self.assertEqual(record.map_name, "m2.json")

    def test_event_persisted_with_current_state(self):
        ok = persistence.record_event(self.engine, 1, "A01", "initial", "occupied", 1.0)
        self.assertTrue(ok)
        with Session(self.engine) as session:
            event = session.query(OccupancyEvent).one()
            self.assertEqual((event.bay_id, event.event, event.status, event.video_seconds),
                             ("A01", "initial", "occupied", 1.0))
            state = session.query(BayState).one()
            self.assertEqual(state.status, "occupied")

    def test_repeated_identical_events_do_not_duplicate(self):
        persistence.record_event(self.engine, 1, "A01", "initial", "occupied", 1.0)
        persistence.record_event(self.engine, 1, "A01", "initial", "occupied", 1.0)
        with Session(self.engine) as session:
            self.assertEqual(session.query(OccupancyEvent).count(), 1)
            self.assertEqual(session.query(BayState).count(), 1)

    def test_follow_up_event_updates_state_keeps_history(self):
        persistence.record_event(self.engine, 1, "A01", "initial", "occupied", 1.0)
        persistence.record_event(self.engine, 1, "A01", "changed", "empty", 12.5)
        with Session(self.engine) as session:
            self.assertEqual(session.query(OccupancyEvent).count(), 2)
            state = session.query(BayState).one()
            self.assertEqual(state.status, "empty")
            self.assertEqual(state.video_seconds, 12.5)

    def test_alignment_upsert(self):
        persistence.record_alignment(self.engine, 1, "warning", 0.7, 0.155)
        persistence.record_alignment(self.engine, 1, "aligned", 0.89, 0.044)
        with Session(self.engine) as session:
            rows = session.query(CameraAlignment).all()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].status, "aligned")
            self.assertEqual(rows[0].in_map_ratio, 0.89)


if __name__ == "__main__":
    unittest.main()
