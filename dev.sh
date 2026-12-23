#!/usr/bin/env bash
# Run the full USM CarSpot stack: API + user frontend + admin frontend.
# Ctrl-C stops all three.
set -euo pipefail
cd "$(dirname "$0")"

# ---- one-time setup (auto-skipped once done) ----
if ! backend/.venv/bin/python -c 'import python_multipart, uvicorn' >/dev/null 2>&1; then
  python3 -m venv backend/.venv
  backend/.venv/bin/python -m pip install -r backend/requirements.txt
fi
[ -d frontend/node_modules ]       || (cd frontend       && npm install)
[ -d admin-frontend/node_modules ] || (cd admin-frontend && npm install)
# The admin app calls the API directly and needs its base URL
[ -f admin-frontend/.env.local ]   || printf 'VITE_API_BASE_URL=http://localhost:8000\n' > admin-frontend/.env.local

# ---- run everything ----
trap 'kill 0' EXIT INT TERM
echo "API      → http://localhost:8000   (docs: http://localhost:8000/docs)"
echo "Admin    → http://localhost:5173"
echo "Frontend → http://localhost:5174"
(cd backend        && exec .venv/bin/python -m uvicorn app.main:app --reload --port 8000) &


(cd admin-frontend && exec npm run dev -- --port 5173 --strictPort) &
(cd frontend       && exec npm run dev -- --port 5174 --strictPort) &
wait
