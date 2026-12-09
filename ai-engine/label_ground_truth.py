"""Phase 5: sample frames for manual ground-truth labelling.

Writes one annotated overlay image per sampled frame (predictions pre-filled in
the template so you only correct mistakes) plus a JSON labelling sheet:

  python label_ground_truth.py                       # 12 frames, A_existing prefill
  python label_ground_truth.py --frames 20 --prefill C_point_95
  python label_ground_truth.py --frames 20 --append  # add frames, keep labelled ones

Open each image in outputs/ground-truth/, compare it with the video, then edit
validation/ground-truth.json: for every bay set "occupied", "empty", or
"unknown" (visually ambiguous / obscured). Bays masked in lot_status.py are
pre-set to "unknown" and can be overwritten. Afterwards run evaluate.py.

--append never touches existing frame entries or their labels; new frames are
appended after the existing ones. Prefilled values are labelling aids only -
always verify them against the video; never accept them as ground truth.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from diagnostics import draw_frame
from lot_status import MASKED
from matching import ALGORITHMS, VEHICLE_CLASSES
from run_video import (find_occupied_bays, load_anchor_height, load_bays,
                       load_centered_coverage)

ROOT = Path(__file__).resolve().parent


def prefill_occupied(args, boxes, bays):
    """Prefill predictions: an experiment algorithm or the production config."""
    if args.prefill == "production":
        return find_occupied_bays(boxes, bays,
                                  anchor_height=load_anchor_height(args.map),
                                  centered_coverage=load_centered_coverage(args.map))
    outcome = ALGORITHMS[args.prefill](boxes, bays)
    return outcome[0] if isinstance(outcome, tuple) else outcome


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=ROOT.parent / "videos/VID20261207124252.mp4")
    parser.add_argument("--map", type=Path, default=ROOT / "configs/lot-clip4.json")
    parser.add_argument("--model", type=Path, default=ROOT / "yolov8n.pt")
    parser.add_argument("--frames", type=int, default=12, help="Number of frames to label")
    parser.add_argument("--prefill", choices=["production"] + sorted(ALGORITHMS),
                        default="A_existing")
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--classes", choices=["car", "car_bus_truck"], default="car_bus_truck")
    parser.add_argument("--output", type=Path, default=ROOT / "validation/ground-truth.json")
    parser.add_argument("--image-dir", type=Path, default=ROOT / "outputs/ground-truth")
    parser.add_argument("--append", action="store_true",
                        help="Add frames to an existing sheet without touching its labels")
    args = parser.parse_args()

    bays = load_bays(args.map)
    model = YOLO(str(args.model))
    classes = VEHICLE_CLASSES[args.classes]

    cap = cv2.VideoCapture(str(args.video))
    if not cap.isOpened():
        parser.error(f"Could not open {args.video}")
    fps = cap.get(cv2.CAP_PROP_FPS)
    duration = cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps
    grid = [round(float(s), 1) for s in np.arange(1.0, duration, 0.5)]
    if args.append and args.output.exists():
        sheet = json.loads(args.output.read_text(encoding="utf-8"))
        existing = [f for f in sheet["frames"]]
        taken = {f["second"] for f in existing}
        candidates = [s for s in grid if s not in taken]
        if args.frames > len(candidates):
            parser.error(f"Only {len(candidates)} unlabelled grid frames remain")
        picks = sorted({candidates[i] for i in
                        np.linspace(0, len(candidates) - 1, args.frames).round().astype(int)})
        print(f"Appending {len(picks)} new frames; preserving {len(existing)} existing entries.")
    else:
        sheet = {"video": args.video.name, "map": args.map.name,
                 "prefill_algorithm": args.prefill,
                 "instructions": "Set each bay to 'occupied', 'empty', or 'unknown'. "
                                 "Correct the prefilled values.",
                 "frames": []}
        picks = []
        for s in np.linspace(grid[0], grid[-1], args.frames):
            snapped = round(round(float(s) / 0.5) * 0.5, 1)
            if snapped not in picks and snapped <= grid[-1]:
                picks.append(snapped)
    args.image_dir.mkdir(parents=True, exist_ok=True)

    for second in picks:
        cap.set(cv2.CAP_PROP_POS_MSEC, second * 1000)
        ok, frame = cap.retrieve()
        if not ok:
            parser.error(f"Could not read frame at {second:.1f}s")
        result = model.predict(frame, imgsz=1280, conf=args.conf, classes=classes, verbose=False)[0]
        boxes = result.boxes.xyxy.cpu().numpy()
        confs = result.boxes.conf.cpu().numpy()
        clss = result.boxes.cls.cpu().numpy()
        occupied = prefill_occupied(args, boxes, bays)
        image = draw_frame(frame, boxes, confs, clss, bays, occupied)
        name = f"gt-{args.video.stem}-{second:.1f}s.jpg"
        cv2.imwrite(str(args.image_dir / name), image)
        bays_state = {bay: ("unknown" if bay in MASKED else
                            ("occupied" if bay in occupied else "empty")) for bay in bays}
        sheet["frames"].append({"second": round(second, 1), "image": str(args.image_dir / name),
                                "bays": bays_state})
        print(f"{name}: prefill occupied={sum(v == 'occupied' for v in bays_state.values())}")
    cap.release()

    args.output.write_text(json.dumps(sheet, indent=1), encoding="utf-8")
    print(f"Wrote {args.output} ({len(sheet['frames'])} frames) - "
          f"label the new frames, then run: python evaluate.py")


if __name__ == "__main__":
    main()
