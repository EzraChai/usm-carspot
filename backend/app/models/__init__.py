
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import DeclarativeBase, mapped_column


class Base(DeclarativeBase):
    pass


# 1. Parking zones
class Zone(Base):
    __tablename__ = "zones"

    id = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    name = mapped_column(String(100), nullable=False, unique=True)
    description = mapped_column(Text)
    is_active = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("NOW()"))


# 2. Parking bay categories
class BayType(Base):
    __tablename__ = "bay_types"

    id = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    name = mapped_column(String(50), nullable=False, unique=True)
    description = mapped_column(Text)


# 3. Parking bays
class Bay(Base):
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
class User(Base):
    __tablename__ = "users"

    id = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    full_name = mapped_column(String(100), nullable=False)
    email = mapped_column(String(255), nullable=False, unique=True)
    role = mapped_column(String(30), nullable=False, server_default=text("'admin'"))
    is_active = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("NOW()"))


# 5. Bay status history
class BayStatusLog(Base):
    __tablename__ = "bay_status_logs"

    id = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    bay_id = mapped_column(BigInteger, ForeignKey("bays.id"), nullable=False)
    status = mapped_column(String(20), nullable=False)
    recorded_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("NOW()"))
    source = mapped_column(String(30), nullable=False, server_default=text("'detection'"))


# 6. Potential violations
class Violation(Base):
    __tablename__ = "violations"

    id = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    bay_id = mapped_column(BigInteger, ForeignKey("bays.id"), nullable=False)
    violation_type = mapped_column(String(30), nullable=False, server_default=text("'overstay'"))
    detected_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("NOW()"))
    duration_minutes = mapped_column(Integer, nullable=False, server_default=text("0"))
    evidence_image_path = mapped_column(Text)
    review_status = mapped_column(String(20), nullable=False, server_default=text("'pending'"))
    reviewed_by = mapped_column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at = mapped_column(DateTime(timezone=True))
    remarks = mapped_column(Text)


# 7. Hourly occupancy summaries
class HourlyOccupancySummary(Base):
    __tablename__ = "hourly_occupancy_summaries"

    id = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    bay_id = mapped_column(BigInteger, ForeignKey("bays.id"), nullable=False)
    hour_start = mapped_column(DateTime(timezone=True), nullable=False)
    occupied_minutes = mapped_column(Integer, nullable=False, server_default=text("0"))
    available_minutes = mapped_column(Integer, nullable=False, server_default=text("0"))
