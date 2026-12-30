"""Historical weather analytics API routes."""

from flask import Blueprint, jsonify, request

from backend.services.csv_processor import load_active_dataframe
from backend.services.weather_analytics import (
    compute_humidity_analysis,
    compute_overview,
    compute_rainfall_analysis,
    compute_seasonal_analysis,
    compute_temperature_analysis,
    compute_wind_analysis,
)

analytics_bp = Blueprint("analytics", __name__)


def _get_df():
    location = request.args.get("location")
    return load_active_dataframe(location=location)


@analytics_bp.route("/api/analytics/overview", methods=["GET"])
def overview():
    try:
        return jsonify(compute_overview(_get_df())), 200
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc)}), 404
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@analytics_bp.route("/api/analytics/temperature", methods=["GET"])
def temperature():
    try:
        return jsonify(compute_temperature_analysis(_get_df())), 200
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc)}), 404
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@analytics_bp.route("/api/analytics/rainfall", methods=["GET"])
def rainfall():
    try:
        return jsonify(compute_rainfall_analysis(_get_df())), 200
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc)}), 404
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@analytics_bp.route("/api/analytics/humidity", methods=["GET"])
def humidity():
    try:
        return jsonify(compute_humidity_analysis(_get_df())), 200
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc)}), 404
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@analytics_bp.route("/api/analytics/wind", methods=["GET"])
def wind():
    try:
        return jsonify(compute_wind_analysis(_get_df())), 200
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc)}), 404
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@analytics_bp.route("/api/analytics/seasonal", methods=["GET"])
def seasonal():
    try:
        return jsonify(compute_seasonal_analysis(_get_df())), 200
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc)}), 404
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500
