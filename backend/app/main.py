import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.zones import router as zones_router
from app.api.bays import router as bays_router
from app.api.parking_bays import router as parking_bays_router
from app.api.analytics import router as analytics_router
from app.api.violations import router as violations_router
from app.api.settings import router as settings_router

from app.database import engine
from app.rate_limit import RateLimitMiddleware
from app.services import persistence
from app.services.scheduler import start_scheduler, stop_scheduler
from app.services.scheduler import get_scheduler_status


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Create missing tables (locations, bay states, transition history,
    # camera alignment). A database outage must not stop the API - the
    # monitor degrades to memory-only serving until the database returns.
    try:
        persistence.init_db(engine)
    except Exception as exc:  # pragma: no cover - environment-dependent
        print(f"database init failed: {exc}", file=sys.stderr)

    start_scheduler()

    try:
        yield
    finally:
        stop_scheduler()


app = FastAPI(
    title="USM CarSpot API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(bays_router)
app.include_router(zones_router)
app.include_router(parking_bays_router)
app.include_router(analytics_router)
app.include_router(violations_router)
app.include_router(settings_router)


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


@app.get("/health/scheduler")
def scheduler_health():
    return get_scheduler_status()
