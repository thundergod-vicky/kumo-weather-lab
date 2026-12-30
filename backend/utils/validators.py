"""Security and input validation utilities."""

import os
import re
from pathlib import Path
from typing import Tuple
from werkzeug.utils import secure_filename

ALLOWED_EXTENSIONS = {"csv"}
MAX_FILE_SIZE_BYTES = int(float(os.getenv("MAX_UPLOAD_SIZE_MB", "25")) * 1024 * 1024)
VALID_HORIZONS = {1, 7, 15, 30}


def allowed_file(filename: str) -> bool:
    """Return True if the filename has an allowed extension."""
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS


def sanitize_filename(filename: str) -> str:
    """Produce a safe filename preventing path traversal."""
    cleaned = secure_filename(filename or "")
    if not cleaned:
        cleaned = "weather_dataset.csv"
    if not cleaned.lower().endswith(".csv"):
        cleaned = f"{cleaned}.csv"
    return cleaned


def validate_safe_path(base_dir: Path, target_name: str) -> Path:
    """Ensure target_name resolves strictly inside base_dir."""
    base_resolved = base_dir.resolve()
    safe_name = os.path.basename(target_name)
    candidate = (base_resolved / safe_name).resolve()
    if base_resolved not in candidate.parents and candidate != base_resolved:
        raise ValueError("Invalid file path detected.")
    return candidate


def validate_csv_content(file_path: Path) -> Tuple[bool, str]:
    """Perform basic safety and sanity checks on an uploaded CSV file."""
    if not file_path.exists():
        return False, "Uploaded file could not be found."
    size = file_path.stat().st_size
    if size == 0:
        return False, "The uploaded CSV file is empty."
    if size > MAX_FILE_SIZE_BYTES:
        mb = MAX_FILE_SIZE_BYTES // (1024 * 1024)
        return False, f"File exceeds the maximum allowed size of {mb} MB."

    try:
        with open(file_path, "rb") as f:
            sample = f.read(4096)
        if b"\x00" in sample:
            return False, "File appears to be binary rather than a plain-text CSV."
    except OSError as exc:
        return False, f"Could not inspect uploaded file: {exc}"

    return True, ""


def validate_horizon(value) -> Tuple[bool, int, str]:
    """Validate prediction horizon in days."""
    try:
        days = int(value)
    except (TypeError, ValueError):
        return False, 0, "Prediction horizon must be an integer number of days."
    if days not in VALID_HORIZONS:
        return False, 0, f"Supported horizons are: {sorted(VALID_HORIZONS)} days."
    return True, days, ""


def sanitize_text_input(text: str, max_length: int = 1000) -> str:
    """Clean free-text user input for the chatbot."""
    if not isinstance(text, str):
        return ""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text).strip()
    return cleaned[:max_length]
