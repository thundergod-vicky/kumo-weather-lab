"""Machine learning training, listing, and performance routes."""

from flask import Blueprint, jsonify, request

from backend.services.csv_processor import load_active_dataframe
from backend.services.weather_prediction_engine import train_all_models
from backend.utils.helpers import clean_for_json, load_state

models_bp = Blueprint("models", __name__)


@models_bp.route("/api/models/train", methods=["POST"])
def train_models():
    body = request.get_json(silent=True) or {}
    location = body.get("location")
    try:
        df = load_active_dataframe(location=location)
        results = train_all_models(df)
        return jsonify({"message": "Machine learning models trained and evaluated successfully.", "results": results}), 200
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Model training failed: {exc}"}), 500


@models_bp.route("/api/models", methods=["GET"])
def list_models():
    state = load_state()
    if not state.get("models_trained") or not state.get("model_results"):
        return jsonify({"models_trained": False, "models": []}), 200
    mr = state["model_results"]
    models_summary = []
    for key, info in (mr.get("targets") or {}).items():
        models_summary.append({
            "target": key,
            "label": info["label"],
            "unit": info["unit"],
            "selected_model": info["selected_model"],
            "training_records": info["training_records"],
            "testing_records": info["testing_records"],
            "metrics": info["metrics"],
            "status": info["status"],
        })
    return jsonify(clean_for_json({
        "models_trained": True,
        "trained_at": mr.get("trained_at"),
        "daily_records": mr.get("daily_records"),
        "supported_horizons": mr.get("supported_horizons", [1]),
        "models": models_summary,
        "has_classification": mr.get("classification") is not None,
    })), 200


@models_bp.route("/api/models/performance", methods=["GET"])
def model_performance():
    state = load_state()
    if not state.get("models_trained") or not state.get("model_results"):
        return jsonify({"models_trained": False, "error": "No trained models available."}), 200
    return jsonify(clean_for_json({"models_trained": True, **state["model_results"]})), 200
