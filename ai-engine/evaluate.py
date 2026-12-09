"""Phase 5: score every algorithm from experiments.json against labelled frames.

  python evaluate.py                          # first 4 labelled frames held out for calibration
  python evaluate.py --calibration-frames 0   # score all labelled frames

Metrics per algorithm (bays labelled 'unknown' are skipped):
accuracy, precision, recall, F1, false-positive rate, false-negative rate.
Only frames present in both the ground-truth sheet and experiments.json count.
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def confusion(frame_pred, frame_truth):
    tp = fp = tn = fn = 0
    per_bay_errors = {}
    for bay, actual in frame_truth.items():
        if actual not in ("occupied", "empty"):
            continue
        predicted = bay in frame_pred
        actual = actual == "occupied"
        if predicted and actual:
            tp += 1
        elif predicted and not actual:
            fp += 1
            per_bay_errors[bay] = "FP"
        elif not predicted and actual:
            fn += 1
            per_bay_errors[bay] = "FN"
        else:
            tn += 1
    return tp, fp, tn, fn, per_bay_errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ground-truth", type=Path, default=ROOT / "validation/ground-truth.json")
    parser.add_argument("--experiments", type=Path, default=ROOT / "outputs/experiments.json")
    parser.add_argument("--calibration-frames", type=int, default=4,
                        help="First N labelled frames used for tuning; excluded from scoring")
    parser.add_argument("--frames-slice", default="4:",
                        help="Python slice over sheet frames to score, e.g. '4:12' or '12:'. "
                             "Default '4:' scores everything after the calibration frames.")
    args = parser.parse_args()

    truth = json.loads(args.ground_truth.read_text())
    results = json.loads(args.experiments.read_text())
    valid = {"occupied", "empty", "unknown", None}
    for frame in truth["frames"]:
        for bay, value in frame["bays"].items():
            if value not in valid:
                parser.error(f"Malformed label at t={frame['second']}s bay {bay}: {value!r}. "
                             f"Use 'occupied', 'empty', 'unknown' or null.")
    parts = args.frames_slice.split(":")
    start = int(parts[0]) if parts[0] else None
    stop = int(parts[1]) if len(parts) > 1 and parts[1] else None
    if args.frames_slice != "4:":
        args.calibration_frames = 0  # explicit slice defines its own split
    labelled = truth["frames"][start:stop]
    if args.frames_slice == "4:":
        labelled = truth["frames"][args.calibration_frames:]
    if not labelled:
        parser.error("No evaluation frames left after the calibration split; label more frames "
                     "or lower --calibration-frames.")

    print(f"Ground truth: {truth['video']} / {truth['map']}, "
          f"{len(labelled)} eval frames ({args.calibration_frames} held out for calibration)\n")

    rows = []
    for name, data in results["algorithms"].items():
        tp = fp = tn = fn = 0
        bay_errors = {}
        for frame in labelled:
            second = f"{frame['second']:.1f}"
            if second not in data["per_frame"]:
                continue
            t, f, n, m, errors = confusion(data["per_frame"][second], frame["bays"])
            tp += t; fp += f; tn += n; fn += m
            for bay, kind in errors.items():
                bay_errors.setdefault(bay, []).append(kind)
        total = tp + fp + tn + fn
        if total == 0:
            continue
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        rows.append({
            "algorithm": name, "labelled_bays": total, "TP": tp, "FP": fp, "FN": fn, "TN": tn,
            "accuracy": (tp + tn) / total,
            "precision": precision, "recall": recall,
            "F1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
            "FPR": fp / (fp + tn) if fp + tn else 0.0,
            "FNR": fn / (fn + tp) if fn + tp else 0.0,
            "bay_errors": bay_errors,
        })

    rows.sort(key=lambda r: -r["F1"])
    header = f"{'algorithm':16s} {'acc':>6s} {'prec':>6s} {'rec':>6s} {'F1':>6s} {'FPR':>6s} {'FNR':>6s}  {'FP':>4s} {'FN':>4s} {'bays':>5s}"
    print(header)
    print("-" * len(header))
    for r in rows:
        print(f"{r['algorithm']:16s} {r['accuracy']:6.3f} {r['precision']:6.3f} {r['recall']:6.3f} "
              f"{r['F1']:6.3f} {r['FPR']:6.3f} {r['FNR']:6.3f}  {r['FP']:4d} {r['FN']:4d} {r['labelled_bays']:5d}")

    best = rows[0]
    if best["bay_errors"]:
        hot = {b: f"{kinds.count('FP')}FP/{kinds.count('FN')}FN" for b, kinds in best["bay_errors"].items()}
        print(f"\nMost frequent errors for {best['algorithm']}: " +
              ", ".join(f"{b}={v}" for b, v in sorted(hot.items(), key=lambda kv: -len(kv[1]))[:8]))

    out = ROOT / "outputs/evaluation.json"
    for r in rows:
        r["bay_errors"] = {b: v for b, v in r["bay_errors"].items()}
    out.write_text(json.dumps({"ground_truth": str(args.ground_truth),
                               "calibration_frames": args.calibration_frames,
                               "results": rows}, indent=1))
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
