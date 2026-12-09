"""Iteration 4, Task 3: anchor displacement investigation for the far rows.

L09's remaining false negatives are category F (anchor one/two bays nearer the
camera than the true bay). The far-row cars are tree-occluded and their boxes
often span 2-3 bay rows vertically, so any single bottom anchor lands below the
true bay. Variants tested on development frames only:

  - single anchors at 80/85/90/95/100 % of box height
  - dual-corner anchors (bottom-left + bottom-right at 95 %)
  - upward scan ("two-point+" model): from 95 % upward in 10 % steps until a
    bay contains the point (first-hit row wins)

Renders comparison images to outputs/anchor-comparison/ and prints per-bay
recall per variant. Nothing here changes production.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from run_video import load_anchor_height, load_bays, load_centered_coverage

ROOT = Path(__file__).resolve().parent


def anchor_at(box, height_frac):
    x1, y1, x2, y2 = box[:4]
    return (float((x1 + x2) / 2), float(y2 - (1 - height_frac) * (y2 - y1)))


def corners_at(box, height_frac):
    x1, y1, x2, y2 = box[:4]
    y = float(y2 - (1 - height_frac) * (y2 - y1))
    return [(float(x1), y), (float(x2), y)]


def claim_bays(box, bays, variant):
    """Return the set of bays this box claims under the given anchor variant."""
    hits = []
    if variant.startswith("h"):
        height = float(variant[1:]) / 100
        point = anchor_at(box, height)
        hits = [bay for bay, (p, _a, _m) in bays.items()
                if cv2.pointPolygonTest(p, point, False) >= 0]
    elif variant == "dualcorner":
        for point in corners_at(box, 0.95):
            hits += [bay for bay, (p, _a, _m) in bays.items()
                     if cv2.pointPolygonTest(p, point, False) >= 0]
    elif variant == "upscan":
        for height in (0.95, 0.85, 0.75, 0.65, 0.55):
            point = anchor_at(box, height)
            row = [bay for bay, (p, _a, _m) in bays.items()
                   if cv2.pointPolygonTest(p, point, False) >= 0]
            if row:
                hits = row
                break
    return list(dict.fromkeys(hits))


def match_variant(boxes, bays, variant, anchor_height=0.95, centered_coverage=0.05):
    """Production-style matching driven by the variant's claim rule."""
    occupied = set()
    for row in boxes:
        box, conf = row[:4], row[4]
        claims = claim_bays(box, bays, variant)
        if not claims:
            continue
        car = np.array([[box[0], box[1]], [box[2], box[1]], [box[2], box[3]], [box[0], box[3]]],
                        dtype=np.float32)
        best, best_score = None, (0.0, 0.0)
        for bay in claims:
            polygon, area, minimum = bays[bay]
            overlap, _ = cv2.intersectConvexConvex(polygon, car)
            coverage = overlap / area
            floor = centered_coverage if centered_coverage is not None else minimum
            if coverage >= floor and coverage > best_score[1]:
                best, best_score = bay, (1.0, coverage)
        if best:
            occupied.add(best)
    return occupied


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=ROOT.parent / "videos/VID20261207124252.mp4")
    parser.add_argument("--map", type=Path, default=ROOT / "configs/lot-clip4.json")
    parser.add_argument("--model", type=Path, default=ROOT / "yolov8n.pt")
    parser.add_argument("--ground-truth", type=Path, default=ROOT / "validation/ground-truth.json")
    parser.add_argument("--slice", default="4:12", help="Development frames only")
    args = parser.parse_args()

    bays = load_bays(args.map)
    truth = json.loads(args.ground_truth.read_text(encoding="utf-8"))
    parts = args.slice.split(":")
    sheets = truth["frames"][int(parts[0]) if parts[0] else None:
                             int(parts[1]) if len(parts) > 1 and parts[1] else None]
    model = YOLO(str(args.model))
    cap = cv2.VideoCapture(str(args.video))

    variants = ["h80", "h85", "h90", "h95", "h100", "dualcorner", "upscan"]
    per_bay = {v: {bay: {"TP": 0, "FP": 0, "FN": 0} for bay in bays} for v in variants}
    frames_cache = {}
    for sheet in sheets:
        second = sheet["second"]
        cap.set(cv2.CAP_PROP_POS_MSEC, second * 1000)
        ok, frame = cap.retrieve()
        if not ok:
            continue
        result = model.predict(frame, imgsz=1280, conf=0.15, classes=[2, 5, 7], verbose=False)[0]
        boxes = np.hstack([result.boxes.xyxy.cpu().numpy(),
                           result.boxes.conf.cpu().numpy().reshape(-1, 1)])
        prod = boxes[boxes[:, 4] >= 0.25]
        frames_cache[second] = (frame, boxes, prod)
        for variant in variants:
            occupied = match_variant(prod, bays, variant)
            for bay, actual in sheet["bays"].items():
                if actual not in ("occupied", "empty"):
                    continue
                predicted = bay in occupied
                actual_b = actual == "occupied"
                if predicted and actual_b:
                    per_bay[variant][bay]["TP"] += 1
                elif predicted and not actual_b:
                    per_bay[variant][bay]["FP"] += 1
                elif not predicted and actual_b:
                    per_bay[variant][bay]["FN"] += 1
    cap.release()

    print(f"Anchor variants on frames[{args.slice}] (dev only), far-row focus:")
    print(f"{'variant':10s} {'F1':>6s} {'FP':>4s} {'FN':>4s}  L07r  L08r  L09r  B03r")
    for variant in variants:
        tp = sum(b["TP"] for b in per_bay[variant].values())
        fp = sum(b["FP"] for b in per_bay[variant].values())
        fn = sum(b["FN"] for b in per_bay[variant].values())
        prec = tp / (tp + fp) if tp + fp else 0
        rec = tp / (tp + fn) if tp + fn else 0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0
        recalls = {}
        for bay in ("L07", "L08", "L09", "B03"):
            c = per_bay[variant][bay]
            recalls[bay] = c["TP"] / (c["TP"] + c["FN"]) if c["TP"] + c["FN"] else 0
        print(f"{variant:10s} {f1:6.3f} {fp:4d} {fn:4d}  {recalls['L07']:.2f}  "
              f"{recalls['L08']:.2f}  {recalls['L09']:.2f}  {recalls['B03']:.2f}")

    out_dir = ROOT / "outputs/anchor-comparison"
    out_dir.mkdir(exist_ok=True)
    colours = {"h95": (0, 0, 255), "h100": (255, 0, 255), "upscan": (0, 255, 0),
               "h90": (255, 128, 0)}
    for second in list(frames_cache)[::4]:
        frame, boxes, prod = frames_cache[second]
        image = frame.copy()
        for bay, (polygon, _a, _m) in bays.items():
            cv2.polylines(image, [polygon.astype(np.int32)], True, (0, 255, 255), 1)
        for row in prod:
            box = row[:4]
            x1, y1, x2, y2 = [int(v) for v in box]
            cv2.rectangle(image, (x1, y1), (x2, y2), (255, 0, 0), 1)
            for variant, colour in colours.items():
                if variant == "upscan":
                    for height in (0.95, 0.85, 0.75, 0.65, 0.55):
                        point = anchor_at(box, height)
                        if any(cv2.pointPolygonTest(p, point, False) >= 0
                               for p, _a, _m in bays.values()):
                            cv2.circle(image, (int(point[0]), int(point[1])), 5, colour, -1)
                            break
                else:
                    point = anchor_at(box, float(variant[1:]) / 100)
                    cv2.circle(image, (int(point[0]), int(point[1])), 5, colour, -1)
        legend = "red=h95 (prod)  magenta=h100  orange=h90  green=upscan first-hit"
        cv2.rectangle(image, (0, 0), (image.shape[1], 28), (0, 0, 0), -1)
        cv2.putText(image, legend, (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
        cv2.imwrite(str(out_dir / f"anchor-{second:.1f}s.jpg"), image)
    print(f"Comparison images: {out_dir}/anchor-*.jpg")


if __name__ == "__main__":
    main()
