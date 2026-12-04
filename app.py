"""Canonical Streamlit Cloud entrypoint.

Keep app.py as the deployment entrypoint, but run the maintained V3
application so deployments configured to launch app.py do not show the
older starter interface.
"""

# Importing the V3 module executes its Streamlit page at top level.
import Shubh_Stocks_app_redesign_v3  # noqa: F401
