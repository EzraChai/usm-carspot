import json
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from occupancy_filter import OccupancyFilter


root = Path(__file__).resolve().parent
video_path = root / "data" / "indah kembara" / "video_2026-12-03_23-56-47.mp4"
map_path = root / "configs" / "bays-second.json"

bay_points = json.loads(map_path.read_text(encoding="utf-8"))
bays = {}
for bay_id, corners in bay_points.items():
    polygon = np.array(corners, dtype=np.float32)
    area = cv2.contourArea(polygon)
    if area <= 0 or not cv2.isContourConvex(polygon):
        raise ValueError(f"Check the four corners of {bay_id} in {map_path.name}")
    bays[bay_id] = (polygon, area)

# Each bay remembers its own last three predictions throughout the video.
filters = {bay_id: OccupancyFilter() for bay_id in bays}
model = YOLO(str(root / "yolov8n.pt"))


def find_occupied_bays(car_boxes, bays):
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
        best_overlap = 0.0
        for bay_id, (polygon, area) in bays.items():
            if cv2.pointPolygonTest(polygon, anchor, False) < 0:
                continue

            overlap, _ = cv2.intersectConvexConvex(polygon, car)
            coverage = overlap / area
            minimum_coverage = 0.25 if bay_id == "A02" else 0.50
            if coverage >= minimum_coverage and coverage > best_overlap:
                best_bay = bay_id
                best_overlap = coverage

        if best_bay is not None:
            occupied_bays.add(best_bay)

    return occupied_bays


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
        if samples in (3, 59, 65):  # 1.0 s, 29.0 s, 32.0 s at two samples/sec # About 00:01.0, when A03 was confirmed occupied
            debug = frame.copy()

            for x1, y1, x2, y2 in car_boxes.astype(int):
                cv2.rectangle(debug, (x1, y1), (x2, y2), (255, 0, 0), 2)

            for bay_id, (polygon, area) in bays.items():
                corners = polygon.astype(np.int32)
                cv2.polylines(debug, [corners], True, (0, 255, 255), 3)
                x, y = corners[0]
                cv2.putText(debug, bay_id, (int(x), int(y)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)

            output = root / "outputs" / f"{video_path.stem}-debug-{seconds:.1f}s.jpg"
            output.parent.mkdir(exist_ok=True)
            if cv2.imwrite(str(output), debug):
                print(f"Saved debug image: {output}")

        occupied_bays = find_occupied_bays(car_boxes, bays)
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