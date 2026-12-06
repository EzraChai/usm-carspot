import asyncio
import threading
import time
from pathlib import Path

import cv2
import numpy as np

from app.services.detector import find_occupied_bays, load_bays, predict_car_boxes

import logging

from app.database import SessionLocal
from app.models import Bay, Zone

SAMPLE_INTERVAL = 0.5

logger = logging.getLogger(__name__)


class OccupancyFilter:
    """Keep one filter per parking bay across video frames."""

    def __init__(self):
        self.stable = None
        self.candidate = None
        self.count = 0

    def update(self, occupied):
        """Return 'initial' or 'changed' when a status is confirmed."""
        if occupied is None:
            self.candidate = None
            self.count = 0
            return None

        if occupied == self.candidate:
            self.count += 1
        else:
            self.candidate = occupied
            self.count = 1

        if self.count < 3 or self.stable == occupied:
            return None

        event = "initial" if self.stable is None else "changed"
        self.stable = occupied
        return event

def update_database_status(zone_name: str, bay_code: str, status: str):
    db = SessionLocal()

    try:
        bay = (
            db.query(Bay)
            .join(Zone, Bay.zone_id == Zone.id)
            .filter(
                Zone.name == zone_name,
                Bay.bay_code == bay_code
            )
            .first()
        )

        if bay is None:
            logger.warning(
                "Parking bay %s not found in zone %s",
                bay_code,
                zone_name
            )
            return

        bay.current_status = status
        db.commit()

        logger.info(
            "Updated %s in %s to %s",
            bay_code,
            zone_name,
            status
        )

    except Exception:
        db.rollback()
        logger.exception(
            "Failed to update %s in zone %s",
            bay_code,
            zone_name
        )

    finally:
        db.close()

class OccupancyMonitor:
    """Process one video on its own timeline and broadcast confirmed
    bay events to subscribers."""

    def __init__(self, video_path, map_name, zone_name, predict_fn=None):
        self.video_path = Path(video_path)
        self.zone_name = zone_name
        self.bays = load_bays(map_name)
        self.predict = predict_fn or predict_car_boxes
        self.filters = {bay_id: OccupancyFilter() for bay_id in self.bays}
        self.finished = False
        self.current_seconds = 0.0
        self._loop = None
        self._subscribers = set()
        self._subscriber_lock = threading.Lock()
        self._started = threading.Event()

    def ensure_started(self) -> None:
        """Start processing from an async context if not running."""
        self._loop = asyncio.get_running_loop()
        if not self._started.is_set():
            self._started.set()
            thread = threading.Thread(
                target=self._run, daemon=True, name=f"occupancy-{self.video_path.name}"
            )
            thread.start()

    def subscribe(self) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue()
        with self._subscriber_lock:
            self._subscribers.add(queue)
        self.ensure_started()
        return queue

    def snapshot(self) -> dict[str, str]:
        """Current confirmed status per bay, at the video's current time."""
        return {
            bay_id: "unknown" if tracker.stable is None
            else ("occupied" if tracker.stable else "empty")
            for bay_id, tracker in self.filters.items()
        }

    def unsubscribe(self, queue) -> None:
        with self._subscriber_lock:
            self._subscribers.discard(queue)

    def _emit(self, payload: dict) -> None:
        with self._subscriber_lock:
            subscribers = list(self._subscribers)
        for queue in subscribers:
            self._loop.call_soon_threadsafe(queue.put_nowait, payload)

    def _run(self) -> None:
        cap = cv2.VideoCapture(str(self.video_path))
        try:
            if not cap.isOpened():
                self._emit(
                    {"event": "error", "detail": f"Could not open {self.video_path}"}
                )
                return

            fps = cap.get(cv2.CAP_PROP_FPS)
            if not np.isfinite(fps) or fps <= 0:
                self._emit(
                    {"event": "error", "detail": "Could not read the video's frame rate."}
                )
                return

            frame_number = 0
            next_sample_time = 0.0
            started = time.monotonic()

            while cap.grab():
                seconds = frame_number / fps
                frame_number += 1
                if seconds < next_sample_time:
                    continue
                next_sample_time += SAMPLE_INTERVAL

                ok, frame = cap.retrieve()
                if not ok:
                    for tracker in self.filters.values():
                        tracker.update(None)
                    continue

                car_boxes = self.predict(frame)
                occupied = find_occupied_bays(car_boxes, self.bays)
                confirmed = []
                for bay_id in self.bays:
                    event = self.filters[bay_id].update(bay_id in occupied)
                    if event:
                        confirmed.append(
                            {
                                "event": event,
                                "bay": bay_id,
                                "status": "occupied" if self.filters[bay_id].stable else "empty",
                                "seconds": round(seconds, 1),
                            }
                        )

                lag = (started + seconds) - time.monotonic()
                if lag > 0:
                    time.sleep(lag)
                self.current_seconds = seconds

                for payload in confirmed:
                    database_status = ("occupied" if payload["status"] == "occupied" else "free")
                    update_database_status(self.zone_name, payload["bay"], database_status)
                    self._emit(payload)

            lag = (started + frame_number / fps) - time.monotonic()
            if lag > 0:
                time.sleep(lag)
            self._emit({"event": "done", "video": self.video_path.name})
        finally:
            cap.release()
            self.finished = True


_monitors: dict[tuple[str, str, str], OccupancyMonitor] = {}
_registry_lock = threading.Lock()


def get_monitor(video_path, map_name, zone_name, predict_fn=None):
    key = (
        str(Path(video_path).resolve()),
        map_name,
        zone_name
    )

    with _registry_lock:
        monitor = _monitors.get(key)

        if monitor is None or monitor.finished:
            monitor = OccupancyMonitor(
                video_path,
                map_name,
                zone_name,
                predict_fn=predict_fn
            )
            _monitors[key] = monitor

        return monitor
