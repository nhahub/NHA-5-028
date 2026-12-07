"""Main chat area: welcome screen, history, login card and turn handling."""
import logging
from functools import partial
from html import escape as e

import streamlit as st

import banking.service as svc
from ai.orchestrator import ChatAssistant
from exceptions import AuthenticationRequired
from ui import state
from ui.components import render_block
from ui.login import render_login

logger = logging.getLogger(__name__)
AVATARS = {"user": "🧑", "assistant": "🏦"}

SUGGESTIONS = [
    ("What is a savings account?", "What is a savings account?"),
    ("How can I protect my account?", "How can I protect my account?"),
    ("🔒 Show my recent transactions", "Show my recent transactions"),
    ("🔒 Show my accounts", "Show my accounts"),
    ("🔒 How much did I spend?", "How much did I spend?"),
    ("🔒 What is my risk score?", "What is my risk score?"),
]


@st.cache_resource
def get_assistant() -> ChatAssistant:
    return ChatAssistant()


def _queue(text: str) -> None:
    st.session_state.queued = text


def go_to_page(msg_idx: int, block_idx: int, delta: int) -> None:
    """Pagination callback: refetch the page for the logged-in customer only."""
    ss = st.session_state
    block = state.current_chat()["messages"][msg_idx]["blocks"][block_idx]
    try:
        target = block.data.page + delta
        if block.kind == "accounts":
            block.data = svc.get_accounts_page(ss.session, target, block.data.page_size)
        elif block.kind == "transactions":
            block.data = svc.get_transactions_page(ss.session, target, block.data.page_size,
                                                   block.meta.get("filter"))
    except AuthenticationRequired:
        state.expire_session()
    except Exception as exc:
        logger.error("Pagination failed: %s", type(exc).__name__)
        ss.flash = ("error", "Sorry, I couldn't load that page. Please try again.")


def _welcome() -> None:
    p = st.session_state.profile
    name = (p.full_name.split()[0] if p and p.full_name else None)
    greeting = f"Welcome back, {e(name)} 👋" if name else "How can I help you today?"
    st.markdown(f"<div class='hero'><h1>{greeting}</h1>"
                "<div class='muted'>Ask me about banking, or about your own accounts and "
                "transactions. 🔒 = needs login.</div></div>", unsafe_allow_html=True)
    cols = st.columns(2)
    for i, (label, prompt) in enumerate(SUGGESTIONS):
        cols[i % 2].button(label, key=f"sugg-{i}", on_click=_queue, args=(prompt,))


def _history(chat: dict) -> None:
    ss = st.session_state
    messages = chat["messages"]
    last = len(messages) - 1
    for i, msg in enumerate(messages):
        with st.chat_message(msg["role"], avatar=AVATARS[msg["role"]]):
            st.markdown(msg["content"])
            for j, block in enumerate(msg.get("blocks", [])):
                live = ss.session is not None and i == last
                render_block(block, f"{ss.current_id}-{i}-{j}", partial(go_to_page, i, j) if live else None)


def _process(text: str, add_user: bool) -> None:
    ss = st.session_state
    chat = state.current_chat()
    if add_user:
        with st.chat_message("user", avatar=AVATARS["user"]):
            st.markdown(text)
        chat["messages"].append({"role": "user", "content": text, "blocks": []})
        if chat["title"] == "New chat":
            chat["title"] = text[:36] + ("…" if len(text) > 36 else "")
    if ss.session is not None:
        chat["private"] = True

    history = [{"role": m["role"], "content": m["content"]} for m in chat["messages"][:-1 if add_user else None]]
    with st.chat_message("assistant", avatar=AVATARS["assistant"]):
        with st.spinner("Thinking…"):
            try:
                reply = get_assistant().respond(history, text, ss.session)
            except Exception as exc:
                logger.error("Assistant failure: %s", type(exc).__name__)
                reply = None

    if reply is None:
        chat["messages"].append({"role": "assistant", "blocks": [],
                                 "content": "Sorry, something went wrong. Please try again."})
    else:
        chat["messages"].append({"role": "assistant", "content": reply.text, "blocks": reply.blocks})
        if reply.auth_required:
            if ss.session is not None:          # session died mid-conversation
                state.expire_session()
            ss.show_login = True
            ss.pending_after_login = text
    st.rerun()


def render() -> None:
    ss = st.session_state
    if ss.flash:
        level, text = ss.flash
        ss.flash = None
        getattr(st, level)(text)

    prompt = st.chat_input("Ask about banking, or your own accounts…")
    text, add_user = None, True
    if prompt:
        text = prompt
    elif ss.replay:
        text, ss.replay = ss.replay, None
        add_user = not any(m["role"] == "user" and m["content"] == text
                           for m in state.current_chat()["messages"])
    elif ss.queued:
        text, ss.queued = ss.queued, None

    chat = state.current_chat()
    if not chat["messages"] and text is None:
        _welcome()
    else:
        _history(chat)
    if ss.show_login and ss.session is None:
        render_login()
    if text:
        _process(text, add_user)
