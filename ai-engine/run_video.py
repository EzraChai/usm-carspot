import argparse
import json
import sys
import tomllib
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from occupancy_filter import OccupancyFilter, RecentOccupancy


root = Path(__file__).resolve().parent
video_path = root / "data" / "indah kembara" / "video_2026-12-03_23-56-47.mp4"
map_path = root / "configs" / "bays-second.json"

def load_bays(map_path):
    bay_points = json.loads(map_path.read_text(encoding="utf-8"))
    settings_path = map_path.with_suffix(".toml")
    if settings_path.exists():
        with settings_path.open("rb") as config:
            settings = tomllib.load(config)
        default = settings.get("default_coverage", 0.50)
        overrides = settings.get("bay_coverage", {})
        if set(overrides) - set(bay_points):
            raise ValueError(f"Unknown bay ID in {settings_path}")
    else:
        # Preserve the thresholds used by the original camera maps.
        default, overrides = 0.50, {"A02": 0.25}
    bays = {}
    for bay_id, corners in bay_points.items():
        polygon = np.array(corners, dtype=np.float32)
        area = cv2.contourArea(polygon)
        if area <= 0 or not cv2.isContourConvex(polygon):
            raise ValueError(f"Check the four corners of {bay_id} in {map_path.name}")
        minimum = overrides.get(bay_id, default)
        if type(minimum) not in (int, float) or not 0 < minimum <= 1:
            raise ValueError(f"Invalid coverage for {bay_id}: {minimum}")
        bays[bay_id] = (polygon, area, minimum)
    if not bays:
        raise ValueError(f'No bays in {map_path}')
    return bays


def load_anchor_height(map_path):
    """Optional per-camera anchor height (TOML key `anchor_height`, default 0.90).

    Experiments on the clip-4 camera show 0.95 halves the frame-to-frame flip
    rate while converging to the same bay states; 0.90 keeps the original
    behaviour, so existing configurations are unaffected until they opt in.
    """
    settings_path = map_path.with_suffix(".toml")
    if settings_path.exists():
        with settings_path.open("rb") as config:
            settings = tomllib.load(config)
        value = settings.get("anchor_height", 0.90)
        if type(value) not in (int, float) or not 0 < value <= 1:
            raise ValueError(f"Invalid anchor_height in {settings_path}: {value}")
        return float(value)
    return 0.90


def load_grace_samples(map_path):
    """Optional per-camera manoeuvring grace (TOML key `grace_samples`).

    A bay stays eligible for the loose strip match for this many samples after
    its last raw occupancy (samples arrive at 2 per second). Default 6 (~3 s),
    bounding the previously unbounded eligibility that let a bay stay
    manoeuvre-eligible forever after its first confirmed occupancy.
    """
    settings_path = map_path.with_suffix(".toml")
    if settings_path.exists():
        with settings_path.open("rb") as config:
            settings = tomllib.load(config)
        value = settings.get("grace_samples", 6)
        if type(value) is not int or value < 0:
            raise ValueError(f"Invalid grace_samples in {settings_path}: {value}")
        return value
    return 6


def load_centered_coverage(map_path):
    """Optional per-camera coverage floor for anchor-centred matches (TOML key
    `centered_coverage`).

    Ground-truth evaluation (8 labelled frames, 184 bay labels) showed the bay
    coverage threshold is the main false-negative source for far, partially
    occluded bays (L-row, B07): a correctly anchored car fails the 0.30 gate
    because its small box barely overlaps the flat bay polygon. When set, a
    vehicle whose ground-contact anchor is inside the bay needs only this much
    coverage. Absent (default) keeps the original full-threshold behaviour.
    """
    settings_path = map_path.with_suffix(".toml")
    if settings_path.exists():
        with settings_path.open("rb") as config:
            settings = tomllib.load(config)
        if "centered_coverage" not in settings:
            return None
        value = settings["centered_coverage"]
        if type(value) not in (int, float) or not 0 <= value <= 1:
            raise ValueError(f"Invalid centered_coverage in {settings_path}: {value}")
        return float(value)
    return None


def load_masked_bays(map_path):
    """Optional per-camera masked bays (TOML key `masked_bays`, a list of IDs).

    Masked bays are permanently ambiguous for that camera (lorry, foliage,
    unclear ground lines): occupancy stays "unknown" instead of being forced
    to empty or occupied. Default: no masked bays. `lot_status.py` keeps its
    clip-specific MASKED constant for CLI compatibility; the backend reads
    this key so masking travels with the map.
    """
    settings_path = map_path.with_suffix(".toml")
    if settings_path.exists():
        with settings_path.open("rb") as config:
            settings = tomllib.load(config)
        entries = settings.get("masked_bays", [])
        if not isinstance(entries, list) or not all(isinstance(b, str) for b in entries):
            raise ValueError(f"Invalid masked_bays in {settings_path}: {entries!r}")
        return set(entries)
    return set()


def load_bay_confidence(map_path):
    """Optional per-bay confidence floors (TOML table `[bay_confidence]`).

    Iteration-4 evidence: all remaining A-category false negatives sat in
    L07/L08/L09 with conf 0.15-0.24 and correct geometry. With floors of 0.20
    for those bays only (everything else keeps 0.25), dev F1 0.944 -> 0.957
    and the fresh 20-frame holdout confirmed 0.944 -> 0.957 with zero false
    positives. Absent table = original global 0.25 behaviour.
    """
    settings_path = map_path.with_suffix(".toml")
    if settings_path.exists():
        with settings_path.open("rb") as config:
            settings = tomllib.load(config)
        entries = settings.get("bay_confidence", {})
        if not isinstance(entries, dict):
            raise ValueError(f"Invalid [bay_confidence] in {settings_path}")
        for bay_id, value in entries.items():
            if type(value) not in (int, float) or not 0 < value <= 1:
                raise ValueError(f"Invalid confidence for {bay_id}: {value}")
        return {k: float(v) for k, v in entries.items()}
    return {}


def inference_confidence(bay_confidence, default=0.25):
    """Lowest per-bay floor, so sub-threshold detections reach the matcher."""
    return min([default] + list(bay_confidence.values())) if bay_confidence else default


def load_model(backend="torch"):
    """Load YOLOv8n with the requested inference backend.

    "torch" (default) loads the original PyTorch weights; "onnx" loads
    yolov8n.onnx through onnxruntime via the same ultralytics predictor
    (identical letterbox, NMS and confidence filtering; validated equivalent
    in outputs/onnx-equivalence.json). Any ONNX load failure falls back to
    PyTorch with a stderr warning - never to a silent behaviour change.
    """
    onnx_path = root / "yolov8n.onnx"
    if backend == "onnx":
        if not onnx_path.exists():
            print("yolov8n.onnx not found; using PyTorch instead.", file=sys.stderr)
        else:
            try:
                import onnxruntime  # noqa: F401  pre-check on purpose: without it,
                # ultralytics silently pip-installs onnxruntime at runtime,
                # which we must not allow in production.
            except ImportError:
                print("ONNX backend unavailable (onnxruntime not installed); using "
                      "PyTorch instead. Optional install: pip install onnxruntime",
                      file=sys.stderr)
            else:
                try:
                    import numpy as np
                    from ultralytics.utils import LOGGER
                    # Ultralytics logs model loading to stdout, which would break
                    # lot_status.py's machine-readable output - silence it here.
                    previous_level = LOGGER.level
                    LOGGER.setLevel("ERROR")
                    try:
                        model = YOLO(str(onnx_path))
                        model.predict(np.zeros((64, 64, 3), np.uint8), imgsz=1280,
                                      conf=0.5, verbose=False)  # load-time smoke check
                    finally:
                        LOGGER.setLevel(previous_level)
                    print(f"inference backend: onnx ({onnx_path.name})", file=sys.stderr)
                    return model
                except Exception as exc:
                    print(f"ONNX backend unavailable ({exc}); using PyTorch instead.",
                          file=sys.stderr)
    model = YOLO(str(root / "yolov8n.pt"))
    if backend == "onnx":
        print(f"inference backend: torch fallback ({model.ckpt_path if hasattr(model, 'ckpt_path') else 'yolov8n.pt'})",
              file=sys.stderr)
    return model


def find_occupied_bays(car_boxes, bays, previously_occupied=(), anchor_height=0.90,
                       centered_coverage=None, bay_confidence=None, confidences=None):
    if bay_confidence and confidences is None:
        raise ValueError("confidences are required when bay_confidence is set")
    occupied_bays = set()

    for index in range(len(car_boxes)):
        x1, y1, x2, y2 = car_boxes[index][:4]
        # Estimate where the car touches the ground.
        # Move slightly above the box bottom to avoid landing on a bay line.
        anchor = (float((x1 + x2) / 2), float(y2 - (1 - anchor_height) * (y2 - y1)))
        car = np.array(
            [[x1, y1], [x2, y1], [x2, y2], [x1, y2]],
            dtype=np.float32,
        )

        best_bay = None
        best_score = (False, 0.0)
        for bay_id, (polygon, area, minimum_coverage) in bays.items():
            if bay_confidence and confidences[index] < bay_confidence.get(bay_id, 0.25):
                continue
            centered = cv2.pointPolygonTest(polygon, anchor, False) >= 0
            if not centered and bay_id not in previously_occupied:
                continue
            # For an already occupied bay, allow the car to manoeuvre while
            # its central lower edge still crosses the bay at ground level.
            if not centered:
                radius = float(x2 - x1) / 4
                strip = np.array([[anchor[0] - radius, anchor[1] - 0.5],
                                  [anchor[0] + radius, anchor[1] - 0.5],
                                  [anchor[0] + radius, anchor[1] + 0.5],
                                  [anchor[0] - radius, anchor[1] + 0.5]], dtype=np.float32)
                contact, _ = cv2.intersectConvexConvex(polygon, strip)
                if contact <= 0:
                    continue

            overlap, _ = cv2.intersectConvexConvex(polygon, car)
            coverage = overlap / area
            score = (centered, coverage)
            minimum = centered_coverage if (centered and centered_coverage is not None) \
                else minimum_coverage
            if coverage >= minimum and score > best_score:
                best_bay = bay_id
                best_score = score

        if best_bay is not None:
            occupied_bays.add(best_bay)

    return occupied_bays


def process_video(video_path, bays, model, anchor_height=0.90, grace_samples=6,
                  centered_coverage=None, bay_confidence=None):
    conf = inference_confidence(bay_confidence)
    filters = {bay_id: OccupancyFilter() for bay_id in bays}
    recent = RecentOccupancy(grace_samples)
    cap = cv2.VideoCapture(str(video_path))
    try:
        if not cap.isOpened():
            raise RuntimeError(f"Could not open {video_path}")

        fps = cap.get(cv2.CAP_PROP_FPS)
        if not np.isfinite(fps) or fps <= 0:
            raise RuntimeError("Could not read the video's frame rate.")

        print(f"Processing {video_path.name} at 2 samples per second...")
        frame_number = 0
        next_sample_time = 0.0
        samples = 0
        changes = 0

        while cap.grab():
            seconds = frame_number / fps
            frame_number += 1
            if seconds < next_sample_time:
                continue
            next_sample_time += 0.5

            ok, frame = cap.retrieve()
            if not ok:
                for tracker in filters.values():
                    tracker.update(None)
                continue

            samples += 1
            result = model.predict(frame, imgsz=1280, conf=conf, classes=[2], verbose=False)[0]
            car_boxes = result.boxes.xyxy.cpu().numpy()
            car_confs = result.boxes.conf.cpu().numpy()
            if samples in (3, 59, 65):  # Diagnostic frames for the two pilot clips
                debug = frame.copy()

                for x1, y1, x2, y2 in car_boxes.astype(int):
                    cv2.rectangle(debug, (x1, y1), (x2, y2), (255, 0, 0), 2)

                for bay_id, (polygon, area, minimum_coverage) in bays.items():
                    corners = polygon.astype(np.int32)
                    cv2.polylines(debug, [corners], True, (0, 255, 255), 3)
                    x, y = corners[0]
                    cv2.putText(debug, bay_id, (int(x), int(y)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)

                output = root / "outputs" / f"{video_path.stem}-debug-{seconds:.1f}s.jpg"
                output.parent.mkdir(exist_ok=True)
                if cv2.imwrite(str(output), debug):
                    print(f"Saved debug image: {output}")

            # Bays occupied within the grace window keep the loose strip match
            # so a manoeuvring vehicle holds its assignment briefly; the
            # eligibility expires instead of persisting for the whole video.
            previous = recent.eligible()
            occupied_bays = find_occupied_bays(car_boxes, bays, previous, anchor_height,
                                               centered_coverage, bay_confidence, car_confs)
            recent.update(occupied_bays)
            for bay_id in bays:
                occupied = bay_id in occupied_bays
                tracker = filters[bay_id]
                event = tracker.update(occupied)

                if event:
                    status = "occupied" if tracker.stable else "empty"
                    timestamp = f"{int(seconds // 60):02d}:{seconds % 60:04.1f}"
                    print(f"{timestamp} | {bay_id} | {event} | {status}", flush=True)
                    if event == "changed":
                        changes += 1

        if samples == 0:
            raise RuntimeError("Could not decode any video frames.")
        print(f"Finished. Processed {samples} samples and detected {changes} changes.")
    finally:
        cap.release()


def main():
    parser = argparse.ArgumentParser(description="Detect parking occupancy in a video or screenshot.")
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--video", type=Path, help="Path to a recorded clip")
    inputs.add_argument("--image", type=Path, help="Path to a screenshot. Prints bay statuses as JSON.")
    parser.add_argument("--map", type=Path, default=map_path, help="Bay polygons for the camera view")
    parser.add_argument("--backend", choices=["torch", "onnx"], default="torch",
                        help="Inference backend (default: PyTorch; onnx falls back to PyTorch on failure)")
    args = parser.parse_args()
    bays = load_bays(args.map)
    anchor_height = load_anchor_height(args.map)
    centered_coverage = load_centered_coverage(args.map)
    bay_confidence = load_bay_confidence(args.map)
    if set(bay_confidence) - set(bays):
        parser.error(f"Unknown bay ID in [bay_confidence] for {args.map.name}: "
                    f"{sorted(set(bay_confidence) - set(bays))}")
    if args.image is not None:
        frame = cv2.imread(str(args.image))
        if frame is None:
            parser.error(f"Could not read image {args.image}")
        height, width = frame.shape[:2]
        for bay_id, (polygon, _, _) in bays.items():
            if (polygon < 0).any() or (polygon >= (width, height)).any():
                parser.error(f"{bay_id} coordinates are outside the image. Use its matching bay map and resolution.")
        model = load_model(args.backend)
        boxes = model.predict(frame, imgsz=1280, conf=inference_confidence(bay_confidence),
                              classes=[2], verbose=False)[0].boxes
        occupied = find_occupied_bays(boxes.xyxy.cpu().numpy(), bays,
                                      anchor_height=anchor_height,
                                      centered_coverage=centered_coverage,
                                      bay_confidence=bay_confidence,
                                      confidences=boxes.conf.cpu().numpy())
        print(json.dumps({bay_id: "occupied" if bay_id in occupied else "empty" for bay_id in bays}))
    else:
        model = load_model(args.backend)
        process_video(args.video or video_path, bays, model,
                      anchor_height, load_grace_samples(args.map), centered_coverage,
                      bay_confidence)


if __name__ == "__main__":
    main()
