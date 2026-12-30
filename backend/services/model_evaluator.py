"""Evaluation metrics and diagnostics for regression and classification models."""

from typing import Any, Dict, List
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
)


def evaluate_regression(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    dates: List[str],
) -> Dict[str, Any]:
    """Compute regression evaluation metrics and diagnostic distributions."""
    y_t = np.asarray(y_true, dtype=float)
    y_p = np.asarray(y_pred, dtype=float)
    mae = float(mean_absolute_error(y_t, y_p))
    mse = float(mean_squared_error(y_t, y_p))
    rmse = float(np.sqrt(mse))
    r2 = float(r2_score(y_t, y_p)) if len(y_t) >= 2 and np.std(y_t) > 0 else None

    residuals = y_t - y_p
    residual_std = float(np.std(residuals, ddof=1)) if len(residuals) > 1 else float(np.std(residuals))

    # Error distribution histogram
    bins = min(12, max(5, int(np.sqrt(len(residuals)))))
    counts, edges = np.histogram(residuals, bins=bins)
    error_dist = [
        {"bin": f"{edges[i]:.2f} to {edges[i+1]:.2f}", "count": int(counts[i])}
        for i in range(len(counts))
    ]

    # Sample actual vs predicted series (cap at 120 points for crisp UI chart)
    step = max(1, int(np.ceil(len(y_t) / 120)))
    actual_vs_predicted = [
        {
            "date": dates[i] if i < len(dates) else str(i),
            "actual": round(float(y_t[i]), 3),
            "predicted": round(float(y_p[i]), 3),
            "error": round(float(residuals[i]), 3),
        }
        for i in range(0, len(y_t), step)
    ]

    return {
        "mae": round(mae, 4),
        "mse": round(mse, 4),
        "rmse": round(rmse, 4),
        "r2": round(r2, 4) if r2 is not None else None,
        "residual_std": round(residual_std, 4),
        "error_distribution": error_dist,
        "actual_vs_predicted": actual_vs_predicted,
    }


def evaluate_classification(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    labels: List[str],
) -> Dict[str, Any]:
    """Compute classification metrics and confusion matrix."""
    acc = float(accuracy_score(y_true, y_pred))
    prec = float(precision_score(y_true, y_pred, average="weighted", zero_division=0))
    rec = float(recall_score(y_true, y_pred, average="weighted", zero_division=0))
    f1 = float(f1_score(y_true, y_pred, average="weighted", zero_division=0))
    cm = confusion_matrix(y_true, y_pred, labels=labels).tolist()

    return {
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1_score": round(f1, 4),
        "labels": [str(l) for l in labels],
        "confusion_matrix": cm,
    }
