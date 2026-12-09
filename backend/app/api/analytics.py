from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from app.models import HourlyOccupancySummary
from sqlalchemy.orm import Session
from sqlalchemy import func, case

from app.database import get_db
from app.models import Bay, Zone, BayState, LocationRecord
from app.services.bay_registry import bay_types_by_code

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview")
def get_overview(db: Session = Depends(get_db)):
    total_bays = (
        db.query(func.count(Bay.id))
        .filter(Bay.is_active == True)
        .scalar()
    )

    occupied_bays = (
        db.query(func.count(Bay.id))
        .filter(
            Bay.is_active == True,
            Bay.current_status == "occupied"
        )
        .scalar()
    )

    available_bays = (
        db.query(func.count(Bay.id))
        .filter(
            Bay.is_active == True,
            Bay.current_status == "free"
        )
        .scalar()
    )

    occupancy_percentage = (
        round((occupied_bays / total_bays) * 100, 2)
        if total_bays > 0 else 0
    )

    return {
        "total_bays": total_bays,
        "occupied_bays": occupied_bays,
        "available_bays": available_bays,
        "occupancy_percentage": occupancy_percentage
    }


@router.get("/zones")
def get_zone_analytics(db: Session = Depends(get_db)):
    results = (
        db.query(
            Zone.id.label("zone_id"),
            Zone.name.label("zone_name"),
            func.count(Bay.id).label("total_bays"),
            func.sum(
                case(
                    (Bay.current_status == "occupied", 1),
                    else_=0
                )
            ).label("occupied_bays"),
            func.sum(
                case(
                    (Bay.current_status == "free", 1),
                    else_=0
                )
            ).label("available_bays")
        )
        .outerjoin(
            Bay,
            (Bay.zone_id == Zone.id) & (Bay.is_active == True)
        )
        .filter(Zone.is_active == True)
        .group_by(Zone.id, Zone.name)
        .order_by(Zone.id)
        .all()
    )

    analytics = []

    for row in results:
        total = row.total_bays or 0
        occupied = row.occupied_bays or 0
        available = row.available_bays or 0

        percentage = (
            round((occupied / total) * 100, 2)
            if total > 0 else 0
        )

        analytics.append({
            "zone_id": row.zone_id,
            "zone_name": row.zone_name,
            "total_bays": total,
            "occupied_bays": occupied,
            "available_bays": available,
            "occupancy_percentage": percentage
        })

    return analytics

@router.get("/history/hourly")
def get_hourly_history(
    days: int = Query(default=7, ge=1, le=90),
    zone_id: int | None = Query(default=None),
    db: Session = Depends(get_db)
):
    start_time = datetime.now(timezone.utc) - timedelta(days=days)

    hour_bucket = func.date_trunc(
        "hour",
        HourlyOccupancySummary.hour_start
    )

    query = (
        db.query(
            hour_bucket.label("hour_start"),
            func.sum(
                HourlyOccupancySummary.occupied_minutes
            ).label("occupied_minutes"),
            func.sum(
                HourlyOccupancySummary.available_minutes
            ).label("available_minutes")
        )
        .join(
            Bay,
            HourlyOccupancySummary.bay_id == Bay.id
        )
        .filter(
            HourlyOccupancySummary.hour_start >= start_time,
            Bay.is_active == True
        )
    )

    if zone_id is not None:
        query = query.filter(Bay.zone_id == zone_id)

    results = (
        query
        .group_by(hour_bucket)
        .order_by(hour_bucket)
        .all()
    )

    history = []

    for row in results:
        occupied = row.occupied_minutes or 0
        available = row.available_minutes or 0
        total = occupied + available

        percentage = (
            round((occupied / total) * 100, 2)
            if total > 0 else 0
        )

        history.append({
            "hour_start": row.hour_start,
            "occupied_minutes": occupied,
            "available_minutes": available,
            "occupancy_percentage": percentage
        })

    return {
        "period_days": days,
        "zone_id": zone_id,
        "history": history
    }


@router.get("/live")
def get_live_occupancy(db: Session = Depends(get_db)):
    """Live occupancy per parking place, from the detection pipeline.

    bay_states holds the last confirmed state per (location, bay); the
    locations table is synced from locations.json (registry of record).
    """
    places = db.query(LocationRecord).order_by(LocationRecord.id).all()

    place_reports = []
    totals = {"occupied": 0, "empty": 0, "unknown": 0}
    last_updated = None

    for place in places:
        rows = (
            db.query(
                BayState.status,
                func.count(BayState.id)
            )
            .filter(BayState.location_id == place.id)
            .group_by(BayState.status)
            .all()
        )

        counts = {status: count for status, count in rows}
        occupied = counts.get("occupied", 0)
        empty = counts.get("empty", 0)
        unknown = counts.get("unknown", 0)
        total = occupied + empty + unknown

        place_last_updated = (
            db.query(func.max(BayState.updated_at))
            .filter(BayState.location_id == place.id)
            .scalar()
        )

        totals["occupied"] += occupied
        totals["empty"] += empty
        totals["unknown"] += unknown

        if place_last_updated is not None and (
            last_updated is None or place_last_updated > last_updated
        ):
            last_updated = place_last_updated

        place_reports.append({
            "location_id": place.id,
            "name": place.name,
            "total_bays": total,
            "occupied_bays": occupied,
            "empty_bays": empty,
            "unknown_bays": unknown,
            "occupancy_percentage": (
                round((occupied / total) * 100, 2) if total > 0 else 0
            ),
            "last_updated": place_last_updated.isoformat()
            if place_last_updated else None,
        })

    total_spaces = (
        totals["occupied"] + totals["empty"] + totals["unknown"]
    )

    return {
        "total_spaces": total_spaces,
        "occupied_bays": totals["occupied"],
        "empty_bays": totals["empty"],
        "unknown_bays": totals["unknown"],
        "occupancy_percentage": (
            round((totals["occupied"] / total_spaces) * 100, 2)
            if total_spaces > 0 else 0
        ),
        "last_updated": last_updated.isoformat() if last_updated else None,
        "places": place_reports,
    }


@router.get("/live/{location_id}")
def get_live_place_occupancy(
    location_id: int,
    db: Session = Depends(get_db)
):
    """Live per-bay occupancy of one parking place."""
    place = db.get(LocationRecord, location_id)

    if place is None:
        raise HTTPException(status_code=404, detail="Parking place not found")

    rows = (
        db.query(BayState)
        .filter(BayState.location_id == place.id)
        .order_by(BayState.bay_id)
        .all()
    )

    bay_types = bay_types_by_code(db, place.name)

    counts = {"occupied": 0, "empty": 0, "unknown": 0}
    bays = []

    for row in rows:
        status = row.status if row.status in counts else "unknown"
        counts[status] += 1

        bays.append({
            "bay_id": row.bay_id,
            "status": status,
            "bay_type": bay_types.get(row.bay_id),
            "updated_at": row.updated_at.isoformat()
            if row.updated_at else None,
        })

    total = len(rows)

    return {
        "location_id": place.id,
        "name": place.name,
        "total_bays": total,
        "occupied_bays": counts["occupied"],
        "empty_bays": counts["empty"],
        "unknown_bays": counts["unknown"],
        "occupancy_percentage": (
            round((counts["occupied"] / total) * 100, 2) if total > 0 else 0
        ),
        "last_updated": max(
            (row.updated_at for row in rows if row.updated_at),
            default=None
        ).isoformat() if rows else None,
        "bays": bays,
    }
