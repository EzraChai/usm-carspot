"""Timeline-paced occupancy monitoring on top of the validated AI engine.

One shared monitor per (video, map) pair processes the clip at 2 samples per
second with the engine's matcher, per-bay confidence floors, manoeuvre grace
and temporal filter, and broadcasts confirmed `initial`/`changed`/`done`
events to SSE subscribers in sync with the video clock. Masked bays stay
`unknown`. Camera alignment is tracked continuously and reported through the
status API.

The model is shared process-wide (app.services.ai_engine) - one YOLO instance
for every monitor, serialised by a lock, never one per SSE client.
"""
import asyncio
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

from app.services import ai_engine
from app.services import persistence

SAMPLE_INTERVAL = 0.5
ALIGNMENT_PERSIST_SECONDS = 30.0


class OccupancyMonitor:
    """Process one video on its own timeline and broadcast confirmed bay
    events to subscribers, using the validated engine for all detection."""

    def __init__(self, video_path, map_name, predict_fn=None, location=None,
                 persist_engine=None):
        self.video_path = Path(video_path)
        self.map_name = map_name
        self.config = ai_engine.load_engine_config(
            ai_engine.CONFIGS_DIR / map_name)
        self.bays = self.config["bays"]
        self.masked_bays = self.config["masked_bays"]
        self.active_bays = [bay for bay in self.bays if bay not in self.masked_bays]
        self.filters = {bay_id: ai_engine.OccupancyFilter() for bay_id in self.bays}
        self._active_match_bays = {bay: self.bays[bay] for bay in self.active_bays}
        self._recent = ai_engine.RecentOccupancy(self.config["grace_samples"])
        self._alignment = ai_engine.AlignmentMonitor(
            self.bays, anchor_height=self.config["anchor_height"])
        # predict_fn (tests): frame -> (boxes Nx4, confidences). None: engine.
        self._predict_fn = predict_fn
        self.location = location
        self._persist_engine = persist_engine
        self.finished = False
        self.current_seconds = 0.0
        self._last_alignment_check = None
        self._loop = None
        self._subscribers = set()
        self._subscriber_lock = threading.Lock()
        self._started = threading.Event()

    # -- lifecycle ---------------------------------------------------------

    def ensure_started(self) -> None:
        """Start processing from an async context if not running."""
        self._loop = asyncio.get_running_loop()
        if not self._started.is_set():
            self._started.set()
            if self.location is not None and self._persist_engine is not None:
                persistence.sync_location(self._persist_engine, self.location)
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

    def unsubscribe(self, queue) -> None:
        with self._subscriber_lock:
            self._subscribers.discard(queue)

    def snapshot(self) -> dict[str, str]:
        """Current confirmed status per bay; masked bays stay `unknown`."""
        return {
            bay_id: "unknown" if tracker.stable is None
            else ("occupied" if tracker.stable else "empty")
            for bay_id, tracker in self.filters.items()
        }

    def alignment_info(self) -> dict:
        """Live camera alignment for operators (engine AlignmentMonitor)."""
        result = self._alignment.status()
        return {
            "status": result["status"],
            "ratio": result.get("ratio"),
            "identity_offset": result.get("identity_mean_offset"),
            "sufficient_evidence": result["status"] != "insufficient-evidence",
            "samples": result.get("video_samples", 0),
            "last_check": self._last_alignment_check,
        }

    # -- internals ---------------------------------------------------------

    def _emit(self, payload: dict) -> None:
        with self._subscriber_lock:
            subscribers = list(self._subscribers)
        for queue in subscribers:
            self._loop.call_soon_threadsafe(queue.put_nowait, payload)

    def _detections(self, frame, model):
        if self._predict_fn is not None:
            return self._predict_fn(frame)
        result = ai_engine.predict(model, frame, self.config["inference_confidence"])
        return result.boxes.xyxy.cpu().numpy(), result.boxes.conf.cpu().numpy()

    def _persist_event(self, payload: dict) -> None:
        if self.location is None or self._persist_engine is None:
            return
        persistence.record_event(
            self._persist_engine, self.location.id, payload["bay"], payload["event"],
            payload["status"], payload["seconds"])

    def _run(self) -> None:
        cap = cv2.VideoCapture(str(self.video_path))
        model = None
        try:
            if not cap.isOpened():
                self._emit({"event": "error", "detail": f"Could not open {self.video_path}"})
                return
            fps = cap.get(cv2.CAP_PROP_FPS)
            if not np.isfinite(fps) or fps <= 0:
                self._emit({"event": "error", "detail": "Could not read the video's frame rate."})
                return
            if self._predict_fn is None:
                model = ai_engine.get_engine_model()
                # Warm the model before starting the pacing clock so the
                # first occupancy events are not delayed by one-off load and
                # session-creation cost.
                ai_engine.predict(model, np.zeros((64, 64, 3), np.uint8),
                                  self.config["inference_confidence"])

            frame_number = 0
            next_sample_time = 0.0
            started = time.monotonic()
            # First alignment persist only once the monitor has enough
            # samples for a meaningful verdict (avoid premature
            # insufficient-evidence rows overriding a final result).
            next_alignment_persist = ALIGNMENT_PERSIST_SECONDS

            while cap.grab():
                seconds = frame_number / fps
                frame_number += 1
                if seconds < next_sample_time:
                    continue
                next_sample_time += SAMPLE_INTERVAL

                ok, frame = cap.retrieve()
                if not ok:
                    # Unreadable sample: hold state, never emit empty events.
                    for tracker in self.filters.values():
                        tracker.update(None)
                    continue

                boxes, confidences = self._detections(frame, model)
                self._alignment.observe(seconds, boxes, confidences)
                self._last_alignment_check = datetime.now(timezone.utc).isoformat()

                previous = self._recent.eligible() & set(self.active_bays)
                occupied = ai_engine.match_occupancy(
                    boxes, confidences, self.config, previous)
                occupied = {bay for bay in occupied if bay in self._active_match_bays}
                self._recent.update(occupied)

                confirmed = []
                for bay_id in self.active_bays:
                    event = self.filters[bay_id].update(bay_id in occupied)
                    if event:
                        confirmed.append({
                            "event": event,
                            "bay": bay_id,
                            "status": "occupied" if self.filters[bay_id].stable else "empty",
                            "seconds": round(seconds, 1),
                        })

                # Pace events to the video timeline.
                lag = (started + seconds) - time.monotonic()
                if lag > 0:
                    time.sleep(lag)
                self.current_seconds = seconds

                for payload in confirmed:
                    self._emit(payload)
                    self._persist_event(payload)

                if seconds >= next_alignment_persist:
                    next_alignment_persist = seconds + ALIGNMENT_PERSIST_SECONDS
                    info = self.alignment_info()
                    if self.location is not None and self._persist_engine is not None:
                        persistence.record_alignment(
                            self._persist_engine, self.location.id, info["status"],
                            info["ratio"], info["identity_offset"])

            lag = (started + frame_number / fps) - time.monotonic()
            if lag > 0:
                time.sleep(lag)
            info = self.alignment_info()
            if self.location is not None and self._persist_engine is not None:
                persistence.record_alignment(
                    self._persist_engine, self.location.id, info["status"],
                    info["ratio"], info["identity_offset"])
            self._emit({"event": "done", "video": self.video_path.name})
        finally:
            if cap is not None:
                cap.release()
            self.finished = True
            _release_monitor(self)


_monitors: dict[tuple[str, str], OccupancyMonitor] = {}
_registry_lock = threading.Lock()


def _release_monitor(monitor: OccupancyMonitor) -> None:
    """Drop a finished monitor from the registry so it can be garbage
    collected instead of being retained indefinitely."""
    with _registry_lock:
        key = (str(monitor.video_path.resolve()), monitor.map_name)
        if _monitors.get(key) is monitor:
            del _monitors[key]


def get_monitor(video_path, map_name, predict_fn=None, location=None,
                persist_engine=None) -> OccupancyMonitor:
    """One shared monitor per (video, map): concurrent requests join the
    running monitor instead of starting duplicate inference loops."""
    key = (str(Path(video_path).resolve()), map_name)
    with _registry_lock:
        monitor = _monitors.get(key)
        if monitor is None or monitor.finished:
            monitor = OccupancyMonitor(video_path, map_name, predict_fn=predict_fn,
                                       location=location, persist_engine=persist_engine)
            _monitors[key] = monitor
        return monitor
