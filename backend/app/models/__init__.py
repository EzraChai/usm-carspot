"""SQLAlchemy models for CarSpot.

Two model families live side by side:

1. Occupancy persistence (from the validated AI engine integration) on
   `Base`: locations are synced from locations.json (registry of record for
   configuration); the database retains the runtime state that used to be
   memory-only: current occupancy per bay, the transition history, and
   camera alignment health. Tables are created by `persistence.init_db`
   (SQLite-compatible).
2. Administration models (zones, bays, users, violations, analytics) on
   `AdminBase`, backing the admin front-end and its routers. These tables
   are PostgreSQL-only (NOW()/TRUE defaults) and are created by the
   database schema, not by init_db.
"""
from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Identity,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


# --- Occupancy persistence (AI engine integration) ---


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


# --- Administration models (admin front-end) ---


class AdminBase(DeclarativeBase):
    pass


# 1. Parking zones
class Zone(AdminBase):
    __tablename__ = "zones"

    id = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    name = mapped_column(String(100), nullable=False, unique=True)
    description = mapped_column(Text)
    is_active = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("NOW()"))


# 2. Parking bay categories
class BayType(AdminBase):
    __tablename__ = "bay_types"

    id = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    name = mapped_column(String(50), nullable=False, unique=True)
    description = mapped_column(Text)


# 3. Parking bays
class Bay(AdminBase):
    __tablename__ = "bays"

    id = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    zone_id = mapped_column(BigInteger, ForeignKey("zones.id"), nullable=False)
    bay_type_id = mapped_column(BigInteger, ForeignKey("bay_types.id"), nullable=False)
    bay_code = mapped_column(String(30), nullable=False)
    current_status = mapped_column(String(20), nullable=False, server_default=text("'free'"))
    status_changed_at = mapped_column(DateTime(timezone=True))
    is_active = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("NOW()"))


# 4. Users
class User(AdminBase):
    __tablename__ = "users"

    id = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    full_name = mapped_column(String(100), nullable=False)
    email = mapped_column(String(255), nullable=False, unique=True)
    password_hash = mapped_column(String(255), nullable=True)
    role = mapped_column(String(30), nullable=False, server_default=text("'admin'"))
    is_active = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("NOW()"))


# 5. Bay status history
class BayStatusLog(AdminBase):
    __tablename__ = "bay_status_logs"

    id = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    bay_id = mapped_column(BigInteger, ForeignKey("bays.id"), nullable=False)
    status = mapped_column(String(20), nullable=False)
    recorded_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("NOW()"))
    source = mapped_column(String(30), nullable=False, server_default=text("'detection'"))


# 6. Potential violations
class Violation(AdminBase):
    __tablename__ = "violations"

    id = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    bay_id = mapped_column(BigInteger, ForeignKey("bays.id"), nullable=False)
    violation_type = mapped_column(String(30), nullable=False, server_default=text("'overstay'"))
    license_plate = mapped_column(String(20))
    evidence_image = mapped_column(LargeBinary)
    evidence_image_mime_type = mapped_column(String(32))

    detected_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("NOW()"))
    duration_minutes = mapped_column(Integer, nullable=False, server_default=text("0"))
    evidence_image_path = mapped_column(Text)
    review_status = mapped_column(String(20), nullable=False, server_default=text("'pending'"))
    reviewed_by = mapped_column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at = mapped_column(DateTime(timezone=True))
    remarks = mapped_column(Text)


# 7. Hourly occupancy summaries
class HourlyOccupancySummary(AdminBase):
    __tablename__ = "hourly_occupancy_summaries"

    id = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    bay_id = mapped_column(BigInteger, ForeignKey("bays.id"), nullable=False)
    hour_start = mapped_column(DateTime(timezone=True), nullable=False)
    occupied_minutes = mapped_column(Integer, nullable=False, server_default=text("0"))
    available_minutes = mapped_column(Integer, nullable=False, server_default=text("0"))


# 8. Administration settings (single row, id = 1, for the admin portal)
class SystemSetting(AdminBase):
    __tablename__ = "system_settings"

    id = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    occupancy_threshold = mapped_column(Integer, nullable=False, server_default=text("80"))
    long_occupancy_limit_hours = mapped_column(Integer, nullable=False, server_default=text("4"))
    email_notifications = mapped_column(Boolean, nullable=False, server_default=text("true"))
    violation_notifications = mapped_column(Boolean, nullable=False, server_default=text("true"))
    system_notifications = mapped_column(Boolean, nullable=False, server_default=text("false"))
    changed_by = mapped_column(BigInteger,ForeignKey("users.id", ondelete="SET NULL"),nullable=True)
    updated_at = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )
