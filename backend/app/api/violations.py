
import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, defer

from app.database import get_db
from app.auth import require_admin_session
from app.models import Bay, LocationRecord, Violation, Zone

router = APIRouter(
    prefix="/violations",
    tags=["Violations"]
)

MAX_EVIDENCE_BYTES = 8 * 1024 * 1024
IMAGE_SIGNATURES = {
    "image/jpeg": lambda data: data.startswith(b"\xff\xd8\xff"),
    "image/png": lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"),
    "image/webp": lambda data: (
        len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    ),
}
VIOLATION_TYPES = {
    "overtime",
    "double_parking",
    "illegal_parking",
    "incorrect_occupancy_status",
}


@router.post("/complaints", status_code=201)
async def create_complaint(
    location_id: int = Form(...),
    bay_code: str = Form(..., min_length=1, max_length=30),
    license_plate: str = Form(..., min_length=2, max_length=20),
    violation_type: str = Form(...),
    evidence: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    normalized_plate = " ".join(license_plate.upper().split())
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9 -]{0,18}[A-Z0-9]", normalized_plate):
        raise HTTPException(
            status_code=422,
            detail="Enter a valid license plate using letters, numbers, spaces, or hyphens",
        )

    normalized_type = violation_type.strip().lower()
    if normalized_type not in VIOLATION_TYPES:
        raise HTTPException(
            status_code=422,
            detail=(
                "Violation type must be overtime, double_parking, illegal_parking, "
                "or incorrect_occupancy_status"
            ),
        )

    location = db.get(LocationRecord, location_id)
    if location is None:
        raise HTTPException(status_code=404, detail="Parking location not found")

    zone = db.scalar(
        select(Zone).where(
            Zone.name == location.name,
            Zone.is_active.is_(True),
        )
    )
    if zone is None:
        raise HTTPException(
            status_code=404,
            detail="No active admin zone matches this parking location",
        )

    normalized_bay_code = bay_code.strip().upper()
    bay = db.scalar(
        select(Bay).where(
            Bay.zone_id == zone.id,
            func.upper(Bay.bay_code) == normalized_bay_code,
            Bay.is_active.is_(True),
        )
    )
    if bay is None:
        raise HTTPException(
            status_code=404,
            detail=f"Parking bay {normalized_bay_code} was not found in {zone.name}",
        )

    content_type = (evidence.content_type or "").lower()
    signature_check = IMAGE_SIGNATURES.get(content_type)
    if signature_check is None:
        raise HTTPException(
            status_code=415,
            detail="Upload a JPEG, PNG, or WebP car image",
        )

    image_data = await evidence.read(MAX_EVIDENCE_BYTES + 1)
    if len(image_data) > MAX_EVIDENCE_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Car image must be 8 MB or smaller",
        )
    if not image_data or not signature_check(image_data):
        raise HTTPException(
            status_code=415,
            detail="The uploaded file is not a valid image of the selected type",
        )

    violation = Violation(
        bay_id=bay.id,
        violation_type=normalized_type,
        license_plate=normalized_plate,
        evidence_image=image_data,
        evidence_image_mime_type=content_type,
        detected_at=datetime.now(timezone.utc),
        review_status="pending",
    )
    db.add(violation)

    try:
        db.commit()
        db.refresh(violation)
    except SQLAlchemyError:
        db.rollback()
        raise

    return {
        "id": violation.id,
        "bay_code": bay.bay_code,
        "zone_name": zone.name,
        "license_plate": violation.license_plate,
        "violation_type": violation.violation_type,
        "review_status": violation.review_status,
        "evidence_image_url": f"/violations/{violation.id}/evidence",
    }


@router.get("/")
def get_violations(
    review_status: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _admin: str = Depends(require_admin_session),
):
    query = (
        select(
            Violation,
            Bay,
            Zone,
            Violation.evidence_image.is_not(None).label("has_evidence"),
        )
        .join(Bay, Violation.bay_id == Bay.id)
        .join(Zone, Bay.zone_id == Zone.id)
        .options(defer(Violation.evidence_image))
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
            "license_plate": violation.license_plate,
            "detected_at": violation.detected_at,
            "duration_minutes": violation.duration_minutes,
            "evidence_image_path": violation.evidence_image_path,
            "evidence_image_url": (
                f"/violations/{violation.id}/evidence" if has_evidence else None
            ),
            "review_status": violation.review_status,
            "remarks": violation.remarks
        }
        for violation, bay, zone, has_evidence in results
    ]


@router.get("/{violation_id}/evidence")
def get_violation_evidence(
    violation_id: int,
    db: Session = Depends(get_db),
    _admin: str = Depends(require_admin_session),
):
    violation = db.get(Violation, violation_id)
    if violation is None or violation.evidence_image is None:
        raise HTTPException(status_code=404, detail="Complaint evidence not found")

    content_type = violation.evidence_image_mime_type
    if content_type not in IMAGE_SIGNATURES:
        raise HTTPException(status_code=404, detail="Complaint evidence not found")

    return Response(
        content=violation.evidence_image,
        media_type=content_type,
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.patch("/{violation_id}/review")
def review_violation(
    violation_id: int,
    review_status: str = Query(...),
    remarks: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _admin: str = Depends(require_admin_session),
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
