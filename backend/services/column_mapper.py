"""Intelligent weather column detection using names, synonyms, types, and sample values."""

import re
from typing import Dict, List, Optional, Tuple
import pandas as pd

# Canonical schema fields supported by the platform
CANONICAL_FIELDS = [
    "date",
    "time",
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
    "location",
    "weather_condition",
]

FIELD_LABELS = {
    "date": "Date / Timestamp",
    "time": "Time",
    "temperature": "Temperature (Avg)",
    "temp_max": "Maximum Temperature",
    "temp_min": "Minimum Temperature",
    "humidity": "Humidity / Relative Humidity",
    "pressure": "Atmospheric Pressure",
    "wind_speed": "Wind Speed",
    "wind_direction": "Wind Direction",
    "rainfall": "Rainfall / Precipitation",
    "cloud_cover": "Cloud Cover",
    "visibility": "Visibility",
    "uv_index": "UV Index",
    "location": "Location / City / Station",
    "weather_condition": "Weather Condition",
}

FIELD_SYNONYMS: Dict[str, List[str]] = {
    "date": [
        "date", "datetime", "date_time", "timestamp", "recorded_at", "obs_date",
        "observation_date", "formatted_date", "day", "period", "dt", "time_utc",
        "local_date", "utc_time",
    ],
    "time": [
        "time", "hour", "obs_time", "observation_time", "recorded_time", "clock",
    ],
    "temperature": [
        "temperature", "temp", "avg_temp", "average_temperature", "mean_temp",
        "tavg", "tmean", "temp_c", "temp_f", "air_temp", "dry_bulb", "temperature_c",
        "temperature_2m", "temperature_2m_mean", "meantemp", "avgtemp",
    ],
    "temp_max": [
        "temp_max", "max_temp", "maximum_temperature", "tmax", "high", "high_temp",
        "temperature_max", "max_temperature", "tempmax", "temperature_2m_max",
        "max_temp_c", "max_temp_f",
    ],
    "temp_min": [
        "temp_min", "min_temp", "minimum_temperature", "tmin", "low", "low_temp",
        "temperature_min", "min_temperature", "tempmin", "temperature_2m_min",
        "min_temp_c", "min_temp_f",
    ],
    "humidity": [
        "humidity", "relative_humidity", "rel_humidity", "rh", "hum", "humidity_pct",
        "relative_humidity_2m", "relative_humidity_2m_mean", "humidity_percent",
        "avg_humidity", "mean_humidity",
    ],
    "pressure": [
        "pressure", "atmospheric_pressure", "sea_level_pressure", "barometric_pressure",
        "slp", "pres", "surface_pressure", "air_pressure", "pressure_hpa", "pressure_mb",
        "mslp", "barometer",
    ],
    "wind_speed": [
        "wind_speed", "windspeed", "wind", "wspd", "wind_spd", "avg_wind", "wind_kmh",
        "wind_mph", "wind_ms", "wind_speed_10m", "wind_speed_kmh", "wind_speed_max",
        "wind_velocity",
    ],
    "wind_direction": [
        "wind_direction", "wind_dir", "winddir", "wdir", "wind_bearing",
        "wind_degree", "wind_deg", "wind_direction_10m", "direction",
    ],
    "rainfall": [
        "rainfall", "precipitation", "precip", "rain", "prcp", "rain_mm",
        "precipitation_sum", "total_rain", "daily_rain", "rain_in", "rainfall_mm",
        "precipitation_mm", "rainfall_amount",
    ],
    "cloud_cover": [
        "cloud_cover", "clouds", "cloud", "cloudiness", "cloud_pct", "cloudcover",
        "sky_cover", "total_cloud_cover",
    ],
    "visibility": [
        "visibility", "vis", "vis_km", "vis_mi", "visibility_km", "visibility_m",
    ],
    "uv_index": [
        "uv_index", "uv", "uvi", "uv_index_max", "solar_uv",
    ],
    "location": [
        "location", "city", "station", "place", "region", "site", "area", "town",
        "station_name", "location_name", "name",
    ],
    "weather_condition": [
        "weather_condition", "condition", "weather", "summary", "description",
        "weather_type", "sky_condition", "outlook", "events", "category", "phenomenon",
        "weather_state", "weather_summary", "conditions",
    ],
}

# Reasonable numeric value ranges for heuristic verification
NUMERIC_RANGES: Dict[str, Tuple[float, float]] = {
    "temperature": (-90, 145),
    "temp_max": (-90, 150),
    "temp_min": (-95, 140),
    "humidity": (0, 100),
    "pressure": (850, 1100),
    "wind_speed": (0, 300),
    "wind_direction": (0, 360),
    "rainfall": (0, 2000),
    "cloud_cover": (0, 100),
    "visibility": (0, 200),
    "uv_index": (0, 20),
}


def _normalize(col_name: str) -> str:
    """Normalize column name for fuzzy/synonym comparison."""
    s = str(col_name).strip().lower()
    s = re.sub(r"\([^)]*\)", "", s)  # remove unit hints in parens temporarily
    s = re.sub(r"[^a-z0-9]+", "_", s)
    return s.strip("_")


def _extract_unit_hint(col_name: str) -> str:
    """Extract subtle unit hints from column names like 'Temp (°F)' or 'Rain (in)'."""
    s = str(col_name).lower()
    if any(tok in s for tok in ("°f", "(f)", "_f", "fahrenheit")):
        return "F"
    if any(tok in s for tok in ("°c", "(c)", "_c", "celsius")):
        return "C"
    if any(tok in s for tok in ("mph", "mi/h")):
        return "mph"
    if any(tok in s for tok in ("m/s", "ms")):
        return "m/s"
    if any(tok in s for tok in ("km/h", "kmh", "kph")):
        return "km/h"
    if any(tok in s for tok in ("(in)", "_in", "inch", "inches")):
        return "in"
    if any(tok in s for tok in ("(mm)", "_mm")):
        return "mm"
    return ""


def _score_date_column(series: pd.Series) -> float:
    sample = series.dropna().head(50)
    if sample.empty:
        return 0.0
    if pd.api.types.is_numeric_dtype(sample):
        # Avoid mistaking pure numeric measurements for dates
        return 0.0
    parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
    valid_ratio = parsed.notna().mean()
    return float(valid_ratio)


def _score_numeric_range(series: pd.Series, field: str) -> float:
    if field not in NUMERIC_RANGES:
        return 0.5
    coerced = pd.to_numeric(series.dropna().head(100), errors="coerce").dropna()
    if coerced.empty:
        return 0.0
    lo, hi = NUMERIC_RANGES[field]
    in_range = ((coerced >= lo) & (coerced <= hi)).mean()
    return float(in_range)


def detect_columns(df: pd.DataFrame) -> Dict[str, object]:
    """
    Auto-detect canonical weather fields from a DataFrame.

    Returns:
        {
            "mapping": {canonical_field: source_column_name, ...},
            "confidence": {canonical_field: float 0..1, ...},
            "unmapped_columns": [...],
            "uncertain_fields": [...],
            "unit_hints": {canonical_field: unit_str, ...},
        }
    """
    columns = list(df.columns)
    norm_map = {col: _normalize(col) for col in columns}

    candidates: List[Tuple[float, str, str]] = []  # (score, field, col)

    for field in CANONICAL_FIELDS:
        synonyms = FIELD_SYNONYMS.get(field, [])
        for col in columns:
            norm = norm_map[col]
            score = 0.0

            # 1. Exact synonym match
            if norm in synonyms:
                score = 0.92 if synonyms[0] == norm else 0.85
            else:
                # 2. Substring / token match
                for syn in synonyms:
                    if syn == norm:
                        score = max(score, 0.9)
                    elif len(syn) >= 4 and (syn in norm or norm in syn):
                        score = max(score, 0.65)
                    elif any(tok == syn for tok in norm.split("_")):
                        score = max(score, 0.72)

            if score == 0.0:
                continue

            # 3. Data type / value validation boost or penalty
            series = df[col]
            if field == "date":
                date_ratio = _score_date_column(series)
                if date_ratio >= 0.7:
                    score = min(1.0, score + 0.08)
                elif date_ratio < 0.3:
                    score *= 0.25
            elif field == "time":
                if pd.api.types.is_numeric_dtype(series):
                    score *= 0.4
            elif field in ("location", "weather_condition"):
                if pd.api.types.is_numeric_dtype(series):
                    score *= 0.15
                else:
                    nunique = series.dropna().nunique()
                    if nunique >= 1:
                        score = min(1.0, score + 0.05)
            else:
                if field == "wind_direction" and series.dropna().dtype == object:
                    # Allow compass directions like N, NE, SSW
                    compass = {"n", "ne", "e", "se", "s", "sw", "w", "nw", "nne", "ene", "ese", "sse", "ssw", "wsw", "wnw", "nnw"}
                    sample_vals = {str(v).strip().lower() for v in series.dropna().head(30)}
                    if sample_vals and sample_vals.issubset(compass):
                        score = min(1.0, score + 0.08)
                else:
                    range_ratio = _score_numeric_range(series, field)
                    if range_ratio >= 0.8:
                        score = min(1.0, score + 0.06)
                    elif range_ratio < 0.3:
                        score *= 0.35

            if score >= 0.35:
                candidates.append((score, field, col))

    # Greedy assignment by highest score, ensuring 1-to-1 mapping
    candidates.sort(key=lambda x: x[0], reverse=True)
    assigned_fields = set()
    assigned_cols = set()
    mapping: Dict[str, str] = {}
    confidence: Dict[str, float] = {}
    unit_hints: Dict[str, str] = {}

    for score, field, col in candidates:
        if field in assigned_fields or col in assigned_cols:
            continue
        mapping[field] = col
        confidence[field] = round(score, 2)
        hint = _extract_unit_hint(col)
        if hint:
            unit_hints[field] = hint
        assigned_fields.add(field)
        assigned_cols.add(col)

    # Fallback: if no date column matched by name, check all non-numeric columns
    if "date" not in mapping:
        best_col = None
        best_ratio = 0.0
        for col in columns:
            if col in assigned_cols:
                continue
            ratio = _score_date_column(df[col])
            if ratio > best_ratio and ratio >= 0.85:
                best_ratio = ratio
                best_col = col
        if best_col:
            mapping["date"] = best_col
            confidence["date"] = round(0.75 * best_ratio, 2)
            assigned_cols.add(best_col)

    unmapped = [c for c in columns if c not in assigned_cols]
    uncertain = [f for f, conf in confidence.items() if conf < 0.78]

    return {
        "mapping": mapping,
        "confidence": confidence,
        "unmapped_columns": unmapped,
        "uncertain_fields": uncertain,
        "unit_hints": unit_hints,
        "available_fields": list(mapping.keys()),
        "field_labels": FIELD_LABELS,
    }


def apply_manual_mapping(
    detected: Dict[str, object],
    manual_overrides: Optional[Dict[str, Optional[str]]],
    available_columns: List[str],
) -> Dict[str, object]:
    """Merge user-supplied manual column mappings into the detected mapping."""
    if not manual_overrides:
        return detected

    mapping = dict(detected.get("mapping", {}))
    confidence = dict(detected.get("confidence", {}))
    unit_hints = dict(detected.get("unit_hints", {}))

    for field, col in manual_overrides.items():
        if field not in CANONICAL_FIELDS:
            continue
        if col is None or col == "" or col == "__none__":
            mapping.pop(field, None)
            confidence.pop(field, None)
            unit_hints.pop(field, None)
            continue
        if col in available_columns:
            # Remove previous owner of this column
            for existing_f, existing_c in list(mapping.items()):
                if existing_c == col and existing_f != field:
                    mapping.pop(existing_f, None)
                    confidence.pop(existing_f, None)
            mapping[field] = col
            confidence[field] = 1.0
            hint = _extract_unit_hint(col)
            if hint:
                unit_hints[field] = hint

    assigned_cols = set(mapping.values())
    unmapped = [c for c in available_columns if c not in assigned_cols]
    uncertain = [f for f, conf in confidence.items() if conf < 0.78]

    return {
        "mapping": mapping,
        "confidence": confidence,
        "unmapped_columns": unmapped,
        "uncertain_fields": uncertain,
        "unit_hints": unit_hints,
        "available_fields": list(mapping.keys()),
        "field_labels": FIELD_LABELS,
    }
