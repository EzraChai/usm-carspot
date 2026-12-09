"""Iteration 3, Task 2: detailed error analysis of the production configuration.

Scores the unchanged production matcher (run_video.find_occupied_bays with the
clip-4 TOML: anchor_height, centered_coverage) against labelled ground-truth
frames, renders a diagnostic image per false positive / false negative, and
triages each error into a category using measurable evidence:

  A vehicle detection failure      (no box over the bay, or conf < 0.25)
  B incorrect bounding-box position (box over the bay, coverage below floor)
  C incorrect anchor placement     (anchor outside every bay)
  D incorrect parking bay polygon  (anchor sits just outside the labelled bay)
  E vehicle occlusion              (detection present but tiny / truncated)
  F incorrect vehicle-to-bay assignment (anchor in a different bay)
  G temporal filtering issue       (not visible in per-frame analysis)
  H ambiguous ground truth         (FP with a real vehicle over an "empty" bay)

Per-bay precision/recall and the error list are written to
outputs/error-analysis.json; images go to outputs/error-analysis/.

  python error_analysis.py                       # frames 4: (all after calibration)
  python error_analysis.py --frames-slice 12:    # iteration-3 holdout only
  python error_analysis.py --frames-slice 4:12   # iteration-2 development set
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from diagnostics import CLASS_NAMES, draw_frame
from matching import coverage_ratios, ground_anchor, point_in_bays
from run_video import (find_occupied_bays, inference_confidence, load_anchor_height,
                       load_bays, load_bay_confidence, load_centered_coverage)

ROOT = Path(__file__).resolve().parent


def production_occupied(boxes, bays, anchor_height, centered_coverage,
                        bay_confidence=None):
    confidences = boxes[:, 4] if bay_confidence else None
    return find_occupied_bays(boxes, bays, (), anchor_height, centered_coverage,
                              bay_confidence, confidences)


def bay_box_stats(box, bay_polygon):
    car = np.array([[box[0], box[1]], [box[2], box[1]], [box[2], box[3]], [box[0], box[3]]],
                   dtype=np.float32)
    overlap, _ = cv2.intersectConvexConvex(bay_polygon, car)
    return overlap


def triage_false_negative(bay, polygon, boxes_all, boxes_prod, occupied_pred, anchor_height,
                          centered_coverage, bays):
    """Evidence-based triage for a bay labelled occupied but predicted empty."""
    area = cv2.contourArea(polygon)
    overlapping = []
    for row in boxes_all:  # includes conf >= 0.15 near-misses
        box, conf, cls = row[:4], row[4], row[5]
        overlap = bay_box_stats(box, polygon)
        if overlap > 0:
            overlapping.append((overlap / area, conf, box, cls))
    if not overlapping:
        return "A", "no vehicle box intersects the bay at conf >= 0.15"
    best = max(overlapping, key=lambda o: o[0])
    coverage, conf, box, cls = best
    in_prod = any(np.allclose(box, row[:4]) for row in boxes_prod)
    if conf < 0.25:
        return "A", f"detection conf {conf:.2f} below the 0.25 threshold (coverage {coverage:.2f})"
    anchor = ground_anchor(box, anchor_height)
    hits = point_in_bays(anchor, bays)
    if bay in hits:
        if coverage < centered_coverage:
            return "B", f"anchor in bay but coverage {coverage:.2f} below floor {centered_coverage}"
        return "G?", f"anchor in bay and coverage {coverage:.2f} >= floor; matcher should fire"
    if hits:
        return "F", f"anchor lands in {','.join(hits)} instead of {bay} (coverage here {coverage:.2f})"
    distance = cv2.pointPolygonTest(polygon, anchor, True)
    if distance > -10:
        return "D", f"anchor {abs(distance):.1f}px outside the labelled bay boundary"
    return "C", f"anchor {abs(distance):.0f}px outside the bay (box coverage {coverage:.2f})"


def triage_false_positive(bay, polygon, boxes_prod, anchor_height, bays):
    """Evidence-based triage for a bay labelled empty but predicted occupied."""
    for box in boxes_prod:
        anchor = ground_anchor(box, anchor_height)
        if bay in point_in_bays(anchor, bays):
            conf = float(box[4]) if len(box) > 4 else None
            return "H", (f"vehicle detected (conf {conf:.2f}) with anchor inside a bay "
                         f"labelled empty - check for a passing/manoeuvring vehicle or a "
                         f"ground-truth ambiguity")
    return "F", "no production detection anchors in this bay"


def render_error(frame, boxes_all, bays, bay_id, kind, truth_value, pred_value, anchor_height,
                 out_path):
    image = frame.copy()
    for row in boxes_all:
        box, conf, cls = row[:4], row[4], row[5]
        x1, y1, x2, y2 = [int(round(v)) for v in box]
        weak = conf < 0.25
        cv2.rectangle(image, (x1, y1), (x2, y2), (255, 0, 0), 1 if weak else 2)
        anchor = ground_anchor(box, anchor_height)
        cv2.circle(image, (int(round(anchor[0])), int(round(anchor[1]))), 5, (0, 0, 255), -1)
        label = f"{CLASS_NAMES.get(int(cls), cls)} {conf:.2f}{' (sub-threshold)' if weak else ''}"
        cv2.putText(image, label, (x1, max(15, y1 - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 1)
    for bid, (polygon, _a, _m) in bays.items():
        corners = polygon.astype(np.int32)
        cv2.polylines(image, [corners], True, (0, 255, 255), 1)
        cv2.putText(image, bid, tuple(corners[0]), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                    (0, 255, 255), 1)
    corners = bays[bay_id][0].astype(np.int32)
    colour = (0, 0, 255) if kind == "FN" else (0, 128, 255)  # red FN, orange FP
    cv2.polylines(image, [corners], True, colour, 4)
    cv2.fillPoly(image, [corners], colour)
    cv2.addWeighted(image, 0.75, frame.copy(), 0.25, 0, image)
    banner = (f"{kind} {bay_id}: GT={truth_value} PRED={pred_value} "
              f"(red bay = missed occupied, orange = spurious occupied)")
    cv2.rectangle(image, (0, 0), (image.shape[1], 30), (0, 0, 0), -1)
    cv2.putText(image, banner, (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, colour, 2)
    cv2.imwrite(str(out_path), image)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=ROOT.parent / "videos/VID20261207124252.mp4")
    parser.add_argument("--map", type=Path, default=ROOT / "configs/lot-clip4.json")
    parser.add_argument("--model", type=Path, default=ROOT / "yolov8n.pt")
    parser.add_argument("--ground-truth", type=Path, default=ROOT / "validation/ground-truth.json")
    parser.add_argument("--frames-slice", default="4:",
                        help="Sheet-frame slice to score, e.g. '4:12' (dev) or '12:' (holdout)")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs/error-analysis")
    args = parser.parse_args()

    parts = args.frames_slice.split(":")
    start = int(parts[0]) if parts[0] else None
    stop = int(parts[1]) if len(parts) > 1 and parts[1] else None

    bays = load_bays(args.map)
    anchor_height = load_anchor_height(args.map)
    centered_coverage = load_centered_coverage(args.map)
    bay_confidence = load_bay_confidence(args.map)
    truth = json.loads(args.ground_truth.read_text(encoding="utf-8"))
    frames = truth["frames"][start:stop]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    model = YOLO(str(args.model))
    cap = cv2.VideoCapture(str(args.video))

    per_bay = {bay: {"TP": 0, "FP": 0, "FN": 0, "TN": 0} for bay in bays}
    errors = []
    for frame_sheet in frames:
        second = frame_sheet["second"]
        cap.set(cv2.CAP_PROP_POS_MSEC, second * 1000)
        ok, frame = cap.retrieve()
        if not ok:
            parser.error(f"Could not read frame at {second}s")
        result = model.predict(frame, imgsz=1280,
                               conf=min(0.15, inference_confidence(bay_confidence)),
                               classes=[2, 5, 7], verbose=False)[0]
        boxes_all = np.hstack([result.boxes.xyxy.cpu().numpy(),
                               result.boxes.conf.cpu().numpy().reshape(-1, 1),
                               result.boxes.cls.cpu().numpy().reshape(-1, 1)])
        floor = inference_confidence(bay_confidence)
        # "Production" boxes: at least one bay is claimable at this confidence.
        boxes_prod = boxes_all[[any(boxes_all[i, 4] >= bay_confidence.get(b, 0.25)
                                    for b in bays) for i in range(len(boxes_all))]]
        occupied = production_occupied(boxes_prod, bays, anchor_height,
                                       centered_coverage, bay_confidence)
        for bay, actual in frame_sheet["bays"].items():
            if actual not in ("occupied", "empty"):
                continue
            predicted = bay in occupied
            actual_b = actual == "occupied"
            if predicted and actual_b:
                per_bay[bay]["TP"] += 1
            elif predicted and not actual_b:
                per_bay[bay]["FP"] += 1
                category, evidence = triage_false_positive(bay, bays[bay][0], boxes_prod,
                                                           anchor_height, bays)
                errors.append({"second": second, "bay": bay, "kind": "FP", "category": category,
                               "evidence": evidence, "image": None})
            elif not predicted and actual_b:
                per_bay[bay]["FN"] += 1
                category, evidence = triage_false_negative(bay, bays[bay][0], boxes_all,
                                                           boxes_prod[:, :4], occupied,
                                                           anchor_height, centered_coverage, bays)
                errors.append({"second": second, "bay": bay, "kind": "FN", "category": category,
                               "evidence": evidence, "image": None})
            else:
                per_bay[bay]["TN"] += 1
        for error in [e for e in errors if e["second"] == second and e["image"] is None]:
            out = args.output_dir / (f"err-{args.video.stem}-{second:.1f}s-"
                                     f"{error['kind']}-{error['bay']}.jpg")
            render_error(frame, boxes_all, bays, error["bay"], error["kind"],
                         frame_sheet["bays"][error["bay"]],
                         "occupied" if error["kind"] == "FP" else "empty",
                         anchor_height, out)
            error["image"] = str(out)

    tp = sum(b["TP"] for b in per_bay.values())
    fp = sum(b["FP"] for b in per_bay.values())
    fn = sum(b["FN"] for b in per_bay.values())
    tn = sum(b["TN"] for b in per_bay.values())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    summary = {
        "slice": args.frames_slice, "frames_scored": len(frames),
        "labels": tp + fp + fn + tn,
        "accuracy": round((tp + tn) / (tp + fp + fn + tn), 3),
        "precision": round(precision, 3), "recall": round(recall, 3),
        "F1": round(2 * precision * recall / (precision + recall), 3) if precision + recall else 0.0,
        "FP": fp, "FN": fn,
        "per_bay": per_bay, "errors": errors,
        "category_counts": {},
    }
    for error in errors:
        summary["category_counts"][error["category"]] = \
            summary["category_counts"].get(error["category"], 0) + 1

    print(f"Production config on frames[{args.frames_slice}]: "
          f"acc={summary['accuracy']} prec={summary['precision']} rec={summary['recall']} "
          f"F1={summary['F1']} FP={fp} FN={fn} ({len(frames)} frames, {summary['labels']} labels)")
    print("Error categories:", summary["category_counts"])
    for bay, counts in per_bay.items():
        if counts["FP"] or counts["FN"]:
            prec = counts["TP"] / (counts["TP"] + counts["FP"]) if counts["TP"] + counts["FP"] else 0
            rec = counts["TP"] / (counts["TP"] + counts["FN"]) if counts["TP"] + counts["FN"] else 0
            print(f"  {bay}: TP={counts['TP']} FP={counts['FP']} FN={counts['FN']} "
                  f"prec={prec:.2f} rec={rec:.2f}")
    for error in errors:
        print(f"  t={error['second']}s {error['kind']} {error['bay']} [{error['category']}]: "
              f"{error['evidence']}")

    out_json = args.output_dir / f"error-analysis-{args.frames_slice.replace(':', '_')}.json"
    out_json.write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(f"Wrote {out_json}")


if __name__ == "__main__":
    main()
