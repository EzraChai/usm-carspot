"""Iteration 4, Task 2: far-row confidence experiment.

All A-category false negatives from iteration 3 sit in L07/L08/L09: detections
with conf 0.15-0.24, correct geometry, rejected by the global 0.25 threshold.
This experiment applies a lower confidence floor for those bays only (per-bay
threshold applied at matching time; inference runs at the 0.15 floor).

  python far_row_confidence.py                  # dev selection + holdout report
  python far_row_confidence.py --far-row 0.20   # single configuration
"""
import argparse
import json
import time
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from run_video import load_anchor_height, load_bays, load_centered_coverage

ROOT = Path(__file__).resolve().parent
FAR_ROW = ("L07", "L08", "L09")  # all iteration-3 A-category errors were here
INFERENCE_FLOOR = 0.15


def occupied_with_bay_confidences(boxes, bays, anchor_height, centered_coverage,
                                  bay_conf):
    """Production matching logic, but a vehicle may only claim bay B when its
    confidence reaches bay_conf[B] (default 0.25)."""
    occupied = set()
    for row in boxes:
        x1, y1, x2, y2, conf = row[:5]
        anchor = (float((x1 + x2) / 2), float(y2 - (1 - anchor_height) * (y2 - y1)))
        car = np.array([[x1, y1], [x2, y1], [x2, y2], [x1, y2]], dtype=np.float32)
        best_bay, best_score = None, (False, 0.0)
        for bay_id, (polygon, area, minimum_coverage) in bays.items():
            threshold = bay_conf.get(bay_id, 0.25)
            if conf < threshold:
                continue
            centered = cv2.pointPolygonTest(polygon, anchor, False) >= 0
            if not centered:
                continue
            overlap, _ = cv2.intersectConvexConvex(polygon, car)
            coverage = overlap / area
            minimum = centered_coverage if centered_coverage is not None else minimum_coverage
            if coverage >= minimum and (centered, coverage) > best_score:
                best_bay, best_score = bay_id, (centered, coverage)
        if best_bay is not None:
            occupied.add(best_bay)
    return occupied


def evaluate(frames, sheets, bays, anchor_height, centered_coverage, bay_conf):
    per_bay = {bay: {"TP": 0, "FP": 0, "FN": 0, "TN": 0} for bay in bays}
    for second, boxes in frames:
        sheet = sheets.get(round(second, 1))
        if sheet is None:
            continue
        occupied = occupied_with_bay_confidences(boxes, bays, anchor_height,
                                                 centered_coverage, bay_conf)
        for bay, actual in sheet["bays"].items():
            if actual not in ("occupied", "empty"):
                continue
            predicted = bay in occupied
            actual_b = actual == "occupied"
            if predicted and actual_b:
                per_bay[bay]["TP"] += 1
            elif predicted and not actual_b:
                per_bay[bay]["FP"] += 1
            elif not predicted and actual_b:
                per_bay[bay]["FN"] += 1
            else:
                per_bay[bay]["TN"] += 1
    tp = sum(b["TP"] for b in per_bay.values())
    fp = sum(b["FP"] for b in per_bay.values())
    fn = sum(b["FN"] for b in per_bay.values())
    tn = sum(b["TN"] for b in per_bay.values())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {"per_bay": per_bay, "labels": tp + fp + fn + tn,
            "accuracy": round((tp + tn) / (tp + fp + fn + tn), 3),
            "precision": round(precision, 3), "recall": round(recall, 3),
            "F1": round(2 * precision * recall / (precision + recall), 3)
            if precision + recall else 0.0,
            "FP": fp, "FN": fn}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=ROOT.parent / "videos/VID20261207124252.mp4")
    parser.add_argument("--map", type=Path, default=ROOT / "configs/lot-clip4.json")
    parser.add_argument("--model", type=Path, default=ROOT / "yolov8n.pt")
    parser.add_argument("--ground-truth", type=Path, default=ROOT / "validation/ground-truth.json")
    parser.add_argument("--far-row", type=float, default=None,
                        help="Confidence floor for L07/L08/L09; skip the sweep")
    args = parser.parse_args()

    bays = load_bays(args.map)
    anchor_height = load_anchor_height(args.map)
    centered_coverage = load_centered_coverage(args.map)
    truth = json.loads(args.ground_truth.read_text(encoding="utf-8"))
    sheets = {f["second"]: f for f in truth["frames"]}

    model = YOLO(str(args.model))
    cap = cv2.VideoCapture(str(args.video))
    if not cap.isOpened():
        parser.error(f"Could not open {args.video}")
    fps = cap.get(cv2.CAP_PROP_FPS)

    # Latency comparison: inference at the 0.15 floor vs the 0.25 baseline.
    index = 0
    next_sample = 0.0
    frames = []
    infer_015_ms, infer_025_ms = [], []
    while cap.grab():
        seconds = index / fps
        index += 1
        if seconds < next_sample:
            continue
        next_sample += 0.5
        ok, frame = cap.retrieve()
        if not ok:
            continue
        t0 = time.perf_counter()
        result = model.predict(frame, imgsz=1280, conf=INFERENCE_FLOOR, classes=[2, 5, 7],
                               verbose=False)[0]
        infer_015_ms.append((time.perf_counter() - t0) * 1000)
        boxes = np.hstack([result.boxes.xyxy.cpu().numpy(),
                           result.boxes.conf.cpu().numpy().reshape(-1, 1)])
        frames.append((seconds, boxes))
        if len(frames) <= 60:  # latency probe on the first 60 samples only
            t0 = time.perf_counter()
            model.predict(frame, imgsz=1280, conf=0.25, classes=[2, 5, 7], verbose=False)
            infer_025_ms.append((time.perf_counter() - t0) * 1000)
    cap.release()
    extra_per_frame = np.mean([sum(b[:, 4] < 0.25) for _, b in frames])

    configs = ([("baseline 0.25", {}), ("far-row 0.20", {b: 0.20 for b in FAR_ROW}),
                ("far-row 0.15", {b: INFERENCE_FLOOR for b in FAR_ROW})]
               if args.far_row is None else
               [(f"far-row {args.far_row}", {b: args.far_row for b in FAR_ROW})])

    for split_name, lo, hi in (("development", 4, 12), ("holdout", 12, 32)):
        print(f"\n=== {split_name} frames [{lo}:{hi}] ===")
        for label, bay_conf in configs:
            result = evaluate(frames, {s: sheets[s] for s in
                                       [f["second"] for f in truth["frames"][lo:hi]]},
                              bays, anchor_height, centered_coverage, bay_conf)
            far = {b: result["per_bay"][b] for b in FAR_ROW}
            far_rec = {b: (v["TP"] / (v["TP"] + v["FN"]) if v["TP"] + v["FN"] else 0)
                       for b, v in far.items()}
            print(f"{label:14s} acc={result['accuracy']:.3f} prec={result['precision']:.3f} "
                  f"rec={result['recall']:.3f} F1={result['F1']:.3f} FP={result['FP']} "
                  f"FN={result['FN']} | L07 rec={far_rec['L07']:.2f} "
                  f"L08 rec={far_rec['L08']:.2f} L09 rec={far_rec['L09']:.2f}")
    print(f"\nSub-threshold detections: {extra_per_frame:.1f} extra boxes/frame at the "
          f"{INFERENCE_FLOOR} floor")
    print(f"Inference latency (60 frames): conf 0.15 avg={np.mean(infer_015_ms):.1f} ms "
          f"p95={np.percentile(infer_015_ms, 95):.1f}; conf 0.25 avg={np.mean(infer_025_ms):.1f} "
          f"ms p95={np.percentile(infer_025_ms, 95):.1f}")


if __name__ == "__main__":
    main()
