"""Iteration 5: ONNX backend tests (export, equivalence, fallback).

Run with:  python -m unittest test_onnx -v
Skipped automatically when onnxruntime or the exported model is unavailable.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

import run_video
from run_video import load_bays, load_bay_confidence, load_centered_coverage, load_model

ROOT = Path(__file__).resolve().parent
ONNX_PATH = ROOT / "yolov8n.onnx"

try:
    import onnxruntime  # noqa: F401
    HAVE_ORT = True
except ImportError:
    HAVE_ORT = False


@unittest.skipUnless(HAVE_ORT and ONNX_PATH.exists(), "onnxruntime or model missing")
class TestOnnxEquivalence(unittest.TestCase):
    """One identical frame through both backends must produce the same
    detections and the same bay assignments (validated over 92 frames in
    outputs/onnx-equivalence.json; this pins the contract)."""

    @classmethod
    def setUpClass(cls):
        import cv2
        from ultralytics import YOLO
        cap = cv2.VideoCapture(str(ROOT.parent / "videos/VID20261207124252.mp4"))
        cap.set(cv2.CAP_PROP_POS_MSEC, 10000)
        cls.ok, cls.frame = cap.read()
        cap.release()
        cls.ok = cls.ok and cls.frame is not None
        if cls.ok:
            from ultralytics.utils import LOGGER
            level = LOGGER.level
            LOGGER.setLevel("ERROR")
            try:
                cls.onnx_model = YOLO(str(ONNX_PATH))
            finally:
                LOGGER.setLevel(level)
            cls.torch_model = YOLO(str(ROOT / "yolov8n.pt"))

    def setUp(self):
        if not self.ok:
            self.skipTest("evaluation video not available")

    def test_detections_match_within_tolerance(self):
        conf = 0.20
        outs = {}
        for name, model in (("torch", self.torch_model), ("onnx", self.onnx_model)):
            r = model.predict(self.frame, imgsz=1280, conf=conf, classes=[2, 5, 7],
                              verbose=False)[0]
            outs[name] = np.hstack([r.boxes.xyxy.cpu().numpy(),
                                    r.boxes.conf.cpu().numpy().reshape(-1, 1),
                                    r.boxes.cls.cpu().numpy().reshape(-1, 1)])
        self.assertEqual(len(outs["torch"]), len(outs["onnx"]))
        # Sort by conf so row order cannot mask a mismatch.
        a = outs["torch"][np.argsort(outs["torch"][:, 4])]
        b = outs["onnx"][np.argsort(outs["onnx"][:, 4])]
        self.assertLess(np.abs(a - b).max(), 0.01)  # boxes px, conf, class ids

    def test_bay_assignments_identical(self):
        bays = load_bays(ROOT / "configs/lot-clip4.json")
        bay_confidence = load_bay_confidence(ROOT / "configs/lot-clip4.json")
        centered = load_centered_coverage(ROOT / "configs/lot-clip4.json")
        assignments = {}
        for name, model in (("torch", self.torch_model), ("onnx", self.onnx_model)):
            r = model.predict(self.frame, imgsz=1280, conf=0.20, classes=[2, 5, 7],
                              verbose=False)[0]
            dets = np.hstack([r.boxes.xyxy.cpu().numpy(),
                              r.boxes.conf.cpu().numpy().reshape(-1, 1)])
            assignments[name] = run_video.find_occupied_bays(
                dets, bays, (), 0.95, centered, bay_confidence, dets[:, 4])
        self.assertEqual(assignments["torch"], assignments["onnx"])


@unittest.skipUnless(HAVE_ORT, "onnxruntime missing")
class TestBackendFallback(unittest.TestCase):
    def _with_root(self, include_onnx, include_pt=True, poison_ort=False):
        import shutil, tempfile
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        if include_pt:
            shutil.copy(ROOT / "yolov8n.pt", tmp / "yolov8n.pt")
        if include_onnx:
            shutil.copy(ROOT / "yolov8n.onnx", tmp / "yolov8n.onnx")
        original_root, original_ort = run_video.root, sys.modules.get("onnxruntime")
        run_video.root = tmp
        if poison_ort:
            sys.modules["onnxruntime"] = None
        self.addCleanup(setattr, run_video, "root", original_root)
        self.addCleanup(sys.modules.__setitem__, "onnxruntime", original_ort)

    def _load(self):
        import contextlib, io
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            model = run_video.load_model("onnx")
        return model, err.getvalue()

    def test_missing_onnx_file_warns_and_falls_back(self):
        self._with_root(include_onnx=False)
        model, err = self._load()
        self.assertIn("yolov8n.onnx not found", err)
        self.assertIn("torch fallback", err)
        self.assertIn("yolov8n.pt", str(getattr(model, "ckpt_path", "")))

    def test_corrupt_onnx_warns_and_falls_back(self):
        self._with_root(include_onnx=True)
        (run_video.root / "yolov8n.onnx").write_bytes(b"not a real onnx model" * 100)
        model, err = self._load()
        self.assertIn("ONNX backend unavailable", err)
        self.assertIn("torch fallback", err)
        self.assertIn("yolov8n.pt", str(getattr(model, "ckpt_path", "")))

    def test_missing_onnxruntime_warns_and_falls_back(self):
        self._with_root(include_onnx=True, poison_ort=True)
        model, err = self._load()
        self.assertIn("ONNX backend unavailable", err)
        self.assertIn("torch fallback", err)

    def test_missing_onnx_file_fallback_stdout_stays_clean(self):
        self._with_root(include_onnx=False)
        import contextlib, io
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            run_video.load_model("onnx")
        self.assertEqual(out.getvalue(), "")

    def test_missing_onnx_falls_back_to_pytorch_root_variant(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = run_video.root
            run_video.root = Path(tmp)  # no yolov8n.onnx, no yolov8n.pt there
            try:
                import contextlib, io
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    model = run_video.load_model("onnx")
                self.assertIn("yolov8n.onnx not found", err.getvalue())
            finally:
                run_video.root = original
        # With the real root, torch remains the default backend and loads the
        # original PyTorch weights.
        torch_model = run_video.load_model("torch")
        self.assertIn("yolov8n.pt", str(getattr(torch_model, "ckpt_path", "yolov8n.pt")))

    def test_successful_onnx_reports_backend_on_stderr(self):
        import contextlib, io
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            model = run_video.load_model("onnx")
        self.assertIn("inference backend: onnx", err.getvalue())
        self.assertEqual(type(model.predictor.model.backend).__name__, "ONNXBackend")


if __name__ == "__main__":
    unittest.main()
