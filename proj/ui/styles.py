"""Design system. Neutral translucent surfaces work in both light and dark themes;
the accent colour comes from .streamlit/config.toml."""
import streamlit as st

CSS = """
<style>
#MainMenu, footer {visibility: hidden;}
.block-container {max-width: 860px; padding-top: 2rem; padding-bottom: 6rem;}
div.stButton > button, div[data-testid="stFormSubmitButton"] > button {
  width: 100%; border-radius: 10px; font-weight: 500;}
section[data-testid="stSidebar"] div.stButton > button {justify-content: flex-start; text-align: left;}
.brand {font-size: 1.25rem; font-weight: 700; padding: .25rem 0 .75rem 0;}
.hero {text-align: center; padding: 2.5rem 0 1.5rem 0;}
.hero h1 {font-size: 2rem; margin-bottom: .25rem;}
.muted {opacity: .7; font-size: .85rem;}
.card {border: 1px solid rgba(127,127,127,.28); border-radius: 14px; padding: 14px 16px;
  background: rgba(127,127,127,.07);}
.card-title {font-weight: 600; font-size: 1.02rem; margin-bottom: 2px;}
.grid {display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 12px; margin: .25rem 0 .5rem 0;}
.pills {margin: 8px 0; display: flex; flex-wrap: wrap; gap: 6px;}
.pill {border-radius: 999px; padding: 2px 10px; font-size: .75rem; border: 1px solid rgba(127,127,127,.35);}
.pill.ok {background: rgba(16,185,129,.16); border-color: rgba(16,185,129,.5);}
.pill.bad {background: rgba(239,68,68,.14); border-color: rgba(239,68,68,.5);}
.big {font-size: 2.2rem; font-weight: 700; line-height: 1.1;}
.kv {display: grid; grid-template-columns: 1fr auto; gap: 4px 16px; font-size: .9rem; margin-top: 10px;}
.kv span:nth-child(odd) {opacity: .7;}
.pager {text-align: center; padding-top: .45rem; font-size: .9rem; opacity: .8;}
@media (max-width: 640px) {.block-container {padding-left: .75rem; padding-right: .75rem;} .hero h1 {font-size: 1.5rem;}}
</style>
"""


def inject() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
