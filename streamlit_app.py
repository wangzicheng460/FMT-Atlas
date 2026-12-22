"""Streamlit Community Cloud entry point. Only embeds the bundled local page."""
from pathlib import Path
import streamlit as st

st.set_page_config(page_title="菌移图谱 · FMT Atlas",page_icon="🧬",layout="wide",initial_sidebar_state="collapsed")
st.html("""<style>
[data-testid="stHeader"] {display:none;}
[data-testid="stMainBlockContainer"] {max-width:100%; padding:0; height:100dvh;}
[data-testid="stMainBlockContainer"] > div {height:100%;}
[data-testid="stMainBlockContainer"] iframe {width:100%;height:100dvh;display:block;border:none}
</style>""")
st.iframe(Path(__file__).with_name("index.html"), height="stretch",tab_index=0)

