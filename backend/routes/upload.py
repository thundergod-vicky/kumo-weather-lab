"""Dataset upload, inspection, manual column mapping, and deletion routes."""

import json
from flask import Blueprint, jsonify, request

from backend.services.csv_processor import (
    RAW_DATA_PATH,
    delete_active_dataset,
    get_dataset_preview,
    process_uploaded_csv,
)
from backend.utils.helpers import UPLOADS_DIR, clean_for_json, load_state, save_state
from backend.utils.validators import allowed_file, sanitize_filename, validate_csv_content

upload_bp = Blueprint("upload", __name__)


@upload_bp.route("/api/upload", methods=["POST"])
def upload_dataset():
    if "file" not in request.files:
        return jsonify({"error": "No file part provided in the request."}), 400

    file = request.files["file"]
    if not file or not file.filename:
        return jsonify({"error": "No CSV file selected."}), 400
    if not allowed_file(file.filename):
        return jsonify({"error": "Only .csv files are accepted."}), 400

    safe_name = sanitize_filename(file.filename)
    tmp_path = UPLOADS_DIR / f"tmp_{safe_name}"

    try:
        file.save(tmp_path)
        valid, err = validate_csv_content(tmp_path)
        if not valid:
            tmp_path.unlink(missing_ok=True)
            return jsonify({"error": err}), 400

        manual_mapping = None
        if request.form.get("manual_mapping"):
            try:
                manual_mapping = json.loads(request.form["manual_mapping"])
            except json.JSONDecodeError:
                manual_mapping = None

        metadata = process_uploaded_csv(
            tmp_path,
            original_filename=safe_name,
            manual_mapping=manual_mapping,
            invalidate_models=True,
        )

        # Automatically train ML models and generate initial forecast when dataset supports it
        auto_trained = False
        auto_predicted = False
        try:
            from backend.services.csv_processor import load_active_dataframe
            from backend.services.weather_prediction_engine import generate_predictions, train_all_models

            df = load_active_dataframe()
            mr = train_all_models(df)
            auto_trained = True
            supported = mr.get("supported_horizons", [1])
            default_horizon = 7 if 7 in supported else max(supported)
            generate_predictions(df, horizon_days=default_horizon)
            auto_predicted = True
            metadata["models_trained"] = True
            metadata["last_trained_at"] = mr.get("trained_at")
        except Exception:
            # Tiny/incomplete datasets still upload cleanly; ML stays disabled until sufficient data exists
            pass

        return jsonify({
            "message": "Dataset uploaded and processed successfully.",
            "dataset": metadata,
            "auto_trained": auto_trained,
            "auto_predicted": auto_predicted,
        }), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Failed to process CSV dataset: {exc}"}), 500
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


@upload_bp.route("/api/dataset/remap", methods=["POST"])
def remap_dataset_columns():
    if not RAW_DATA_PATH.exists():
        return jsonify({"error": "No uploaded dataset found to remap."}), 404
    body = request.get_json(silent=True) or {}
    manual_mapping = body.get("manual_mapping") or {}
    state = load_state()
    original_name = state.get("filename", "weather_dataset.csv")
    try:
        metadata = process_uploaded_csv(
            RAW_DATA_PATH,
            original_filename=original_name,
            manual_mapping=manual_mapping,
            invalidate_models=True,
        )
        return jsonify({"message": "Column mapping updated and dataset reprocessed.", "dataset": metadata}), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Failed to remap columns: {exc}"}), 500


@upload_bp.route("/api/dataset", methods=["GET"])
def get_dataset_info():
    state = load_state()
    if not state.get("has_dataset"):
        return jsonify({"has_dataset": False}), 200
    # Strip bulky nested objects from metadata check
    info = {k: v for k, v in state.items() if k not in ("model_results", "predictions", "chat_history", "chat_context")}
    return jsonify(clean_for_json(info)), 200


@upload_bp.route("/api/dataset/location", methods=["POST"])
def set_active_location():
    body = request.get_json(silent=True) or {}
    loc = body.get("location")
    state = load_state()
    if not state.get("has_dataset"):
        return jsonify({"error": "No active dataset."}), 404
    state["active_location"] = loc
    save_state(state)
    return jsonify({"active_location": loc}), 200


@upload_bp.route("/api/dataset/preview", methods=["GET"])
def preview_dataset():
    try:
        limit = min(50, max(1, int(request.args.get("limit", 20))))
        return jsonify(get_dataset_preview(limit=limit)), 200
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc)}), 404
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@upload_bp.route("/api/dataset", methods=["DELETE"])
def remove_dataset():
    delete_active_dataset()
    return jsonify({"message": "Active dataset and associated models have been deleted."}), 200


@upload_bp.route("/api/reset", methods=["POST"])
def reset_application():
    """Reset the entire application state: dataset, models, predictions, chat, and generated reports."""
    from backend.utils.helpers import REPORTS_DIR, clear_directory_files
    delete_active_dataset()
    clear_directory_files(REPORTS_DIR, extensions=(".pdf",))
    return jsonify({"message": "Application reset successfully. Ready for a new dataset."}), 200


@upload_bp.route("/api/dataset/template", methods=["GET"])
def download_template_csv():
    """Serve an acceptable historical weather CSV template for easy user formatting."""
    import csv
    import io
    from flask import Response

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Date", "Location", "Temperature", "Max Temperature", "Min Temperature",
        "Humidity", "Rainfall", "Wind Speed", "Wind Direction",
        "Atmospheric Pressure", "Cloud Cover", "Visibility", "UV Index", "Weather Condition",
    ])
    writer.writerows([
        ["2025-01-01", "Your City", 18.5, 23.0, 14.2, 62, 0.0, 11.4, "NE", 1015.2, 25, 10.0, 5.2, "Sunny"],
        ["2025-01-02", "Your City", 17.8, 21.5, 13.9, 71, 4.6, 14.8, "E", 1012.8, 70, 7.5, 3.1, "Rainy"],
        ["2025-01-03", "Your City", 19.2, 24.1, 15.0, 58, 0.0, 9.6, "NW", 1016.0, 40, 11.2, 5.8, "Cloudy"],
    ])
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=kumo_weather_template.csv"},
    )
