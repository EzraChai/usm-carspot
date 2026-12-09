
import json
import os
from dataclasses import dataclass
from pathlib import Path

from app.services.detector import AI_ENGINE_DIR

PROJECT_ROOT = AI_ENGINE_DIR.parent

LOCATIONS_FILE = Path(
    os.getenv(
        "LOCATIONS_CONFIG",
        Path(__file__).resolve().parents[2] / "locations.json"
    )
)


@dataclass(frozen=True)
class Location:
    id: int
    name: str
    zone_name: str
    video: Path
    map_name: str


def load_locations() -> dict[int, Location]:
    if not LOCATIONS_FILE.exists():
        return {}

    entries = json.loads(
        LOCATIONS_FILE.read_text(encoding="utf-8")
    )

    locations = {}

    for entry in entries:
        location_id = int(entry["id"])

        video = Path(entry["video"])

        if not video.is_absolute():
            video = PROJECT_ROOT / video

        locations[location_id] = Location(
            id=location_id,
            name=entry.get("name", f"Location {location_id}"),
            zone_name=entry.get(
                "zone_name",
                entry.get("name", f"Location {location_id}")
            ),
            video=video,
            map_name=entry["map"],
        )

    return locations


def list_locations() -> list[dict]:
    return [
        {
            "id": location.id,
            "name": location.name,
            "zone_name": location.zone_name,
            "video": location.video.name,
            "map": location.map_name,
        }
        for location in load_locations().values()
    ]


def get_location(location_id: int) -> Location:
    locations = load_locations()

    if location_id not in locations:
        raise LookupError(
            f"Unknown location {location_id}. Available: "
            + ", ".join(str(key) for key in locations)
            or "none configured"
        )

    return locations[location_id]
