import argparse
import json
import tomllib
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from occupancy_filter import OccupancyFilter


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


def find_occupied_bays(car_boxes, bays, previously_occupied=()):
    occupied_bays = set()

    for x1, y1, x2, y2 in car_boxes:
        # Estimate where the car touches the ground.
        # Move slightly above the box bottom to avoid landing on a bay line.
        anchor = (float((x1 + x2) / 2), float(y2 - 0.1 * (y2 - y1)))
        car = np.array(
            [[x1, y1], [x2, y1], [x2, y2], [x1, y2]],
            dtype=np.float32,
        )

        best_bay = None
        best_score = (False, 0.0)
        for bay_id, (polygon, area, minimum_coverage) in bays.items():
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
            if coverage >= minimum_coverage and score > best_score:
                best_bay = bay_id
                best_score = score

        if best_bay is not None:
            occupied_bays.add(best_bay)

    return occupied_bays


def process_video(video_path, bays, model):
    filters = {bay_id: OccupancyFilter() for bay_id in bays}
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
            result = model.predict(frame, imgsz=1280, classes=[2], verbose=False)[0]
            car_boxes = result.boxes.xyxy.cpu().numpy()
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

            previous = {key for key, tracker in filters.items() if tracker.stable}
            occupied_bays = find_occupied_bays(car_boxes, bays, previous)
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
    args = parser.parse_args()
    bays = load_bays(args.map)
    if args.image is not None:
        frame = cv2.imread(str(args.image))
        if frame is None:
            parser.error(f"Could not read image {args.image}")
        height, width = frame.shape[:2]
        for bay_id, (polygon, _, _) in bays.items():
            if (polygon < 0).any() or (polygon >= (width, height)).any():
                parser.error(f"{bay_id} coordinates are outside the image. Use its matching bay map and resolution.")
        model = YOLO(str(root / "yolov8n.pt"))
        boxes = model.predict(frame, imgsz=1280, classes=[2], verbose=False)[0].boxes
        occupied = find_occupied_bays(boxes.xyxy.cpu().numpy(), bays)
        print(json.dumps({bay_id: "occupied" if bay_id in occupied else "empty" for bay_id in bays}))
    else:
        model = YOLO(str(root / "yolov8n.pt"))
        process_video(args.video or video_path, bays, model)


if __name__ == "__main__":
    main()
