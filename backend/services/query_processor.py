"""Entity extraction and analytical query execution against active Pandas DataFrame & ML models."""

import re
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from backend.services.weather_analytics import (
    MONTH_ORDER,
    compute_humidity_analysis,
    compute_overview,
    compute_rainfall_analysis,
    compute_seasonal_analysis,
    compute_temperature_analysis,
    compute_wind_analysis,
)
from backend.services.weather_prediction_engine import generate_predictions
from backend.utils.helpers import load_state

MONTH_LOOKUP = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6,
    "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}


def extract_months(query: str) -> List[int]:
    tokens = re.findall(r"[a-z]+", query.lower())
    found: List[int] = []
    for tok in tokens:
        if tok in MONTH_LOOKUP and MONTH_LOOKUP[tok] not in found:
            found.append(MONTH_LOOKUP[tok])
    return found


def extract_years(query: str) -> List[int]:
    return [int(y) for y in re.findall(r"\b(19\d{2}|20\d{2})\b", query)]


def extract_horizon(query: str) -> int:
    q = query.lower()
    if "30" in q or "month" in q:
        return 30
    if "15" in q or "two week" in q:
        return 15
    if "7" in q or "week" in q:
        return 7
    if "tomorrow" in q or "next day" in q or "1 day" in q:
        return 1
    m = re.search(r"next\s+(\d+)\s+day", q)
    if m:
        val = int(m.group(1))
        for opt in (1, 7, 15, 30):
            if val <= opt:
                return opt
        return 30
    return 7


def execute_query(
    intent: str,
    query: str,
    df: pd.DataFrame,
    context: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Execute the appropriate Pandas calculation or ML prediction.
    Returns (result_payload, context_updates).
    """
    state = load_state()
    months = extract_months(query)
    years = extract_years(query)
    ctx_updates: Dict[str, Any] = {}
    q = query.lower()

    if intent == "dataset_summary":
        return {"metadata": {
            "filename": state.get("filename"),
            "records": len(df),
            "date_range": state.get("date_range"),
            "locations": state.get("locations", []),
            "parameters": state.get("available_parameters", []),
            "completeness": (state.get("quality_report") or {}).get("completeness_score"),
            "models_trained": state.get("models_trained", False),
        }}, ctx_updates

    if intent == "avg_temperature":
        if "temperature" not in df.columns:
            return {"missing_data": "temperature"}, ctx_updates
        subset = df
        scope = "overall dataset"
        if "last month" in q and "date" in df.columns:
            latest = df["date"].max()
            last_m = (latest.to_period("M") - 1)
            m_df = df[df["date"].dt.to_period("M") == last_m]
            if not m_df.empty:
                subset = m_df
                scope = last_m.strftime("%B %Y")
        elif months and "date" in df.columns:
            m_num = months[0]
            m_df = df[df["date"].dt.month == m_num]
            if not m_df.empty:
                subset = m_df
                scope = MONTH_ORDER[m_num - 1]
                ctx_updates["last_month"] = m_num
        elif years and "date" in df.columns:
            y_df = df[df["date"].dt.year == years[0]]
            if not y_df.empty:
                subset = y_df
                scope = str(years[0])
        ctx_updates.update({"last_metric": "temperature", "last_value": round(float(subset["temperature"].mean()), 2), "last_unit": "°C"})
        return {
            "scope": scope,
            "avg": float(subset["temperature"].mean()),
            "min": float(subset["temperature"].min()),
            "max": float(subset["temperature"].max()),
            "count": int(subset["temperature"].notna().sum()),
        }, ctx_updates

    if intent == "hottest_record":
        if "temperature" not in df.columns:
            return {"missing_data": "temperature"}, ctx_updates
        idx = df["temperature"].idxmax()
        row = df.loc[idx]
        date_str = row["date"].strftime("%Y-%m-%d") if "date" in df.columns else "unknown date"
        temp_val = float(row["temperature"])
        hottest_month = None
        if "date" in df.columns:
            mm = df.groupby(df["date"].dt.month)["temperature"].mean()
            if not mm.empty:
                hm_idx = int(mm.idxmax())
                hottest_month = {"name": MONTH_ORDER[hm_idx - 1], "avg": float(mm.max())}
                ctx_updates["last_month"] = hm_idx
        ctx_updates.update({"last_metric": "temperature", "last_value": round(temp_val, 2), "last_unit": "°C"})
        return {"date": date_str, "temperature": temp_val, "hottest_month": hottest_month}, ctx_updates

    if intent == "coldest_record":
        if "temperature" not in df.columns:
            return {"missing_data": "temperature"}, ctx_updates
        idx = df["temperature"].idxmin()
        row = df.loc[idx]
        date_str = row["date"].strftime("%Y-%m-%d") if "date" in df.columns else "unknown date"
        temp_val = float(row["temperature"])
        coldest_month = None
        if "date" in df.columns:
            mm = df.groupby(df["date"].dt.month)["temperature"].mean()
            if not mm.empty:
                cm_idx = int(mm.idxmin())
                coldest_month = {"name": MONTH_ORDER[cm_idx - 1], "avg": float(mm.min())}
                ctx_updates["last_month"] = cm_idx
        ctx_updates.update({"last_metric": "temperature", "last_value": round(temp_val, 2), "last_unit": "°C"})
        return {"date": date_str, "temperature": temp_val, "coldest_month": coldest_month}, ctx_updates

    if intent == "rainfall_summary":
        rain = compute_rainfall_analysis(df)
        if not rain.get("available"):
            return {"missing_data": "rainfall"}, ctx_updates
        wettest = None
        driest = None
        if rain["monthly"]:
            w_row = max(rain["monthly"], key=lambda x: x["total"])
            d_row = min(rain["monthly"], key=lambda x: x["total"])
            wettest = w_row
            driest = d_row
            m_idx = MONTH_ORDER.index(w_row["month_full"]) + 1
            ctx_updates.update({
                "last_metric": "rainfall",
                "last_month": m_idx,
                "last_month_name": w_row["month_full"],
                "last_value": round(float(w_row["total"]), 2),
                "last_unit": "mm",
            })
        return {"summary": rain["summary"], "wettest": wettest, "driest": driest}, ctx_updates

    if intent == "followup_amount":
        if context.get("last_value") is not None:
            return {
                "metric": context.get("last_metric"),
                "month_name": context.get("last_month_name"),
                "value": context.get("last_value"),
                "unit": context.get("last_unit", ""),
            }, ctx_updates
        return {"no_context": True}, ctx_updates

    if intent == "compare_months":
        if "date" not in df.columns:
            return {"missing_data": "date"}, ctx_updates
        m_a = months[0] if len(months) >= 1 else None
        m_b = months[1] if len(months) >= 2 else None
        if m_a and not m_b and context.get("last_month"):
            m_b = m_a
            m_a = int(context["last_month"])
        if not m_a or not m_b:
            return {"need_two_months": True}, ctx_updates
        metric = context.get("last_metric", "rainfall" if "rainfall" in df.columns else "temperature")
        if metric not in df.columns:
            metric = "temperature" if "temperature" in df.columns else "rainfall"
        s_a = df[df["date"].dt.month == m_a][metric].dropna()
        s_b = df[df["date"].dt.month == m_b][metric].dropna()
        agg_fn = "sum" if metric == "rainfall" else "mean"
        val_a = float(s_a.sum() if agg_fn == "sum" else s_a.mean()) if not s_a.empty else None
        val_b = float(s_b.sum() if agg_fn == "sum" else s_b.mean()) if not s_b.empty else None
        unit = "mm" if metric == "rainfall" else ("°C" if metric == "temperature" else "%")
        ctx_updates.update({"last_month": m_b, "last_month_name": MONTH_ORDER[m_b - 1], "last_metric": metric})
        return {
            "metric": metric,
            "agg_label": "Total" if agg_fn == "sum" else "Average",
            "unit": unit,
            "month_a": MONTH_ORDER[m_a - 1],
            "val_a": val_a,
            "month_b": MONTH_ORDER[m_b - 1],
            "val_b": val_b,
        }, ctx_updates

    if intent == "compare_years":
        if "date" not in df.columns or "temperature" not in df.columns:
            return {"missing_data": "date/temperature"}, ctx_updates
        available_years = sorted(df["date"].dt.year.unique().tolist())
        if len(available_years) < 2:
            return {"insufficient_years": available_years}, ctx_updates
        if len(years) >= 2 and years[0] in available_years and years[1] in available_years:
            y1, y2 = years[0], years[1]
        else:
            y1, y2 = available_years[-2], available_years[-1]
        a1 = float(df[df["date"].dt.year == y1]["temperature"].mean())
        a2 = float(df[df["date"].dt.year == y2]["temperature"].mean())
        return {"year_a": int(y1), "avg_a": a1, "year_b": int(y2), "avg_b": a2}, ctx_updates

    if intent == "temperature_trend":
        return compute_temperature_analysis(df), ctx_updates

    if intent == "humidity_wind":
        return {
            "humidity": compute_humidity_analysis(df),
            "wind": compute_wind_analysis(df),
        }, ctx_updates

    if intent == "seasonal_analysis":
        return compute_seasonal_analysis(df), ctx_updates

    if intent == "anomalies":
        temp = compute_temperature_analysis(df)
        rain = compute_rainfall_analysis(df)
        return {
            "temp_anomalies": temp.get("anomalies", []) if temp.get("available") else [],
            "heavy_rain": rain.get("heavy_events", []) if rain.get("available") else [],
        }, ctx_updates

    if intent == "predict_weather":
        if not state.get("models_trained"):
            return {"models_not_trained": True}, ctx_updates
        horizon = extract_horizon(query)
        supported = (state.get("model_results") or {}).get("supported_horizons", [1])
        if horizon not in supported:
            horizon = max(supported)
        preds = generate_predictions(df, horizon_days=horizon)
        return {"predictions": preds}, ctx_updates

    if intent == "model_performance":
        if not state.get("models_trained") or not state.get("model_results"):
            return {"models_not_trained": True}, ctx_updates
        return {"model_results": state["model_results"]}, ctx_updates

    if intent == "full_report":
        return {
            "overview": compute_overview(df),
            "model_results": state.get("model_results"),
            "filename": state.get("filename"),
            "date_range": state.get("date_range"),
        }, ctx_updates

    return {}, ctx_updates
