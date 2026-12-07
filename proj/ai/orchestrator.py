"""Conversation orchestration: OpenAI tool calling with a safe fallback."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Callable, Dict, List, Optional

from ai import fallback
from ai.prompts import SYSTEM_PROMPT
from ai.tools import TOOL_SCHEMAS, Block, execute_tool
from auth.session import AuthSession
from config import OPENAI_API_KEY, OPENAI_MODEL

logger = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 4
MAX_HISTORY_MESSAGES = 20
MAX_MESSAGE_CHARS = 2000


@dataclass
class AssistantReply:
    text: str
    blocks: List[Block] = field(default_factory=list)
    auth_required: bool = False
    used_fallback: bool = False


def _make_default_client():
    if not OPENAI_API_KEY:
        return None
    try:
        from openai import OpenAI
        return OpenAI(api_key=OPENAI_API_KEY)
    except Exception as exc:  # pragma: no cover
        logger.error("OpenAI client unavailable: %s", type(exc).__name__)
        return None


class ChatAssistant:
    def __init__(self, client: Any = "default", model: str = OPENAI_MODEL,
                 today_fn: Callable[[], date] = date.today):
        self._client = _make_default_client() if client == "default" else client
        self._model = model
        self._today = today_fn

    @property
    def ai_enabled(self) -> bool:
        return self._client is not None

    def respond(self, history: List[Dict[str, str]], user_message: str,
                session: Optional[AuthSession]) -> AssistantReply:
        user_message = (user_message or "").strip()[:MAX_MESSAGE_CHARS]
        if not user_message:
            return AssistantReply("Please type a question and I'll do my best to help.")
        if self._client is None:
            return fallback.respond(user_message, session)
        try:
            return self._run_llm(history, user_message, session)
        except Exception as exc:  # network/quota/etc: degrade, don't crash
            logger.error("AI call failed, using fallback: %s", type(exc).__name__)
            return fallback.respond(user_message, session)

    def _run_llm(self, history, user_message, session) -> AssistantReply:
        clean = [{"role": m["role"], "content": str(m["content"])[:MAX_MESSAGE_CHARS]}
                 for m in history[-MAX_HISTORY_MESSAGES:]
                 if m.get("role") in ("user", "assistant") and m.get("content")]
        messages = [{"role": "system", "content": SYSTEM_PROMPT.format(today=self._today().isoformat())},
                    *clean, {"role": "user", "content": user_message}]
        blocks: List[Block] = []
        auth_required = False

        for _ in range(MAX_TOOL_ROUNDS):
            resp = self._client.chat.completions.create(
                model=self._model, messages=messages, tools=TOOL_SCHEMAS, temperature=0.2)
            msg = resp.choices[0].message
            calls = getattr(msg, "tool_calls", None)
            if not calls:
                return AssistantReply((msg.content or "").strip() or
                                      "Sorry, I couldn't put together a response.",
                                      blocks, auth_required)
            messages.append({"role": "assistant", "content": msg.content, "tool_calls": [
                {"id": c.id, "type": "function",
                 "function": {"name": c.function.name, "arguments": c.function.arguments}}
                for c in calls]})
            for call in calls:
                try:
                    args = json.loads(call.function.arguments or "{}")
                except (ValueError, TypeError):
                    args = {}
                result = execute_tool(call.function.name, args, session)
                auth_required = auth_required or result.auth_required
                if result.block is not None:
                    blocks.append(result.block)
                messages.append({"role": "tool", "tool_call_id": call.id,
                                 "content": json.dumps(result.payload, default=str)})

        return AssistantReply("I wasn't able to complete that request. Please try rephrasing it.",
                              blocks, auth_required)
