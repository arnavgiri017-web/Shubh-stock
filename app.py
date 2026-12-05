"""Streamlit Cloud entrypoint for the maintained Shubh Stocks V4 app.

Use runpy rather than a normal import: Streamlit reruns this entrypoint after
widget interactions, while Python caches imported modules. run_path executes
the app on every rerun so the page cannot disappear after the first render.
"""
from pathlib import Path
import runpy

APP_FILE = Path(__file__).with_name("Shubh_Stocks_app_redesign_v4.py")
runpy.run_path(str(APP_FILE), run_name="__main__")
