"""Iteration 6, Task 3: long-running ONNX backend stability.

Checks memory growth, repeated model loading, repeated inference over
multiple full-video passes, degenerate frames, end-of-video behaviour and
resource release. Prints a timeline of current/peak RSS.

    python stability_test.py            # 3 full-video passes + edge cases
"""
import argparse
import gc
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO
from ultralytics.utils import LOGGER

from run_video import load_model

ROOT = Path(__file__).resolve().parent
LOGGER.setLevel("ERROR")


def rss_mb():
    out = subprocess.run(["ps", "-o", "rss=", "-p", str(__import__("os").getpid())],
                         capture_output=True, text=True).stdout
    return round(int(out.strip()) / 1024, 1) if out.strip() else float("nan")


def peak_rss_mb():
    import resource
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024), 1)


def full_video_pass(video, model, conf=0.20):
    """One production-style 2 fps pass; returns samples, detections, failures."""
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise RuntimeError("could not open video")
    fps = cap.get(cv2.CAP_PROP_FPS)
    index = 0
    next_sample = 0.0
    samples = detections = failures = 0
    while cap.grab():
        seconds = index / fps
        index += 1
        if seconds < next_sample:
            continue
        next_sample += 0.5
        ok, frame = cap.retrieve()
        if not ok:
            failures += 1  # unreadable sample: pipeline feeds tracker None
            continue
        samples += 1
        detections += len(model.predict(frame, imgsz=1280, conf=conf,
                                        classes=[2, 5, 7], verbose=False)[0].boxes)
    cap.release()
    return samples, detections, failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=ROOT.parent / "videos/VID20261207124252.mp4")
    parser.add_argument("--passes", type=int, default=3)
    args = parser.parse_args()

    gc.collect()
    print(f"start:            current RSS {rss_mb()} MB, peak {peak_rss_mb()} MB")

    print("repeated model loading (5x load + discard):")
    for i in range(5):
        model = YOLO(str(ROOT / "yolov8n.onnx"))
        model.predict(np.zeros((64, 64, 3), np.uint8), imgsz=1280, conf=0.5, verbose=False)
        del model
        gc.collect()
    print(f"  after 5 loads:  current RSS {rss_mb()} MB, peak {peak_rss_mb()} MB")

    model = load_model("onnx")
    assert str(type(model.predictor.model.backend).__name__) == "ONNXBackend"
    for i in range(1, args.passes + 1):
        t0 = time.perf_counter()
        samples, detections, failures = full_video_pass(args.video, model)
        print(f"  pass {i}:        {samples} samples, {detections} detections, "
              f"{failures} unreadable, {time.perf_counter() - t0:.1f} s, "
              f"current RSS {rss_mb()} MB, peak {peak_rss_mb()} MB")

    print("degenerate frames (no crash expected):")
    for name, frame in (("all-black 1920x1080", np.zeros((1080, 1920, 3), np.uint8)),
                        ("1x1 pixel", np.zeros((1, 1, 3), np.uint8)),
                        ("random noise", np.random.randint(0, 255, (540, 960, 3), np.uint8))):
        result = model.predict(frame, imgsz=1280, conf=0.25, classes=[2, 5, 7], verbose=False)[0]
        print(f"  {name:22s} -> {len(result.boxes)} detections")

    print("end-of-video: full_video_pass returned normally; VideoCapture released "
          "(no exception).")
    del model
    gc.collect()
    print(f"final:            current RSS {rss_mb()} MB, peak {peak_rss_mb()} MB "
          f"(initial peak was 5-load baseline; growth = final current - start current)")


if __name__ == "__main__":
    main()
