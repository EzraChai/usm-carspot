
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Zone
from app.schemas import ZoneCreate, ZoneUpdate, ZoneResponse

router = APIRouter(prefix="/zones", tags=["zones"])


# Get all parking zones
@router.get("/", response_model=list[ZoneResponse])
def get_zones(db: Session = Depends(get_db)):
    return db.scalars(
        select(Zone).order_by(Zone.id)
    ).all()


# Add a parking zone
@router.post("/", response_model=ZoneResponse, status_code=201)
def create_zone(
    zone_data: ZoneCreate,
    db: Session = Depends(get_db)
):
    zone = Zone(
        name=zone_data.name.strip(),
        description=zone_data.description
    )

    if not zone.name:
        raise HTTPException(status_code=422, detail="Zone name cannot be empty")

    db.add(zone)

    try:
        db.commit()
        db.refresh(zone)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A zone with this name already exists"
        )

    return zone


# Edit or deactivate a parking zone
@router.patch("/{zone_id}", response_model=ZoneResponse)
def update_zone(
    zone_id: int,
    zone_data: ZoneUpdate,
    db: Session = Depends(get_db)
):
    zone = db.get(Zone, zone_id)

    if zone is None:
        raise HTTPException(status_code=404, detail="Zone not found")

    changes = zone_data.model_dump(exclude_unset=True)

    if "name" in changes:
        if changes["name"] is None or not changes["name"].strip():
            raise HTTPException(
                status_code=422,
                detail="Zone name cannot be empty"
            )
        changes["name"] = changes["name"].strip()

    for field, value in changes.items():
        setattr(zone, field, value)

    try:
        db.commit()
        db.refresh(zone)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A zone with this name already exists"
        )

    return zone
