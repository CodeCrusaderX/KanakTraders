"""Database configuration and SQLAlchemy session management."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

if getattr(sys, "frozen", False):
    OUTPUT_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
    OUTPUT_DIR = BASE_DIR / "KanakTraders"
DB_DIR = OUTPUT_DIR / "Database"
REPORTS_DIR = OUTPUT_DIR / "Reports"
CONFIG_PATH = DB_DIR / "db_config.json"

DB_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def _load_db_config() -> dict:
    if CONFIG_PATH.exists():
        with CONFIG_PATH.open("r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "dialect": "mysql",
        "host": "127.0.0.1",
        "port": 3306,
        "user": "root",
        "password": "",
        "database": "kanak_traders",
        "sqlite_fallback": True,
        "sqlite_path": "kanak_traders.db",
    }


def _build_engine():
    env_url = os.environ.get("KANAK_DB_URL")
    if env_url:
        connect_args = {"check_same_thread": False} if env_url.startswith("sqlite") else {}
        return create_engine(env_url, pool_pre_ping=True, connect_args=connect_args)

    cfg = _load_db_config()
    if cfg.get("dialect", "mysql") == "mysql":
        user = cfg.get("user", "root")
        password = cfg.get("password", "")
        host = cfg.get("host", "127.0.0.1")
        port = cfg.get("port", 3306)
        database = cfg.get("database", "kanak_traders")
        mysql_url = f"mysql+pymysql://{user}:{password}@{host}:{port}/{database}?charset=utf8mb4"
        try:
            engine = create_engine(mysql_url, pool_pre_ping=True)
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return engine
        except Exception:
            if not cfg.get("sqlite_fallback", True):
                raise

    sqlite_file = DB_DIR / cfg.get("sqlite_path", "kanak_traders.db")
    sqlite_url = f"sqlite:///{sqlite_file}"
    return create_engine(sqlite_url, connect_args={"check_same_thread": False})


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def _ensure_columns() -> None:
    """Add any missing columns on existing tables (lightweight schema evolution)."""
    migrations = {
        "items": [
            ("remark", "VARCHAR(255) NOT NULL DEFAULT ''"),
            ("category_id", "INTEGER REFERENCES categories(id)"),
        ],
        "parties": [
            ("address2", "VARCHAR(255) NOT NULL DEFAULT ''"),
            ("city", "VARCHAR(120) NOT NULL DEFAULT ''"),
            ("state", "VARCHAR(120) NOT NULL DEFAULT ''"),
            ("opening_debit", "NUMERIC(12, 2) NOT NULL DEFAULT 0.00"),
            ("opening_credit", "NUMERIC(12, 2) NOT NULL DEFAULT 0.00"),
            ("remark", "VARCHAR(255) NOT NULL DEFAULT ''"),
            ("whatsapp_opt_in", "BOOLEAN NOT NULL DEFAULT 1"),
        ],
        "sales": [
            ("party_city", "VARCHAR(120) NOT NULL DEFAULT ''"),
            ("party_state", "VARCHAR(120) NOT NULL DEFAULT ''"),
            ("adj_amount", "NUMERIC(14, 2) NOT NULL DEFAULT 0.00"),
            ("remark", "VARCHAR(255) DEFAULT ''"),
        ],
        "purchases": [
            ("remark", "VARCHAR(255) DEFAULT ''"),
        ],
    }
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    with engine.begin() as conn:
        for table_name, cols in migrations.items():
            if table_name not in existing_tables:
                continue
            existing_cols = {c["name"] for c in inspector.get_columns(table_name)}
            for col_name, col_def in cols:
                if col_name not in existing_cols:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def}"))


def init_tables() -> None:
    """Create all database tables if they do not exist."""
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _ensure_columns()
    with SessionLocal() as db:
        if not db.get(models.AppSetting, "app_password"):
            db.add(models.AppSetting(key="app_password", value=os.environ.get("APP_PASSWORD", "12345678")))
            db.commit()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
