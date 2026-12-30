"""Automatically generate data-backed weather insights from historical analytics."""

from typing import Any, Dict, List
import numpy as np
import pandas as pd


def generate_insights(df: pd.DataFrame) -> List[Dict[str, str]]:
    """Produce concise, factual insights strictly supported by the active dataset."""
    insights: List[Dict[str, str]] = []
    if df.empty:
        return insights

    has_date = "date" in df.columns
    work = df.copy()
    if has_date:
        work["month_num"] = work["date"].dt.month
        work["month_name"] = work["date"].dt.strftime("%B")
        work["year"] = work["date"].dt.year

    # Temperature insights
    if "temperature" in work.columns and work["temperature"].notna().sum() > 0:
        t = work["temperature"].dropna()
        if has_date:
            monthly_t = work.dropna(subset=["temperature"]).groupby(["month_num", "month_name"])["temperature"].mean()
            if not monthly_t.empty:
                hottest_m = monthly_t.idxmax()
                coldest_m = monthly_t.idxmin()
                insights.append({
                    "category": "Temperature",
                    "type": "highlight",
                    "title": "Hottest Month",
                    "text": f"{hottest_m[1]} had the highest average temperature at {monthly_t.max():.1f}°C.",
                })
                insights.append({
                    "category": "Temperature",
                    "type": "highlight",
                    "title": "Coldest Month",
                    "text": f"{coldest_m[1]} recorded the lowest average temperature at {monthly_t.min():.1f}°C.",
                })

            max_idx = work["temperature"].idxmax()
            min_idx = work["temperature"].idxmin()
            if pd.notna(max_idx):
                dt_max = work.loc[max_idx, "date"].strftime("%Y-%m-%d")
                insights.append({
                    "category": "Extremes",
                    "type": "extreme",
                    "title": "Highest Recorded Temperature",
                    "text": f"Peak temperature reached {work.loc[max_idx, 'temperature']:.1f}°C on {dt_max}.",
                })
            if pd.notna(min_idx):
                dt_min = work.loc[min_idx, "date"].strftime("%Y-%m-%d")
                insights.append({
                    "category": "Extremes",
                    "type": "extreme",
                    "title": "Lowest Recorded Temperature",
                    "text": f"Lowest temperature dropped to {work.loc[min_idx, 'temperature']:.1f}°C on {dt_min}.",
                })

        # Anomalies (> 2 std deviations from mean)
        std_t = float(t.std())
        mean_t = float(t.mean())
        if std_t > 0:
            anomalies = work[work["temperature"].sub(mean_t).abs() > 2.0 * std_t]
            if len(anomalies) > 0:
                insights.append({
                    "category": "Anomaly",
                    "type": "warning",
                    "title": "Unusual Temperature Patterns",
                    "text": f"Detected {len(anomalies)} observation(s) deviating more than 2 standard deviations from the {mean_t:.1f}°C mean.",
                })

        # Yearly trend check
        if has_date and work["year"].nunique() >= 2:
            yearly = work.dropna(subset=["temperature"]).groupby("year")["temperature"].mean().sort_index()
            delta = float(yearly.iloc[-1] - yearly.iloc[0])
            direction = "increased" if delta > 0 else "decreased"
            if abs(delta) >= 0.2:
                insights.append({
                    "category": "Trend",
                    "type": "info",
                    "title": "Multi-Year Temperature Shift",
                    "text": f"Average temperature {direction} by {abs(delta):.2f}°C from {int(yearly.index[0])} ({yearly.iloc[0]:.1f}°C) to {int(yearly.index[-1])} ({yearly.iloc[-1]:.1f}°C).",
                })

    # Rainfall insights
    if "rainfall" in work.columns and work["rainfall"].notna().sum() > 0:
        r = work["rainfall"].dropna()
        if has_date:
            monthly_r = work.dropna(subset=["rainfall"]).groupby(["month_num", "month_name"])["rainfall"].sum()
            if not monthly_r.empty and monthly_r.sum() > 0:
                wettest = monthly_r.idxmax()
                driest = monthly_r.idxmin()
                insights.append({
                    "category": "Rainfall",
                    "type": "highlight",
                    "title": "Wettest Month",
                    "text": f"{wettest[1]} accumulated the highest total rainfall at {monthly_r.max():.1f} mm.",
                })
                insights.append({
                    "category": "Rainfall",
                    "type": "info",
                    "title": "Driest Month",
                    "text": f"{driest[1]} received the least total rainfall at {monthly_r.min():.1f} mm.",
                })

        rainy_days = int((r > 0.1).sum())
        pct_rainy = (rainy_days / len(r)) * 100.0
        insights.append({
            "category": "Rainfall",
            "type": "info",
            "title": "Precipitation Frequency",
            "text": f"{rainy_days} of {len(r)} valid observations ({pct_rainy:.1f}%) recorded measurable rainfall (>0.1 mm).",
        })

        heavy_threshold = max(20.0, float(r.quantile(0.95)))
        heavy_days = int((r >= heavy_threshold).sum())
        if heavy_days > 0 and r.max() >= 10.0:
            insights.append({
                "category": "Rainfall",
                "type": "warning",
                "title": "Heavy Rainfall Events",
                "text": f"{heavy_days} observation(s) exceeded {heavy_threshold:.1f} mm, peaking at {r.max():.1f} mm.",
            })

    # Humidity insights
    if "humidity" in work.columns and "temperature" in work.columns:
        pair = work[["humidity", "temperature"]].dropna()
        if len(pair) >= 10:
            corr = float(pair["humidity"].corr(pair["temperature"]))
            if not np.isnan(corr):
                relation = "negatively" if corr < 0 else "positively"
                strength = "strongly" if abs(corr) >= 0.6 else ("moderately" if abs(corr) >= 0.3 else "weakly")
                insights.append({
                    "category": "Humidity",
                    "type": "info",
                    "title": "Humidity–Temperature Correlation",
                    "text": f"Humidity and temperature are {strength} {relation} correlated (r = {corr:.2f}).",
                })

    # Wind insights
    if "wind_speed" in work.columns and work["wind_speed"].notna().sum() > 0:
        w = work["wind_speed"].dropna()
        insights.append({
            "category": "Wind",
            "type": "info",
            "title": "Wind Profile",
            "text": f"Average wind speed is {w.mean():.1f} km/h with peak gusts recorded at {w.max():.1f} km/h.",
        })

    return insights
