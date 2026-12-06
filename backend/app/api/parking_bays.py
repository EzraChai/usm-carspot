
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Bay, BayType, Zone
from app.schemas import (
    BayCreate,
    BayUpdate,
    BayResponse,
    BayTypeResponse,
)

router = APIRouter(prefix="/parking-bays", tags=["parking-bays"])


# Get all parking bays, optionally filtered by zone
@router.get("/", response_model=list[BayResponse])
def get_parking_bays(
    zone_id: int | None = None,
    db: Session = Depends(get_db)
):
    query = select(Bay).order_by(Bay.id)

    if zone_id is not None:
        query = query.where(Bay.zone_id == zone_id)

    return db.scalars(query).all()


# Get all parking bay categories
@router.get("/types", response_model=list[BayTypeResponse])
def get_bay_types(db: Session = Depends(get_db)):
    return db.scalars(
        select(BayType).order_by(BayType.id)
    ).all()


# Create a parking bay
@router.post("/", response_model=BayResponse, status_code=201)
def create_parking_bay(
    bay_data: BayCreate,
    db: Session = Depends(get_db)
):
    zone = db.get(Zone, bay_data.zone_id)
    bay_type = db.get(BayType, bay_data.bay_type_id)

    if zone is None:
        raise HTTPException(status_code=404, detail="Zone not found")

    if bay_type is None:
        raise HTTPException(status_code=404, detail="Bay type not found")

    bay = Bay(
        zone_id=bay_data.zone_id,
        bay_type_id=bay_data.bay_type_id,
        bay_code=bay_data.bay_code.strip(),
    )

    if not bay.bay_code:
        raise HTTPException(status_code=422, detail="Bay code cannot be empty")

    db.add(bay)

    try:
        db.commit()
        db.refresh(bay)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A bay with this code already exists in this zone"
        )

    return bay


# Update a parking bay
@router.patch("/{bay_id}", response_model=BayResponse)
def update_parking_bay(
    bay_id: int,
    bay_data: BayUpdate,
    db: Session = Depends(get_db)
):
    bay = db.get(Bay, bay_id)

    if bay is None:
        raise HTTPException(status_code=404, detail="Parking bay not found")

    changes = bay_data.model_dump(exclude_unset=True)

    if "zone_id" in changes:
        if changes["zone_id"] is None or db.get(Zone, changes["zone_id"]) is None:
            raise HTTPException(status_code=404, detail="Zone not found")

    if "bay_type_id" in changes:
        if changes["bay_type_id"] is None or db.get(BayType, changes["bay_type_id"]) is None:
            raise HTTPException(status_code=404, detail="Bay type not found")

    if "bay_code" in changes:
        if changes["bay_code"] is None or not changes["bay_code"].strip():
            raise HTTPException(status_code=422, detail="Bay code cannot be empty")
        changes["bay_code"] = changes["bay_code"].strip()

    for field, value in changes.items():
        setattr(bay, field, value)

    try:
        db.commit()
        db.refresh(bay)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A bay with this code already exists in this zone"
        )

    return bay
