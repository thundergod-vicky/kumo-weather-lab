"""Weather prediction generation and retrieval routes."""

from flask import Blueprint, jsonify, request

from backend.services.csv_processor import load_active_dataframe
from backend.services.weather_prediction_engine import generate_predictions
from backend.utils.helpers import clean_for_json, load_state
from backend.utils.validators import validate_horizon

predictions_bp = Blueprint("predictions", __name__)


@predictions_bp.route("/api/predictions/generate", methods=["POST"])
def create_predictions():
    body = request.get_json(silent=True) or {}
    ok, horizon_days, err = validate_horizon(body.get("horizon_days", 7))
    if not ok:
        return jsonify({"error": err}), 400
    location = body.get("location")
    try:
        df = load_active_dataframe(location=location)
        preds = generate_predictions(df, horizon_days=horizon_days)
        return jsonify(preds), 200
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Prediction generation failed: {exc}"}), 500


@predictions_bp.route("/api/predictions", methods=["GET"])
def get_predictions():
    state = load_state()
    preds = state.get("predictions")
    if not preds:
        return jsonify({"has_predictions": False, "models_trained": bool(state.get("models_trained"))}), 200
    return jsonify(clean_for_json({"has_predictions": True, "models_trained": True, **preds})), 200
