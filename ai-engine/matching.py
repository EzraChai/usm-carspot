"""Vehicle-to-bay matching algorithms used by diagnostics and experiments.

Each algorithm is a pure per-frame function: (boxes, bays) -> per-bay booleans.
`bays` is the mapping produced by run_video.load_bays: bay_id -> (polygon, area, min_coverage).
Boxes are rows of [x1, y1, x2, y2] optionally followed by conf and class columns.
"""
import cv2
import numpy as np

VEHICLE_CLASSES = {"car": [2], "car_bus_truck": [2, 5, 7]}


def ground_anchor(box, height_frac=0.90):
    """Ground-contact estimate: bottom-centre moved up by (1 - height_frac) of box height."""
    x1, y1, x2, y2 = box[:4]
    return (float((x1 + x2) / 2), float(y2 - (1.0 - height_frac) * (y2 - y1)))


def car_polygon(box):
    x1, y1, x2, y2 = box[:4]
    return np.array([[x1, y1], [x2, y1], [x2, y2], [x1, y2]], dtype=np.float32)


def coverage_ratios(box, bays):
    """Fraction of each bay's area covered by the box (can exceed 1 near the camera)."""
    car = car_polygon(box)
    ratios = {}
    for bay_id, (polygon, area, _minimum) in bays.items():
        overlap, _ = cv2.intersectConvexConvex(polygon, car)
        ratios[bay_id] = overlap / area if area > 0 else 0.0
    return ratios


def point_in_bays(anchor, bays):
    return [bid for bid, (polygon, _, _) in bays.items()
            if cv2.pointPolygonTest(polygon, anchor, False) >= 0]


def alg_existing(boxes, bays, previously_occupied=()):
    """Algorithm A: the current run_video.find_occupied_bays logic (re-implemented
    verbatim so experiments do not depend on run_video's temporal state)."""
    occupied = {}
    for box in boxes:
        anchor = ground_anchor(box, 0.90)
        x1, y1, x2, y2 = box[:4]
        car = car_polygon(box)
        best_bay, best_score = None, (False, 0.0)
        for bay_id, (polygon, area, minimum_coverage) in bays.items():
            centered = cv2.pointPolygonTest(polygon, anchor, False) >= 0
            if not centered and bay_id not in previously_occupied:
                continue
            if not centered:
                radius = float(x2 - x1) / 4
                strip = np.array(
                    [[anchor[0] - radius, anchor[1] - 0.5],
                     [anchor[0] + radius, anchor[1] - 0.5],
                     [anchor[0] + radius, anchor[1] + 0.5],
                     [anchor[0] - radius, anchor[1] + 0.5]], dtype=np.float32)
                contact, _ = cv2.intersectConvexConvex(polygon, strip)
                if contact <= 0:
                    continue
            overlap, _ = cv2.intersectConvexConvex(polygon, car)
            coverage = overlap / area
            score = (centered, coverage)
            if coverage >= minimum_coverage and score > best_score:
                best_bay, best_score = bay_id, score
        if best_bay is not None:
            occupied[best_bay] = True
    return occupied


def alg_point_in_polygon(boxes, bays, height_frac=0.90):
    """Algorithm C: a bay is occupied when a vehicle's ground-contact point is inside it."""
    occupied = {}
    multi = 0
    for box in boxes:
        hits = point_in_bays(ground_anchor(box, height_frac), bays)
        if len(hits) > 1:
            multi += 1
        for bay_id in hits:
            occupied[bay_id] = True
    return occupied, multi


def alg_coverage(boxes, bays, threshold=None, per_bay=False):
    """Algorithm D: a bay is occupied when box/bay intersection reaches the threshold.
    threshold=None with per_bay=True uses each bay's configured minimum coverage."""
    occupied = {}
    multi = 0
    for box in boxes:
        ratios = coverage_ratios(box, bays)
        hits = []
        for bay_id, coverage in ratios.items():
            minimum = bays[bay_id][2] if (threshold is None and per_bay) else threshold
            if coverage >= minimum:
                hits.append(bay_id)
        if len(hits) > 1:
            multi += 1
        for bay_id in hits:
            occupied[bay_id] = True
    return occupied, multi


def alg_combined(boxes, bays, anchor_frac=0.90, anchor_min=0.15, strong_min=0.50):
    """Algorithm E: anchor-in-bay plus modest coverage, or strong coverage alone.
    Each vehicle claims at most one bay (highest coverage among anchor hits)."""
    occupied = {}
    for box in boxes:
        anchor = ground_anchor(box, anchor_frac)
        hits = point_in_bays(anchor, bays)
        ratios = coverage_ratios(box, bays)
        best = None
        for bay_id in hits:
            if ratios[bay_id] >= anchor_min and (best is None or ratios[bay_id] > ratios[best]):
                best = bay_id
        if best is None:
            for bay_id, coverage in sorted(ratios.items(), key=lambda kv: -kv[1]):
                if coverage >= strong_min:
                    best = bay_id
                    break
        if best is not None:
            occupied[best] = True
    return occupied


ALGORITHMS = {
    "A_existing": lambda boxes, bays: alg_existing(boxes, bays),
    "C_point_100": lambda boxes, bays: alg_point_in_polygon(boxes, bays, 1.00),
    "C_point_95": lambda boxes, bays: alg_point_in_polygon(boxes, bays, 0.95),
    "C_point_90": lambda boxes, bays: alg_point_in_polygon(boxes, bays, 0.90),
    "D_cov_020": lambda boxes, bays: alg_coverage(boxes, bays, 0.20),
    "D_cov_030": lambda boxes, bays: alg_coverage(boxes, bays, 0.30),
    "D_cov_040": lambda boxes, bays: alg_coverage(boxes, bays, 0.40),
    "D_cov_050": lambda boxes, bays: alg_coverage(boxes, bays, 0.50),
    "D_per_bay": lambda boxes, bays: alg_coverage(boxes, bays, per_bay=True),
    "E_combined_90": lambda boxes, bays: alg_combined(boxes, bays, 0.90),
    "E_combined_95": lambda boxes, bays: alg_combined(boxes, bays, 0.95),
}
