"""Leakage-free time-series feature engineering for historical weather data."""

from typing import Dict, List, Tuple
import numpy as np
import pandas as pd


def get_season_code(month: int) -> int:
    """Numeric season encoding: 0=Winter, 1=Spring, 2=Summer, 3=Autumn."""
    if month in (12, 1, 2):
        return 0
    if month in (3, 4, 5):
        return 1
    if month in (6, 7, 8):
        return 2
    return 3


def aggregate_daily(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate sub-daily rows into clean daily series for time-series modeling."""
    work = df.copy()
    work["date_day"] = pd.to_datetime(work["date"]).dt.normalize()
    agg_rules: Dict[str, str] = {}
    for col in ("temperature", "temp_max", "temp_min", "humidity", "pressure", "wind_speed", "cloud_cover", "visibility", "uv_index"):
        if col in work.columns:
            agg_rules[col] = "max" if col == "temp_max" else ("min" if col == "temp_min" else "mean")
    if "rainfall" in work.columns:
        agg_rules["rainfall"] = "sum"
    if "weather_condition" in work.columns:
        agg_rules["weather_condition"] = lambda s: s.dropna().mode().iloc[0] if not s.dropna().empty else np.nan

    daily = work.groupby("date_day", as_index=False).agg(agg_rules).sort_values("date_day")
    daily = daily.rename(columns={"date_day": "date"}).reset_index(drop=True)
    return daily


def add_calendar_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add cyclical and discrete calendar features from the date column."""
    out = df.copy()
    dt = pd.to_datetime(out["date"])
    out["day"] = dt.dt.day
    out["month"] = dt.dt.month
    out["year"] = dt.dt.year
    out["day_of_week"] = dt.dt.dayofweek
    out["day_of_year"] = dt.dt.dayofyear
    out["season_code"] = out["month"].apply(get_season_code)

    # Cyclical encoding captures seasonality smoothly for linear & tree models
    out["doy_sin"] = np.sin(2 * np.pi * out["day_of_year"] / 365.25)
    out["doy_cos"] = np.cos(2 * np.pi * out["day_of_year"] / 365.25)
    out["month_sin"] = np.sin(2 * np.pi * out["month"] / 12.0)
    out["month_cos"] = np.cos(2 * np.pi * out["month"] / 12.0)
    return out


CALENDAR_FEATURES = [
    "day", "month", "year", "day_of_week", "day_of_year",
    "season_code", "doy_sin", "doy_cos", "month_sin", "month_cos",
]


def build_supervised_features(
    daily_df: pd.DataFrame,
    target_col: str,
    lags: Tuple[int, ...] = (1, 2, 3, 7, 14),
    rolling_windows: Tuple[int, ...] = (3, 7, 14),
) -> Tuple[pd.DataFrame, List[str]]:
    """
    Create strictly causal (no-leakage) lagged & rolling features for a target variable.

    Every lagged and rolling feature uses strictly past observations (.shift(k) with k >= 1).
    """
    df = add_calendar_features(daily_df)
    if target_col not in df.columns:
        raise ValueError(f"Target column '{target_col}' is not present in dataset.")

    # Interpolate minor gaps strictly forward-in-time (never bfill from future!)
    target_series = pd.to_numeric(df[target_col], errors="coerce").ffill()
    df[target_col] = target_series

    feature_cols: List[str] = list(CALENDAR_FEATURES)
    n = len(df)

    # Adaptive lag set when dataset is shorter
    active_lags = [lag for lag in lags if lag < max(2, n // 4)]
    if not active_lags:
        active_lags = [1]

    for lag in active_lags:
        col_name = f"{target_col}_lag_{lag}"
        df[col_name] = df[target_col].shift(lag)
        feature_cols.append(col_name)

    shifted_1 = df[target_col].shift(1)
    active_windows = [w for w in rolling_windows if w < max(3, n // 4)]
    for w in active_windows:
        mean_col = f"{target_col}_roll_mean_{w}"
        std_col = f"{target_col}_roll_std_{w}"
        df[mean_col] = shifted_1.rolling(window=w, min_periods=1).mean()
        df[std_col] = shifted_1.rolling(window=w, min_periods=1).std().fillna(0.0)
        feature_cols.extend([mean_col, std_col])

    # Cross-variable lagged signals (strictly shift(1) to prevent future leakage)
    for aux_col in ("temperature", "humidity", "pressure", "rainfall", "wind_speed"):
        if aux_col == target_col or aux_col not in df.columns:
            continue
        aux_series = pd.to_numeric(df[aux_col], errors="coerce").ffill()
        if aux_series.notna().sum() < max(10, int(n * 0.4)):
            continue
        lag_name = f"{aux_col}_lag_1"
        df[lag_name] = aux_series.shift(1)
        feature_cols.append(lag_name)

    # Drop rows with NaN in target or required lagged features
    valid_df = df.dropna(subset=[target_col] + feature_cols).reset_index(drop=True)
    return valid_df, feature_cols


def build_classification_features(
    daily_df: pd.DataFrame,
    target_col: str = "weather_condition",
) -> Tuple[pd.DataFrame, List[str]]:
    """Build strictly causal features for weather condition classification."""
    df = add_calendar_features(daily_df)
    feature_cols: List[str] = list(CALENDAR_FEATURES)

    numeric_sources = [c for c in ("temperature", "temp_max", "temp_min", "humidity", "pressure", "wind_speed", "rainfall", "cloud_cover") if c in df.columns]
    for col in numeric_sources:
        s = pd.to_numeric(df[col], errors="coerce").ffill()
        lag_col = f"{col}_lag_1"
        roll_col = f"{col}_roll_mean_3"
        df[lag_col] = s.shift(1)
        df[roll_col] = s.shift(1).rolling(3, min_periods=1).mean()
        feature_cols.extend([lag_col, roll_col])

    valid = df.dropna(subset=[target_col] + feature_cols).copy()
    valid[target_col] = valid[target_col].astype(str).str.strip()
    valid = valid[valid[target_col] != ""].reset_index(drop=True)
    return valid, feature_cols
