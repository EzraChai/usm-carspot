import asyncio
import json
import time

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.database import engine as database_engine
from app.services.bay_registry import bay_types_for_location
from app.services.detector import available_maps
from app.services.locations import get_location, list_locations
from app.services.occupancy_monitor import get_monitor

router = APIRouter(prefix="/bays", tags=["bays"])

STATUS_WAIT_TIMEOUT = 8.0


@router.get("/locations")
def get_locations():
    return {"locations": list_locations(), "maps": available_maps()}


def _get_location_or_404(location_id: int):
    try:
        return get_location(location_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def _get_monitor_or_error(location_id: int):
    location = _get_location_or_404(location_id)
    if not location.video.is_file():
        raise HTTPException(status_code=404, detail=f"Video not found: {location.video}")
    try:
        return location, get_monitor(location.video, location.map_name,
                                     location=location, persist_engine=database_engine)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{location_id}/status")
async def bay_status(location_id: int):
    """Snapshot of the bays' occupancy at the video's current timeline
    position. Starts the monitor if it is not running yet, and waits
    briefly for the initial states to settle."""
    location, monitor = _get_monitor_or_error(location_id)
    monitor.ensure_started()

    # Wait for the *active* bays to confirm their initial state. Masked bays
    # stay "unknown" by design, so including them would make every request
    # wait out the full timeout.
    active_bays = [bay for bay in monitor.filters if bay not in monitor.masked_bays]
    deadline = time.monotonic() + STATUS_WAIT_TIMEOUT
    while time.monotonic() < deadline:
        if monitor.finished or all(
            monitor.filters[bay].stable is not None for bay in active_bays
        ):
            break
        await asyncio.sleep(0.25)

    return {
        "location": {"id": location.id, "name": location.name},
        "video": monitor.video_path.name,
        "seconds": round(monitor.current_seconds, 1),
        "bays": monitor.snapshot(),
        # Bay categories from the admin registry (General / Staff / OKU),
        # keyed by bay code. Empty when the registry has no match.
        "bay_types": bay_types_for_location(location.name),
        # Compatibility note: occupancy is served even when alignment is
        # degraded, but never silently - the flag below lets operators (and
        # clients) distrust the states until the camera is re-calibrated.
        "alignment": monitor.alignment_info(),
    }


def _sse(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload)}\n\n"


@router.get("/{location_id}/events")
async def stream_events(location_id: int):
    location, monitor = _get_monitor_or_error(location_id)
    queue = monitor.subscribe()

    async def event_stream():
        try:
            yield _sse(
                "hello",
                {
                    "location": {"id": location.id, "name": location.name},
                    "video": monitor.video_path.name,
                    "bays": list(monitor.bays),
                    "masked_bays": sorted(monitor.masked_bays),
                    "alignment": monitor.alignment_info(),
                },
            )
            yield "retry: 3000\n\n"
            while True:
                payload = await queue.get()
                event = payload.get("event", "message")
                yield _sse(event, payload)
                if event in ("done", "error"):
                    break
        finally:
            monitor.unsubscribe(queue)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
