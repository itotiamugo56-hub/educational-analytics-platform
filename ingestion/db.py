from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session as SessionType
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env
dotenv_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=dotenv_path)

DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = int(os.getenv("DB_PORT"))
DB_NAME = os.getenv("DB_NAME")

DB_URL = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# Engine and session
engine = create_engine(DB_URL, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Session: SessionType = SessionLocal

# -----------------------------
# This is the function analytics/api.py should import
# -----------------------------
def get_db():
    """
    Yield a SQLAlchemy session, close automatically after use.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# -----------------------------
# 🔥 NEW: Direct DB connection for processing engine
# -----------------------------
def get_db_connection():
    """
    Return a direct DB connection (psycopg2-compatible)
    for use in processing engine (cursor-based operations).
    """
    return engine.raw_connection()