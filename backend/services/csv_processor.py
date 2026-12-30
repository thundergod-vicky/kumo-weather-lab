"""CSV ingestion, cleaning, validation, quality reporting, and active dataset persistence."""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from backend.services.column_mapper import (
    CANONICAL_FIELDS,
    FIELD_LABELS,
    apply_manual_mapping,
    detect_columns,
)
from backend.utils.helpers import (
    MODELS_DIR,
    UPLOADS_DIR,
    clean_for_json,
    clear_directory_files,
    load_state,
    save_state,
    utc_now_iso,
)

CLEANED_DATA_PATH = UPLOADS_DIR / "active_cleaned.csv"
RAW_DATA_PATH = UPLOADS_DIR / "active_raw.csv"

COMPASS_TO_DEG = {
    "N": 0, "NNE": 22.5, "NE": 45, "ENE": 67.5,
    "E": 90, "ESE": 112.5, "SE": 135, "SSE": 157.5,
    "S": 180, "SSW": 202.5, "SW": 225, "WSW": 247.5,
    "W": 270, "WNW": 292.5, "NW": 315, "NNW": 337.5,
}

NUMERIC_FIELDS = [
    "temperature",
    "temp_max",
    "temp_min",
    "humidity",
    "pressure",
    "wind_speed",
    "wind_direction",
    "rainfall",
    "cloud_cover",
    "visibility",
    "uv_index",
]


def _read_csv_with_fallback(path: Path) -> pd.DataFrame:
    """Read CSV trying common encodings and separators safely."""
    encodings = ["utf-8-sig", "utf-8", "latin-1", "cp1252"]
    last_err = None
    for enc in encodings:
        try:
            df = pd.read_csv(path, encoding=enc, low_memory=False)
            if df.shape[1] == 1:
                # Retry with semicolon or tab if single column
                for sep in (";", "\t"):
                    try:
                        alt = pd.read_csv(path, encoding=enc, sep=sep, low_memory=False)
                        if alt.shape[1] > 1:
                            return alt
                    except Exception:
                        pass
            return df
        except Exception as exc:
            last_err = exc
    raise ValueError(f"Unable to parse CSV file: {last_err}")


def _detect_temperature_unit(series: pd.Series, unit_hint: str) -> str:
    if unit_hint in ("F", "C"):
        return unit_hint
    median_val = series.dropna().median()
    if pd.isna(median_val):
        return "C"
    # If median temperature is above 55, it is almost certainly Fahrenheit
    return "F" if median_val > 55 else "C"


def _convert_units(df: pd.DataFrame, unit_hints: Dict[str, str]) -> Tuple[pd.DataFrame, Dict[str, str]]:
    """Normalize units heuristically where clearly indicated (e.g., °F -> °C, in -> mm)."""
    applied_units: Dict[str, str] = {}

    temp_cols = [c for c in ("temperature", "temp_max", "temp_min") if c in df.columns]
    if temp_cols:
        # Check hint on any temperature column
        hint = next((unit_hints.get(c, "") for c in temp_cols if unit_hints.get(c)), "")
        detected_unit = _detect_temperature_unit(df[temp_cols[0]], hint)
        applied_units["temperature"] = "°C"
        if detected_unit == "F":
            for c in temp_cols:
                df[c] = (df[c] - 32.0) * (5.0 / 9.0)
            applied_units["temperature_source"] = "°F (converted to °C)"
        else:
            applied_units["temperature_source"] = "°C"

    if "rainfall" in df.columns:
        hint = unit_hints.get("rainfall", "")
        if hint == "in":
            df["rainfall"] = df["rainfall"] * 25.4
            applied_units["rainfall"] = "mm"
            applied_units["rainfall_source"] = "in (converted to mm)"
        else:
            applied_units["rainfall"] = "mm"
            applied_units["rainfall_source"] = "mm"

    if "wind_speed" in df.columns:
        hint = unit_hints.get("wind_speed", "")
        if hint == "mph":
            df["wind_speed"] = df["wind_speed"] * 1.60934
            applied_units["wind_speed"] = "km/h"
            applied_units["wind_speed_source"] = "mph (converted to km/h)"
        elif hint == "m/s":
            df["wind_speed"] = df["wind_speed"] * 3.6
            applied_units["wind_speed"] = "km/h"
            applied_units["wind_speed_source"] = "m/s (converted to km/h)"
        else:
            applied_units["wind_speed"] = "km/h"
            applied_units["wind_speed_source"] = "km/h"

    if "humidity" in df.columns:
        applied_units["humidity"] = "%"
    if "pressure" in df.columns:
        applied_units["pressure"] = "hPa"
    if "visibility" in df.columns:
        applied_units["visibility"] = "km"
    if "cloud_cover" in df.columns:
        applied_units["cloud_cover"] = "%"

    return df, applied_units


def _count_outliers_iqr(series: pd.Series) -> int:
    clean = series.dropna()
    if len(clean) < 10:
        return 0
    q1 = clean.quantile(0.25)
    q3 = clean.quantile(0.75)
    iqr = q3 - q1
    if iqr == 0:
        return 0
    lower = q1 - 1.5 * iqr
    upper = q3 + 1.5 * iqr
    return int(((clean < lower) | (clean > upper)).sum())


def process_uploaded_csv(
    raw_path: Path,
    original_filename: str,
    manual_mapping: Optional[Dict[str, Optional[str]]] = None,
    invalidate_models: bool = True,
) -> Dict[str, Any]:
    """
    Full CSV ingestion pipeline:
      1. Read CSV with encoding/delimiter fallback
      2. Detect & apply column mapping
      3. Parse dates, clean numeric fields, handle duplicates & invalid rows
      4. Normalize clear unit mismatches (°F->°C, in->mm, mph/m/s->km/h)
      5. Compute comprehensive data quality report
      6. Persist cleaned CSV and metadata; invalidate old models if requested
    """
    raw_df = _read_csv_with_fallback(raw_path)
    if raw_df.empty:
        raise ValueError("The uploaded CSV contains no data rows.")
    if len(raw_df.columns) < 2:
        raise ValueError("The uploaded CSV must contain at least 2 columns.")

    raw_df.columns = [str(c).strip() for c in raw_df.columns]
    raw_row_count = int(len(raw_df))

    # Persist raw copy for re-mapping without re-upload
    if raw_path.resolve() != RAW_DATA_PATH.resolve():
        raw_df.to_csv(RAW_DATA_PATH, index=False)

    detected = detect_columns(raw_df)
    if manual_mapping:
        detected = apply_manual_mapping(detected, manual_mapping, list(raw_df.columns))

    mapping: Dict[str, str] = detected["mapping"]  # canonical -> source
    if not mapping:
        raise ValueError("No recognizable weather columns were detected. Please map columns manually.")

    # Build normalized DataFrame
    cleaned = pd.DataFrame(index=raw_df.index)
    invalid_numeric_counts: Dict[str, int] = {}

    for field, src_col in mapping.items():
        if src_col not in raw_df.columns:
            continue
        series = raw_df[src_col]
        if field == "date":
            cleaned["date"] = series
        elif field == "time":
            cleaned["time"] = series.astype(str).str.strip()
        elif field in ("location", "weather_condition"):
            cleaned[field] = series.astype(str).str.strip().replace({"nan": np.nan, "None": np.nan, "": np.nan})
        elif field == "wind_direction":
            num = pd.to_numeric(series, errors="coerce")
            if num.notna().sum() >= series.dropna().shape[0] * 0.5:
                cleaned["wind_direction"] = num % 360
                cleaned["wind_direction_label"] = np.nan
            else:
                labels = series.astype(str).str.strip().str.upper().replace({"NAN": np.nan, "NONE": np.nan, "": np.nan})
                cleaned["wind_direction_label"] = labels
                cleaned["wind_direction"] = labels.map(COMPASS_TO_DEG)
        else:
            non_null_before = int(series.notna().sum())
            # Strip trailing unit characters if present in dirty CSVs
            if series.dtype == object:
                cleaned_str = series.astype(str).str.replace(r"[^0-9.\-+eE]", "", regex=True)
                coerced = pd.to_numeric(cleaned_str, errors="coerce")
            else:
                coerced = pd.to_numeric(series, errors="coerce")
            non_null_after = int(coerced.notna().sum())
            invalid_numeric_counts[field] = max(0, non_null_before - non_null_after)
            cleaned[field] = coerced

    # Date parsing & combining with time if present
    invalid_dates_count = 0
    if "date" in cleaned.columns:
        raw_date_str = cleaned["date"].astype(str).str.strip()
        if "time" in cleaned.columns:
            combined = raw_date_str + " " + cleaned["time"].astype(str).str.strip()
            parsed = pd.to_datetime(combined, errors="coerce", format="mixed")
            if parsed.isna().sum() > len(cleaned) * 0.5:
                parsed = pd.to_datetime(raw_date_str, errors="coerce", format="mixed")
        else:
            parsed = pd.to_datetime(raw_date_str, errors="coerce", format="mixed")

        invalid_dates_count = int(parsed.isna().sum())
        cleaned["date"] = parsed
        cleaned = cleaned.dropna(subset=["date"]).copy()
        if cleaned.empty:
            raise ValueError("All rows had invalid or unparseable dates. Please check the Date column mapping.")
    else:
        # No date column available
        invalid_dates_count = 0

    # Derive temperature if only temp_max and temp_min exist
    if "temperature" not in cleaned.columns and "temp_max" in cleaned.columns and "temp_min" in cleaned.columns:
        cleaned["temperature"] = (cleaned["temp_max"] + cleaned["temp_min"]) / 2.0

    # Ensure physically reasonable clamps for obvious corrupt values
    if "humidity" in cleaned.columns:
        cleaned.loc[(cleaned["humidity"] < 0) | (cleaned["humidity"] > 100), "humidity"] = np.nan
    if "rainfall" in cleaned.columns:
        cleaned.loc[cleaned["rainfall"] < 0, "rainfall"] = np.nan
    if "wind_speed" in cleaned.columns:
        cleaned.loc[cleaned["wind_speed"] < 0, "wind_speed"] = np.nan
    if "cloud_cover" in cleaned.columns:
        cleaned.loc[(cleaned["cloud_cover"] < 0) | (cleaned["cloud_cover"] > 100), "cloud_cover"] = np.nan

    # Unit normalization
    cleaned, applied_units = _convert_units(cleaned, detected.get("unit_hints", {}))

    # Duplicate handling
    duplicate_records = 0
    if "date" in cleaned.columns:
        subset_cols = ["date", "location"] if "location" in cleaned.columns else ["date"]
        duplicate_records = int(cleaned.duplicated(subset=subset_cols).sum())
        cleaned = cleaned.drop_duplicates(subset=subset_cols, keep="first")
        cleaned = cleaned.sort_values("date").reset_index(drop=True)
    else:
        duplicate_records = int(cleaned.duplicated().sum())
        cleaned = cleaned.drop_duplicates(keep="first").reset_index(drop=True)

    # Quality metrics before/after imputation
    missing_values: Dict[str, int] = {}
    missing_percentages: Dict[str, float] = {}
    outliers_by_field: Dict[str, int] = {}
    total_rows = int(len(cleaned))

    for col in cleaned.columns:
        if col == "wind_direction_label":
            continue
        miss = int(cleaned[col].isna().sum())
        missing_values[col] = miss
        missing_percentages[col] = round((miss / total_rows) * 100.0, 2) if total_rows else 0.0
        if col in NUMERIC_FIELDS:
            outliers_by_field[col] = _count_outliers_iqr(cleaned[col])

    # Missing time intervals check
    missing_intervals = 0
    inferred_frequency = "unknown"
    date_range = {"start": None, "end": None}
    if "date" in cleaned.columns and len(cleaned) >= 2:
        # Check on single location or overall unique dates
        unique_dates = pd.Series(cleaned["date"].dt.normalize().unique()).sort_values()
        date_range = {
            "start": unique_dates.iloc[0].strftime("%Y-%m-%d"),
            "end": unique_dates.iloc[-1].strftime("%Y-%m-%d"),
        }
        diffs = unique_dates.diff().dropna().dt.days
        if not diffs.empty:
            median_gap = float(diffs.median())
            if median_gap <= 1.0:
                inferred_frequency = "daily"
                expected_days = int((unique_dates.iloc[-1] - unique_dates.iloc[0]).days) + 1
                missing_intervals = max(0, expected_days - int(len(unique_dates)))
            elif median_gap <= 8.0:
                inferred_frequency = "weekly"
                missing_intervals = int((diffs > 10).sum())
            elif median_gap <= 32.0:
                inferred_frequency = "monthly"
                missing_intervals = int((diffs > 35).sum())
            else:
                inferred_frequency = f"irregular (~{int(median_gap)}d)"

    # Locations list
    locations: List[str] = []
    if "location" in cleaned.columns:
        locations = sorted([str(x) for x in cleaned["location"].dropna().unique().tolist()])

    # Save cleaned dataset
    cleaned.to_csv(CLEANED_DATA_PATH, index=False)

    # Invalidate models trained on previous dataset
    if invalidate_models:
        clear_directory_files(MODELS_DIR, extensions=(".joblib", ".pkl"))

    available_numeric = [f for f in NUMERIC_FIELDS if f in cleaned.columns and cleaned[f].notna().sum() > 0]
    completeness = 100.0
    if available_numeric and total_rows > 0:
        non_null_cells = sum(int(cleaned[c].notna().sum()) for c in available_numeric)
        completeness = round((non_null_cells / (len(available_numeric) * total_rows)) * 100.0, 2)

    quality_report = {
        "raw_rows": raw_row_count,
        "cleaned_rows": total_rows,
        "removed_rows": max(0, raw_row_count - total_rows),
        "duplicate_records": duplicate_records,
        "invalid_dates": invalid_dates_count,
        "invalid_numerical_values": invalid_numeric_counts,
        "missing_values": missing_values,
        "missing_percentages": missing_percentages,
        "outliers": outliers_by_field,
        "missing_time_intervals": missing_intervals,
        "inferred_frequency": inferred_frequency,
        "completeness_score": completeness,
        "warnings": _build_quality_warnings(
            cleaned, total_rows, invalid_dates_count, duplicate_records,
            missing_intervals, detected.get("uncertain_fields", []),
        ),
    }

    metadata = {
        "has_dataset": True,
        "filename": original_filename,
        "uploaded_at": utc_now_iso(),
        "total_records": total_rows,
        "date_range": date_range,
        "locations": locations,
        "primary_location": locations[0] if locations else "Unspecified Location",
        "columns_raw": list(raw_df.columns),
        "columns_canonical": [c for c in cleaned.columns if c != "wind_direction_label"],
        "available_parameters": available_numeric + (["weather_condition"] if "weather_condition" in cleaned.columns else []),
        "column_mapping": detected,
        "units": applied_units,
        "quality_report": quality_report,
        "models_trained": False if invalidate_models else load_state().get("models_trained", False),
        "last_trained_at": None if invalidate_models else load_state().get("last_trained_at"),
        "active_location": locations[0] if locations else None,
        "field_labels": FIELD_LABELS,
        "canonical_fields": CANONICAL_FIELDS,
    }

    if invalidate_models:
        state = dict(metadata)
        state["model_results"] = None
        state["predictions"] = None
        state["chat_history"] = []
    else:
        state = load_state()
        state.update(metadata)
    save_state(state)

    return clean_for_json(metadata)


def _build_quality_warnings(
    df: pd.DataFrame,
    total_rows: int,
    invalid_dates: int,
    duplicates: int,
    missing_intervals: int,
    uncertain_fields: List[str],
) -> List[str]:
    warnings: List[str] = []
    if "date" not in df.columns:
        warnings.append("No date column detected. Time-series analysis and ML forecasting are disabled until a Date column is mapped.")
    if "temperature" not in df.columns:
        warnings.append("No temperature column detected. Temperature analytics and temperature prediction will be unavailable.")
    if "rainfall" not in df.columns:
        warnings.append("No rainfall/precipitation column detected. Rainfall analytics will be unavailable.")
    if invalid_dates > 0:
        warnings.append(f"{invalid_dates} row(s) had invalid or unparseable dates and were excluded.")
    if duplicates > 0:
        warnings.append(f"{duplicates} duplicate record(s) were detected and removed.")
    if missing_intervals > 0:
        warnings.append(f"Approximately {missing_intervals} missing time interval(s) detected in the historical sequence.")
    if total_rows < 30:
        warnings.append(f"Dataset contains only {total_rows} valid records. Machine learning models require at least 30 rows for reliable evaluation.")
    if uncertain_fields:
        labels = ", ".join(FIELD_LABELS.get(f, f) for f in uncertain_fields)
        warnings.append(f"Automatic mapping confidence was lower for: {labels}. Please review column mappings if needed.")
    return warnings


def load_active_dataframe(location: Optional[str] = None) -> pd.DataFrame:
    """Load the active cleaned dataset from disk, optionally filtered by location."""
    if not CLEANED_DATA_PATH.exists():
        raise FileNotFoundError("No active weather dataset has been uploaded yet.")
    df = pd.read_csv(CLEANED_DATA_PATH)
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        df = df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)
    if location and location != "__all__" and "location" in df.columns:
        filtered = df[df["location"].astype(str) == str(location)].copy()
        if not filtered.empty:
            df = filtered.reset_index(drop=True)
    return df


def get_dataset_preview(limit: int = 20) -> Dict[str, Any]:
    """Return the first N records of the active cleaned dataset."""
    df = load_active_dataframe()
    preview_df = df.head(limit).copy()
    if "date" in preview_df.columns:
        preview_df["date"] = preview_df["date"].dt.strftime("%Y-%m-%d %H:%M:%S").str.replace(" 00:00:00", "", regex=False)
    records = preview_df.where(pd.notna(preview_df), None).to_dict(orient="records")
    return clean_for_json({
        "columns": list(preview_df.columns),
        "rows": records,
        "total_records": int(len(df)),
        "shown_records": int(len(records)),
    })


def delete_active_dataset() -> None:
    """Remove the active dataset, raw copy, trained models, and reset state."""
    for p in (CLEANED_DATA_PATH, RAW_DATA_PATH):
        if p.exists():
            try:
                p.unlink()
            except OSError:
                pass
    clear_directory_files(MODELS_DIR, extensions=(".joblib", ".pkl"))
    save_state({
        "has_dataset": False,
        "models_trained": False,
        "model_results": None,
        "predictions": None,
        "chat_history": [],
    })
