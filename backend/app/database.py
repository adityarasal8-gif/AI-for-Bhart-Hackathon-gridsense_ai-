from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = BACKEND_ROOT / "ev_charging.db"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH.as_posix()}")

sqlite_connect_args = {}
if "sqlite" in DATABASE_URL:
    sqlite_connect_args = {
        "timeout": 30,
        "check_same_thread": False,
    }

# Configure connection pool for SQLite with better concurrency handling
engine = create_engine(
    DATABASE_URL,
    connect_args=sqlite_connect_args,
    pool_size=20,  # Increase from default 5 to handle concurrent requests
    max_overflow=40,  # Allow up to 40 overflow connections
    pool_pre_ping=True,  # Verify connection before using it
    echo=False  # Set to True for SQL debugging
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_charging_station_schema() -> None:
    if "sqlite" not in DATABASE_URL:
        return

    required_columns = {
        "name": "TEXT",
        "source": "TEXT DEFAULT 'osm'",
        "osm_id": "TEXT",
        "operator": "TEXT",
        "wait_time": "REAL DEFAULT 0",
    }

    with engine.begin() as connection:
        existing_columns = {
            row[1]
            for row in connection.exec_driver_sql("PRAGMA table_info(charging_stations)").fetchall()
        }

        for column_name, column_definition in required_columns.items():
            if column_name not in existing_columns:
                connection.exec_driver_sql(f"ALTER TABLE charging_stations ADD COLUMN {column_name} {column_definition}")

        connection.exec_driver_sql(
            "UPDATE charging_stations SET source = COALESCE(NULLIF(source, ''), 'osm')"
        )