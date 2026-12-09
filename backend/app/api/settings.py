
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import SystemSetting
from app.schemas import SystemSettings, SystemSettingsUpdate

router = APIRouter(prefix="/settings", tags=["settings"])

# The settings table holds exactly one row (id = 1).
SETTINGS_ROW_ID = 1


def load_settings(db: Session) -> SystemSettings:
    row = db.get(SystemSetting, SETTINGS_ROW_ID)

    if row is None:
        row = SystemSetting(id=SETTINGS_ROW_ID)
        db.add(row)
        db.commit()
        db.refresh(row)

    return SystemSettings.model_validate(row)


# Get the persisted administration settings
@router.get("/", response_model=SystemSettings)
def get_settings(db: Session = Depends(get_db)):
    return load_settings(db)


# Update (part of) the administration settings
@router.put("/", response_model=SystemSettings)
def update_settings(
    settings_data: SystemSettingsUpdate,
    db: Session = Depends(get_db)
):
    row = db.scalars(
        select(SystemSetting).where(SystemSetting.id == SETTINGS_ROW_ID)
    ).first()

    if row is None:
        row = SystemSetting(id=SETTINGS_ROW_ID)
        db.add(row)

    changes = settings_data.model_dump(exclude_unset=True)

    for field, value in changes.items():
        setattr(row, field, value)

    db.commit()
    db.refresh(row)

    return SystemSettings.model_validate(row)
