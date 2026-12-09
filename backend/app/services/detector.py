"""Bay-map discovery and model weights for the backend.

The detection pipeline itself (preprocessing, letterboxing, NMS, confidence
floors, bay matching, temporal filtering, drift detection) is the validated
AI engine imported through app.services.ai_engine - nothing is reimplemented
here. This module keeps the historical import surface used by the API and
location services.
"""
import threading
from pathlib import Path

from app.services import ai_engine

AI_ENGINE_DIR = ai_engine.AI_ENGINE_DIR
CONFIGS_DIR = ai_engine.CONFIGS_DIR

_model_cache: dict[str, object] = {}
_cache_lock = threading.RLock()


def available_maps() -> list[str]:
    return sorted(path.name for path in ai_engine.CONFIGS_DIR.glob("*.json"))


def get_model():
    """Shared YOLO model (AI_BACKEND env, PyTorch fallback) - kept for
    backwards compatibility with older import sites."""
    return ai_engine.get_engine_model()


__all__ = ["AI_ENGINE_DIR", "CONFIGS_DIR", "available_maps", "get_model"]
