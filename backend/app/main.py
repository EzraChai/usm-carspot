import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.api.bays import router as bays_router
from app.database import engine
from app.rate_limit import RateLimitMiddleware
from app.services import persistence


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Create missing tables (locations, bay states, transition history,
    # camera alignment). A database outage must not stop the API - the
    # monitor degrades to memory-only serving until the database returns.
    try:
        persistence.init_db(engine)
    except Exception as exc:  # pragma: no cover - environment-dependent
        print(f"database init failed: {exc}", file=sys.stderr)
    yield


app = FastAPI(
    title="USM CarSpot API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(RateLimitMiddleware)

app.include_router(bays_router)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/health/database")
def database_health():
    with engine.connect() as connection:
        # CURRENT_TIMESTAMP works on both PostgreSQL and SQLite.
        result = connection.execute(text("SELECT CURRENT_TIMESTAMP"))

        return {
            "database": "connected",
            "server_time": str(result.scalar())
        }
