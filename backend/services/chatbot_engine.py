"""Orchestrates the local conversational weather analysis chatbot pipeline."""

from typing import Any, Dict

from backend.services.csv_processor import load_active_dataframe
from backend.services.intent_classifier import IntentClassifier
from backend.services.query_processor import execute_query
from backend.services.response_generator import generate_response
from backend.services.weather_context import WeatherContext
from backend.utils.helpers import clean_for_json
from backend.utils.validators import sanitize_text_input


class ChatbotEngine:
    def __init__(self) -> None:
        self.classifier = IntentClassifier()
        self.context = WeatherContext()

    def ask(self, raw_message: str) -> Dict[str, Any]:
        message = sanitize_text_input(raw_message)
        if not message:
            return generate_response("greeting", {})

        session = self.context.get_session()
        has_ctx = bool(session)
        intent, confidence = self.classifier.classify(message, has_context=has_ctx)

        self.context.append_turn("user", message, {"intent": intent})

        if intent in ("greeting", "live_weather_refusal", "out_of_scope"):
            resp = generate_response(intent, {})
        else:
            try:
                df = load_active_dataframe()
            except FileNotFoundError:
                resp = generate_response("no_dataset", {})
                self.context.append_turn("assistant", resp["reply"], {"source_label": resp["source_label"]})
                return clean_for_json({**resp, "intent": "no_dataset", "confidence": confidence})

            data, ctx_updates = execute_query(intent, message, df, session)
            if ctx_updates:
                self.context.update_session(ctx_updates)
            resp = generate_response(intent, data)

        self.context.append_turn("assistant", resp["reply"], {
            "intent": intent,
            "source_type": resp.get("source_type"),
            "source_label": resp.get("source_label"),
        })

        return clean_for_json({
            **resp,
            "intent": intent,
            "confidence": confidence,
        })

    def get_history(self):
        return clean_for_json(self.context.get_history())

    def clear_history(self) -> None:
        self.context.clear()


chatbot_engine = ChatbotEngine()
