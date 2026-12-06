from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.api.zones import router as zones_router
from app.api.bays import router as bays_router
from app.api.parking_bays import router as parking_bays_router
from app.api.analytics import router as analytics_router
from app.api.violations import router as violations_router

from app.database import engine
from app.rate_limit import RateLimitMiddleware

from app.services.scheduler import start_scheduler, stop_scheduler
from app.services.scheduler import get_scheduler_status

from fastapi.middleware.cors import CORSMiddleware

@asynccontextmanager
async def lifespan(app: FastAPI):
    start_scheduler()

    try:
        yield
    finally:
        stop_scheduler()

app = FastAPI(
    title="USM CarSpot API",
    version="0.1.0",
    lifespan=lifespan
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

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/health/database")
def database_health():
    with engine.connect() as connection:
        result = connection.execute(text("SELECT NOW()"))

        return {
            "database": "connected",
            "server_time": str(result.scalar())
        }

@app.get("/health/scheduler")
def scheduler_health():
    return get_scheduler_status()
