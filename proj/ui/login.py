"""Inline login card. Passwords are never stored by this app."""
import logging

import streamlit as st

import banking.service as svc
from auth.service import authenticate
from exceptions import AccountLocked, InvalidCredentials
from ui import state

logger = logging.getLogger(__name__)


def render_login() -> None:
    with st.container(border=True):
        st.markdown("#### 🔒 Log in to your account")
        st.caption("Enter your Customer ID and password to see your personal banking information.")
        with st.form("login_form"):
            customer_text = st.text_input("Customer ID", placeholder="e.g. 1234")
            password = st.text_input("Password", type="password", placeholder="Your password")
            col1, col2 = st.columns(2)
            submitted = col1.form_submit_button("Log in", type="primary")
            cancelled = col2.form_submit_button("Cancel")

    if cancelled:
        st.session_state.show_login = False
        st.session_state.pending_after_login = None
        st.rerun()
    if not submitted:
        return
    if not customer_text.strip().isdigit() or int(customer_text) < 1:
        st.error("Customer ID must be a positive number.")
        return
    if not password:
        st.error("Please enter your password.")
        return
    try:
        session = authenticate(int(customer_text), password)
    except InvalidCredentials:
        st.error("Incorrect Customer ID or password.")
        return
    except AccountLocked as exc:
        st.error(f"Too many failed attempts. Please try again in about "
                 f"{max(1, exc.retry_after_seconds // 60)} minute(s).")
        return
    except Exception as exc:
        logger.error("Login service error: %s", type(exc).__name__)
        st.error("We couldn't reach the banking service. Please try again in a moment.")
        return

    ss = st.session_state
    ss.session = session
    try:
        ss.profile = svc.get_profile(session)
    except Exception as exc:
        logger.error("Profile load failed: %s", type(exc).__name__)
        ss.profile = None
    ss.show_login = False
    ss.replay = ss.pending_after_login          # re-run the question that triggered login
    ss.pending_after_login = None
    ss.flash = ("success", "You're logged in.")
    st.rerun()
