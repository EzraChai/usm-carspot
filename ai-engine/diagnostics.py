"""Phase 2: generate annotated diagnostic images for chosen video frames.

Overlays per frame:
  - blue rectangles: YOLO vehicle boxes with class and confidence
  - red dot + cross: estimated ground-contact anchor
  - yellow polygons: parking bays with their IDs
  - green polygon fill: bays matched as occupied by the selected algorithm
  - box label: matched bay ID (or "-")

Usage:
  python diagnostics.py --frames 2,10,20,30,40
  python diagnostics.py --video ../videos/VID20261206104448.mp4 --algorithm C_point_90
"""
import argparse
import time
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from matching import ALGORITHMS, ground_anchor, point_in_bays
from run_video import load_bays

ROOT = Path(__file__).resolve().parent
CLASS_NAMES = {2: "car", 3: "moto", 5: "bus", 7: "truck"}


def draw_frame(frame, boxes, confs, classes, bays, occupied, algorithm_name=None):
    image = frame.copy()

    for box, conf, cls in zip(boxes, confs, classes):
        x1, y1, x2, y2 = [int(round(v)) for v in box[:4]]
        cv2.rectangle(image, (x1, y1), (x2, y2), (255, 0, 0), 2)
        anchor = ground_anchor(box)
        ax, ay = int(round(anchor[0])), int(round(anchor[1]))
        cv2.circle(image, (ax, ay), 6, (0, 0, 255), -1)
        cv2.line(image, (ax - 10, ay), (ax + 10, ay), (0, 0, 255), 2)
        hits = point_in_bays(anchor, bays)
        bay_text = ",".join(hits) if hits else "-"
        cv2.putText(image, f"{CLASS_NAMES.get(int(cls), cls)} {conf:.2f} -> {bay_text}",
                    (x1, max(15, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 0, 0), 2)

    for bay_id, (polygon, _area, _minimum) in bays.items():
        corners = polygon.astype(np.int32)
        cv2.polylines(image, [corners], True, (0, 255, 255), 2)
        x, y = int(corners[0][0]), int(corners[0][1])
        cv2.putText(image, bay_id, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

    for bay_id in occupied:
        polygon = bays[bay_id][0].astype(np.int32)
        overlay = image.copy()
        cv2.fillPoly(overlay, [polygon], (0, 120, 0))
        image = cv2.addWeighted(overlay, 0.35, image, 0.65, 0)

    legend = [
        "blue box: YOLO vehicle (conf)", "red dot: ground-contact anchor",
        "yellow: bay polygon + ID", "green fill: matched occupied bay",
    ]
    for i, text in enumerate(legend):
        cv2.putText(image, text, (10, 1070 - (len(legend) - 1 - i) * 22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=ROOT.parent / "videos/VID20261207124252.mp4")
    parser.add_argument("--map", type=Path, default=ROOT / "configs/lot-clip4.json")
    parser.add_argument("--frames", type=str, default="1,5,10,15,20,25,30,35,40,44",
                        help="Comma-separated seconds to render")
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--classes", choices=["car", "car_bus_truck"], default="car_bus_truck")
    parser.add_argument("--model", type=Path, default=ROOT / "yolov8n.pt")
    parser.add_argument("--algorithm", choices=sorted(ALGORITHMS), default="A_existing")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs")
    args = parser.parse_args()

    bays = load_bays(args.map)
    model = YOLO(str(args.model))
    from matching import VEHICLE_CLASSES
    classes = VEHICLE_CLASSES[args.classes]
    algorithm = ALGORITHMS[args.algorithm]

    cap = cv2.VideoCapture(str(args.video))
    if not cap.isOpened():
        parser.error(f"Could not open {args.video}")
    fps = cap.get(cv2.CAP_PROP_FPS)
    args.output_dir.mkdir(exist_ok=True)

    for second in [float(s) for s in args.frames.split(",")]:
        cap.set(cv2.CAP_PROP_POS_MSEC, second * 1000)
        ok, frame = cap.retrieve()
        if not ok:
            print(f"Could not read frame at {second}s")
            continue
        t0 = time.perf_counter()
        result = model.predict(frame, imgsz=1280, conf=args.conf, classes=classes, verbose=False)[0]
        inference_ms = (time.perf_counter() - t0) * 1000
        boxes = result.boxes.xyxy.cpu().numpy()
        confs = result.boxes.conf.cpu().numpy()
        clss = result.boxes.cls.cpu().numpy()
        outcome = algorithm(boxes, bays)
        occupied, multi = (outcome if isinstance(outcome, tuple) else (outcome, 0))
        image = draw_frame(frame, boxes, confs, clss, bays, occupied, args.algorithm)
        out = args.output_dir / f"diag-{args.video.stem}-{second:g}s-{args.algorithm}.jpg"
        cv2.imwrite(str(out), image)
        print(f"{out.name}: vehicles={len(boxes)} occupied={len(occupied)} "
              f"multi-bay={multi} inference={inference_ms:.0f}ms")
        print(f"  occupied bays: {sorted(occupied)}")
    cap.release()


if __name__ == "__main__":
    main()
