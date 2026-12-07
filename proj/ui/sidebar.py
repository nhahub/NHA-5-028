from html import escape as e

import streamlit as st

from ui import state


def _title(cid: str, chat: dict) -> str:
    mark = "● " if cid == st.session_state.current_id else ""
    lock = "🔒 " if chat["private"] else ""
    return f"{mark}{lock}{chat['title']}"


def render(ai_enabled: bool) -> None:
    ss = st.session_state
    with st.sidebar:
        st.markdown("<div class='brand'>🏦 Banking Assistant</div>", unsafe_allow_html=True)
        st.button("＋ New chat", key="new_chat", on_click=state.new_chat, type="primary")

        st.caption("CHATS")
        for cid, chat in reversed(list(ss.conversations.items())):
            if chat["messages"]:
                st.button(_title(cid, chat), key=f"chat-{cid}", on_click=state.select_chat, args=(cid,))

        st.divider()
        if ss.session is not None:
            p = ss.profile
            if p is not None:
                st.markdown(
                    f"<div class='card'><div class='card-title'>👤 {e(p.full_name or 'Customer')}</div>"
                    f"<div class='muted'>ID {e(str(p.customer_id))}<br>{e(p.city or '')}, {e(p.country or '')}</div></div>",
                    unsafe_allow_html=True)
            st.button("Log out", key="logout", on_click=state.logout)
        else:
            st.caption("You're browsing as a guest. Log in to see your own banking information.")
            st.button("🔒 Log in", key="login_btn", on_click=lambda: ss.update(show_login=True))

        st.caption("AI mode: on" if ai_enabled else "Basic mode (set OPENAI_API_KEY for full AI)")
