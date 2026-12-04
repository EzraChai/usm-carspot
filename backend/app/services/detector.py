import json
import os
import threading
from pathlib import Path

import cv2
import numpy as np

AI_ENGINE_DIR = Path(
    os.getenv("AI_ENGINE_DIR", Path(__file__).resolve().parents[3] / "ai-engine")
)
CONFIGS_DIR = AI_ENGINE_DIR / "configs"
DEFAULT_MAP = "bays-second.json"
MIN_BAY_COVERAGE = 0.70
MIN_ROOF_EXTENSION = 15.0
MIN_BUMPER_CAR_COVERAGE = 0.10
MIN_CENTER_CAR_COVERAGE = 0.18
MIN_CENTER_WIDTH_COVERAGE = 0.82

_model = None
_model_lock = threading.RLock()


def model_weights_path() -> Path:
    backend_dir = Path(__file__).resolve().parents[2]
    candidates = [
        backend_dir / "yolov8n.pt",
        AI_ENGINE_DIR / "yolov8n.pt",
        AI_ENGINE_DIR / "models" / "yolov8n.pt",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def available_maps() -> list[str]:
    return sorted(path.name for path in CONFIGS_DIR.glob("*.json"))


def get_model():
    global _model
    with _model_lock:
        if _model is None:
            from ultralytics import YOLO

            weights = model_weights_path()
            if not weights.exists():
                raise FileNotFoundError(f"YOLO weights not found: {weights}")
            _model = YOLO(str(weights))
        return _model


def load_bays(map_name: str) -> dict[str, tuple[np.ndarray, float]]:
    maps = available_maps()
    if map_name not in maps:
        raise FileNotFoundError(
            f"Unknown bay map '{map_name}'. Available: {', '.join(maps)}"
        )
    bay_points = json.loads((CONFIGS_DIR / map_name).read_text(encoding="utf-8"))
    bays = {}
    for bay_id, corners in bay_points.items():
        polygon = np.array(corners, dtype=np.float32)
        area = cv2.contourArea(polygon)
        if area <= 0 or not cv2.isContourConvex(polygon):
            raise ValueError(f"Check the four corners of {bay_id} in {map_name}")
        bays[bay_id] = (polygon, area)
    if not bays:
        raise ValueError(f"No bays in {map_name}")
    return bays


def find_occupied_bays(car_boxes: np.ndarray, bays: dict) -> set[str]:
    """A car is matched to the bay its bumper (ground contact, the
    bottom-center of its box) lands in. Failing that, a wide box that
    spans the bay and is centered on it (merged detections) also
    matches. Both require the box to rise well above the bay's far
    line, so cars in rows or lanes behind a bay do not match it."""
    occupied_bays = set()

    for x1, y1, x2, y2 in car_boxes:
        car = np.array(
            [[x1, y1], [x2, y1], [x2, y2], [x1, y2]],
            dtype=np.float32,
        )
        car_area = cv2.contourArea(car)
        anchor = (float((x1 + x2) / 2), float(y2 - 0.1 * (y2 - y1)))
        center = (float((x1 + x2) / 2), float((y1 + y2) / 2))

        bumper_bays = set()
        center_bays = set()
        for bay_id, (polygon, area) in bays.items():
            overlap, _ = cv2.intersectConvexConvex(polygon, car)
            bay_coverage = overlap / area
            car_coverage = overlap / car_area
            if bay_coverage < MIN_BAY_COVERAGE:
                continue

            bay_top = polygon[:, 1].min()
            if bay_top - y1 < MIN_ROOF_EXTENSION:
                continue

            if (
                cv2.pointPolygonTest(polygon, anchor, False) > 0
                and car_coverage >= MIN_BUMPER_CAR_COVERAGE
            ):
                bumper_bays.add(bay_id)

            bay_left = polygon[:, 0].min()
            bay_right = polygon[:, 0].max()
            width_coverage = (min(x2, bay_right) - max(x1, bay_left)) / (bay_right - bay_left)
            if (
                cv2.pointPolygonTest(polygon, center, False) > 0
                and car_coverage >= MIN_CENTER_CAR_COVERAGE
                and width_coverage >= MIN_CENTER_WIDTH_COVERAGE
            ):
                center_bays.add(bay_id)

        occupied_bays |= bumper_bays or center_bays

    return occupied_bays


def predict_car_boxes(frame) -> np.ndarray:
    with _model_lock:
        result = get_model().predict(frame, imgsz=1280, classes=[2], verbose=False)[0]
    return result.boxes.xyxy.cpu().numpy()


def detect_occupancy(frame, bays: dict) -> dict[str, str]:
    car_boxes = predict_car_boxes(frame)
    occupied = find_occupied_bays(car_boxes, bays)
    return {bay_id: "occupied" if bay_id in occupied else "empty" for bay_id in bays}
