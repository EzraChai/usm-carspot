"""Bay-type lookup against the admin registry.

Maps a monitored location's bays to their admin-registered bay types
(General / Staff / OKU) by matching the zone name and bay code. A
database outage degrades to an empty mapping - live occupancy is never
blocked by the admin registry.
"""
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Bay, BayType, Zone


def bay_types_by_code(db: Session, location_name: str) -> dict[str, str]:
    rows = (
        db.query(Bay.bay_code, BayType.name)
        .join(BayType, Bay.bay_type_id == BayType.id)
        .join(Zone, Bay.zone_id == Zone.id)
        .filter(
            func.lower(Zone.name) == location_name.strip().lower(),
            Bay.is_active == True,
        )
        .all()
    )

    return {bay_code: type_name for bay_code, type_name in rows}


def bay_types_for_location(location_name: str) -> dict[str, str]:
    """Bay types keyed by bay code; empty mapping on database outage."""
    try:
        with SessionLocal() as db:
            return bay_types_by_code(db, location_name)
    except SQLAlchemyError:
        return {}
