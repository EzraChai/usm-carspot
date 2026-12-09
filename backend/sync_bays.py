"""One-off / repeatable sync: register every bay of a monitored parking
place in the admin `bays` table.

Reads the bay map of each location in locations.json (the registry of
record), matches the location to an admin zone by name, then upserts one
`bays` row per bay in the map. Live occupancy from `bay_states` seeds
`current_status` so the admin registry reflects the detection pipeline.

Run from backend/:
    .venv/bin/python sync_bays.py
"""
from pathlib import Path

import json

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Bay, BayState, Zone
from app.services.ai_engine import CONFIGS_DIR
from app.services.locations import load_locations

BAY_TYPE_GENERAL = 1  # bay_types.id for "General"


def load_map_bay_ids(location) -> list[str]:
    map_file = Path(CONFIGS_DIR) / location.map_name
    bays = json.loads(map_file.read_text())

    return sorted(bays.keys())


def sync_bays() -> None:
    with SessionLocal() as db:
        zones = {
            zone.name.strip().lower(): zone
            for zone in db.scalars(select(Zone)).all()
        }

        for location in load_locations().values():
            zone = zones.get(location.name.strip().lower())

            if zone is None:
                print(f"no admin zone for location {location.name!r} - skipped")
                continue

            bay_ids = load_map_bay_ids(location)

            live_states = {
                state.bay_id: state
                for state in db.scalars(
                    select(BayState).where(
                        BayState.location_id == location.id
                    )
                ).all()
            }

            existing = {
                bay.bay_code: bay
                for bay in db.scalars(
                    select(Bay).where(Bay.zone_id == zone.id)
                ).all()
            }

            created = 0
            updated = 0

            for bay_id in bay_ids:
                state = live_states.get(bay_id)
                status = (
                    "occupied" if state and state.status == "occupied"
                    else "free"
                )

                bay = existing.get(bay_id)

                if bay is None:
                    db.add(Bay(
                        zone_id=zone.id,
                        bay_type_id=BAY_TYPE_GENERAL,
                        bay_code=bay_id,
                        current_status=status,
                        status_changed_at=(
                            state.updated_at if state else None
                        ),
                        is_active=True,
                    ))
                    created += 1
                else:
                    bay.current_status = status
                    bay.status_changed_at = (
                        state.updated_at if state else bay.status_changed_at
                    )
                    updated += 1

            db.commit()

            print(
                f"{zone.name}: {len(bay_ids)} bays in map - "
                f"{created} created, {updated} updated"
            )


if __name__ == "__main__":
    sync_bays()
