# USM CarSpot Backend

FastAPI service that turns parking-lot camera video into live bay occupancy,
served to the frontend as a status snapshot plus timeline-synced SSE events.

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Requires:

- **YOLO weights** — `yolov8n.pt` in the backend directory (gitignored).
- **Bay maps** — JSON files in `ai-engine/configs/`, one per camera view
  (`bays-pilot.json`, `bays-second.json`). Each maps bay IDs to four clicked
  corner points, produced by `ai-engine/mark_bays.py`.
- **Videos** — recorded clips, e.g. `videos/` at the project root.
- **`.env`** — `DATABASE_URL` (Postgres) for the health/database check.

## Run

```bash
.venv/bin/uvicorn app.main:app --reload
# API at http://localhost:8000, docs at /docs
```

## Locations

Each parking place is one entry in `locations.json`. Adding a camera is a
config change, not a code change:

```json
{
  "id": 3,
  "name": "Another lot",
  "video": "videos/another.mp4",
  "map": "bays-another.json"
}
```

- `video` resolves relative to the project root (absolute paths work too).
- `map` resolves against `ai-engine/configs/`.
- Bay IDs are per-location, so `A01` in lot 1 and lot 3 do not collide.

## API

### `GET /health`
Liveness check. → `{"status": "ok"}`

### `GET /health/database`
Checks the configured Postgres connection.

### `GET /bays/locations`
Lists configured places. →
`{"locations": [{"id": 1, "name": "Pilot lot", "video": "pilot.mp4", "map": "bays-pilot.json"}], "maps": [...]}`

### `GET /bays/{id}/status`
Vacancy snapshot at the video's current timeline position. Starts the
monitor if it is not running, waits briefly (up to 8s) for the first
confirmed states, then returns:

```json
{
  "location": {"id": 2, "name": "Indah Kembara"},
  "video": "video_2026-12-03_23-56-47.mp4",
  "seconds": 21.5,
  "bays": {"A01": "occupied", "A02": "empty", "A03": "empty"}
}
```

### `GET /bays/{id}/events` (SSE)
`text/event-stream` of occupancy events, delivered **in sync with the video
timeline** — a change at 61s into the clip is sent 61s after the monitor
started. The stream ends with `done` when the clip ends.

```
event: hello
data: {"location": {...}, "video": "...", "bays": ["A01", "A02", "A03"]}

event: initial                      # first confirmed status per bay
data: {"event": "initial", "bay": "A01", "status": "occupied", "seconds": 1.0}

event: changed                      # confirmed change
data: {"event": "changed", "bay": "A02", "status": "empty", "seconds": 60.5}

event: done
data: {"event": "done", "video": "pilot.mp4"}
```

Test point:

```bash
curl -N http://localhost:8000/bays/1/events
```

Errors: 404 unknown location/video/map. Unknown location ids return 404 with
the list of configured ids.

## How detection works

`app/services/detector.py` runs YOLOv8n (classes=[2], cars only) at 2
samples/second and matches each car box to a bay:

1. Box covers ≥ 70% of the bay polygon.
2. The box rises well above the bay's far (top) line — rejects cars in rows
   or lanes behind the bay.
3. The car claims the bay whose polygon contains its ground-contact point
   (bottom-center, lifted 10% of box height). Failing that, a wide box that
   spans ≥ 82% of the bay's width and is centered on it (merged detections)
   also matches — this separates near-row cars from far-row bleed.

Camera shake jitters boxes around these thresholds, so
`app/services/occupancy_monitor.py` debounces: a status must repeat for 3
consecutive samples (~1.5s) before `initial`/`changed` is confirmed. The
monitor is also paced to the video clock — events are emitted when wall
time reaches their video timestamp.

Each (video, map) pair has one shared monitor, so `/status` and every SSE
client see the same timeline. When the clip ends the monitor finishes and
the next request starts a fresh run.

## Layout

```
app/
  main.py                    # app setup, health routes, router
  api/bays.py                # location-scoped routes
  services/
    detector.py              # YOLO + bay matching (thread-safe)
    occupancy_monitor.py     # paced video loop, debounce, SSE broadcast
    locations.py             # locations.json registry
  database.py                # SQLAlchemy engine
locations.json               # one entry per camera/place
yolov8n.pt                   # model weights (gitignored)
```

## Rate limits

Per-client fixed-window limits (`app/rate_limit.py`), enforced before
routing. SSE streams count once at connect, never while streaming.

| Bucket | Routes | Default |
| --- | --- | --- |
| default | everything else | 60/min |
| events | `GET /bays/{id}/events` | 30/min |

Exceeding a limit returns `429` with a `Retry-After` header. Clients are
identified by the first `X-Forwarded-For` hop, falling back to the socket
address — requests arriving through one proxy (e.g. the Vite dev server)
share a bucket.

## Configuration

| Env var | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | — | Postgres connection (required at import) |
| `LOCATIONS_CONFIG` | `backend/locations.json` | Locations registry path |
| `AI_ENGINE_DIR` | sibling `ai-engine/` | Where bay maps are read from |
| `RATE_LIMIT_DISABLED` | `0` | Set `1` to disable rate limiting |
| `RATE_LIMIT_PER_MINUTE` | `60` | Default bucket limit |
| `RATE_LIMIT_EVENTS_PER_MINUTE` | `30` | SSE connect limit |

## Frontend integration

The Vite dev server proxies `/bays` and `/health` to `localhost:8000`. The
frontend loads `/bays/locations`, then per location: `GET /bays/{id}/status`
for the initial board, then `EventSource('/bays/{id}/events')` for live
`changed` events.
