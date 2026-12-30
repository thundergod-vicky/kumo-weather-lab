"""Conversation context and follow-up state manager for the local chatbot."""

from typing import Any, Dict, List, Optional
from backend.utils.helpers import load_state, save_state, utc_now_iso


class WeatherContext:
    """Stores lightweight conversational state bound to the active dataset."""

    def get_session(self) -> Dict[str, Any]:
        state = load_state()
        return state.get("chat_context", {})

    def update_session(self, updates: Dict[str, Any]) -> None:
        state = load_state()
        ctx = state.get("chat_context", {})
        ctx.update(updates)
        state["chat_context"] = ctx
        save_state(state)

    def get_history(self) -> List[Dict[str, Any]]:
        state = load_state()
        return state.get("chat_history", [])

    def append_turn(self, role: str, text: str, meta: Optional[Dict[str, Any]] = None) -> None:
        state = load_state()
        history = state.get("chat_history", [])
        history.append({
            "role": role,
            "text": text,
            "timestamp": utc_now_iso(),
            "meta": meta or {},
        })
        # Keep recent 50 messages locally
        state["chat_history"] = history[-50:]
        save_state(state)

    def clear(self) -> None:
        state = load_state()
        state["chat_history"] = []
        state["chat_context"] = {}
        save_state(state)
