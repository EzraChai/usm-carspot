# USM CarSpot Backend

FastAPI service that turns parking-lot camera video into live bay occupancy,
served to the frontend as a status snapshot plus timeline-synced SSE events.

## Setup

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Requires:

- **YOLO weights** — `yolov8n.pt` in the backend directory (gitignored).
- **Bay maps** — JSON files in `ai-engine/configs/`, one per camera view
  (`bays-pilot.json`, `bays-second.json`). Each maps bay IDs to four clicked
  corner points, produced by `ai-engine/mark_bays.py`.
- **Videos** — recorded clips, e.g. `videos/` at the project root.
- **`.env`** — copy `.env.example` and set `DATABASE_URL`. Never commit the
  configured `.env`.

Apply `migrations/0003_add_admin_password_hash.sql` to the PostgreSQL database,
then create the first admin from the backend directory with
`.venv/bin/python create_admin.py`. The command
prompts for an email, name, and password and stores only a salted PBKDF2 hash;
run it again to reset an existing admin password.

Admin login looks up an active admin account in the database. Its eight-hour
sessions are stored in the API process and cleared on logout or restart, so run
one API worker. The session cookie is `HttpOnly`, `SameSite=Lax`, and secure by
default; it uses the `__Host-` prefix when secure cookies are enabled. Set
`ADMIN_SESSION_COOKIE_SECURE=false` only for local HTTP development and
`ADMIN_ALLOWED_ORIGINS` to the exact trusted admin frontend origins. Admin
analytics, zones, bays, settings, and violation review routes require login;
public complaint submissions and live parking endpoints remain public.

## Run

```bash
.venv/bin/python -m uvicorn app.main:app --reload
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

### `POST /violations/complaints`
Creates a pending user complaint from a parking-area bay selection.
Submit `multipart/form-data` with `location_id`, `bay_code`, `license_plate`,
`violation_type` (`overtime`, `double_parking`, `illegal_parking`, or
`incorrect_occupancy_status`), and an `evidence` image (JPEG, PNG, or WebP, up to
8 MB). The occupancy-status complaint covers bays where the displayed occupancy
does not match whether a car is present. Complaint details and image bytes are
saved to the database and can be reviewed in the admin portal.

Apply `migrations/0001_add_complaint_evidence.sql` and
`migrations/0002_allow_reported_violation_types.sql` before enabling this
endpoint on an existing database.

Errors: 404 unknown location/video/map. Unknown location ids return 404 with
the list of configured ids.

## How detection works

Detection runs the **validated CarSpot AI engine** (`ai-engine/`), imported
directly - nothing is reimplemented here:

- `app/services/ai_engine.py` puts the engine on `sys.path` and re-exports
  `run_video`'s matcher, `OccupancyFilter`/`RecentOccupancy`,
  `AlignmentMonitor`, and the per-camera TOML settings loader
  (anchor height, centered coverage, per-bay confidence floors, grace
  samples, masked bays).
- One shared YOLOv8n model serves every monitor; predictions are serialised
  by a lock (ultralytics predictor state is not thread-safe). The backend is
  selected with `AI_BACKEND` (`torch` default, `onnx` optional, automatic
  PyTorch fallback with a stderr warning).
- The monitor loop samples at 2/s, feeds the engine matcher (per-bay
  confidence floors applied there), confirms states with the 3-sample
  temporal filter, keeps a 6-sample manoeuvre grace, tracks camera alignment
  continuously, and paces events to the video clock. Masked bays (`masked_bays`
  in the map's TOML) stay `unknown`.

Camera shake jitters boxes around thresholds, so a status must repeat for 3
consecutive samples (~1.5s) before `initial`/`changed` is confirmed. Each
(video, map) pair has one shared monitor, so `/status` and every SSE client
see the same timeline. When the clip ends the monitor emits `done`, releases
the video and leaves the registry; the next request starts a fresh run.

### Camera alignment policy

Every confirmed state is served with an `alignment` block (`status`, in-map
ratio, bay-identity offset, evidence sufficiency, last check). Occupancy is
**served but flagged** when alignment degrades to `warning`/`unreliable` -
never silently trusted, never hidden. Masked bays are never reported as
empty, and unreadable frames hold state instead of emitting empty events.

### Persistence

Confirmed transitions, current bay states, locations and camera alignment are
persisted through SQLAlchemy (`app/models/`, `app/services/persistence.py`)
in one transaction per transition; replayed clips never duplicate history
(unique constraint on location/bay/event/video-seconds). A database outage
degrades to memory-only serving - the SSE stream keeps working.

## Layout

```
app/
  main.py                    # app setup, health routes, router, DB init
  api/bays.py                # location-scoped routes (+ alignment reporting)
  services/
    ai_engine.py             # bridge to the validated ai-engine package
    detector.py              # thin façade (map discovery, shared model)
    occupancy_monitor.py     # paced video loop, engine matcher, SSE, persist
    locations.py             # locations.json registry
    persistence.py           # occupancy history + alignment persistence
  models/__init__.py         # SQLAlchemy models
  database.py                # SQLAlchemy engine
locations.json               # one entry per camera/place
```

## Rate limits

Per-client fixed-window limits (`app/rate_limit.py`), enforced before
routing. SSE streams count once at connect, never while streaming.

| Bucket | Routes | Default |
| --- | --- | --- |
| default | everything else | 60/min |
| events | `GET /bays/{id}/events` | 30/min |
| auth login | `POST /auth/login` | 10/min |

Exceeding a limit returns `429` with a `Retry-After` header. Clients are
identified by the first `X-Forwarded-For` hop, falling back to the socket
address — requests arriving through one proxy (e.g. the Vite dev server)
share a bucket.

## Configuration

| Env var | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | — | Postgres connection (required at import; SQLite works too) |
| `ADMIN_ALLOWED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated trusted admin origins |
| `ADMIN_SESSION_COOKIE_SECURE` | `true` | Set `false` only for local HTTP development |
| `RATE_LIMIT_AUTH_LOGIN_PER_MINUTE` | `10` | Login attempts allowed per client per minute |
| `LOCATIONS_CONFIG` | `backend/locations.json` | Locations registry path |
| `AI_ENGINE_DIR` | sibling `ai-engine/` | Where bay maps and the engine live |
| `AI_BACKEND` | `torch` | Inference backend: `torch` or `onnx` (falls back to PyTorch) |
| `RATE_LIMIT_DISABLED` | `0` | Set `1` to disable rate limiting |
| `RATE_LIMIT_PER_MINUTE` | `60` | Default bucket limit |
| `RATE_LIMIT_EVENTS_PER_MINUTE` | `30` | SSE connect limit |
| `RATE_LIMIT_COMPLAINTS_PER_MINUTE` | `10` | Complaint upload limit |

## Frontend integration

The Vite dev server proxies `/bays` and `/health` to `localhost:8000`. The
frontend loads `/bays/locations`, then per location: `GET /bays/{id}/status`
for the initial board, then `EventSource('/bays/{id}/events')` for live
`changed` events.
