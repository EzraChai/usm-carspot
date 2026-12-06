from datetime import datetime, timedelta, timezone

from fastapi import Query
from app.models import HourlyOccupancySummary
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, case

from app.database import get_db
from app.models import Bay, Zone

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
