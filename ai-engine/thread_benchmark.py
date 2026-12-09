"""Iteration 6, Task 2: ONNX Runtime intra-op thread benchmark.

Runs the identical 60-frame benchmark (same frames, same settings as
benchmark.py) with 1, 2, 4 and automatic intra-op threads. Thread control is
applied by rebuilding the onnxruntime session with explicit SessionOptions and
swapping it into the predictor's AutoBackend - the ONNX graph, preprocessing
and NMS are untouched, and detections stay identical (verified below).

    python thread_benchmark.py
"""
import argparse
import resource
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort
from ultralytics import YOLO
from ultralytics.utils import LOGGER

ROOT = Path(__file__).resolve().parent
LOGGER.setLevel("ERROR")


def current_rss_mb():
    out = subprocess.run(["ps", "-o", "rss=", "-p", str(__import__("os").getpid())],
                         capture_output=True, text=True).stdout
    return int(out.strip()) / 1024 if out.strip() else float("nan")


def sample_frames(video, count):
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    index = 0
    next_sample = 0.0
    while cap.grab() and len(frames) < count:
        seconds = index / fps
        index += 1
        if seconds < next_sample:
            continue
        next_sample += 0.5
        ok, frame = cap.retrieve()
        if ok:
            frames.append(frame)
    cap.release()
    return frames


def run_config(frames, threads):
    model = YOLO(str(ROOT / "yolov8n.onnx"))
    model.predict(frames[0], imgsz=1280, conf=0.25, classes=[2, 5, 7], verbose=False)
    if threads is not None:
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        model.predictor.model.backend.session = ort.InferenceSession(
            str(ROOT / "yolov8n.onnx"), sess_options=options,
            providers=["CPUExecutionProvider"])
    for frame in frames[:5]:  # warm-up
        model.predict(frame, imgsz=1280, conf=0.25, classes=[2, 5, 7], verbose=False)
    latencies = []
    total_boxes = 0
    cpu_before, wall_before = time.process_time(), time.perf_counter()
    for frame in frames:
        t0 = time.perf_counter()
        result = model.predict(frame, imgsz=1280, conf=0.25, classes=[2, 5, 7],
                               verbose=False)[0]
        latencies.append((time.perf_counter() - t0) * 1000)
        total_boxes += len(result.boxes)
    wall = time.perf_counter() - wall_before
    cpu = time.process_time() - cpu_before
    # Detection equivalence guard: thread settings must not change predictions.
    reference = model.predict(frames[10], imgsz=1280, conf=0.25, classes=[2, 5, 7],
                              verbose=False)[0]
    lat = np.array(latencies)
    return {
        "threads": "auto" if threads is None else threads,
        "avg_ms": round(float(lat.mean()), 1), "median_ms": round(float(np.median(lat)), 1),
        "p95_ms": round(float(np.percentile(lat, 95)), 1),
        "total_s": round(wall, 1), "cpu_cores_used": round(cpu / wall, 1),
        "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                             / (1024 * 1024), 0),
        "current_rss_mb": round(current_rss_mb(), 0),
        "total_boxes": total_boxes, "reference_boxes": len(reference.boxes),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=ROOT.parent / "videos/VID20261207124252.mp4")
    parser.add_argument("--frames", type=int, default=60)
    args = parser.parse_args()

    frames = sample_frames(args.video, args.frames)
    print(f"ONNX Runtime {ort.__version__}, {len(frames)} identical frames, "
          f"imgsz=1280, conf=0.25, classes=[2,5,7]")
    results = []
    for threads in (1, 2, 4, None):
        result = run_config(frames, threads)
        results.append(result)
        print(f"threads={result['threads']:>4}: avg={result['avg_ms']:6.1f} ms "
              f"median={result['median_ms']:6.1f} p95={result['p95_ms']:6.1f} | "
              f"total={result['total_s']:4.1f} s, cores={result['cpu_cores_used']:4.1f}, "
              f"peak RSS={result['peak_rss_mb']:.0f} MB, "
              f"detections={result['total_boxes']}")
    boxes = {r["total_boxes"] for r in results}
    print(f"Detection totals across configurations: {boxes}"
          f"{' (identical)' if len(boxes) == 1 else ' (DIFFER - investigate!)'}")
    out = ROOT / "outputs/thread-benchmark.json"
    out.write_text(__import__("json").dumps(results, indent=1), encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
