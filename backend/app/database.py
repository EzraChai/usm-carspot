import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing")

# SQLite (tests, local runs) uses its own pooling and rejects these options.
_pool_args = {} if DATABASE_URL.startswith("sqlite") else {
    "pool_pre_ping": True,
    "pool_size": 5,
    "max_overflow": 2,
}

engine = create_engine(DATABASE_URL, **_pool_args)

# Create a reusable database session factory
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False
)


# Provide a database session to FastAPI endpoints
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
