"""Regression tests for the consolidated stock research brief."""
import unittest

import numpy as np
import pandas as pd

from research_workspace import build_research_report


class ResearchReportTests(unittest.TestCase):
    def make_inputs(self):
        data = pd.DataFrame(
            {"High": [102.0, 104.0], "Low": [98.0, 99.0], "Close": [100.0, 103.0]},
            index=pd.to_datetime(["2026-12-28", "2026-12-29"]),
        )
        latest = pd.Series({
            "Close": 103.0, "SMA20": 101.0, "SMA50": 99.0,
            "SMA200": np.nan, "RSI14": 58.0, "MACD": 1.2, "MACD_signal": 0.8,
        })
        risk = {"volatility": 18.2, "max_drawdown": -12.0, "best_day": 4.0, "worst_day": -3.5}
        summary = {"bias": "Mixed / neutral", "bullish_signals": 1, "bearish_signals": 1,
                   "evidence": ["SMA 20 is above SMA 50."]}
        return data, latest, risk, summary

    def test_report_contains_snapshot_evidence_and_limitations(self):
        data, latest, risk, summary = self.make_inputs()
        report = build_research_report(
            "TCS.NS", "India (NSE)", "Yahoo Finance", "1d", data, latest, 1.5,
            risk, summary, "₹",
        )
        self.assertIn("# Shubh Stocks Research Brief — TCS.NS", report)
        self.assertIn("Yahoo Finance", report)
        self.assertIn("SMA 20 is above SMA 50.", report)
        self.assertIn("Maximum drawdown: -12.00%", report)
        self.assertIn("not investment advice", report)
        self.assertIn("2026-12-29", report)
        self.assertIn("Price bars: 2", report)

    def test_missing_indicator_is_reported_as_na(self):
        data, latest, risk, summary = self.make_inputs()
        report = build_research_report(
            "TCS.NS", "India (NSE)", "Yahoo Finance", "1d", data, latest, 1.5,
            risk, summary, "₹",
        )
        self.assertIn("| SMA 200 | N/A |", report)

    def test_empty_history_is_rejected(self):
        data, latest, risk, summary = self.make_inputs()
        with self.assertRaises(ValueError):
            build_research_report(
                "TCS.NS", "India (NSE)", "Yahoo Finance", "1d", data.iloc[0:0],
                latest, 1.5, risk, summary, "₹",
            )


if __name__ == "__main__":
    unittest.main()
