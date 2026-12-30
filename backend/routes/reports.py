"""PDF report generation, safe download, and CSV export routes."""

import csv
import io
from flask import Blueprint, Response, jsonify, send_file

from backend.services.csv_processor import load_active_dataframe
from backend.services.report_generator import generate_pdf_report
from backend.services.weather_analytics import compute_seasonal_analysis
from backend.utils.helpers import REPORTS_DIR, load_state
from backend.utils.validators import validate_safe_path

reports_bp = Blueprint("reports", __name__)


@reports_bp.route("/api/reports/generate", methods=["POST"])
def create_report():
    try:
        df = load_active_dataframe()
        meta = generate_pdf_report(df)
        return jsonify({
            "message": "PDF weather analysis report generated successfully.",
            "filename": meta["filename"],
            "download_url": f"/api/reports/download/{meta['filename']}",
            "generated_at": meta["generated_at"],
            "size_bytes": meta["size_bytes"],
        }), 200
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc)}), 404
    except Exception as exc:
        return jsonify({"error": f"Report generation failed: {exc}"}), 500


@reports_bp.route("/api/reports", methods=["GET"])
def list_reports():
    items = []
    if REPORTS_DIR.exists():
        for p in sorted(REPORTS_DIR.glob("*.pdf"), key=lambda x: x.stat().st_mtime, reverse=True):
            items.append({
                "filename": p.name,
                "size_bytes": p.stat().st_size,
                "download_url": f"/api/reports/download/{p.name}",
            })
    return jsonify({"reports": items}), 200


@reports_bp.route("/api/reports/download/<filename>", methods=["GET"])
def download_report(filename: str):
    if not filename.lower().endswith(".pdf"):
        return jsonify({"error": "Invalid report file type."}), 400
    try:
        safe_path = validate_safe_path(REPORTS_DIR, filename)
    except ValueError:
        return jsonify({"error": "Invalid report path."}), 400
    if not safe_path.exists():
        return jsonify({"error": "Report not found."}), 404
    return send_file(safe_path, as_attachment=True, download_name=safe_path.name, mimetype="application/pdf")


@reports_bp.route("/api/reports/export/summary-csv", methods=["GET"])
def export_summary_csv():
    try:
        df = load_active_dataframe()
        seasonal = compute_seasonal_analysis(df)
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc)}), 404

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Season", "Records", "Avg Temp (C)", "Max Temp (C)", "Min Temp (C)", "Total Rainfall (mm)", "Avg Humidity (%)", "Avg Wind Speed (km/h)"])
    for s in seasonal.get("seasons", []):
        writer.writerow([
            s.get("season"), s.get("records"), s.get("avg_temperature"),
            s.get("max_temperature"), s.get("min_temperature"), s.get("total_rainfall"),
            s.get("avg_humidity"), s.get("avg_wind_speed"),
        ])
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=weather_seasonal_summary.csv"},
    )


@reports_bp.route("/api/reports/export/predictions-csv", methods=["GET"])
def export_predictions_csv():
    state = load_state()
    preds = state.get("predictions")
    if not preds or not preds.get("targets"):
        return jsonify({"error": "No predictions available to export."}), 404

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Target", "Model", "Date", "Predicted", "Lower Bound (~80%)", "Upper Bound (~80%)", "Historical Monthly Avg", "Unit"])
    for _, info in preds["targets"].items():
        for fc in info.get("forecasts", []):
            writer.writerow([
                info.get("label"), info.get("model_name"), fc.get("date"),
                fc.get("predicted"), fc.get("lower_bound"), fc.get("upper_bound"),
                fc.get("historical_monthly_avg"), info.get("unit"),
            ])
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=weather_predictions.csv"},
    )
