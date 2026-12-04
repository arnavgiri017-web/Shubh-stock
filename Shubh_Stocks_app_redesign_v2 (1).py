"""Compatibility entrypoint: route older Streamlit deployments to V3.

Some Streamlit Cloud apps may still be configured to launch a legacy V2
filename. Keep those paths working, but execute the maintained V3 app.
"""

import Shubh_Stocks_app_redesign_v3  # noqa: F401
