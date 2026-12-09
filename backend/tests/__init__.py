"""Backend integration tests for the AI-engine integration.

Run from backend/:  .venv/bin/python -m unittest discover -s tests -v

These tests use synthetic videos and scripted detection functions (mocked
model) plus an in-memory SQLite database. They verify integration behaviour,
not real-camera accuracy - the validated accuracy evidence lives in
ai-engine/FINDINGS.md.
"""
import os
import sys
from pathlib import Path

# The app requires DATABASE_URL at import; tests use in-memory SQLite.
# dotenv does not override pre-set variables, so this wins over .env.
os.environ.setdefault("DATABASE_URL", "sqlite://")
# Keep rate limiting out of the way during API tests.
os.environ.setdefault("RATE_LIMIT_DISABLED", "1")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
