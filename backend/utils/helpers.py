"""Helper utilities for paths, JSON serialization, seasons, and state management."""

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
UPLOADS_DIR = PROJECT_ROOT / "uploads"
MODELS_DIR = PROJECT_ROOT / "models"
REPORTS_DIR = PROJECT_ROOT / "generated_reports"
STATE_FILE = MODELS_DIR / "active_state.json"

for _d in (UPLOADS_DIR, MODELS_DIR, REPORTS_DIR):
    _d.mkdir(parents=True, exist_ok=True)


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def clean_for_json(obj: Any) -> Any:
    """Recursively convert NumPy/Pandas types and NaN/Inf values into safe JSON primitives."""
    if obj is None:
        return None
    if isinstance(obj, bool):
        return obj
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        val = float(obj)
        return None if (math.isnan(val) or math.isinf(val)) else round(val, 4)
    if isinstance(obj, float):
        return None if (math.isnan(obj) or math.isinf(obj)) else round(obj, 4)
    if isinstance(obj, (pd.Timestamp, datetime)):
        return obj.isoformat()
    if isinstance(obj, np.ndarray):
        return [clean_for_json(v) for v in obj.tolist()]
    if isinstance(obj, dict):
        return {str(k): clean_for_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_for_json(v) for v in obj]
    if pd.isna(obj):
        return None
    return obj


def load_json(path: Path, default: Any = None) -> Any:
    """Safely load JSON from disk."""
    if not path.exists():
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return default


def save_json(path: Path, data: Any) -> None:
    """Atomically write JSON data to disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(clean_for_json(data), f, indent=2)
    tmp_path.replace(path)


def get_season(month: int) -> str:
    """Map calendar month (1-12) to meteorological season."""
    if month in (12, 1, 2):
        return "Winter"
    if month in (3, 4, 5):
        return "Spring"
    if month in (6, 7, 8):
        return "Summer"
    return "Autumn"


def safe_float(val: Any, default: Optional[float] = None) -> Optional[float]:
    """Convert a value to float safely, returning default on failure or NaN."""
    try:
        num = float(val)
        if math.isnan(num) or math.isinf(num):
            return default
        return num
    except (TypeError, ValueError):
        return default


def load_state() -> Dict[str, Any]:
    """Load persisted active dataset / model metadata state."""
    return load_json(STATE_FILE, default={})


def save_state(state: Dict[str, Any]) -> None:
    """Persist active dataset / model metadata state."""
    save_json(STATE_FILE, state)


def clear_directory_files(directory: Path, extensions: Optional[tuple] = None) -> None:
    """Remove obsolete files in a local directory safely."""
    if not directory.exists():
        return
    for item in directory.iterdir():
        if not item.is_file():
            continue
        if extensions and item.suffix.lower() not in extensions:
            continue
        try:
            item.unlink()
        except OSError:
            pass
