from fastapi import FastAPI
from sqlalchemy import text

from app.api.zones import router as zones_router
from app.api.bays import router as bays_router
from app.api.parking_bays import router as parking_bays_router
from app.database import engine
from app.rate_limit import RateLimitMiddleware

app = FastAPI(
    title="USM CarSpot API",
    version="0.1.0"
)

app.add_middleware(RateLimitMiddleware)

app.include_router(bays_router)
app.include_router(zones_router)
app.include_router(parking_bays_router)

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
