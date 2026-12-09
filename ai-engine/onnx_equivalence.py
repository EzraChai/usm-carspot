"""Iteration 5: PyTorch vs ONNX detection equivalence on identical frames.

Both backends run through the same ultralytics predictor interface (identical
letterbox, NMS, confidence and class filtering); only the forward pass
differs (PyTorch CPU vs onnxruntime CPU). Reports per-frame detection counts,
matched pairs (IoU > 0.5, same class), confidence and coordinate deltas,
missing/extra detections, and per-bay occupancy assignments from the
unchanged production matcher.

  python onnx_equivalence.py                  # all 2 fps samples
  python onnx_equivalence.py --frames 30 --conf 0.15
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from run_video import (find_occupied_bays, inference_confidence, load_anchor_height,
                       load_bays, load_bay_confidence, load_centered_coverage)
from matching import point_in_bays, ground_anchor

ROOT = Path(__file__).resolve().parent


def detections(model, frame, conf, classes):
    result = model.predict(frame, imgsz=1280, conf=conf, classes=classes, verbose=False)[0]
    return np.hstack([result.boxes.xyxy.cpu().numpy(),
                      result.boxes.conf.cpu().numpy().reshape(-1, 1),
                      result.boxes.cls.cpu().numpy().reshape(-1, 1)])


def iou(p, q):
    ix1, iy1 = max(p[0], q[0]), max(p[1], q[1])
    ix2, iy2 = min(p[2], q[2]), min(p[3], q[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    union = (p[2] - p[0]) * (p[3] - p[1]) + (q[2] - q[0]) * (q[3] - q[1]) - inter
    return inter / union if union else 0.0


def compare_frame(a, b):
    used_a = set()
    used_b = set()
    pairs = []
    for j, row in enumerate(b):
        best_index, best_value = -1, 0.0
        for i, other in enumerate(a):
            if i in used_a or other[5] != row[5]:
                continue
            value = iou(row, other)
            if value > best_value:
                best_index, best_value = i, value
        if best_value > 0.5:
            used_a.add(best_index)
            used_b.add(j)
            pairs.append((a[best_index], row))
    return pairs, [a[i] for i in range(len(a)) if i not in used_a], \
        [b[j] for j in range(len(b)) if j not in used_b]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=ROOT.parent / "videos/VID20261207124252.mp4")
    parser.add_argument("--map", type=Path, default=ROOT / "configs/lot-clip4.json")
    parser.add_argument("--torch-weights", type=Path, default=ROOT / "yolov8n.pt")
    parser.add_argument("--onnx-weights", type=Path, default=ROOT / "yolov8n.onnx")
    parser.add_argument("--frames", type=int, default=0, help="0 = all 2 fps samples")
    parser.add_argument("--conf", type=float, default=None,
                        help="Inference floor (default: production value)")
    args = parser.parse_args()

    bays = load_bays(args.map)
    anchor_height = load_anchor_height(args.map)
    centered_coverage = load_centered_coverage(args.map)
    bay_confidence = load_bay_confidence(args.map)
    conf = args.conf if args.conf is not None else inference_confidence(bay_confidence)
    classes = [2, 5, 7]

    torch_model = YOLO(str(args.torch_weights))
    onnx_model = YOLO(str(args.onnx_weights))

    cap = cv2.VideoCapture(str(args.video))
    if not cap.isOpened():
        parser.error(f"Could not open {args.video}")
    fps = cap.get(cv2.CAP_PROP_FPS)
    index = 0
    next_sample = 0.0
    frames_done = 0
    stats = {"frames": 0, "torch_dets": 0, "onnx_dets": 0, "matched": 0,
             "torch_only": 0, "onnx_only": 0, "conf_deltas": [], "box_deltas": [],
             "bay_disagreements": 0, "far_row_diffs": 0}
    disagreements = []
    far_row_bays = {"L07", "L08", "L09"}
    while cap.grab():
        seconds = index / fps
        index += 1
        if seconds < next_sample:
            continue
        next_sample += 0.5
        ok, frame = cap.retrieve()
        if not ok:
            continue
        if args.frames and frames_done >= args.frames:
            break
        frames_done += 1
        a = detections(torch_model, frame, conf, classes)
        b = detections(onnx_model, frame, conf, classes)
        pairs, only_a, only_b = compare_frame(a, b)
        stats["frames"] += 1
        stats["torch_dets"] += len(a)
        stats["onnx_dets"] += len(b)
        stats["matched"] += len(pairs)
        stats["torch_only"] += len(only_a)
        stats["onnx_only"] += len(only_b)
        stats["conf_deltas"] += [abs(p[0][4] - p[1][4]) for p in pairs]
        stats["box_deltas"] += [float(np.abs(p[0][:4] - p[1][:4]).max()) for p in pairs]

        occupied_a = find_occupied_bays(a, bays, (), anchor_height, centered_coverage,
                                        bay_confidence, a[:, 4])
        occupied_b = find_occupied_bays(b, bays, (), anchor_height, centered_coverage,
                                        bay_confidence, b[:, 4])
        if occupied_a != occupied_b:
            stats["bay_disagreements"] += 1
            disagreements.append({"second": round(seconds, 1),
                                  "torch": sorted(occupied_a), "onnx": sorted(occupied_b)})
        if (occupied_a ^ occupied_b) & far_row_bays:
            stats["far_row_diffs"] += 1
        for row, backend in [(r, "torch-only") for r in only_a] + \
                            [(r, "onnx-only") for r in only_b]:
            hit = point_in_bays(ground_anchor(row, anchor_height), bays)
            if hit:
                disagreements.append({"second": round(seconds, 1),
                                      "kind": "detection-diff", "conf": round(float(row[4]), 3),
                                      "class": int(row[5]), "bays": hit,
                                      "backend": backend})
    cap.release()

    conf_d = np.array(stats["conf_deltas"]) if stats["conf_deltas"] else np.array([0.0])
    box_d = np.array(stats["box_deltas"]) if stats["box_deltas"] else np.array([0.0])
    print(f"Frames compared:      {stats['frames']}")
    print(f"Detections:           torch {stats['torch_dets']}, onnx {stats['onnx_dets']}")
    print(f"Matched pairs:        {stats['matched']} "
          f"(torch-only {stats['torch_only']}, onnx-only {stats['onnx_only']})")
    print(f"Conf delta:           mean {conf_d.mean():.6f}, max {conf_d.max():.6f}")
    print(f"Box delta (px):       mean {box_d.mean():.4f}, max {box_d.max():.4f}")
    print(f"Bay disagreements:    {stats['bay_disagreements']} frames "
          f"(far-row involved: {stats['far_row_diffs']})")
    for entry in disagreements[:20]:
        print(" ", entry)
    out = ROOT / "outputs/onnx-equivalence.json"
    out.write_text(json.dumps({k: (v if not isinstance(v, list) else
                                   [round(float(x), 6) for x in v[:2000]])
                              for k, v in stats.items()} | {"disagreements": disagreements},
                             indent=1), encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
