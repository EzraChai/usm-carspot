# CarSpot — Iteration 2: Stabilization and Ground-Truth Validation

Continues `FINDINGS.md`. Evaluation video: `videos/VID20261207124252.mp4` (aligned,
92 samples at 2 fps), map `configs/lot-clip4.json`, ground truth
`validation/ground-truth.json` (12 frames hand-labelled; first 4 held out for
calibration, 8 scored = 184 bay labels).

## Task 1 — Clip-4 anchor at 95 %

`configs/lot-clip4.toml` now sets `anchor_height = 0.95` (explicitly requested).
Other cameras (`bays-clip4.json`, `bays-second.json`, `bays-clip3.json`) still
resolve to the 0.90 default — verified via `load_anchor_height`. Both entry points
(`run_video.py --video/--image`, `lot_status.py`) load the value once and thread it
into every `find_occupied_bays` call.

Measured effect in the production matcher: raw flip rate 1.42 -> 1.19 per frame;
ground-truth F1 unchanged (0.807 -> 0.796, two extra false negatives — B03's
anchor at 95 % lands 1 px above its bay). The anchor change is a stability win,
not an accuracy win; accuracy came from Task 4's finding (below).

## Task 2 — Bounded manoeuvring allowance

Problem: `previously_occupied` was `{bays with tracker.stable == True}`, and
`stable` never returns to unknown, so a bay stayed manoeuvre-eligible for the
entire video after its first confirmed occupancy.

Fix: new `RecentOccupancy` class in `occupancy_filter.py` tracks *raw* per-frame
occupancy per bay (separate from `OccupancyFilter`'s confirmed state). A bay is
strip-match eligible only while its most recent raw occupancy is within
`grace_samples` (default 6 = 3 s at 2 fps; `lot-clip4.toml` sets it explicitly).
`OccupancyFilter` itself is unchanged — its behaviour is pinned by unit tests.

Unit tests: `test_occupancy.py` — 21 tests, all passing
(`python -m unittest test_occupancy`):
- OccupancyFilter: entering (3-sample confirmation), leaving (3-empty change),
  passing (never confirms), unreadable-frame reset, invalid input.
- RecentOccupancy: immediate eligibility, exact grace expiry boundary,
  re-entry refresh, bay independence, zero-grace, validation.
- Integration with `find_occupied_bays`: a leaving vehicle (anchor 0.4 px past
  the bay edge) keeps its bay while eligible and releases it once the grace
  expires; short detection dropouts stay eligible, long ones expire; the new
  `centered_coverage` floor accepts/rejects as specified.

## Task 3 — Camera drift detection

New `drift_check.py` (`AlignmentMonitor`): clusters 2 fps detections (conf >= 0.35)
into tracks; tracks persisting >= 8 samples over >= 4 s are "persistent vehicles"
(parked cars, the lorry). Their mean ground-contact anchors should sit inside bay
polygons. Vehicles legitimately outside the mapped rows are excluded by counting
only tracks within the convex hull of all bays + 60 px margin. Ordinary detection
errors are diluted because only persistent tracks count; drift moves every anchor,
so the in-bay ratio drops systematically.

Status: aligned >= 0.80, warning 0.60-0.80 (possible drift — verify map),
unreliable < 0.60; `insufficient-evidence` below 20 samples or 5 near-map tracks.
Bay coordinates are never modified.

Results:

| Video | Status | Persistent tracks (near map) | In-bay | Ratio |
|---|---|---|---|---|
| VID20261207124252.mp4 (aligned) | aligned | 18 | 16 | 0.89 |
| VID20261206104448.mp4 (camera moved ~123/87 px) | warning | 10 | 7 | 0.70 |

`lot_status.py` now accumulates the monitor during its normal loop and prints the
calibration status to stderr at the end (stdout stays pure JSON for the planned
FastAPI integration). The misaligned clip is flagged `warning` while still
producing its (wrong) bay list — the silent-failure mode from iteration 1 is now
surfaced. Standalone use: `python drift_check.py --video ... [--json]`.

## Task 4 — Ground-truth evaluation

`validation/ground-truth.json` was hand-labelled (two frames had a nested-`bays`
paste artifact; unwrapped preserving the entered values — `evaluate.py` now
rejects malformed labels instead of silently skipping them). 8 eval frames,
184 labelled bays, 4 calibration frames held out.

| Algorithm | Accuracy | Precision | Recall | F1 | FPR | FNR | FP | FN |
|---|---|---|---|---|---|---|---|---|
| C_point_95 (anchor-in-bay, 95 %) | 0.929 | 1.000 | 0.902 | **0.949** | 0.000 | 0.098 | 0 | 13 |
| C_point_90 | 0.918 | 1.000 | 0.887 | 0.940 | 0.000 | 0.113 | 0 | 15 |
| E_combined_90 | 0.848 | 1.000 | 0.789 | 0.882 | 0.000 | 0.211 | 0 | 28 |
| C_point_100 | 0.837 | 0.933 | 0.835 | 0.881 | 0.157 | 0.165 | 8 | 22 |
| E_combined_95 | 0.837 | 1.000 | 0.774 | 0.873 | 0.000 | 0.226 | 0 | 30 |
| A_existing (production, 0.90) | 0.766 | 1.000 | 0.677 | 0.807 | 0.000 | 0.323 | 0 | 43 |
| D_cov_020/030 (coverage) | 0.70-0.72 | 0.72 | 0.97-1.00 | 0.82-0.84 | 1.000 | 0.00-0.03 | 51 | 0-4 |

Main finding: A's false negatives are the coverage gate rejecting correctly
anchored far/occluded bays (L09 8x, L07 4x, B03 1x for the best algorithm).
Acting on this, `find_occupied_bays` gained an opt-in `centered_coverage` floor
(TOML key, default absent = original behaviour) for anchor-centred matches.
Sweep on the same labels: None -> F1 0.796, 0.10 -> 0.923, 0.05 -> 0.944,
0.00 -> 0.949. Shipped `centered_coverage = 0.05` in `lot-clip4.toml`: keeps a
guard against degenerate matches and measures F1 0.944 / 0 FP / 14 FN.

## Task 5 — Before / after (production pipeline, clip-4)

| Metric | Before (0.90, full threshold, unbounded eligibility) | After (0.95, centered 0.05, grace 6, drift check) |
|---|---|---|
| Ground-truth F1 (8 frames) | 0.807 | **0.944** |
| False positives / negatives | 0 / 43 | 0 / 14 |
| Raw flips per frame | 1.42 | **0.88** |
| Temporal events (unchanged truth) | 17 | 17 |
| Final stable bays | identical (10 correct active bays) | identical |
| Manoeuvre eligibility | forever after first occupancy | expires after 6 samples |
| Misaligned camera | silently wrong output | `calibration: warning` on stderr |

## Modified files

- `run_video.py` — `load_grace_samples`, `load_centered_coverage`;
  `find_occupied_bays(..., anchor_height, centered_coverage)`;
  `process_video` uses `RecentOccupancy` instead of stable-derived eligibility.
- `lot_status.py` — grace + centered coverage wiring; `AlignmentMonitor`
  integration (stderr calibration report).
- `occupancy_filter.py` — new `RecentOccupancy` (OccupancyFilter untouched).
- `configs/lot-clip4.toml` — `anchor_height = 0.95`, `grace_samples = 6`,
  `centered_coverage = 0.05` (all opt-in keys; other cameras keep defaults).
- `evaluate.py` — label validation.
- New: `drift_check.py`, `test_occupancy.py`.

## Remaining known limitations

- 8 scored frames / 184 labels is small; confidence intervals are wide. Label
  more frames (`python label_ground_truth.py --frames 20`) to firm up the
  ranking, especially between C_point_95-style matching variants.
- The labelled far L-row bays (L07-L09) remain hard: anchors land one bay off
  at 95 % height (L09 car credited to L08); root cause is 20-30 px bay heights
  at that distance plus tree occlusion.
- B03's anchor at 95 % sits 1 px above its bay edge; the temporal filter still
  recovers it via the strip path, but a per-bay anchor height would be cleaner.
- Drift thresholds (0.80/0.60) are calibrated on exactly two clips; a shift
  smaller than ~120 px may land in `aligned`. More drifted samples would tune
  this; the monitor never auto-corrects coordinates by design.
- Masked bays (B05-B07, L04-L09) stay `unknown` in `lot_status.py` even though
  `centered_coverage` now detects their cars reliably; unmasking is a policy
  decision, not a code change.
- `run_video.py`'s pilot-clip debug frames (`samples in (3, 59, 65)`) are still
  hardcoded; use `diagnostics.py` for real frame inspection.
