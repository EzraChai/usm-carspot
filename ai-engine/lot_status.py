"""Report available marked car bays for the fixed clip-4 camera."""
import argparse
import json
from pathlib import Path

import cv2
from ultralytics import YOLO

from occupancy_filter import OccupancyFilter
from run_video import find_occupied_bays, load_bays

ROOT = Path(__file__).resolve().parent
MAP = ROOT / "configs" / "lot-clip4.json"
# Clip-specific visibility exclusions: lorry, foliage, or ambiguous ground boundaries.
MASKED = {"B05", "B06", "B07", "L04", "L05", "L06", "L07", "L08", "L09"}


def snapshot(filters):
    groups = {"empty": [], "occupied": [], "unknown": []}
    for bay, tracker in filters.items():
        key = "unknown" if tracker.stable is None else ("occupied" if tracker.stable else "empty")
        groups[key].append(bay)
    return {"mapped": len(filters), "available_count": len(groups["empty"]), **groups}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=ROOT / "data/clip4.mp4")
    args = parser.parse_args()
    bays = load_bays(MAP)
    active = {k: v for k, v in bays.items() if k not in MASKED}
    trackers = {k: OccupancyFilter() for k in bays}
    model = YOLO(str(ROOT / "yolov8n.pt"))
    cap = cv2.VideoCapture(str(args.video))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened() or not fps > 0:
            raise ValueError(f"Cannot open {args.video}")
        if (cap.get(3), cap.get(4)) != (1920, 1080):
            raise ValueError("This map requires the clip-4 framing at 1920 x 1080.")
        index = sample = 0
        last = None
        while cap.grab():
            t = index / fps
            index += 1
            if t < sample / 2:
                continue
            sample += 1
            ok, frame = cap.retrieve()
            if not ok:
                raise RuntimeError(f"Unreadable sample at {t:.1f}s")
            boxes = model.predict(frame, imgsz=1280, classes=[2, 5, 7], verbose=False)[0].boxes.xyxy.cpu().numpy()
            previous = {k for k in active if trackers[k].stable}
            present = find_occupied_bays(boxes, active, previous)
            for k in active:
                trackers[k].update(k in present)
            result = snapshot(trackers)
            if result != last:
                print(json.dumps({"seconds": round(t, 1), **result}), flush=True)
                last = result
        if not sample:
            raise ValueError("No video samples")
    finally:
        cap.release()


if __name__ == "__main__":
    main()
