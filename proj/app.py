"""Banking Assistant - Streamlit entrypoint (thin: all logic lives in packages)."""
import logging

import streamlit as st

st.set_page_config(page_title="Banking Assistant", page_icon="🏦",
                   layout="centered", initial_sidebar_state="expanded")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

from ui import chat, sidebar, state, styles  # noqa: E402

styles.inject()
state.init_state()
state.check_session_expiry()
sidebar.render(chat.get_assistant().ai_enabled)
chat.render()
