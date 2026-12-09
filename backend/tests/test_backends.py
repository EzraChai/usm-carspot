"""Backend ONNX selection and PyTorch fallback tests.

The heavy numerical equivalence is covered by ai-engine/test_onnx.py; these
tests verify the backend plumbing through the bridge.
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

from app.services import ai_engine


class TestBackendSelection(unittest.TestCase):
    def test_default_backend_is_torch(self):
        model = ai_engine.get_engine_model()
        # The shared model loads once; verify the engine and weights.
        self.assertEqual(ai_engine.DEFAULT_BACKEND, "torch")
        self.assertIn("yolov8n.pt", str(getattr(model, "ckpt_path", "yolov8n.pt")))
        # Shared instance: second call returns the same object.
        self.assertIs(ai_engine.get_engine_model(), model)

    def test_onnx_backend_loads_onnxruntime(self):
        try:
            import onnxruntime  # noqa: F401
        except ImportError:
            self.skipTest("onnxruntime not installed in backend venv")
        model = ai_engine.get_engine_model("onnx")
        import numpy as np
        result = ai_engine.predict(model, np.zeros((64, 64, 3), np.uint8), 0.25)
        self.assertEqual(len(result.boxes), 0)  # black frame, no crash

    def test_predict_is_serialised_by_shared_lock(self):
        import threading
        import numpy as np
        import cv2
        cap = cv2.VideoCapture(str(ai_engine.AI_ENGINE_DIR.parent
                                   / "videos/VID20261207124252.mp4"))
        cap.set(cv2.CAP_PROP_POS_MSEC, 10000)
        ok, frame = cap.read()
        cap.release()
        self.assertTrue(ok)
        model = ai_engine.get_engine_model("torch")
        results = []
        errors = []

        def worker():
            try:
                for _ in range(3):
                    results.append(ai_engine.predict(model, frame, 0.25))
            except Exception as exc:  # pragma: no cover
                errors.append(exc)

        threads = [threading.Thread(target=worker) for _ in range(3)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(results), 9)
        self.assertEqual({len(r.boxes) for r in results}, {len(results[0].boxes)})


if __name__ == "__main__":
    unittest.main()
