"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = ROOT / "data" / "simulator.db"


def db_path() -> Path:
    raw = os.environ.get("SCNS_DB_PATH", str(DEFAULT_DB))
    path = Path(raw)
    if not path.is_absolute():
        path = ROOT / path
    return path


def cors_origins() -> list[str]:
    raw = os.environ.get(
        "SCNS_CORS_ORIGINS",
        "http://127.0.0.1:5173,http://localhost:5173",
    )
    return [item.strip() for item in raw.split(",") if item.strip()]
