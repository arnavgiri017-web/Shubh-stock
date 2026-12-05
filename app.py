"""Temporary UI smoke test for diagnosing the blank Streamlit page.

This file is intentionally minimal. It does not import the stock-data,
analysis, Plotly, or paper-trading modules.
"""
import streamlit as st

st.set_page_config(
    page_title="Shubh Stocks — UI Diagnostic",
    page_icon="📈",
    layout="wide",
)

st.title("SHUBH STOCKS")
st.caption("Temporary UI diagnostic — production code is unchanged.")

st.success("Streamlit is rendering this page successfully.")

left, right = st.columns(2)
with left:
    st.metric("UI status", "Rendering")
    st.write("If you can read this, basic Streamlit components are working.")
with right:
    st.metric("Diagnostic", "Minimal")
    st.write("No custom CSS, Plotly chart, market-data calls, or app modules are loaded.")

st.divider()
st.subheader("Interaction test")
if st.button("Test button"):
    st.info("Button interaction is working.")

st.caption("This is a temporary test page on the debug/ui-smoke-test branch. Your main branch and full app have not been changed.")
