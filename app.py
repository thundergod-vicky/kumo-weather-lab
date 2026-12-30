"""Main Flask application entry point for AI-Based Weather Prediction."""

import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, send_from_directory

from backend.routes.analytics import analytics_bp
from backend.routes.chatbot import chatbot_bp
from backend.routes.models import models_bp
from backend.routes.predictions import predictions_bp
from backend.routes.reports import reports_bp
from backend.routes.upload import upload_bp
from backend.utils.validators import MAX_FILE_SIZE_BYTES

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"


def create_app() -> Flask:
    app = Flask(
        __name__,
        static_folder=str(FRONTEND_DIR),
        static_url_path="",
    )
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "local-weather-prediction-secret-key")
    app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE_BYTES

    # Register REST API Blueprints
    app.register_blueprint(upload_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(models_bp)
    app.register_blueprint(predictions_bp)
    app.register_blueprint(chatbot_bp)
    app.register_blueprint(reports_bp)

    @app.route("/api/health", methods=["GET"])
    def health():
        return jsonify({
            "status": "ok",
            "mode": "local",
            "external_apis": False,
        }), 200

    @app.route("/")
    def index():
        return send_from_directory(str(FRONTEND_DIR), "index.html")

    @app.errorhandler(413)
    def file_too_large(_err):
        return jsonify({"error": "Uploaded file exceeds maximum allowed size."}), 413

    @app.errorhandler(404)
    def not_found(err):
        if not str(err).startswith("404 Not Found: The requested URL"):
            return jsonify({"error": "Resource not found."}), 404
        return send_from_directory(str(FRONTEND_DIR), "index.html")

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5050"))
    host = os.getenv("HOST", "127.0.0.1")
    debug = os.getenv("FLASK_DEBUG", "False").lower() == "true"
    print(f"\n  AI-Based Weather Prediction System running at http://{host}:{port}\n")
    app.run(host=host, port=port, debug=debug)
