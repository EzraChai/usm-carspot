from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_admin_session
from app.database import get_db
from app.models import SystemSetting, User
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
    db: Session = Depends(get_db),
    admin_email: str = Depends(require_admin_session)
):
    # Get the currently logged-in administrator
    admin = db.scalar(
        select(User).where(
            User.email == admin_email,
            User.role == "admin",
            User.is_active.is_(True)
        )
    )

    if admin is None:
        raise HTTPException(
            status_code=403,
            detail="Administrator not found"
        )

    # Get the shared system settings
    row = db.get(SystemSetting, SETTINGS_ROW_ID)

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="System settings row not found"
        )

    changes = settings_data.model_dump(
        exclude_unset=True,
        exclude_none=True
    )

    # Update settings
    for field, value in changes.items():
        setattr(row, field, value)

    # Record the administrator only when settings change
    if db.is_modified(row):
        row.changed_by = admin.id
        row.updated_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(row)

    return SystemSettings.model_validate(row)