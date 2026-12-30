"""
Machine learning training, chronological evaluation, model selection,
persistence, and recursive multi-step weather prediction engine.
"""

from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeRegressor

from backend.services.feature_engineering import (
    aggregate_daily,
    build_classification_features,
    build_supervised_features,
    get_season_code,
)
from backend.services.model_evaluator import evaluate_classification, evaluate_regression
from backend.utils.helpers import (
    MODELS_DIR,
    clean_for_json,
    clear_directory_files,
    load_state,
    save_state,
    utc_now_iso,
)

REGRESSION_TARGETS = [
    ("temperature", "Average Temperature", "°C"),
    ("temp_max", "Maximum Temperature", "°C"),
    ("temp_min", "Minimum Temperature", "°C"),
    ("rainfall", "Rainfall", "mm"),
    ("humidity", "Humidity", "%"),
    ("wind_speed", "Wind Speed", "km/h"),
]

MIN_REGRESSION_ROWS = 30
MIN_CLASSIFICATION_ROWS = 40


def _regression_candidates() -> Dict[str, Any]:
    return {
        "Random Forest Regressor": RandomForestRegressor(
            n_estimators=120,
            max_depth=12,
            min_samples_leaf=2,
            random_state=42,
            n_jobs=-1,
        ),
        "Gradient Boosting Regressor": GradientBoostingRegressor(
            n_estimators=100,
            learning_rate=0.07,
            max_depth=4,
            random_state=42,
        ),
        "Linear Regression": Pipeline([
            ("scaler", StandardScaler()),
            ("model", LinearRegression()),
        ]),
        "Decision Tree Regressor": DecisionTreeRegressor(
            max_depth=8,
            min_samples_leaf=3,
            random_state=42,
        ),
    }


def _extract_feature_importance(model: Any, feature_names: List[str]) -> List[Dict[str, Any]]:
    """Extract normalized feature importance for tree-based models or coefficient magnitude for linear."""
    importances = None
    if hasattr(model, "feature_importances_"):
        importances = np.asarray(model.feature_importances_, dtype=float)
    elif isinstance(model, Pipeline) and hasattr(model.named_steps.get("model"), "coef_"):
        coefs = np.abs(np.asarray(model.named_steps["model"].coef_, dtype=float))
        total = coefs.sum()
        importances = coefs / total if total > 0 else coefs

    if importances is None or len(importances) != len(feature_names):
        return []

    pairs = [
        {"feature": name, "importance": round(float(val), 4)}
        for name, val in zip(feature_names, importances)
    ]
    pairs.sort(key=lambda x: x["importance"], reverse=True)
    return pairs[:12]


def _supported_horizons(n_rows: int) -> List[int]:
    """Return forecast horizons reasonably supported by available historical records."""
    horizons = [1]
    if n_rows >= 45:
        horizons.append(7)
    if n_rows >= 90:
        horizons.append(15)
    if n_rows >= 180:
        horizons.append(30)
    return horizons


def train_all_models(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Train, compare, evaluate, and persist ML models strictly using chronological splits.
    """
    if "date" not in df.columns:
        raise ValueError("Cannot train time-series models without a valid Date column.")

    daily = aggregate_daily(df)
    n_daily = int(len(daily))
    if n_daily < MIN_REGRESSION_ROWS:
        raise ValueError(
            f"At least {MIN_REGRESSION_ROWS} distinct daily records are required to train models "
            f"(found {n_daily})."
        )

    clear_directory_files(MODELS_DIR, extensions=(".joblib", ".pkl"))

    trained_targets: Dict[str, Any] = {}
    comparison_table: List[Dict[str, Any]] = []

    for target, label, unit in REGRESSION_TARGETS:
        if target not in daily.columns or daily[target].notna().sum() < MIN_REGRESSION_ROWS:
            continue

        sup_df, feature_cols = build_supervised_features(daily, target)
        if len(sup_df) < 25:
            continue

        # STRICT CHRONOLOGICAL SPLIT (80% train, 20% unseen future test)
        split_idx = max(15, int(len(sup_df) * 0.8))
        if split_idx >= len(sup_df) - 3:
            split_idx = len(sup_df) - 4

        train_df = sup_df.iloc[:split_idx]
        test_df = sup_df.iloc[split_idx:]

        X_train = train_df[feature_cols].to_numpy(dtype=float)
        y_train = train_df[target].to_numpy(dtype=float)
        X_test = test_df[feature_cols].to_numpy(dtype=float)
        y_test = test_df[target].to_numpy(dtype=float)
        test_dates = test_df["date"].dt.strftime("%Y-%m-%d").tolist()

        candidates = _regression_candidates()
        model_scores: List[Dict[str, Any]] = []
        best_name = None
        best_rmse = float("inf")
        best_model = None
        best_metrics = None

        for model_name, estimator in candidates.items():
            estimator.fit(X_train, y_train)
            preds = estimator.predict(X_test)
            if target in ("rainfall", "wind_speed"):
                preds = np.clip(preds, 0.0, None)
            elif target == "humidity":
                preds = np.clip(preds, 0.0, 100.0)

            metrics = evaluate_regression(y_test, preds, test_dates)
            entry = {
                "model_name": model_name,
                "target": target,
                "target_label": label,
                "unit": unit,
                "training_records": int(len(train_df)),
                "testing_records": int(len(test_df)),
                "mae": metrics["mae"],
                "mse": metrics["mse"],
                "rmse": metrics["rmse"],
                "r2": metrics["r2"],
                "residual_std": metrics["residual_std"],
                "is_selected": False,
            }
            model_scores.append(entry)
            if metrics["rmse"] < best_rmse:
                best_rmse = metrics["rmse"]
                best_name = model_name
                best_model = estimator
                best_metrics = metrics

        if best_model is None or best_name is None or best_metrics is None:
            continue

        for entry in model_scores:
            if entry["model_name"] == best_name:
                entry["is_selected"] = True
            comparison_table.append(entry)

        # Persist best model trained on validation split & refit metadata
        feature_importance = _extract_feature_importance(best_model, feature_cols)
        artifact_path = MODELS_DIR / f"model_{target}.joblib"

        # Save historical baseline artifact (validation-evaluated model) for real predictions
        joblib.dump(
            {
                "model": best_model,
                "model_name": best_name,
                "target": target,
                "feature_cols": feature_cols,
                "residual_std": best_metrics["residual_std"],
                "unit": unit,
                "trained_at": utc_now_iso(),
            },
            artifact_path,
        )

        trained_targets[target] = {
            "target": target,
            "label": label,
            "unit": unit,
            "selected_model": best_name,
            "training_records": int(len(train_df)),
            "testing_records": int(len(test_df)),
            "metrics": {
                "mae": best_metrics["mae"],
                "mse": best_metrics["mse"],
                "rmse": best_metrics["rmse"],
                "r2": best_metrics["r2"],
                "residual_std": best_metrics["residual_std"],
            },
            "actual_vs_predicted": best_metrics["actual_vs_predicted"],
            "error_distribution": best_metrics["error_distribution"],
            "feature_importance": feature_importance,
            "candidates": model_scores,
            "status": "trained",
        }

    # Optional Weather Condition Classification
    classification_result = None
    if "weather_condition" in daily.columns:
        clf_df, clf_features = build_classification_features(daily, "weather_condition")
        class_counts = clf_df["weather_condition"].value_counts() if not clf_df.empty else pd.Series(dtype=int)
        valid_classes = class_counts[class_counts >= 3].index.tolist()
        if len(clf_df) >= MIN_CLASSIFICATION_ROWS and len(valid_classes) >= 2:
            clf_df = clf_df[clf_df["weather_condition"].isin(valid_classes)].reset_index(drop=True)
            split_idx = max(20, int(len(clf_df) * 0.8))
            train_c = clf_df.iloc[:split_idx]
            test_c = clf_df.iloc[split_idx:]
            if len(test_c) >= 5 and train_c["weather_condition"].nunique() >= 2:
                clf = RandomForestClassifier(
                    n_estimators=120,
                    max_depth=12,
                    random_state=42,
                    class_weight="balanced",
                    n_jobs=-1,
                )
                X_tr = train_c[clf_features].to_numpy(dtype=float)
                y_tr = train_c["weather_condition"].to_numpy()
                X_te = test_c[clf_features].to_numpy(dtype=float)
                y_te = test_c["weather_condition"].to_numpy()
                clf.fit(X_tr, y_tr)
                y_pr = clf.predict(X_te)
                labels = sorted(list(set(y_tr.tolist()) | set(y_te.tolist())))
                metrics_c = evaluate_classification(y_te, y_pr, labels)

                joblib.dump(
                    {
                        "model": clf,
                        "model_name": "Random Forest Classifier",
                        "target": "weather_condition",
                        "feature_cols": clf_features,
                        "labels": labels,
                        "trained_at": utc_now_iso(),
                    },
                    MODELS_DIR / "model_weather_condition.joblib",
                )

                classification_result = {
                    "target": "weather_condition",
                    "label": "Weather Condition",
                    "selected_model": "Random Forest Classifier",
                    "training_records": int(len(train_c)),
                    "testing_records": int(len(test_c)),
                    "metrics": metrics_c,
                    "feature_importance": _extract_feature_importance(clf, clf_features),
                    "status": "trained",
                }

    if not trained_targets:
        raise ValueError("No weather target had sufficient numeric records to train a machine learning model.")

    trained_at = utc_now_iso()
    horizons = _supported_horizons(n_daily)

    summary = {
        "trained_at": trained_at,
        "daily_records": n_daily,
        "supported_horizons": horizons,
        "targets": trained_targets,
        "classification": classification_result,
        "comparison_table": comparison_table,
    }

    state = load_state()
    state["models_trained"] = True
    state["last_trained_at"] = trained_at
    state["model_results"] = clean_for_json(summary)
    state["predictions"] = None
    save_state(state)

    return clean_for_json(summary)


def _forecast_single_target(
    daily: pd.DataFrame,
    target: str,
    horizon_days: int,
    artifact: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Generate recursive multi-step forecasts strictly from historical values
    and previously predicted steps.
    """
    model = artifact["model"]
    feature_cols: List[str] = artifact["feature_cols"]
    residual_std = float(artifact.get("residual_std", 0.0))

    history = daily.copy().sort_values("date").reset_index(drop=True)
    last_date = pd.to_datetime(history["date"].iloc[-1])

    # Maintain rolling dictionaries of past numeric series for fast recursive updates
    series_buffers: Dict[str, List[float]] = {}
    for col in ("temperature", "temp_max", "temp_min", "humidity", "pressure", "wind_speed", "rainfall"):
        if col in history.columns:
            s = pd.to_numeric(history[col], errors="coerce").ffill().fillna(0.0)
            series_buffers[col] = s.tolist()

    target_buf = series_buffers[target]
    forecasts: List[Dict[str, Any]] = []

    for step in range(1, horizon_days + 1):
        future_date = last_date + timedelta(days=step)
        doy = future_date.timetuple().tm_yday
        month = future_date.month

        feat_map: Dict[str, float] = {
            "day": float(future_date.day),
            "month": float(month),
            "year": float(future_date.year),
            "day_of_week": float(future_date.weekday()),
            "day_of_year": float(doy),
            "season_code": float(get_season_code(month)),
            "doy_sin": float(np.sin(2 * np.pi * doy / 365.25)),
            "doy_cos": float(np.cos(2 * np.pi * doy / 365.25)),
            "month_sin": float(np.sin(2 * np.pi * month / 12.0)),
            "month_cos": float(np.cos(2 * np.pi * month / 12.0)),
        }

        for col_name in feature_cols:
            if col_name in feat_map:
                continue
            if "_lag_" in col_name:
                base, lag_str = col_name.rsplit("_lag_", 1)
                lag = int(lag_str)
                buf = series_buffers.get(base, target_buf)
                val = buf[-lag] if len(buf) >= lag else buf[0]
                feat_map[col_name] = float(val)
            elif "_roll_mean_" in col_name:
                base, w_str = col_name.rsplit("_roll_mean_", 1)
                w = int(w_str)
                buf = series_buffers.get(base, target_buf)
                window_vals = buf[-w:] if len(buf) >= w else buf
                feat_map[col_name] = float(np.mean(window_vals))
            elif "_roll_std_" in col_name:
                base, w_str = col_name.rsplit("_roll_std_", 1)
                w = int(w_str)
                buf = series_buffers.get(base, target_buf)
                window_vals = buf[-w:] if len(buf) >= w else buf
                feat_map[col_name] = float(np.std(window_vals, ddof=1)) if len(window_vals) > 1 else 0.0
            else:
                feat_map[col_name] = 0.0

        X_step = np.array([[feat_map[c] for c in feature_cols]], dtype=float)
        pred_val = float(model.predict(X_step)[0])

        # Physical domain bounds
        if target in ("rainfall", "wind_speed"):
            pred_val = max(0.0, pred_val)
        elif target == "humidity":
            pred_val = min(100.0, max(0.0, pred_val))

        # Uncertainty grows modestly with horizon: sigma * sqrt(1 + 0.12*(step-1))
        spread = residual_std * np.sqrt(1.0 + 0.12 * (step - 1))
        lower = pred_val - 1.28 * spread
        upper = pred_val + 1.28 * spread
        if target in ("rainfall", "wind_speed"):
            lower = max(0.0, lower)
        elif target == "humidity":
            lower = max(0.0, lower)
            upper = min(100.0, upper)

        target_buf.append(pred_val)

        # Historical average for the same calendar month (for comparison)
        hist_same_month = history[history["date"].dt.month == month][target].dropna()
        hist_avg = float(hist_same_month.mean()) if not hist_same_month.empty else float(np.mean(series_buffers[target][:-step]))

        forecasts.append({
            "date": future_date.strftime("%Y-%m-%d"),
            "predicted": round(pred_val, 2),
            "lower_bound": round(lower, 2),
            "upper_bound": round(upper, 2),
            "historical_monthly_avg": round(hist_avg, 2),
        })

    return {
        "target": target,
        "model_name": artifact.get("model_name"),
        "unit": artifact.get("unit", ""),
        "residual_std": round(residual_std, 3),
        "forecasts": forecasts,
    }


def generate_predictions(df: pd.DataFrame, horizon_days: int = 7) -> Dict[str, Any]:
    """Generate multi-step future weather estimates from persisted trained models."""
    state = load_state()
    if not state.get("models_trained"):
        raise ValueError("No trained models found. Please train models first on the active dataset.")

    daily = aggregate_daily(df)
    supported = _supported_horizons(len(daily))
    if horizon_days not in supported:
        raise ValueError(
            f"A {horizon_days}-day forecast is not supported for {len(daily)} daily records. "
            f"Supported horizons: {supported}."
        )

    predictions_by_target: Dict[str, Any] = {}
    historical_tail: Dict[str, List[Dict[str, Any]]] = {}

    tail_df = daily.tail(30).copy()
    tail_dates = tail_df["date"].dt.strftime("%Y-%m-%d").tolist()

    for target, label, unit in REGRESSION_TARGETS:
        artifact_path = MODELS_DIR / f"model_{target}.joblib"
        if not artifact_path.exists() or target not in daily.columns:
            continue
        artifact = joblib.load(artifact_path)
        res = _forecast_single_target(daily, target, horizon_days, artifact)
        res["label"] = label
        predictions_by_target[target] = res

        historical_tail[target] = [
            {"date": d, "value": round(float(v), 2) if pd.notna(v) else None}
            for d, v in zip(tail_dates, tail_df[target].tolist())
        ]

    if not predictions_by_target:
        raise ValueError("Trained model artifacts are missing. Please retrain models.")

    # Optional weather condition prediction for next-day using latest available row
    predicted_condition = None
    clf_path = MODELS_DIR / "model_weather_condition.joblib"
    if clf_path.exists():
        try:
            clf_art = joblib.load(clf_path)
            clf_model = clf_art["model"]
            clf_features = clf_art["feature_cols"]
            last_row = daily.iloc[-1]
            next_date = pd.to_datetime(last_row["date"]) + timedelta(days=1)
            doy = next_date.timetuple().tm_yday
            fmap = {
                "day": float(next_date.day), "month": float(next_date.month),
                "year": float(next_date.year), "day_of_week": float(next_date.weekday()),
                "day_of_year": float(doy), "season_code": float(get_season_code(next_date.month)),
                "doy_sin": float(np.sin(2 * np.pi * doy / 365.25)),
                "doy_cos": float(np.cos(2 * np.pi * doy / 365.25)),
                "month_sin": float(np.sin(2 * np.pi * next_date.month / 12.0)),
                "month_cos": float(np.cos(2 * np.pi * next_date.month / 12.0)),
            }
            for col in clf_features:
                if col in fmap:
                    continue
                if "_lag_1" in col:
                    base = col.replace("_lag_1", "")
                    s = pd.to_numeric(daily[base], errors="coerce").ffill().dropna()
                    fmap[col] = float(s.iloc[-1]) if not s.empty else 0.0
                elif "_roll_mean_3" in col:
                    base = col.replace("_roll_mean_3", "")
                    s = pd.to_numeric(daily[base], errors="coerce").ffill().dropna()
                    fmap[col] = float(s.tail(3).mean()) if not s.empty else 0.0
                else:
                    fmap[col] = 0.0
            X_c = np.array([[fmap[c] for c in clf_features]], dtype=float)
            pred_label = str(clf_model.predict(X_c)[0])
            predicted_condition = {"date": next_date.strftime("%Y-%m-%d"), "condition": pred_label}
        except Exception:
            predicted_condition = None

    output = {
        "generated_at": utc_now_iso(),
        "horizon_days": horizon_days,
        "supported_horizons": supported,
        "disclaimer": (
            "These outputs are historical-data-based machine learning estimates derived from your uploaded dataset, "
            "not official live meteorological forecasts. Uncertainty intervals represent an approximate 80% band "
            "estimated from chronological validation residuals."
        ),
        "last_historical_date": tail_dates[-1] if tail_dates else None,
        "targets": predictions_by_target,
        "historical_tail": historical_tail,
        "predicted_condition": predicted_condition,
    }

    state["predictions"] = clean_for_json(output)
    save_state(state)
    return clean_for_json(output)
