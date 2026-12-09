"""Bridge to the validated CarSpot AI engine (../ai-engine).

Imports the actual engine modules (run_video, occupancy_filter, drift_check)
instead of reimplementing their algorithms. The engine directory is placed on
sys.path once; all inference state (model, backend selection, thread safety)
is managed here.

Inference backend selection: AI_BACKEND env var ("torch" default, "onnx"
optional). One shared model instance serves every monitor; predictions are
serialised by a lock because ultralytics predictor state is not thread-safe.
PyTorch fallback on any ONNX failure is inherited from run_video.load_model.
"""
import os
import sys
import threading
from pathlib import Path

AI_ENGINE_DIR = Path(
    os.getenv("AI_ENGINE_DIR", Path(__file__).resolve().parents[3] / "ai-engine")
)
CONFIGS_DIR = AI_ENGINE_DIR / "configs"

if str(AI_ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(AI_ENGINE_DIR))

# Imported after the path insertion: these are the validated implementations.
import run_video  # noqa: E402
from drift_check import AlignmentMonitor  # noqa: E402
from occupancy_filter import OccupancyFilter, RecentOccupancy  # noqa: E402

DEFAULT_BACKEND = os.getenv("AI_BACKEND", "torch").strip().lower()
if DEFAULT_BACKEND not in ("torch", "onnx"):
    raise RuntimeError(f"Invalid AI_BACKEND {DEFAULT_BACKEND!r}: use 'torch' or 'onnx'")

_model = None
_model_lock = threading.RLock()


def get_engine_model(backend: str | None = None):
    """Return the shared YOLO model for the requested backend (thread-safe).

    One instance is shared by all monitors: the weights are read-only and
    every predict() call is serialised by _model_lock, so concurrent monitors
    cannot corrupt predictor state. Falls back to PyTorch on ONNX failure
    (run_video.load_model reports the actual backend on stderr).
    """
    global _model
    with _model_lock:
        if _model is None:
            _model = run_video.load_model(backend or DEFAULT_BACKEND)
        return _model


def predict(model, frame, conf: float, classes=(2, 5, 7)):
    """Thread-safe inference with the shared model; returns an ultralytics
    Results object with the engine's preprocessing, NMS and filtering."""
    with _model_lock:
        return model.predict(frame, imgsz=1280, conf=conf, classes=list(classes),
                             verbose=False)[0]


def load_engine_config(map_path: Path) -> dict:
    """Every validated per-camera setting for one bay map, in one call."""
    return {
        "bays": run_video.load_bays(Path(map_path)),
        "anchor_height": run_video.load_anchor_height(Path(map_path)),
        "centered_coverage": run_video.load_centered_coverage(Path(map_path)),
        "bay_confidence": run_video.load_bay_confidence(Path(map_path)),
        "grace_samples": run_video.load_grace_samples(Path(map_path)),
        "masked_bays": run_video.load_masked_bays(Path(map_path)),
        "inference_confidence": run_video.inference_confidence(
            run_video.load_bay_confidence(Path(map_path))),
    }


def match_occupancy(boxes, confidences, config, previous_bays=()):
    """Run the validated matcher with the camera's configured parameters."""
    return run_video.find_occupied_bays(
        boxes, config["bays"], previous_bays, config["anchor_height"],
        config["centered_coverage"], config["bay_confidence"], confidences)


__all__ = [
    "AI_ENGINE_DIR", "CONFIGS_DIR", "DEFAULT_BACKEND",
    "OccupancyFilter", "RecentOccupancy", "AlignmentMonitor",
    "get_engine_model", "load_engine_config", "match_occupancy", "predict",
    "run_video",
]
