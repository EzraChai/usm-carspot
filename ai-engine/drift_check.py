"""Camera alignment validation: detect bay-map drift from vehicle anchors.

Principle: vehicles that stay put for several seconds (parked cars, the lorry)
should have ground-contact anchors inside bay polygons. Ordinary detection
errors are excluded by requiring persistent, reasonably confident tracks;
vehicles genuinely outside the mapped rows (e.g. beyond the last bay) are
excluded by only counting tracks near the mapped area (inside the convex hull
of all bays plus a margin). Camera drift moves *every* anchor, so the
in-bay share of persistent tracks drops systematically.

Statuses:
  aligned               in-bay ratio >= 0.80
  warning               0.60 <= ratio < 0.80   (possible drift - verify the map)
  unreliable            ratio < 0.60            (re-map before trusting output)
  insufficient-evidence too few samples or persistent tracks to judge

Usage:
  python drift_check.py --video ../videos/VID20261207124252.mp4
  python drift_check.py --video ... --map configs/lot-clip4.json --json
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from run_video import load_anchor_height, load_bays

ROOT = Path(__file__).resolve().parent

ALIGNED_RATIO = 0.80
WARNING_RATIO = 0.60
IDENTITY_WARNING = 0.15
IDENTITY_UNRELIABLE = 0.30


class AlignmentMonitor:
    """Accumulate persistent-vehicle anchors and score map alignment."""

    def __init__(self, bays, anchor_height=0.95, conf=0.35, match_radius=60.0,
                 hull_margin=60.0, min_track_samples=8, min_track_span=4.0,
                 min_tracks=5, min_video_samples=20):
        self.polygons = [polygon for polygon, _area, _minimum in bays.values()]
        self.hull = cv2.convexHull(np.concatenate(self.polygons).astype(np.float32))
        self.anchor_height = anchor_height
        self.conf = conf
        self.match_radius = match_radius
        self.hull_margin = hull_margin
        self.min_track_samples = min_track_samples
        self.min_track_span = min_track_span
        self.min_tracks = min_tracks
        self.min_video_samples = min_video_samples
        self.video_samples = 0
        self._tracks = []  # [running_centre, anchors, times, box_centre_xs]

    def observe(self, seconds, boxes, confidences):
        """Feed one sampled frame; boxes are rows of x1, y1, x2, y2."""
        self.video_samples += 1
        for box, conf in zip(boxes, confidences):
            if conf < self.conf:
                continue
            x1, y1, x2, y2 = box[:4]
            centre = np.array([(x1 + x2) / 2, (y1 + y2) / 2])
            anchor = np.array([centre[0], y2 - (1 - self.anchor_height) * (y2 - y1)])
            for track in self._tracks:
                if np.linalg.norm(track[0] - centre) < self.match_radius:
                    track[0] = 0.9 * track[0] + 0.1 * centre
                    track[1].append(anchor)
                    track[2].append(seconds)
                    track[3].append(float(centre[0]))
                    break
            else:
                self._tracks.append([centre, [anchor], [seconds], [float(centre[0])]])

    def status(self):
        persistent = [t for t in self._tracks
                      if len(t[2]) >= self.min_track_samples
                      and max(t[2]) - min(t[2]) >= self.min_track_span]
        in_hull = in_bay = 0
        offsets = []
        for track in persistent:
            anchor = np.mean(track[1], axis=0)
            if cv2.pointPolygonTest(self.hull, (float(anchor[0]), float(anchor[1])),
                                    True) < -self.hull_margin:
                continue  # vehicle genuinely outside the mapped area
            in_hull += 1
            box_centre_x = float(np.mean(track[3]))
            for polygon in self.polygons:
                if cv2.pointPolygonTest(polygon, (float(anchor[0]), float(anchor[1])),
                                        False) >= 0:
                    in_bay += 1
                    xs = polygon[:, 0]
                    width = float(xs.max() - xs.min())
                    if width > 0:
                        bay_centre_x = float((xs.max() + xs.min()) / 2)
                        offsets.append((box_centre_x - bay_centre_x) / width)
                    break
        result = {"video_samples": self.video_samples, "persistent_tracks": len(persistent),
                  "tracks_near_map": in_hull, "tracks_in_bay": in_bay}
        if self.video_samples < self.min_video_samples or in_hull < self.min_tracks:
            result["status"] = "insufficient-evidence"
            result["ratio"] = round(in_bay / in_hull, 2) if in_hull else None
            return result
        ratio = in_bay / in_hull
        result["ratio"] = round(ratio, 2)
        if ratio >= ALIGNED_RATIO:
            containment_status = "aligned"
        elif ratio >= WARNING_RATIO:
            containment_status = "warning"
        else:
            containment_status = "unreliable"

        # Bay-identity consistency: parked cars sit near their bay's centre, so
        # the mean normalised x-offset of in-bay persistent tracks is ~0 when
        # aligned. Camera drift moves every car the same way, so the mean
        # offset shifts systematically - this catches pure horizontal drift
        # that containment cannot see (a car shifted sideways still lands in
        # *some* adjacent bay of the same row).
        identity_status = "aligned"
        if in_bay >= self.min_tracks and offsets:
            result["identity_mean_offset"] = round(float(np.mean(offsets)), 3)
            mean_offset = abs(float(np.mean(offsets)))
            if mean_offset >= IDENTITY_UNRELIABLE:
                identity_status = "unreliable"
            elif mean_offset >= IDENTITY_WARNING:
                identity_status = "warning"
        severity = {"aligned": 0, "warning": 1, "unreliable": 2}
        result["containment_status"] = containment_status
        result["identity_status"] = identity_status
        result["status"] = max((containment_status, identity_status), key=lambda s: severity[s])
        return result


def sample_video(video, model, monitor, classes=(2, 5, 7), conf=0.15):
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise ValueError(f"Cannot open {video}")
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps > 0:
        raise ValueError("No frame rate")
    index = 0
    next_sample_time = 0.0
    while cap.grab():
        seconds = index / fps
        index += 1
        if seconds < next_sample_time:
            continue
        next_sample_time += 0.5
        ok, frame = cap.retrieve()
        if not ok:
            continue
        result = model.predict(frame, imgsz=1280, conf=conf, classes=list(classes),
                               verbose=False)[0]
        monitor.observe(seconds, result.boxes.xyxy.cpu().numpy(),
                        result.boxes.conf.cpu().numpy())
    cap.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--map", type=Path, default=ROOT / "configs/lot-clip4.json")
    parser.add_argument("--model", type=Path, default=ROOT / "yolov8n.pt")
    parser.add_argument("--json", action="store_true", help="Print result as JSON")
    args = parser.parse_args()

    bays = load_bays(args.map)
    monitor = AlignmentMonitor(bays, anchor_height=load_anchor_height(args.map))
    sample_video(args.video, YOLO(str(args.model)), monitor)
    result = {"video": args.video.name, "map": args.map.name, **monitor.status()}
    if args.json:
        print(json.dumps(result))
    else:
        identity = result.get("identity_mean_offset")
        print(f"calibration: {result['status']} (in-bay {result['tracks_in_bay']}/"
              f"{result['tracks_near_map']} persistent tracks, ratio {result['ratio']}"
              + (f", identity offset {identity:+.3f}" if identity is not None else "") + ")")
        if result["status"] == "warning":
            print("  Vehicle anchors frequently fall outside bay polygons - verify the "
                  "camera position before trusting bay states.", file=sys.stderr)
        elif result["status"] == "unreliable":
            print("  Most persistent vehicle anchors miss the bay map - re-calibrate "
                  "the bay polygons before trusting bay states.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
