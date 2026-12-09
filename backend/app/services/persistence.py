"""Persistence for occupancy state, transition history and camera alignment.

Every public function takes an engine and swallows database errors after
logging them: a database outage must never break the live SSE stream - the
monitor keeps serving from memory and persistence silently degrades until the
database returns.
"""
import logging
import sys
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import BayState, CameraAlignment, LocationRecord, OccupancyEvent

logger = logging.getLogger("carspot.persistence")
if not logger.handlers:  # keep stdout clean for machine-readable responses
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def init_db(engine) -> None:
    from app.models import Base
    Base.metadata.create_all(engine)


def sync_location(engine, location) -> bool:
    """Insert or update the registry location row; True on success."""
    try:
        with Session(engine) as session, session.begin():
            record = session.get(LocationRecord, location.id)
            if record is None:
                session.add(LocationRecord(id=location.id, name=location.name,
                                           video_path=str(location.video),
                                           map_name=location.map_name))
            else:
                record.name = location.name
                record.video_path = str(location.video)
                record.map_name = location.map_name
        return True
    except SQLAlchemyError as exc:
        logger.warning("location sync failed: %s", exc)
        return False


def record_event(engine, location_id: int, bay_id: str, event: str, status: str,
                 video_seconds: float) -> bool:
    """Persist one confirmed transition and the bay's new current state in a
    single transaction. Repeated identical transitions are ignored (unique
    constraint), so replayed clips never duplicate history."""
    try:
        with Session(engine) as session, session.begin():
            existing = session.query(OccupancyEvent).filter_by(
                location_id=location_id, bay_id=bay_id, event=event,
                video_seconds=video_seconds).one_or_none()
            if existing is None:
                session.add(OccupancyEvent(location_id=location_id, bay_id=bay_id,
                                           event=event, status=status,
                                           video_seconds=video_seconds))
            state = session.query(BayState).filter_by(location_id=location_id,
                                                      bay_id=bay_id).one_or_none()
            if state is None:
                session.add(BayState(location_id=location_id, bay_id=bay_id,
                                     status=status, video_seconds=video_seconds))
            else:
                state.status = status
                state.video_seconds = video_seconds
        return True
    except IntegrityError:
        # Concurrent writer inserted the same transition first - fine.
        return True
    except SQLAlchemyError as exc:
        logger.warning("event persist failed (bay %s): %s", bay_id, exc)
        return False


def record_alignment(engine, location_id: int, status: str,
                     in_map_ratio: float | None, identity_offset: float | None) -> bool:
    try:
        with Session(engine) as session, session.begin():
            record = session.query(CameraAlignment).filter_by(
                location_id=location_id).one_or_none()
            if record is None:
                session.add(CameraAlignment(location_id=location_id, status=status,
                                            in_map_ratio=in_map_ratio,
                                            identity_offset=identity_offset))
            else:
                record.status = status
                record.in_map_ratio = in_map_ratio
                record.identity_offset = identity_offset
        return True
    except SQLAlchemyError as exc:
        logger.warning("alignment persist failed: %s", exc)
        return False
