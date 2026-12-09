# CarSpot Occupancy Accuracy Investigation

Camera: fixed second-floor smartphone overlooking the outdoor lot (clip-4 framing,
1920x1080). Evaluation video: `videos/VID20261207124252.mp4` (45.7 s, 29.97 fps),
sampled at the production rate of 2 fps (92 frames). Bay map: `configs/lot-clip4.json`
(23 bays, `lot-clip4.toml` default coverage 0.30, 9 bays masked in `lot_status.py`).
Nothing in `data/` or `configs/` was modified; all new artefacts live in `outputs/`
and `validation/`.

## 1. Diagnosis of the existing algorithm

Findings from code inspection (`run_video.py`, `lot_status.py`, `occupancy_filter.py`)
and measurement, ordered by measured impact:

1. **Camera drift invalidates the bay map silently (largest observed error source).**
   The map is pixel coordinates for one exact camera placement. A second clip from
   the same lot (`VID20261206104448.mp4`, camera re-mounted) shows the map offset by
   about +123 px / +87 px: vehicle ground-anchors land inside a mapped bay only 51 %
   of the time versus 88 % after warping the polygons to match the footage (random
   baseline 16 %). `lot_status.py` still runs and reports confident, wrong bay states
   with no warning. `VID20261207124252.mp4` is aligned (15/15 static parked cars sit
   in sensible bays; 4 further detections sit outside the mapped rows, including the
   lorry at the top right).

2. **Bounding-box coverage credits the wrong bay (perspective).** A parked car's 2D
   box includes the roof, which visually covers the bay row *behind* it (higher in
   the image). Measured examples: the car parked in L04 has coverage 0.49 on L06 but
   only 0.30 on L04; the B03 car peaks at 0.75 on B04. Coverage-based matching
   therefore both inflates far-row bays and under-counts the correct one.

3. **Coverage threshold rejects correctly-anchored far-row cars.** The B07 car
   (detected, conf 0.65, anchor dead-centre in B07) has B07 coverage 0.11 < 0.30, so
   algorithm A never marks B07 even once in 92 frames. L04/L06/L08 flap in and out
   for the same reason. These bays are masked in `lot_status.py`, which hides but
   does not fix the problem.

4. **Anchor height 0.90 is the noisiest variant.** Raw frame-to-frame flips:
   0.90 -> 1.31, 0.95 -> 0.84, 1.00 -> 1.67 per frame (point-in-polygon variants).

5. **Temporal filter is sound but leaks state.** `OccupancyFilter` (3 consecutive
   samples = 1.5 s) suppresses most single-frame noise, but `previously_occupied`
   is derived from `tracker.stable`, which never returns to unknown, so the
   manoeuvre-strip path stays enabled for a bay forever after its first occupancy.
   A slow vehicle crossing a bay bottom line for >1.5 s can still confirm occupancy.

6. **Detections carry no confidence or class into matching.** Everything above
   YOLO's default 0.25 counts fully; the parameter sweep shows this matters little
   on this footage (occupied count moves 9.2-9.4 across conf 0.15-0.45).

7. Minor: `run_video.py` hardcodes diagnostic frames `samples in (3, 59, 65)`;
   `D_per_bay` and `D_cov_030` are identical because no per-bay overrides exist for
   this map; `bays-second.json` silently falls back to default 0.50/A02 0.25 since
   no TOML exists.

## 2. Diagnostic images

`python diagnostics.py` renders any frame with blue YOLO boxes (class + confidence
+ bay hit), red ground-contact anchors, yellow bay polygons with IDs, and green
fill on matched bays. Defaults cover 1-44 s at 5 s intervals; regenerate with
`--frames 12.5,30 --algorithm C_point_95 --video ... --conf 0.15`. Existing files:
`outputs/diag-VID20261207124252-*.jpg` (10 frames, algorithm A) plus
`outputs/ground-truth/gt-*.jpg` (12 frames, for labelling).

## 3. Experimental comparison (92 frames, conf 0.25, classes car/bus/truck)

Reference state: bays with a vehicle parked >= 15 s (tracked detection clusters)
= A01, A03, A06, A07, B01, B02, B03, B04, L01, L03 occupied among active bays.

| Algorithm | Mean occupied (active) | Raw flips/frame | Multi-bay matches | Final state vs reference |
|---|---|---|---|---|
| A existing (coverage 0.30 + anchor gate) | 9.3 | 1.42 | 0 | exact |
| C point-in-poly, anchor 100 % | 9.4 | 1.67 | 0 | exact (A05 extra pre-filter) |
| C point-in-poly, anchor 95 % | 9.3 | **0.84** | 0 | exact |
| C point-in-poly, anchor 90 % | 9.3 | 1.31 | 0 | exact |
| D coverage 0.20 / 0.30 / 0.40 / 0.50 | 14.0 | 0.15-0.95 | 893-1121 | +4 false bays (A02, A04, A05, L02) |
| D per-bay thresholds | 14.0 | 0.52 | 1117 | +4 false bays |
| E combined (95 %) | 9.3 | **0.75** | 0 | exact |
| E combined (90 %) | 9.3 | 1.02 | 0 | exact |

Detection parameter sweep (`--sweep`):

| Parameter | Result |
|---|---|
| conf 0.15 / 0.25 / 0.35 / 0.45 | detections 4964 / 3905 / 3022 / 2498; occupied 9.2-9.4 for A and C - threshold is not the accuracy driver |
| classes car vs car+bus+truck | 1947 vs 2118 detections; identical A occupancy (lorry area is masked) |
| yolov8n vs yolov8s (MPS) | 61 vs 124 ms/frame, 4964 vs 4793 detections, identical occupancy - no accuracy gain, 2x cost |
| Anchor containment baseline | random point in bay 16-18 %; detected anchors 51 % (misaligned clip) / 71-88 % (aligned clip) |

## 4. Ground-truth evaluation workflow (accuracy metrics pending labels)

`python label_ground_truth.py` wrote 12 grid-aligned frames (1.0-45.5 s) with
A-predictions prefilled: images in `outputs/ground-truth/`, sheet in
`validation/ground-truth.json`. Label each bay `occupied` / `empty` / `unknown`
(masked bays prefilled `unknown`), then:

    python evaluate.py                     # first 4 frames held out for calibration
    python evaluate.py --calibration-frames 0

This prints accuracy, precision, recall, F1, FPR, FNR per algorithm over the same
labelled frames and writes `outputs/evaluation.json`. Until the sheet is labelled,
only the ground-truth-free measures above are claimed; no accuracy numbers are
fabricated.

## 5. Recommendation

1. **Keep anchor-based matching; never rely on box coverage alone.** Coverage-only
   (experiment D) over-reports by ~4 bays on this camera because of the roof/row
   overlap; the anchor point is the reliable signal at this oblique angle.
2. **Raise the anchor to 95 % box height.** Identical converged states, raw flip
   rate 0.84 vs 1.31 (point-in-polygon) and 0.75 vs 1.02 (combined). Implemented as
   an opt-in TOML key (`anchor_height = 0.95`) with default 0.90 - backward
   compatible.
3. **Keep yolov8n, conf 0.25, classes car/bus/truck.** yolov8s doubles latency for
   no measured gain; confidence changes little.
4. **Re-calibrate the map whenever the camera is touched, and detect drift.**
   Recommended check before trusting a run: track vehicles static for >= 15 s; if a
   large share of their anchors fall outside all bays (51 % on the misaligned clip
   vs ~0 % when aligned), warn and re-map. Not implemented - needs evaluation on
   more drifted clips first.
5. **Per-bay coverage thresholds cannot fix far-row misses** (B07 coverage 0.11);
   if far rows are ever unmasked, use anchor-in-bay (C/E) logic instead of
   lowering coverage.

Trade-offs: anchor-only matching is robust to perspective but slightly more
sensitive to box-height jitter (a truncated box moves the anchor); the combined E
variant hedges this with a coverage fallback at 0.50 and was the most stable
measured variant. C/E both flap on B03/B04 where a large car's box overlaps the
neighbouring row; the temporal filter absorbs this today.

## 6. Modified and new files

Modified (documented, CLI and config compatible):
- `run_video.py` - `load_anchor_height()`; `find_occupied_bays(..., anchor_height=0.90)`
  and `process_video(..., anchor_height=0.90)` thread it through. Default behaviour
  unchanged.
- `lot_status.py` - imports and passes `load_anchor_height(MAP)`.

New (no original files touched):
- `matching.py` - shared algorithm implementations A/C/D/E.
- `diagnostics.py` - Phase 2 annotated image generator.
- `experiments.py` - Phase 3/4 runner; writes `outputs/experiments.json`.
- `label_ground_truth.py`, `evaluate.py` - Phase 5 workflow.
- `yolov8s.pt` - downloaded only for the model-size sweep.

## 7. Reproduction

    .venv/bin/python diagnostics.py                     # annotated frames
    .venv/bin/python experiments.py --sweep             # tables above
    .venv/bin/python label_ground_truth.py              # labelling sheet
    # label validation/ground-truth.json, then:
    .venv/bin/python evaluate.py
    .venv/bin/python lot_status.py --video ../videos/VID20261207124252.mp4

---

# Iteration 3: Generalisation, Ground-Truth Expansion & Validation

Baseline unchanged throughout: YOLOv8n, imgsz 1280, conf 0.25, classes [2, 5, 7],
PyTorch; clip-4 TOML `anchor_height = 0.95`, `centered_coverage = 0.05`,
`grace_samples = 6`. No production file changed behaviour in this iteration;
all results below come from the unchanged configuration.

## 1. Methodology

Ground truth was expanded with `label_ground_truth.py --frames 20 --append
--prefill production` (new `--append` preserves existing labels; prefill is a
labelling aid the user corrects, never accepted as truth). Frames were
hand-labelled by the project owner from `outputs/ground-truth/gt-*.jpg`
overlays and the video. Splits: frames[0:4] calibration (92 labels, used in
earlier tuning), frames[4:12] development (184 labels, used to select
`centered_coverage` in iteration 2), frames[12:32] iteration-3 holdout (460
labels, never used for any tuning decision). The production matcher
(`run_video.find_occupied_bays` + TOML) is scored by `error_analysis.py`;
experiment algorithms by `evaluate.py --frames-slice`.

## 2. Ground-truth dataset composition

32 frames, 1.0-45.0 s, all on the 2 fps sampling grid. 736 known bay labels
(526 occupied / 210 empty, 0 unknown - the owner labelled even the masked far
bays as visible). Split: calibration 64/28 occupied/empty, dev 133/51,
holdout 329/131.

## 3. Per-recording results (unchanged production configuration)

| Recording | Frames | Labels | Accuracy | Precision | Recall | F1 | FP | FN |
|---|---|---|---|---|---|---|---|---|
| VID20261207124252 dev (4:12) | 8 | 184 | 0.908 | 1.000 | 0.872 | 0.932 | 0 | 17 |
| VID20261207124252 holdout (12:32) | 20 | 460 | 0.920 | 1.000 | 0.888 | 0.940 | 0 | 37 |
| VID20261207124252 combined (4:32) | 28 | 644 | 0.916 | 1.000 | 0.883 | 0.938 | 0 | 54 |

Holdout F1 (0.940) matches the dev F1 (0.932) and the iteration-2 8-frame
result (0.944): the configuration generalises across frames of the same
recording. No false positives in 644 labels - the pipeline never over-reports.

Stable-state agreement: running the full temporal pipeline over the whole
video converges to exactly the 10 ground-truth active occupied bays at t=45 s
(10/10, no extras, no misses) with 0.05 raw flips/frame on active bays.

## 4. Per-bay precision / recall (holdout, 20 frames)

Perfect (recall 1.00, precision 1.00): A01 A03 A06 A07 B01 B02 B05 B07 L01 L03
L04 L06. B03 0.89, B04 0.95, L08 0.70, L07 0.45, L09 0.10 (all precision 1.00).

## 5. Error analysis (54 errors on combined eval; images in
`outputs/error-analysis/err-*.jpg`)

Every FP/FN got an annotated image: YOLO boxes with confidence and class,
sub-threshold detections marked, predicted anchors, bay polygons, and the
error bay highlighted (red = FN, orange = FP) with GT vs prediction in the
banner. Programmatic triage (measured evidence, categories from the task):

- F incorrect vehicle-to-bay assignment: 36/54 (67%). The anchor of a far-row
  car lands one bay nearer the camera than its true bay: L07 cars -> L06,
  L08 -> L06, L09 -> L07 (sometimes L08), B03 -> B02, B04 -> B03. Coverage on
  the true bay is healthy (0.32-0.84) - the vehicle is detected and its box
  overlaps the right bay; only the anchor point is displaced.
- A vehicle detection failure: 18/54 (33%). All in the far L-row (L09 mostly,
  L08, L07): detections exist at conf 0.15-0.24 with correct geometry
  (coverage 0.28-0.47) but fall below the 0.25 confidence threshold.
- B, C, D, E, G, H: 0 classified occurrences; G (temporal) is invisible to
  per-frame analysis by construction, E/H would need human review of the
  images, and no FP occurred to trigger H.

Per-bay anchor heights and small polygon corrections were tested as evidence
(dev frames only, nothing applied): per-bay anchor 0.90 for L06-L09/B03
F1 0.936 -> 0.932; L07 polygon shifted +3/+6 px -> 0.932; L09+L07 shifted
+3 px -> 0.932. All worse or noise-level - **not justified**; the far-row
anchor displacement is not a uniform offset a geometry tweak can undo.

## 6. Camera drift validation

Real recordings: VID20261207124252 -> aligned (16/18 in-bay, ratio 0.89);
VID20261206104448 (known ~123/87 px move) -> warning (7/10, 0.70).

Synthetic replay (real detections from the aligned clip, polygons shifted
in memory only): (0,0) and (10,10) -> aligned 0.89; (25,25) -> warning 0.78;
(40,40) -> warning 0.72; (100,100) -> warning 0.67; (123,87) -> warning 0.67;
(150,150) -> unreliable 0.57. **Blind spot: pure horizontal shifts of 60-80 px
stay "aligned" (0.89-0.94)** because a car shifted sideways still lands inside
*some* adjacent bay of the same row - containment alone cannot see bay-identity
swaps. Vertical/diagonal drift is caught from ~25 px.

Statuses aligned / warning / unreliable / insufficient-evidence are covered by
unit tests (`test_drift.py`, 6 tests), including false-warning resistance
(passing vehicles are not persistent tracks; vehicles beyond the hull margin
are excluded) and the exact 0.60 warning boundary. Thresholds 0.80/0.60 remain
appropriate for the evidence available (two recordings + synthetic replay);
they are not claimed universal. A sparse lot (< 5 near-map persistent
vehicles) reports insufficient-evidence by design. No bay polygon was modified.

## 7. Temporal behaviour (2 FPS; `test_temporal.py`, 13 tests, all passing)

| Behaviour | Measured |
|---|---|
| Entering confirmation delay | 3rd consecutive sample = 1.5 s (1.0 s after first raw detection) |
| Leaving release delay | 3rd empty sample = 1.5 s (1.0 s after first empty) |
| Passing vehicle (<= 2 samples in bay) | never confirms; no false transitions |
| Temporary dropout (1-2 samples) | stable state unchanged; grace keeps strip eligibility |
| Long dropout (>= 3 samples) | releases after 1.5 s (by design; YOLO loss looks like departure) |
| Unreadable frames (None) | stable state held indefinitely (pinned by test; documented) |
| Manoeuvre allowance expiry | grace_samples 6 = 3.0 s after last raw occupancy |
| Re-entry after grace expiry | strip path closed; anchor-centred match immediate |
| Adjacent bays | two vehicles stay in their own bays; boundary straddler claims exactly one |
| Raw flips (active bays, full video) | 0.05/frame; final stable state 10/10 vs GT |

No reproducible defect was found in `OccupancyFilter` or `RecentOccupancy`;
behaviour unchanged. Two pinned-by-test behaviours to be aware of, not
defects: a >= 3-sample detection loss releases an occupied bay, and unreadable
frames hold state forever.

## 8. CPU performance baseline (PyTorch, no export)

60 samples, imgsz 1280, conf 0.25, classes [2,5,7], after 5-frame warm-up.
Hardware: Apple Silicon laptop (deployment server CPU unavailable - absolute
numbers are a reference class, not deployment guarantees).

| Device | Avg | Median | P95 | Min/Max |
|---|---|---|---|---|
| CPU (explicit) | 56.6 ms | 56.0 ms | 58.0 ms | 54.7 / 77.4 |
| MPS (explicit) | 16.2 ms | 15.7 ms | 20.4 ms | - |

Occupancy matching adds 0.2 ms/sample (median). End-to-end sample 56.8 ms avg
on CPU; total 60-frame run 3.4 s wall, 267% of one core (multi-threaded
inference). Peak RSS 905 MB (CPU) / 952 MB (MPS), 223 MB before model load.
Note: `ultralytics` device auto-selection used the CPU here (57 ms) - MPS must
be requested explicitly. At 2 fps sampling the pipeline uses ~11% of one
CPU-core-second per second of video.

## 9. Independent recording (Task 3 limitation)

Only two recordings exist. `VID20261206104448.mp4` was re-verified as
misaligned with the clip-4 map (drift ratio 0.70, status warning; anchors
in-bay 51% vs 88% warped). No independent *aligned* recording is available,
so cross-recording generalisation is **not measured** - not failed, not
passed: unknown. Recording a new clip without moving the camera (verify with
`drift_check.py` -> aligned) is the highest-value missing evidence.

## 10. Remaining limitations and next iteration

- L09 recall 0.10 / L07 0.45 / L08 0.70 from far-row anchor displacement (F)
  and sub-threshold detections (A). The confidence threshold is fixed this
  iteration; measured evidence (conf 0.15-0.24, correct geometry) supports
  revisiting a per-distance or per-row confidence floor next.
- Zero false positives in 644 labels leaves headroom to trade precision for
  far-row recall.
- Drift monitor cannot see pure horizontal shifts <= ~80 px (bay aliasing).
- 32 labelled frames, one recording, one camera; unknown labels are now 0
  because the owner could see the far bays - keep `unknown` available for
  future harder footage.
- Next iteration, in order of measured value: (1) record a second aligned
  clip and evaluate unchanged; (2) test a far-row confidence floor on dev
  frames only, then report on a fresh holdout; (3) investigate far-row anchor
  displacement (per-row anchor model or a two-point ground contact); (4) only
  then consider model export, using the CPU baseline above as the reference.

## Reproduction

    .venv/bin/python label_ground_truth.py --frames 20 --append --prefill production
    # label the new frames, then:
    .venv/bin/python evaluate.py --frames-slice 12:        # algorithm comparison, holdout
    .venv/bin/python error_analysis.py --frames-slice 12:  # production config + per-error images
    .venv/bin/python error_analysis.py --frames-slice 4:   # combined
    .venv/bin/python drift_check.py --video ../videos/VID20261207124252.mp4
    .venv/bin/python drift_check.py --video ../videos/VID20261206104448.mp4
    .venv/bin/python -m unittest test_occupancy test_drift test_temporal
    .venv/bin/python benchmark.py --device cpu

---

# Iteration 4: Far-Row Accuracy and Independent Camera Validation

Baseline unchanged except one validated, config-gated adoption (Task 2, below).
No model export, no inference-backend change, no polygon edits, no temporal
filter change. 46 unit tests pass (`test_occupancy test_drift test_temporal`).

## 1. Independent recording (Task 1) — not available

No new recording could be obtained. `VID20261206104448.mp4` remains verified
misaligned (ratio 0.70, identity offset +0.155 -> warning). Cross-recording
generalisation stays **unmeasured**; this is the largest remaining evidence
gap. A new clip from the unchanged mount, checked with `drift_check.py`
(-> aligned), would close it.

## 2. Far-row confidence experiment (Task 2) — adopted

Motivation (iteration 3): every A-category FN sat in L07/L08/L09 with conf
0.15-0.24 and correct box geometry. Tested per-bay confidence floors for those
bays only, keeping 0.25 everywhere else; selection on development frames,
confirmation on the 20-frame holdout (never used for selection).

Selection experiment (own matcher, grab-sampled frames):

| Config | dev F1 | dev L07 rec | dev FP |
|---|---|---|---|
| baseline 0.25 | 0.944 | 0.38 | 0 |
| far-row 0.20 | 0.957 | 0.75 | 0 |
| far-row 0.15 | 0.957 | 0.75 | 0 |

0.15 is identical to 0.20 (no useful detections below 0.20), so 0.20 was
selected - the higher floor keeps a safety margin.

Adopted implementation: TOML table `[bay_confidence]` (L07/L08/L09 = 0.20),
`load_bay_confidence` / `inference_confidence` in `run_video.py`, per-bay
gating inside `find_occupied_bays` (requires confidences), wired through
`run_video.py` (video + image modes) and `lot_status.py`. Inference floor =
lowest per-bay value (0.20). Cost: +1.3 detections/frame, latency unchanged
(56.8 vs 57.4 ms avg; within noise).

Holdout re-score with the actual production code path (`error_analysis.py`,
GT-consistent seek-sampled frames):

| Config | Accuracy | Precision | Recall | F1 | FP | FN |
|---|---|---|---|---|---|---|
| baseline (iteration 3) | 0.920 | 1.000 | 0.888 | 0.940 | 0 | 37 |
| adopted far-row 0.20 | 0.926 | 1.000 | 0.897 | 0.946 | 0 | 34 |

Per-bay on holdout: L07 recall 0.30 -> 0.55 (+5 TP), L08 0.90 -> 0.75 (-2 TP,
the known L08/L07 credit see-saw), L09 unchanged 0.10, all other bays
unchanged and perfect. Honest caveat: because L07-L09 are masked in
`lot_status.py`, the production JSON output for clip-4 is unchanged; the gain
applies to the matcher (any non-masked configuration, `run_video.py`, and a
future decision to unmask the far row). The adoption is justified by the
dev-selected, holdout-confirmed matcher metrics with zero false positives.

## 3. Anchor displacement investigation (Task 3) — no change adopted

Variants on development frames (`anchor_experiment.py`, visualisations in
`outputs/anchor-comparison/anchor-*.jpg`):

| Variant | F1 | FP | L07 rec | L08 rec | L09 rec |
|---|---|---|---|---|---|
| h80 (80% height) | 0.874 | 6 | 0.00 | 0.25 | 1.00 |
| h85 | 0.940 | 0 | 0.00 | 0.62 | 0.62 |
| h90 | 0.940 | 0 | 0.00 | 0.88 | 0.38 |
| **h95 (production)** | 0.932 | 0 | 0.12 | 0.88 | 0.00 |
| h100 (bottom-centre) | 0.863 | 0 | 0.12 | 0.88 | 0.00 |
| dual-corner (95%) | 0.915 | 1 | 0.12 | 0.88 | 0.00 |
| upscan (95%->55%) | 0.932 | 0 | 0.12 | 0.88 | 0.00 |

A clean see-saw: the far-row cars' boxes span 2-3 bay rows (tree occlusion and
perspective), so *any* single anchor height credits one row at the expense of
another. h80 reaches L09 but destroys L08/L07 and adds false positives;
h100 (bottom-centre) is the worst overall. A per-bay anchor (L09 at 0.80/0.85,
others 0.95) was tested with the far-row confidence: dev FN unchanged (11 ->
11, pure L08<->L09 trade), holdout +4 TP but selected-on-dev evidence is
zero-sum - **not adopted** per the task rule (independent support required).
The root cause is box displacement/merging in the occluded far row, which
anchor geometry cannot fix; it needs better far-row detections (training
data), out of scope this iteration.

## 4. Drift detection improvement (Task 4) — identity metric adopted

New bay-identity consistency diagnostic in `drift_check.py`: parked cars sit
near their bay's centre, so the mean *normalised x-offset* of in-bay
persistent tracks is ~0 when aligned (measured +0.044 on the aligned clip) and
shifts systematically under horizontal drift - exactly the regime containment
cannot see, because a sideways-shifted car still lands inside *some* adjacent
bay. Status = worst of containment and identity (|mean offset| >= 0.15
warning, >= 0.30 unreliable). Bay polygons are never modified.

Synthetic shift table (real detections from the aligned clip, polygons shifted
in memory only - synthetic, clearly not real recordings):

| Shift (px) | Ratio | Containment | Identity offset | Final status |
|---|---|---|---|---|
| (0, 0) | 0.89 | aligned | +0.044 | aligned |
| (10, 10) | 0.89 | aligned | +0.071 | aligned |
| (25, 25) | 0.78 | warning | +0.088 | warning |
| (40, 40) | 0.68 | warning | +0.079 | warning |
| **(60, 0)** | **0.82** | **aligned** | **+0.160** | **warning** |
| (80, 0) | 0.71 | warning | +0.163 | warning |
| (100, 0) | 0.71 | warning | +0.216 | warning |
| (100, 100) | 0.73 | warning | +0.064 | warning |
| (150, 150) | 0.53 | unreliable | +0.061 | unreliable |

The (60,0) row is the closed iteration-3 blind spot. Real recordings: aligned
clip -> aligned (identity +0.044); moved-camera clip -> warning (ratio 0.70
and identity +0.155 - both metrics agree). New regression test
`test_offcenter_horizontal_shift_is_flagged` pins the behaviour; 8 drift tests
total. Known residual: drift smaller than ~10-15 px is undetectable (honest
floor), and a shift of exactly one bay pitch would alias perfectly.

## 5. Regression and production safety (Task 5)

- 46 tests pass (21 occupancy, 8 drift, 13 temporal, 4 new bay-confidence).
- `lot_status.py` stdout remains pure JSON; calibration status on stderr.
- Other camera configs untouched (verified: `bays-second.json` -> anchor 0.90,
  no confidence floors).
- Temporal filter untouched (no reproducible defect found in iteration 3).
- The far-row adoption is opt-in per map via `[bay_confidence]`; maps without
  the table behave exactly as before (pinned by unit tests).

## 6. Limitations and recommendation

Measured: matcher F1 0.946 / precision 1.000 on the 20-frame holdout; latency
unchanged; drift blind spot closed; zero false positives maintained. Not
measured: any recording other than VID20261207124252 (aligned) - cross-camera
and cross-condition generalisation remains the top evidence gap. Remaining
errors: L09 recall 0.10 and L08/L07 see-saw from occluded far-row boxes
(anchor geometry cannot fix; needs training data), and sub-15px drift
invisibility.

**Final decision: B - adopt the experimentally validated far-row improvement**
(the `[bay_confidence]` floors, already in place), while treating option C as
the mandatory pre-deployment step: record and evaluate a second aligned clip
before freezing the model for ONNX export. The PyTorch inference baseline
(~57 ms CPU / ~16 ms MPS per sample, 0.2 ms matching) is established and
stable; export is justified only after cross-recording validation.

## Reproduction

    .venv/bin/python far_row_confidence.py            # Task 2 experiment
    .venv/bin/python anchor_experiment.py             # Task 3 variants + images
    .venv/bin/python error_analysis.py --frames-slice 12:   # adopted config, holdout
    .venv/bin/python drift_check.py --video ../videos/VID20261207124252.mp4
    .venv/bin/python -m unittest test_occupancy test_drift test_temporal
    .venv/bin/python lot_status.py --video ../videos/VID20261207124252.mp4

---

# Iteration 5: YOLOv8 ONNX Export and PyTorch Equivalence Validation

Baseline preserved: same weights, geometry, matcher, confidences (0.25 global,
0.20 L07-L09 floors), temporal filter and drift detection. PyTorch remains the
default backend; ONNX is opt-in (`--backend onnx`) with automatic fallback.
49 unit tests pass (`test_occupancy test_drift test_temporal test_onnx`).

## 1. Export

    from ultralytics import YOLO
    YOLO("yolov8n.pt").export(format="onnx", imgsz=1280, opset=17,
                              dynamic=True, simplify=False)

Versions: ultralytics 8.4.231, torch 2.15.0, onnx 1.23.2, onnxruntime 1.32.0,
opencv 5.1.0, Python 3.11.16 (Apple M5, macOS). Output `yolov8n.onnx`
(12.7 MB; the .pt is 6.5 MB and untouched, still the default). No
quantisation, no simplification.

- **Dynamic input dimensions: enabled.** Input `images ['batch', 3, 'height',
  'width']`, output `output0 ['batch', 84, 'anchors']` - 4 box coordinates +
  80 COCO class scores per anchor (ultralytics layout; NMS, confidence and
  class filtering run in the same shared Python post-processing as PyTorch).
- Dynamic was required for equivalence: the **static** export forces a square
  1280x1280 letterbox, while the PyTorch path letterboxes the 1920x1080 frames
  to 736x1280 (rect, stride padding). Same content scale, different padding
  and grid alignment -> measured divergence: conf deltas up to 0.20, box
  deltas up to 20 px, different weak detections. With `dynamic=True` both
  backends feed identical tensors (736x1280) and the raw forward outputs agree
  to 8e-6 on class scores.

## 2. Integration (optional backend, shared pipeline)

`run_video.load_model(backend)` loads `yolov8n.onnx` through the same
ultralytics predictor interface (identical letterbox, NMS, class/conf
filtering), so the occupancy matcher, per-bay confidence floors, temporal
filter and drift monitor are **not duplicated** - they consume the identical
detection interface. Model-load logging is silenced so `lot_status.py` stdout
stays machine-readable; any ONNX load failure falls back to PyTorch with a
stderr warning (pinned by `test_onnx.py`). CLI: `run_video.py --backend
{torch,onnx}` and `lot_status.py --backend {torch,onnx}`, default `torch`.
Optional dependency: `pip install onnx onnxruntime` (requirements.txt
unchanged; without them the fallback path keeps PyTorch working).

## 3. Equivalence (identical input frames)

`onnx_equivalence.py`, all 92 samples of the aligned clip, production
inference settings (conf 0.20 floor, classes [2,5,7], imgsz 1280):

| Metric | Result |
|---|---|
| Detections (torch / onnx) | 2042 / 2042 |
| Matched pairs (IoU > 0.5, same class) | 2042; unmatched on either side: 0 |
| Confidence delta | mean 0.000000, max 0.000004 |
| Box coordinate delta | mean 0.0001 px, max 0.0009 px |
| Per-bay occupancy disagreements | 0 of 92 frames (far-row included) |

Full pipeline regression: `lot_status.py` stdout is **byte-identical** between
backends (same JSON lines, same calibration report on stderr);
`run_video.py` video mode produces an **identical event stream** (6 changes,
same timestamps); image mode works. L07/L08/L09 show no backend-specific
differences - the iteration-4 far-row behaviour carries over exactly.

## 4. Performance (60 samples, warm, Apple M5 CPU; not the deployment server)

| Backend | Avg | Median | P95 | End-to-end/sample | Total | CPU threads | Peak RSS | File |
|---|---|---|---|---|---|---|---|---|
| PyTorch CPU | 57.2 ms | 56.7 ms | 58.4 ms | 57.3 ms | 3.4 s | ~2.7 cores | 961 MB | 6.5 MB |
| onnxruntime CPU | 42.4 ms | 43.3 ms | 45.0 ms | 42.7 ms | 2.6 s | ~7.9 cores | 941 MB | 12.7 MB |

Inference-only vs pipeline: occupancy matching adds 0.2-0.3 ms per sample on
both backends. ONNX is ~26% faster per frame on this hardware but uses ~3x
the CPU threads (onnxruntime defaults to all performance cores) - on a
constrained deployment CPU, thread count should be pinned
(`SessionOptions.intra_op_num_threads`) before drawing latency conclusions.
At the production 2 fps sampling both backends use < 10% of a core-second
per second of video.

## 5. Recommendation

**A - ONNX is sufficiently equivalent and can become the optional production
backend.** Evidence: 2042/2042 detections matched with max conf delta 4e-6,
zero per-bay assignment differences over 92 frames, byte-identical
`lot_status.py` JSON output and `run_video.py` event stream, all 49 tests
passing with the fallback path pinned. PyTorch stays the default this
iteration as required; switching the default is a one-line config change
after the second-aligned-recording validation from iteration 4 still
outstanding. ONNX export used opset 17, dynamic shapes, no quantisation -
re-export with the same command for reproducibility.

## Reproduction

    .venv/bin/python -c "from ultralytics import YOLO; YOLO('yolov8n.pt').export(format='onnx', imgsz=1280, opset=17, dynamic=True, simplify=False)"
    .venv/bin/python onnx_equivalence.py
    .venv/bin/python lot_status.py --video ../videos/VID20261207124252.mp4 --backend onnx
    .venv/bin/python run_video.py --video ... --map configs/lot-clip4.json --backend onnx
    .venv/bin/python benchmark.py --backend onnx
    .venv/bin/python -m unittest test_occupancy test_drift test_temporal test_onnx

---

# Iteration 6: ONNX Runtime Optimisation and Deployment Readiness

Baseline frozen: no changes to weights, ONNX graph, preprocessing, letterbox,
NMS, thresholds, matcher, temporal filter or drift detection. The only
production-code change is in `run_video.load_model` (backend reporting and a
dependency pre-check, both stderr-only). PyTorch remains the default. 54 unit
tests pass (`test_occupancy test_drift test_temporal test_onnx`).

## 1. Thread benchmark (identical 60 frames, ONNX Runtime 1.32.0, Apple M5)

| intra-op threads | Avg | Median | P95 | Cores used | Total | Peak RSS | Detections |
|---|---|---|---|---|---|---|---|
| 1 | 88.4 ms | 87.6 ms | 88.8 ms | 1.0 | 5.3 s | 896 MB | 1281 |
| 2 | 80.0 ms | 79.9 ms | 81.7 ms | 2.0 | 4.8 s | 904 MB | 1281 |
| 4 | 51.3 ms | 52.5 ms | 55.7 ms | 4.0 | 3.1 s | 904 MB | 1281 |
| auto (min(8, cores)) | 42.9 ms | 41.4 ms | 47.5 ms | 7.8 | 2.6 s | 904 MB | 1281 |

Detections are identical (1281) in every configuration - thread settings
change scheduling, never predictions (ultralytics' own default caps intra-op
at min(8, cores)). Raw `session.run` scaling on a 736x1280 input: 85.4 / 70.7
/ 43.4 / 42.3 ms. Inter-op threads are irrelevant here (sequential conv graph;
inter_op pinned to 1 in all tests). Selection guidance by contention, not
average latency: `auto` for a dedicated inference host; **4 threads is the
balanced shared-server choice** (80% of auto's throughput, half the cores);
1-2 threads are slower than the PyTorch baseline (57 ms) and only make sense
under a hard 1-2 core budget - the 2 fps sampling leaves ~440 ms of headroom
per sample either way. Thread control is a deployment knob, applied without
touching the graph by rebuilding the session and swapping
`model.predictor.model.backend.session` (`thread_benchmark.py` shows the
exact code); no default was changed.

## 2. Long-running stability (6 full-video passes, 552 inferences)

- Memory: current RSS 224 MB start -> 597 (pass 1) -> 644 -> 644 -> 644 ->
  650 MB (passes 2-6). Plateau from pass 3: +5.3 MB across 276 further
  inferences (~0.02 MB/frame, allocator noise, **no leak**). Peak 650 MB.
- Repeated model loading (5x load/discard/gc): +279 MB retained after the
  first load, no growth per additional load - allocator/session retention,
  not a leak.
- Determinism: 2042 detections per pass, every pass identical.
- Session stability: one session across all passes, no errors.
- Degenerate inputs: all-black, 1x1 and random-noise frames all return 0
  detections without crashing.
- Unreadable samples: 0 in this video; the pipeline's None path is pinned by
  unit tests. End-of-video: normal loop exit, `cap.release()`, no exception.
- Sustained performance: full-speed back-to-back passes slowed from 6.7 s to
  11.2 s per pass (thermal throttling of the laptop CPU at ~8 cores); the
  inference-only rounds stayed flat (68-74 ms avg across 6 rounds of 92
  cached frames), confirming no session degradation. At the production 2 fps
  duty cycle (~8% CPU) throttling does not engage. Reported as measured on a
  laptop; re-measure on the deployment server.

## 3. Fallback validation

| Scenario | stderr | Result |
|---|---|---|
| onnxruntime missing (model present) | "ONNX backend unavailable (onnxruntime not installed); using PyTorch instead. Optional install: pip install onnxruntime" + "inference backend: torch fallback" | torch loaded |
| yolov8n.onnx missing | "yolov8n.onnx not found; using PyTorch instead." + fallback line | torch loaded |
| corrupt yolov8n.onnx | "ONNX backend unavailable (...)" + fallback line | torch loaded |
| onnx loads successfully | "inference backend: onnx (yolov8n.onnx)" | onnx loaded |

stdout stays empty in every fallback path (pinned by
`test_missing_onnx_file_fallback_stdout_stays_clean`). Found and fixed a real
deployment hazard: **ultralytics silently pip-installs onnxruntime at
runtime** when asked to load an .onnx without it (verified in a clean venv:
package appeared after `load_model("onnx")`). `load_model` now pre-imports
onnxruntime and refuses the onnx path with the warning above, so no runtime
package installation can happen; the ONNX graph and predictions are
untouched.

## 4. Clean installation (fresh venv, requirements.txt only)

`python -m venv && pip install -r requirements.txt` (ultralytics, opencv,
requests, python-dotenv) installs **zero onnx packages** (verified: 0 matches
in pip list). `run_video.py --image` works end-to-end PyTorch-only; after
requesting `--backend onnx`, the useful warning appears, PyTorch fallback
engages, and onnxruntime remains absent (no silent install). Optional ONNX:
`pip install onnx onnxruntime`; export command and thread configuration are
documented in sections below. Model files: `ai-engine/yolov8n.pt` (default)
and `ai-engine/yolov8n.onnx`; bay maps in `ai-engine/configs/`.

## 5. Model reproducibility

| Item | Value |
|---|---|
| yolov8n.pt SHA-256 | f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36 (6,549,796 bytes, unchanged since Dec 4) |
| yolov8n.onnx SHA-256 | 28b51a884d3133012e82bdbb247eb1098ba05e5c05d1ffabbea0cc50e27fbd99 (12,677,626 bytes) |
| Opset | 17 |
| Input tensor | images: ['batch', 3, 'height', 'width'] (dynamic) |
| Output tensor | output0: ['batch', 84, 'anchors'] (4 box + 80 class scores; NMS in shared Python) |
| Export | `YOLO("yolov8n.pt").export(format="onnx", imgsz=1280, opset=17, dynamic=True, simplify=False)` |
| Versions | ultralytics 8.4.231, torch 2.15.0, onnx 1.23.2, onnxruntime 1.32.0, opencv 5.1.0, Python 3.11.16 |

Neither model file was overwritten in this iteration.

## 6. Remaining limitations

- Thread and sustained-performance numbers are laptop measurements; pin
  `intra_op_num_threads` and re-benchmark on the deployment CPU.
- The ultralytics auto-install hazard is guarded in `load_model` but exists
  elsewhere in ultralytics (e.g. direct `YOLO("*.onnx")` use).
- Cross-recording validation (iteration 4's gap) is still outstanding before
  making ONNX the default backend; PyTorch stays default as required.

## Reproduction

    .venv/bin/python thread_benchmark.py
    .venv/bin/python stability_test.py --passes 6
    .venv/bin/python -m unittest test_occupancy test_drift test_temporal test_onnx
    python -m venv /tmp/clean && /tmp/clean/bin/pip install -r requirements.txt
    /tmp/clean/bin/python run_video.py --image <frame> --map configs/lot-clip4.json
    shasum -a 256 yolov8n.pt yolov8n.onnx

---

# Iteration 7: Backend Integration of the Validated AI Engine

## 1. Existing architecture discovered

FastAPI backend (`backend/app/`) with SSE occupancy streaming, rate limiting,
locations.json registry, and a shared monitor per (video, map) pair. Two
problems: (a) `app/services/detector.py` was an **older standalone
reimplementation** of detection (70%-coverage heuristics, cars-only,
no TOML settings, no grace, no drift detection) rather than the validated
engine; (b) `app/models/` and `app/schemas/` were **empty** - PostgreSQL was
only touched by `/health/database`, nothing was persisted.

## 2. Integration design

Direct Python import of the engine - no subprocess, no CLI parsing, no
reimplementation:

- `app/services/ai_engine.py` (new bridge): puts `ai-engine/` on `sys.path`
  once and re-exports the validated modules (`run_video.find_occupied_bays`
  and config loaders, `occupancy_filter.OccupancyFilter/RecentOccupancy`,
  `drift_check.AlignmentMonitor`); loads ONE shared model
  (`AI_BACKEND` env, `torch` default, PyTorch fallback inherited from
  `run_video.load_model`); serialises predictions with a lock (ultralytics
  predictor state is not thread-safe - verified by a 3-thread test).
- `app/services/detector.py`: reduced to a thin façade (map discovery, shared
  model) - the old heuristics were deleted, not ported.
- `app/services/occupancy_monitor.py`: rewritten around the engine - loads
  every TOML setting (anchor 0.95, centered coverage 0.05, per-bay confidence
  floors, grace 6, masked bays), samples at 2 fps, feeds the engine matcher,
  applies the 3-sample temporal filter, tracks alignment continuously, paces
  events to the video clock, warms the model before starting the pacing
  clock, and releases the video + registry entry on completion.
- Engine-side addition (additive only): `run_video.load_masked_bays` +
  `masked_bays` in `configs/lot-clip4.toml` (same 9 bays as `lot_status.py`'s
  MASKED) so masking travels with the map; per-map TOML remains the single
  source of the validated configuration.

Preserved exactly: weights, backends, letterbox/NMS, thresholds, matcher,
temporal filter, grace, drift detection, SSE event names (hello/initial/
changed/done), response shapes, rate limiting, timeline pacing, one shared
monitor per (video, map).

## 3. Alignment and unknown-state policy (documented choice)

- Masked bays stay `unknown` forever (never empty); they never emit events.
- Unreadable frames hold state (tracker None path) - no empty events.
- Video end emits `done` only; nothing is marked empty.
- Alignment is served but flagged: `/status` and the SSE `hello` carry an
  `alignment` block (status, in-map ratio, bay-identity offset, evidence
  sufficiency, last check). `warning`/`unreliable` never silently suppress
  occupancy, and operators can distrust states until recalibration.

## 4. Persistence (new)

SQLAlchemy models (`app/models/`): `locations` (synced from the registry),
`bay_states` (current occupancy, unique per location+bay),
`occupancy_events` (transition history, unique per
location+bay+event+video-seconds so replayed clips never duplicate history),
`camera_alignments` (latest per location). `persistence.py` writes each
transition + current state in one transaction and swallows database errors
after logging - a database outage degrades to memory-only serving. Tables
are created at startup (`create_all`); ordinary PostgreSQL via the existing
engine, no Supabase-specific code.

## 5. Files changed

Backend: `app/services/ai_engine.py` (new), `app/services/detector.py`
(façade rewrite), `app/services/occupancy_monitor.py` (engine rewrite),
`app/services/persistence.py` (new), `app/models/__init__.py` (models),
`app/api/bays.py` (location/persistence wiring + additive alignment fields),
`app/main.py` (lifespan DB init, dialect-compatible health query),
`app/database.py` (SQLite-compatible pooling), `README.md` (docs),
`tests/` (new: bridge, monitor, API, persistence, backends, e2e client).
AI engine: `run_video.load_masked_bays`, `configs/lot-clip4.toml`
(`masked_bays`). No engine algorithm or weight was modified (54 engine
tests still pass).

## 6. Testing

- Engine suites: 54/54 pass (occupancy, drift, temporal, ONNX).
- Backend suites: 25/25 pass (mocked model via scripted `predict_fn`,
  synthetic videos, in-memory SQLite): monitor creation and shared reuse,
  multiple SSE subscribers with identical events, initial/changed events,
  timeline pacing, video completion and registry release, masked-bay
  unknowns, drift warning surfacing, alignment info, API shapes and SSE
  event names, persistence upserts and history dedupe, ONNX loading +
  thread-safe shared predictions. Mocked tests verify integration, not
  camera accuracy - that evidence is the labelled ground truth above.

## 7. End-to-end verification (real video, real model, real weights)

Server: `uvicorn app.main:app`, location 1 (VID20261207124252.mp4,
lot-clip4). PostgreSQL could not be started (Supabase host unreachable,
no local daemon/docker) - the run used `sqlite:///e2e.db` via the same
SQLAlchemy code path; this is the only e2e substitution.

| Check | Result |
|---|---|
| `/health`, `/health/database`, `/bays/locations` | correct shapes |
| `/bays/1/status` | 14 active bays + 9 masked `unknown`; `alignment` block |
| SSE stream (torch) | 17 events: hello, 14 initials (matching the validated ground-truth states), B03 change @28.0s, done @45.7s |
| Two concurrent SSE clients | byte-identical 17-event streams |
| Timeline pacing | 0 violations (events arrive at their video timestamp) |
| Persistence | 1 location, 14 bay states, 15 events, alignment row; no duplicates after replay |
| Cleanup after done | monitor leaves registry; next request starts a fresh run |
| ONNX backend (`AI_BACKEND=onnx`) | stderr reports `inference backend: onnx`; **event stream identical to PyTorch** (17/17 events equal); 0 pacing violations after model warm-up |
| Frontend compatibility | contract verified: `bays` map in `/status`, EventSource events with `bay/status/seconds`, additive fields only (`alignment`, `masked_bays`); the React client (frontend/src) reads exactly these fields |

Reproduction: start the backend, `python tests/e2e_client.py
http://localhost:8000 1 out.json`, or curl `/bays/1/events -N`; compare
backends with `AI_BACKEND=onnx`.

## 8. Remaining limitations

- PostgreSQL e2e ran on SQLite (Supabase unreachable from this machine);
  run the same flow against real Postgres before deployment.
- Alignment checks mid-run need >= 20 samples before the verdict is
  meaningful (engine threshold); early `insufficient-evidence` is reported
  honestly.
- One model instance is shared across locations with a serialising lock:
  fine at 2 fps for a handful of lots (~57 ms torch / ~43 ms onnx per
  sample); scale-out needs per-process model workers.
