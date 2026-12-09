"""Iteration 3, Task 6: PyTorch YOLOv8n performance baseline (no export, no
backend change). Separates YOLO inference time from the occupancy-processing
time and reports latency percentiles on the CPU device.

  python benchmark.py                 # 60 samples at 2 fps on the eval video
  python benchmark.py --frames 92 --device cpu
"""
import argparse
import resource
import time
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from run_video import (find_occupied_bays, load_anchor_height, load_bays,
                       load_centered_coverage, load_grace_samples)

ROOT = Path(__file__).resolve().parent


def rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=ROOT.parent / "videos/VID20261207124252.mp4")
    parser.add_argument("--model", type=Path, default=None,
                        help="Weights file (default: backend's yolov8n.pt / yolov8n.onnx)")
    parser.add_argument("--backend", choices=["torch", "onnx"], default="torch")
    parser.add_argument("--map", type=Path, default=ROOT / "configs/lot-clip4.json")
    parser.add_argument("--frames", type=int, default=60)
    parser.add_argument("--device", default="cpu", help="'cpu' or 'auto' (mps if available)")
    args = parser.parse_args()

    from run_video import load_model
    bays = load_bays(args.map)
    anchor_height = load_anchor_height(args.map)
    centered_coverage = load_centered_coverage(args.map)
    weights = args.model or (ROOT / ("yolov8n.onnx" if args.backend == "onnx" else "yolov8n.pt"))
    print(f"Backend: {args.backend}, weights: {weights.name} "
          f"({weights.stat().st_size / 1e6:.1f} MB), imgsz=1280, conf=0.25, "
          f"classes=[2,5,7], device={args.device}")

    rss_before = rss_mb()
    t0 = time.perf_counter()
    if args.backend == "onnx":
        model = load_model("onnx")
        device = None
    else:
        model = YOLO(str(weights))
        device = None if args.device == "auto" else args.device
    load_s = time.perf_counter() - t0

    cap = cv2.VideoCapture(str(args.video))
    if not cap.isOpened():
        parser.error(f"Could not open {args.video}")
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    index = 0
    next_sample_time = 0.0
    while cap.grab() and len(frames) < args.frames:
        seconds = index / fps
        index += 1
        if seconds < next_sample_time:
            continue
        next_sample_time += 0.5
        ok, frame = cap.retrieve()
        if ok:
            frames.append(frame)
    cap.release()
    print(f"Sampled {len(frames)} frames at 2 fps from {args.video.name}")

    # Warm-up (excluded from statistics).
    for frame in frames[:5]:
        model.predict(frame, imgsz=1280, conf=0.25, classes=[2, 5, 7],
                      device=device, verbose=False)

    inference_ms, matching_ms, end_to_end_ms = [], [], []
    cpu_before = time.process_time()
    wall_before = time.perf_counter()
    for frame in frames:
        t_start = time.perf_counter()
        result = model.predict(frame, imgsz=1280, conf=0.25, classes=[2, 5, 7],
                               device=device, verbose=False)[0]
        t_infer = time.perf_counter()
        boxes = result.boxes.xyxy.cpu().numpy()
        find_occupied_bays(boxes, bays, (), anchor_height, centered_coverage)
        t_match = time.perf_counter()
        inference_ms.append((t_infer - t_start) * 1000)
        matching_ms.append((t_match - t_infer) * 1000)
        end_to_end_ms.append((t_match - t_start) * 1000)
    wall_s = time.perf_counter() - wall_before
    cpu_s = time.process_time() - cpu_before

    def stats(values):
        return (f"avg={np.mean(values):7.1f}  median={np.median(values):7.1f}  "
                f"p95={np.percentile(values, 95):7.1f}  min={np.min(values):6.1f}  "
                f"max={np.max(values):7.1f} ms")

    print(f"YOLO inference  (n={len(frames)}): {stats(inference_ms)}")
    print(f"Occupancy match (n={len(frames)}): {stats(matching_ms)}")
    print(f"End-to-end sample:             {stats(end_to_end_ms)}")
    print(f"Total processing: {wall_s:.1f} s wall, {cpu_s:.1f} s process CPU "
          f"({cpu_s / wall_s:.0%} of one core), load model {load_s:.1f} s")
    print(f"Peak RSS: {rss_before:.0f} MB before model load -> {rss_mb():.0f} MB peak "
          f"(macOS ru_maxrss, whole process)")
    print("Hardware note: Apple Silicon laptop CPU; the deployment server CPU was "
          "not available, so treat absolute numbers as an upper-bound-class reference.")


if __name__ == "__main__":
    main()
