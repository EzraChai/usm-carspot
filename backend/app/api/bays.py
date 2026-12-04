import asyncio
import json
import time

import cv2
import numpy as np
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse

from app.services.detector import available_maps, detect_occupancy, load_bays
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
        return location, get_monitor(location.video, location.map_name)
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

    deadline = time.monotonic() + STATUS_WAIT_TIMEOUT
    while time.monotonic() < deadline:
        if monitor.finished or all(
            tracker.stable is not None for tracker in monitor.filters.values()
        ):
            break
        await asyncio.sleep(0.25)

    return {
        "location": {"id": location.id, "name": location.name},
        "video": monitor.video_path.name,
        "seconds": round(monitor.current_seconds, 1),
        "bays": monitor.snapshot(),
    }


@router.post("/{location_id}/occupancy")
def get_occupancy(location_id: int, image: UploadFile = File(...)):
    location = _get_location_or_404(location_id)
    content = image.file.read()
    frame = cv2.imdecode(np.frombuffer(content, np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid image")

    try:
        bays = load_bays(location.map_name)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    height, width = frame.shape[:2]
    for bay_id, (polygon, _) in bays.items():
        if (polygon < 0).any() or (polygon >= (width, height)).any():
            raise HTTPException(
                status_code=400,
                detail=f"{bay_id} coordinates are outside the image. "
                "Use its matching bay map and resolution.",
            )

    try:
        return detect_occupancy(frame, bays)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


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
