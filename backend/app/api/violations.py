
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.database import get_db
from app.models import Violation, Bay, Zone

router = APIRouter(
    prefix="/violations",
    tags=["Violations"]
)


@router.get("/")
def get_violations(
    review_status: str | None = Query(default=None),
    db: Session = Depends(get_db)
):
    query = (
        select(Violation, Bay, Zone)
        .join(Bay, Violation.bay_id == Bay.id)
        .join(Zone, Bay.zone_id == Zone.id)
        .order_by(Violation.detected_at.desc())
    )

    if review_status:
        query = query.where(
            Violation.review_status == review_status
        )

    results = db.execute(query).all()

    return [
        {
            "id": violation.id,
            "bay_id": bay.id,
            "bay_code": bay.bay_code,
            "zone_name": zone.name,
            "violation_type": violation.violation_type,
            "detected_at": violation.detected_at,
            "duration_minutes": violation.duration_minutes,
            "evidence_image_path": violation.evidence_image_path,
            "review_status": violation.review_status,
            "remarks": violation.remarks
        }
        for violation, bay, zone in results
    ]


@router.patch("/{violation_id}/review")
def review_violation(
    violation_id: int,
    review_status: str = Query(...),
    remarks: str | None = Query(default=None),
    db: Session = Depends(get_db)
):
    if review_status not in ["confirmed", "dismissed"]:
        raise HTTPException(
            status_code=400,
            detail="Review status must be confirmed or dismissed"
        )

    violation = db.get(Violation, violation_id)

    if not violation:
        raise HTTPException(
            status_code=404,
            detail="Violation not found"
        )

    violation.review_status = review_status
    violation.remarks = remarks

    db.commit()
    db.refresh(violation)

    return {
        "message": "Violation review updated successfully",
        "id": violation.id,
        "review_status": violation.review_status,
        "remarks": violation.remarks
    }
