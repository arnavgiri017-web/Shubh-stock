"""Compatibility entrypoint for the maintained Shubh Stocks V4 app."""
from pathlib import Path
import runpy

APP_FILE = Path(__file__).with_name("Shubh_Stocks_app_redesign_v4.py")
runpy.run_path(str(APP_FILE), run_name="__main__")
