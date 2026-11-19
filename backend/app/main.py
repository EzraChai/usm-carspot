from fastapi import FastAPI
from sqlalchemy import text

from app.database import engine

app = FastAPI(
    title="USM CarSpot API",
    version="0.1.0"
)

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
