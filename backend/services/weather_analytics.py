"""Historical weather analytics engine powered by Pandas and NumPy."""

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from backend.services.insight_generator import generate_insights
from backend.utils.helpers import clean_for_json, get_season

MONTH_ORDER = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
MONTH_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
SEASON_ORDER = ["Winter", "Spring", "Summer", "Autumn"]


def _downsample_series(df: pd.DataFrame, date_col: str, max_points: int = 365) -> pd.DataFrame:
    """Downsample very large daily time series for smooth Chart.js rendering without distorting shape."""
    if len(df) <= max_points:
        return df
    step = max(1, int(np.ceil(len(df) / max_points)))
    return df.iloc[::step].copy()


def _linear_trend_slope(values: np.ndarray) -> float:
    """Return OLS linear slope per step."""
    mask = np.isfinite(values)
    y = values[mask]
    if len(y) < 3:
        return 0.0
    x = np.arange(len(y), dtype=float)
    slope = float(np.polyfit(x, y, 1)[0])
    return slope


def _prepare_daily(df: pd.DataFrame) -> pd.DataFrame:
    work = df.copy()
    if "date" not in work.columns:
        return work
    work["month_num"] = work["date"].dt.month
    work["month_name"] = work["date"].dt.strftime("%B")
    work["year"] = work["date"].dt.year
    work["season"] = work["month_num"].apply(get_season)
    work["date_str"] = work["date"].dt.strftime("%Y-%m-%d")
    return work


def compute_overview(df: pd.DataFrame) -> Dict[str, Any]:
    work = _prepare_daily(df)
    has_date = "date" in work.columns

    kpis: Dict[str, Any] = {
        "avg_temperature": float(work["temperature"].mean()) if "temperature" in work.columns else None,
        "max_temperature": float(work["temp_max"].max()) if "temp_max" in work.columns else (
            float(work["temperature"].max()) if "temperature" in work.columns else None
        ),
        "min_temperature": float(work["temp_min"].min()) if "temp_min" in work.columns else (
            float(work["temperature"].min()) if "temperature" in work.columns else None
        ),
        "total_rainfall": float(work["rainfall"].sum()) if "rainfall" in work.columns else None,
        "avg_humidity": float(work["humidity"].mean()) if "humidity" in work.columns else None,
        "avg_wind_speed": float(work["wind_speed"].mean()) if "wind_speed" in work.columns else None,
        "avg_pressure": float(work["pressure"].mean()) if "pressure" in work.columns else None,
        "total_records": int(len(work)),
    }

    temp_series = []
    rain_series = []
    humidity_series = []
    wind_series = []
    monthly_temp = []
    monthly_rain = []
    seasonal_summary = []

    if has_date:
        daily_agg: Dict[str, str] = {}
        for col, fn in (
            ("temperature", "mean"), ("temp_max", "max"), ("temp_min", "min"),
            ("rainfall", "sum"), ("humidity", "mean"), ("wind_speed", "mean"),
        ):
            if col in work.columns:
                daily_agg[col] = fn
        if daily_agg:
            daily = work.groupby("date_str", as_index=False).agg(daily_agg).sort_values("date_str")
            sampled = _downsample_series(daily, "date_str", max_points=260)
            if "temperature" in sampled.columns:
                temp_series = [
                    {"date": r["date_str"], "value": r["temperature"]}
                    for _, r in sampled.iterrows()
                ]
            if "rainfall" in sampled.columns:
                rain_series = [
                    {"date": r["date_str"], "value": r["rainfall"]}
                    for _, r in sampled.iterrows()
                ]
            if "humidity" in sampled.columns:
                humidity_series = [
                    {"date": r["date_str"], "value": r["humidity"]}
                    for _, r in sampled.iterrows()
                ]
            if "wind_speed" in sampled.columns:
                wind_series = [
                    {"date": r["date_str"], "value": r["wind_speed"]}
                    for _, r in sampled.iterrows()
                ]

        for m in range(1, 13):
            sub = work[work["month_num"] == m]
            if sub.empty:
                continue
            if "temperature" in sub.columns:
                monthly_temp.append({
                    "month": MONTH_SHORT[m - 1],
                    "avg": sub["temperature"].mean(),
                    "max": sub["temp_max"].max() if "temp_max" in sub.columns else sub["temperature"].max(),
                    "min": sub["temp_min"].min() if "temp_min" in sub.columns else sub["temperature"].min(),
                })
            if "rainfall" in sub.columns:
                monthly_rain.append({
                    "month": MONTH_SHORT[m - 1],
                    "total": sub["rainfall"].sum(),
                    "avg": sub["rainfall"].mean(),
                })

        for season in SEASON_ORDER:
            sub = work[work["season"] == season]
            if sub.empty:
                continue
            seasonal_summary.append({
                "season": season,
                "records": int(len(sub)),
                "avg_temperature": sub["temperature"].mean() if "temperature" in sub.columns else None,
                "total_rainfall": sub["rainfall"].sum() if "rainfall" in sub.columns else None,
                "avg_humidity": sub["humidity"].mean() if "humidity" in sub.columns else None,
                "avg_wind_speed": sub["wind_speed"].mean() if "wind_speed" in sub.columns else None,
            })

    return clean_for_json({
        "kpis": kpis,
        "temperature_series": temp_series,
        "rainfall_series": rain_series,
        "humidity_series": humidity_series,
        "wind_series": wind_series,
        "monthly_temperature": monthly_temp,
        "monthly_rainfall": monthly_rain,
        "seasonal_summary": seasonal_summary,
        "insights": generate_insights(work),
        "available_columns": list(df.columns),
    })


def compute_temperature_analysis(df: pd.DataFrame) -> Dict[str, Any]:
    if "temperature" not in df.columns or df["temperature"].dropna().empty:
        return {"available": False, "message": "No temperature data available in the active dataset."}

    work = _prepare_daily(df)
    t = work["temperature"].dropna()
    mean_t = float(t.mean())
    std_t = float(t.std()) if len(t) > 1 else 0.0

    # Daily variation
    if "temp_max" in work.columns and "temp_min" in work.columns:
        daily_range = (work["temp_max"] - work["temp_min"]).dropna()
        avg_daily_range = float(daily_range.mean()) if not daily_range.empty else None
        max_daily_range = float(daily_range.max()) if not daily_range.empty else None
    else:
        avg_daily_range = float(work["temperature"].diff().abs().mean()) if len(work) > 1 else 0.0
        max_daily_range = float(work["temperature"].diff().abs().max()) if len(work) > 1 else 0.0

    summary = {
        "avg": mean_t,
        "max": float(work["temp_max"].max()) if "temp_max" in work.columns else float(t.max()),
        "min": float(work["temp_min"].min()) if "temp_min" in work.columns else float(t.min()),
        "median": float(t.median()),
        "std_dev": std_t,
        "avg_daily_variation": avg_daily_range,
        "max_daily_variation": max_daily_range,
        "trend_slope_per_obs": _linear_trend_slope(t.to_numpy(dtype=float)),
    }

    monthly = []
    yearly = []
    anomalies = []
    hottest_days = []
    coldest_days = []
    time_series = []

    if "date" in work.columns:
        for m in range(1, 13):
            sub = work[work["month_num"] == m].dropna(subset=["temperature"])
            if sub.empty:
                continue
            monthly.append({
                "month": MONTH_SHORT[m - 1],
                "month_full": MONTH_ORDER[m - 1],
                "avg": sub["temperature"].mean(),
                "min": sub["temp_min"].min() if "temp_min" in sub.columns else sub["temperature"].min(),
                "max": sub["temp_max"].max() if "temp_max" in sub.columns else sub["temperature"].max(),
                "anomaly": sub["temperature"].mean() - mean_t,
            })

        for y, grp in work.dropna(subset=["temperature"]).groupby("year"):
            yearly.append({
                "year": int(y),
                "avg": grp["temperature"].mean(),
                "min": grp["temperature"].min(),
                "max": grp["temperature"].max(),
            })

        # Anomalies (> 2 std)
        if std_t > 0:
            anom_df = work[work["temperature"].sub(mean_t).abs() > 2.0 * std_t].sort_values(
                by="temperature", key=lambda s: (s - mean_t).abs(), ascending=False
            ).head(12)
            for _, row in anom_df.iterrows():
                anomalies.append({
                    "date": row["date_str"],
                    "temperature": row["temperature"],
                    "deviation": row["temperature"] - mean_t,
                    "type": "Warm Anomaly" if row["temperature"] > mean_t else "Cold Anomaly",
                })

        valid_t = work.dropna(subset=["temperature"])
        for _, row in valid_t.nlargest(5, "temperature").iterrows():
            hottest_days.append({"date": row["date_str"], "temperature": row["temperature"]})
        for _, row in valid_t.nsmallest(5, "temperature").iterrows():
            coldest_days.append({"date": row["date_str"], "temperature": row["temperature"]})

        sampled = _downsample_series(valid_t, "date_str", max_points=300)
        for _, row in sampled.iterrows():
            time_series.append({
                "date": row["date_str"],
                "temperature": row["temperature"],
                "temp_max": row["temp_max"] if "temp_max" in sampled.columns else None,
                "temp_min": row["temp_min"] if "temp_min" in sampled.columns else None,
            })

    return clean_for_json({
        "available": True,
        "summary": summary,
        "monthly": monthly,
        "yearly": yearly,
        "anomalies": anomalies,
        "hottest_periods": hottest_days,
        "coldest_periods": coldest_days,
        "time_series": time_series,
    })


def compute_rainfall_analysis(df: pd.DataFrame) -> Dict[str, Any]:
    if "rainfall" not in df.columns or df["rainfall"].dropna().empty:
        return {"available": False, "message": "No rainfall/precipitation data available in the active dataset."}

    work = _prepare_daily(df)
    r = work["rainfall"].dropna()
    rainy_days = int((r > 0.1).sum())
    dry_days = int((r <= 0.1).sum())
    heavy_threshold = max(20.0, float(r.quantile(0.95))) if len(r) >= 10 else 20.0
    heavy_days = int((r >= heavy_threshold).sum())

    summary = {
        "total": float(r.sum()),
        "avg": float(r.mean()),
        "max": float(r.max()),
        "rainy_days": rainy_days,
        "dry_days": dry_days,
        "rainy_percentage": round((rainy_days / len(r)) * 100.0, 2) if len(r) else 0.0,
        "heavy_rainfall_threshold": heavy_threshold,
        "heavy_rainfall_days": heavy_days,
        "trend_slope_per_obs": _linear_trend_slope(r.to_numpy(dtype=float)),
    }

    monthly = []
    yearly = []
    heavy_events = []
    time_series = []

    if "date" in work.columns:
        for m in range(1, 13):
            sub = work[work["month_num"] == m].dropna(subset=["rainfall"])
            if sub.empty:
                continue
            monthly.append({
                "month": MONTH_SHORT[m - 1],
                "month_full": MONTH_ORDER[m - 1],
                "total": sub["rainfall"].sum(),
                "avg": sub["rainfall"].mean(),
                "rainy_days": int((sub["rainfall"] > 0.1).sum()),
            })

        for y, grp in work.dropna(subset=["rainfall"]).groupby("year"):
            yearly.append({
                "year": int(y),
                "total": grp["rainfall"].sum(),
                "avg": grp["rainfall"].mean(),
                "rainy_days": int((grp["rainfall"] > 0.1).sum()),
            })

        valid_r = work.dropna(subset=["rainfall"])
        for _, row in valid_r.nlargest(8, "rainfall").iterrows():
            if row["rainfall"] > 0:
                heavy_events.append({"date": row["date_str"], "rainfall": row["rainfall"]})

        sampled = _downsample_series(valid_r, "date_str", max_points=300)
        time_series = [
            {"date": row["date_str"], "rainfall": row["rainfall"]}
            for _, row in sampled.iterrows()
        ]

    return clean_for_json({
        "available": True,
        "summary": summary,
        "monthly": monthly,
        "yearly": yearly,
        "heavy_events": heavy_events,
        "time_series": time_series,
    })


def compute_humidity_analysis(df: pd.DataFrame) -> Dict[str, Any]:
    if "humidity" not in df.columns or df["humidity"].dropna().empty:
        return {"available": False, "message": "No humidity data available in the active dataset."}

    work = _prepare_daily(df)
    h = work["humidity"].dropna()
    summary = {
        "avg": float(h.mean()),
        "max": float(h.max()),
        "min": float(h.min()),
        "std_dev": float(h.std()) if len(h) > 1 else 0.0,
        "temp_correlation": None,
    }

    scatter = []
    if "temperature" in work.columns:
        pair = work[["humidity", "temperature"]].dropna()
        if len(pair) >= 5:
            summary["temp_correlation"] = float(pair["humidity"].corr(pair["temperature"]))
        sampled_pair = _downsample_series(pair, "humidity", max_points=200)
        scatter = [
            {"x": row["temperature"], "y": row["humidity"]}
            for _, row in sampled_pair.iterrows()
        ]

    monthly = []
    time_series = []
    if "date" in work.columns:
        for m in range(1, 13):
            sub = work[work["month_num"] == m].dropna(subset=["humidity"])
            if sub.empty:
                continue
            monthly.append({
                "month": MONTH_SHORT[m - 1],
                "avg": sub["humidity"].mean(),
                "min": sub["humidity"].min(),
                "max": sub["humidity"].max(),
            })
        sampled = _downsample_series(work.dropna(subset=["humidity"]), "date_str", max_points=260)
        time_series = [{"date": row["date_str"], "humidity": row["humidity"]} for _, row in sampled.iterrows()]

    # Atmospheric extras if available
    atmospheric = _compute_atmospheric_extras(work)

    return clean_for_json({
        "available": True,
        "summary": summary,
        "monthly": monthly,
        "time_series": time_series,
        "humidity_vs_temperature": scatter,
        "atmospheric": atmospheric,
    })


def compute_wind_analysis(df: pd.DataFrame) -> Dict[str, Any]:
    if "wind_speed" not in df.columns or df["wind_speed"].dropna().empty:
        return {"available": False, "message": "No wind speed data available in the active dataset."}

    work = _prepare_daily(df)
    w = work["wind_speed"].dropna()
    summary = {
        "avg": float(w.mean()),
        "max": float(w.max()),
        "min": float(w.min()),
        "std_dev": float(w.std()) if len(w) > 1 else 0.0,
    }

    # Distribution histogram buckets
    hist_counts, hist_edges = np.histogram(w.to_numpy(dtype=float), bins=min(8, max(4, int(len(w) ** 0.5))))
    distribution = [
        {"label": f"{hist_edges[i]:.1f}-{hist_edges[i+1]:.1f}", "count": int(hist_counts[i])}
        for i in range(len(hist_counts))
    ]

    # Wind direction breakdown if available
    directions = []
    if "wind_direction" in work.columns and work["wind_direction"].notna().sum() > 0:
        dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
        bins = [((val + 22.5) % 360) // 45 for val in work["wind_direction"].dropna()]
        counts = pd.Series(bins).value_counts().sort_index()
        for idx, dlabel in enumerate(dirs):
            directions.append({"direction": dlabel, "count": int(counts.get(idx, 0))})

    monthly = []
    time_series = []
    if "date" in work.columns:
        for m in range(1, 13):
            sub = work[work["month_num"] == m].dropna(subset=["wind_speed"])
            if sub.empty:
                continue
            monthly.append({
                "month": MONTH_SHORT[m - 1],
                "avg": sub["wind_speed"].mean(),
                "max": sub["wind_speed"].max(),
            })
        sampled = _downsample_series(work.dropna(subset=["wind_speed"]), "date_str", max_points=260)
        time_series = [{"date": row["date_str"], "wind_speed": row["wind_speed"]} for _, row in sampled.iterrows()]

    return clean_for_json({
        "available": True,
        "summary": summary,
        "distribution": distribution,
        "directions": directions,
        "monthly": monthly,
        "time_series": time_series,
        "atmospheric": _compute_atmospheric_extras(work),
    })


def _compute_atmospheric_extras(work: pd.DataFrame) -> Dict[str, Any]:
    extras: Dict[str, Any] = {}
    for col, label in (
        ("pressure", "Atmospheric Pressure"),
        ("cloud_cover", "Cloud Cover"),
        ("visibility", "Visibility"),
        ("uv_index", "UV Index"),
    ):
        if col in work.columns and work[col].notna().sum() > 0:
            s = work[col].dropna()
            extras[col] = {
                "label": label,
                "avg": float(s.mean()),
                "min": float(s.min()),
                "max": float(s.max()),
            }
    return extras


def compute_seasonal_analysis(df: pd.DataFrame) -> Dict[str, Any]:
    if "date" not in df.columns:
        return {"available": False, "message": "Seasonal analysis requires a Date column."}

    work = _prepare_daily(df)
    seasons = []
    for sname in SEASON_ORDER:
        sub = work[work["season"] == sname]
        if sub.empty:
            continue
        seasons.append({
            "season": sname,
            "records": int(len(sub)),
            "avg_temperature": sub["temperature"].mean() if "temperature" in sub.columns else None,
            "max_temperature": sub["temp_max"].max() if "temp_max" in sub.columns else (
                sub["temperature"].max() if "temperature" in sub.columns else None
            ),
            "min_temperature": sub["temp_min"].min() if "temp_min" in sub.columns else (
                sub["temperature"].min() if "temperature" in sub.columns else None
            ),
            "total_rainfall": sub["rainfall"].sum() if "rainfall" in sub.columns else None,
            "avg_rainfall": sub["rainfall"].mean() if "rainfall" in sub.columns else None,
            "avg_humidity": sub["humidity"].mean() if "humidity" in sub.columns else None,
            "avg_wind_speed": sub["wind_speed"].mean() if "wind_speed" in sub.columns else None,
            "avg_pressure": sub["pressure"].mean() if "pressure" in sub.columns else None,
        })

    yearly_comparison = []
    for y, grp in work.groupby("year"):
        yearly_comparison.append({
            "year": int(y),
            "records": int(len(grp)),
            "avg_temperature": grp["temperature"].mean() if "temperature" in grp.columns else None,
            "total_rainfall": grp["rainfall"].sum() if "rainfall" in grp.columns else None,
            "avg_humidity": grp["humidity"].mean() if "humidity" in grp.columns else None,
            "avg_wind_speed": grp["wind_speed"].mean() if "wind_speed" in grp.columns else None,
        })

    return clean_for_json({
        "available": True,
        "seasons": seasons,
        "yearly_comparison": yearly_comparison,
        "atmospheric": _compute_atmospheric_extras(work),
    })
