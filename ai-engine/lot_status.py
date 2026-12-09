"""Report available marked car bays for the fixed clip-4 camera."""
import argparse
import json
import sys
from pathlib import Path

import cv2
from ultralytics import YOLO

from drift_check import AlignmentMonitor
from occupancy_filter import OccupancyFilter, RecentOccupancy
from run_video import (find_occupied_bays, inference_confidence, load_anchor_height,
                       load_bay_confidence, load_bays, load_centered_coverage,
                       load_grace_samples, load_masked_bays, load_model)

ROOT = Path(__file__).resolve().parent
MAP = ROOT / "configs" / "lot-clip4.json"
# Permanently ambiguous bays for this camera ("unknown", never empty/occupied).
# Read from the map's TOML `masked_bays` so the CLI and the backend share one
# source of truth; currently L07/L08/L09 (see configs/lot-clip4.toml).
MASKED = load_masked_bays(MAP)


def snapshot(filters):
    groups = {"empty": [], "occupied": [], "unknown": []}
    for bay, tracker in filters.items():
        key = "unknown" if tracker.stable is None else ("occupied" if tracker.stable else "empty")
        groups[key].append(bay)
    return {"mapped": len(filters), "available_count": len(groups["empty"]), **groups}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=ROOT / "data/clip4.mp4")
    parser.add_argument("--backend", choices=["torch", "onnx"], default="torch",
                        help="Inference backend (default: PyTorch; onnx falls back to PyTorch on failure)")
    args = parser.parse_args()
    bays = load_bays(MAP)
    anchor_height = load_anchor_height(MAP)
    grace_samples = load_grace_samples(MAP)
    centered_coverage = load_centered_coverage(MAP)
    bay_confidence = load_bay_confidence(MAP)
    active = {k: v for k, v in bays.items() if k not in MASKED}
    trackers = {k: OccupancyFilter() for k in bays}
    recent = RecentOccupancy(grace_samples)
    alignment = AlignmentMonitor(bays, anchor_height=anchor_height)
    model = load_model(args.backend)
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
            result = model.predict(frame, imgsz=1280,
                                   conf=inference_confidence(bay_confidence),
                                   classes=[2, 5, 7], verbose=False)[0]
            boxes = result.boxes.xyxy.cpu().numpy()
            alignment.observe(t, boxes, result.boxes.conf.cpu().numpy())
            previous = recent.eligible() & set(active)
            present = find_occupied_bays(boxes, active, previous, anchor_height,
                                         centered_coverage, bay_confidence,
                                         result.boxes.conf.cpu().numpy())
            recent.update(present)
            for k in active:
                trackers[k].update(k in present)
            result = snapshot(trackers)
            if result != last:
                print(json.dumps({"seconds": round(t, 1), **result}), flush=True)
                last = result
        if not sample:
            raise ValueError("No video samples")
        calibration = alignment.status()
        identity = calibration.get("identity_mean_offset")
        print(f"calibration: {calibration['status']} (in-bay {calibration['tracks_in_bay']}/"
              f"{calibration['tracks_near_map']} persistent tracks, ratio {calibration['ratio']}"
              + (f", identity offset {identity:+.3f}" if identity is not None else "") + ")",
              file=sys.stderr)
    finally:
        cap.release()


if __name__ == "__main__":
    main()
