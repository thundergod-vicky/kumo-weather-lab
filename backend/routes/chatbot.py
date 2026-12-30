"""Local conversational AI Weather Assistant API routes."""

from flask import Blueprint, jsonify, request

from backend.services.chatbot_engine import chatbot_engine

chatbot_bp = Blueprint("chatbot", __name__)


@chatbot_bp.route("/api/chat", methods=["POST"])
def chat():
    body = request.get_json(silent=True) or {}
    message = body.get("message", "")
    if not isinstance(message, str) or not message.strip():
        return jsonify({"error": "Message cannot be empty."}), 400
    result = chatbot_engine.ask(message)
    return jsonify(result), 200


@chatbot_bp.route("/api/chat/history", methods=["GET"])
def chat_history():
    return jsonify({"history": chatbot_engine.get_history()}), 200


@chatbot_bp.route("/api/chat/history", methods=["DELETE"])
def clear_chat():
    chatbot_engine.clear_history()
    return jsonify({"message": "Conversation history cleared."}), 200
