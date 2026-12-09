"""SQLAlchemy models for CarSpot occupancy persistence.

Locations are synced from locations.json (registry of record for
configuration); the database retains the runtime state that used to be
memory-only: current occupancy per bay, the transition history, and camera
alignment health.
"""
from datetime import datetime, timezone

from sqlalchemy import (Float, ForeignKey, Integer, String, Text, UniqueConstraint)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class LocationRecord(Base):
    __tablename__ = "locations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    video_path: Mapped[str] = mapped_column(Text)
    map_name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class BayState(Base):
    """Current occupancy of one bay; one row per (location, bay)."""

    __tablename__ = "bay_states"
    __table_args__ = (UniqueConstraint("location_id", "bay_id", name="uq_bay_state"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id"), index=True)
    bay_id: Mapped[str] = mapped_column(String(20), index=True)
    status: Mapped[str] = mapped_column(String(10))  # occupied | empty | unknown
    video_seconds: Mapped[float] = mapped_column(Float)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class OccupancyEvent(Base):
    """Confirmed transitions (initial / changed), one row each.

    The unique constraint collapses repeated identical states: re-running the
    same clip (or a monitor restart) re-emits the same (bay, event, seconds)
    and the duplicate is ignored instead of double-counting history.
    """

    __tablename__ = "occupancy_events"
    __table_args__ = (
        UniqueConstraint("location_id", "bay_id", "event", "video_seconds",
                         name="uq_occupancy_event"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id"), index=True)
    bay_id: Mapped[str] = mapped_column(String(20), index=True)
    event: Mapped[str] = mapped_column(String(10))  # initial | changed
    status: Mapped[str] = mapped_column(String(10))
    video_seconds: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class CameraAlignment(Base):
    """Latest camera alignment health per location."""

    __tablename__ = "camera_alignments"
    __table_args__ = (UniqueConstraint("location_id", name="uq_camera_alignment"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id"), index=True)
    status: Mapped[str] = mapped_column(String(20))  # aligned | warning | unreliable | ...
    in_map_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    identity_offset: Mapped[float | None] = mapped_column(Float, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
