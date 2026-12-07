"""Streamlit session state: auth session, chats, and secure cleanup.

Privacy rule: any chat held while a customer was logged in is 'private' and is
deleted on logout or session expiry, so no personal data survives in memory.
"""
import uuid
from typing import Any, Dict

import streamlit as st

DEFAULTS = {"session": None, "profile": None, "conversations": {}, "current_id": None,
            "show_login": False, "queued": None, "pending_after_login": None,
            "replay": None, "flash": None}


def init_state() -> None:
    ss = st.session_state
    for key, value in DEFAULTS.items():
        if key not in ss:
            ss[key] = value.copy() if isinstance(value, dict) else value
    if ss.current_id not in ss.conversations:
        new_chat(force=True)


def new_chat(force: bool = False) -> None:
    ss = st.session_state
    current = ss.conversations.get(ss.current_id)
    if not force and current is not None and not current["messages"]:
        return
    chat_id = uuid.uuid4().hex[:8]
    ss.conversations[chat_id] = {"title": "New chat", "messages": [], "private": False}
    ss.current_id = chat_id


def select_chat(chat_id: str) -> None:
    if chat_id in st.session_state.conversations:
        st.session_state.current_id = chat_id


def current_chat() -> Dict[str, Any]:
    return st.session_state.conversations[st.session_state.current_id]


def purge_private_chats() -> None:
    ss = st.session_state
    ss.conversations = {k: v for k, v in ss.conversations.items() if not v["private"]}
    if ss.current_id not in ss.conversations:
        new_chat(force=True)


def clear_auth() -> None:
    ss = st.session_state
    ss.session = None
    ss.profile = None
    ss.show_login = False
    ss.queued = None
    ss.replay = None
    ss.pending_after_login = None
    purge_private_chats()


def logout() -> None:
    clear_auth()
    st.session_state.flash = ("success", "You have been logged out. Your private chats were cleared.")


def expire_session() -> None:
    clear_auth()
    st.session_state.flash = ("warning", "Your session expired for your security. Please log in again.")


def check_session_expiry() -> None:
    session = st.session_state.session
    if session is not None and not session.is_valid():
        expire_session()
