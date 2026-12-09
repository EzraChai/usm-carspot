"""Phase 3 + 4: run occupancy-algorithm and detection-parameter experiments.

Sampling mirrors the production pipeline (2 frames per second). YOLO runs once
per frame at a low confidence floor with all vehicle classes stored, so
confidence and class subsets are filtered locally without re-running inference.

Usage:
  python experiments.py                       # algorithm comparison (A-E)
  python experiments.py --sweep               # + detection parameter sweep
  python experiments.py --video ... --map ... # other camera / bay map
Results are written to outputs/experiments.json and a table is printed.
"""
import argparse
import json
import time
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from lot_status import MASKED
from matching import ALGORITHMS, VEHICLE_CLASSES, alg_combined, alg_existing, alg_point_in_polygon
from occupancy_filter import OccupancyFilter
from run_video import load_bays

ROOT = Path(__file__).resolve().parent
CONF_FLOOR = 0.15


def sample_frames(video, model, conf_floor=CONF_FLOOR, imgsz=1280, classes=None):
    """Yield (seconds, boxes) at 2 fps. boxes columns: x1, y1, x2, y2, conf, cls."""
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open {video}")
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps > 0:
        raise RuntimeError("No frame rate")
    frames = []
    index = 0
    next_sample_time = 0.0
    inference_ms = []
    while cap.grab():
        seconds = index / fps
        index += 1
        if seconds < next_sample_time:
            continue
        next_sample_time += 0.5
        ok, frame = cap.retrieve()
        if not ok:
            continue
        t0 = time.perf_counter()
        result = model.predict(frame, imgsz=imgsz, conf=conf_floor,
                               classes=classes, verbose=False)[0]
        inference_ms.append((time.perf_counter() - t0) * 1000)
        boxes = np.hstack([result.boxes.xyxy.cpu().numpy(),
                           result.boxes.conf.cpu().numpy().reshape(-1, 1),
                           result.boxes.cls.cpu().numpy().reshape(-1, 1)])
        frames.append((seconds, boxes))
    cap.release()
    if not frames:
        raise RuntimeError("No samples decoded")
    return frames, inference_ms


def filter_detections(boxes, conf=None, classes=None):
    keep = np.ones(len(boxes), dtype=bool)
    if conf is not None:
        keep &= boxes[:, 4] >= conf
    if classes is not None:
        keep &= np.isin(boxes[:, 5], classes)
    return boxes[keep]


def run_algorithm(algorithm, frames, bays, conf=None, classes=None):
    """Return {seconds: occupied_bay_set} plus multi-bay match statistics."""
    per_frame = {}
    multi_bay_matches = 0
    total_cars = 0
    for seconds, boxes in frames:
        subset = filter_detections(boxes, conf, classes)
        total_cars += len(subset)
        outcome = algorithm(subset, bays)
        if isinstance(outcome, tuple):
            occupied, multi = outcome
            multi_bay_matches += multi
        else:
            occupied = outcome
        per_frame[round(seconds, 1)] = sorted(occupied)
    return per_frame, multi_bay_matches, total_cars


def summarise(per_frame, bays, active_bays):
    """Raw stability statistics before any temporal filtering."""
    states = [{b for b in bays if b in occ} for occ in per_frame.values()]
    flips = sum(len(s ^ p) for s, p in zip(states, states[1:]))
    occupied_counts = [len(s & active_bays) for s in states]
    return {
        "mean_occupied_active": round(float(np.mean(occupied_counts)), 2),
        "raw_flips_per_frame": round(flips / max(1, len(states) - 1), 2),
        "multi_state_bays": sorted(b for b in active_bays
                                   if len({b in s for s in states}) > 1),
    }


def temporal_summary(per_frame, active_bays, confirmations=3):
    """Apply OccupancyFilter like the production pipeline and report events."""
    filters = {b: OccupancyFilter() for b in active_bays}
    previous = set()
    events = 0
    final = None
    for occ in per_frame.values():
        occupied = set(occ) & active_bays
        for bay in active_bays:
            if filters[bay].update(bay in occupied):
                events += 1
        previous = {b for b in active_bays if filters[b].stable}
    final = {b for b in active_bays if filters[b].stable}
    return {"temporal_events": events, "final_stable_occupied": sorted(final)}


def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if (a or b) else 1.0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=ROOT.parent / "videos/VID20261207124252.mp4")
    parser.add_argument("--map", type=Path, default=ROOT / "configs/lot-clip4.json")
    parser.add_argument("--model", type=Path, default=ROOT / "yolov8n.pt")
    parser.add_argument("--conf", type=float, default=0.25,
                        help="Working confidence for the algorithm comparison")
    parser.add_argument("--sweep", action="store_true", help="Run detection parameter sweep")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/experiments.json")
    args = parser.parse_args()

    bays = load_bays(args.map)
    active_bays = {b for b in bays if b not in MASKED}
    model = YOLO(str(args.model))

    print(f"Sampling {args.video.name} at 2 fps (conf floor {CONF_FLOOR})...")
    frames, inference_ms = sample_frames(args.video, model)
    print(f"{len(frames)} frames, inference {np.mean(inference_ms):.0f} ms/frame "
          f"(min {np.min(inference_ms):.0f}, max {np.max(inference_ms):.0f}, device auto)")

    results = {"video": str(args.video), "map": str(args.map), "model": str(args.model),
               "frames": len(frames), "inference_ms_mean": round(float(np.mean(inference_ms)), 1),
               "conf_floor": CONF_FLOOR, "algorithms": {}}

    for name, algorithm in ALGORITHMS.items():
        per_frame, multi, cars = run_algorithm(algorithm, frames, bays, conf=args.conf,
                                               classes=VEHICLE_CLASSES["car_bus_truck"])
        summary = summarise(per_frame, bays, active_bays)
        summary.update(temporal_summary(per_frame, active_bays))
        summary["multi_bay_matches"] = multi
        results["algorithms"][name] = {"per_frame": per_frame, **summary}
        print(f"{name:16s} occupied(active)={summary['mean_occupied_active']:5.1f} "
              f"flips/frame={summary['raw_flips_per_frame']:5.2f} "
              f"temporal_events={summary['temporal_events']:3d} "
              f"multi-bay={multi:3d}")

    names = list(ALGORITHMS)
    print("\nPairwise Jaccard agreement (mean over frames):")
    agreement = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            scores = [jaccard(results["algorithms"][a]["per_frame"][t],
                              results["algorithms"][b]["per_frame"][t]) for t in results["algorithms"][a]["per_frame"]]
            agreement[f"{a}|{b}"] = round(float(np.mean(scores)), 3)
    results["agreement"] = agreement
    for pair, score in sorted(agreement.items(), key=lambda kv: -kv[1])[:8]:
        print(f"  {pair}: {score}")
    for pair, score in sorted(agreement.items(), key=lambda kv: kv[1])[:5]:
        print(f"  {pair}: {score}  <- disagreement hot spot")

    if args.sweep:
        sweep = {"confidence": {}, "classes": {}, "model_size": {}}
        print("\nConfidence sweep (detection counts, A_existing vs C_point_95):")
        for conf in (0.15, 0.25, 0.35, 0.45):
            det = int(sum((filter_detections(boxes, conf=conf).shape[0]) for _, boxes in frames))
            entry = {"detections": det}
            for name, fn in (("A_existing", alg_existing), ("C_point_95", lambda bx, by: alg_point_in_polygon(bx, by, 0.95))):
                per_frame, multi, cars = run_algorithm(fn, frames, bays, conf=conf)
                entry[name] = summarise(per_frame, bays, active_bays)["mean_occupied_active"]
            sweep["confidence"][conf] = entry
            print(f"  conf>={conf}: detections={det:5d} "
                  f"A_occupied={entry['A_existing']:.1f} C_occupied={entry['C_point_95']:.1f}")

        print("\nClass subset sweep:")
        for label, classes in VEHICLE_CLASSES.items():
            det = int(sum(filter_detections(boxes, classes=classes).shape[0] for _, boxes in frames))
            per_frame, multi, cars = run_algorithm(alg_existing, frames, bays,
                                                   conf=args.conf, classes=classes)
            s = summarise(per_frame, bays, active_bays)
            sweep["classes"][label] = {"detections": det, **s}
            print(f"  {label:14s}: detections={det:5d} A_occupied={s['mean_occupied_active']:.1f}")

        print("\nModel size sweep:")
        for weights in ("yolov8n.pt", "yolov8s.pt"):
            path = ROOT / weights
            m = YOLO(str(path))
            frames_m, ms = sample_frames(args.video, m)
            per_frame, multi, cars = run_algorithm(alg_existing, frames_m, bays, conf=args.conf)
            s = summarise(per_frame, bays, active_bays)
            entry = {"inference_ms_mean": round(float(np.mean(ms)), 1),
                     "detections": int(sum(len(b) for _, b in frames_m)), **s}
            sweep["model_size"][weights] = entry
            print(f"  {weights}: {entry['inference_ms_mean']} ms/frame, "
                  f"detections={entry['detections']}, A_occupied={s['mean_occupied_active']:.1f}")
        results["sweep"] = sweep

    args.output.parent.mkdir(exist_ok=True)
    args.output.write_text(json.dumps(results, indent=1))
    print(f"\nWrote {args.output}")


if __name__ == "__main__":
    main()
