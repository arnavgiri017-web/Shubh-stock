"""Core regression tests for Shubh Stocks."""
import unittest

import numpy as np
import pandas as pd

from analysis import add_indicators, calculate_risk, build_technical_summary
from unittest.mock import patch

from data_provider_updated import resolve_symbol
from paper_trading import (
    STARTING_CASH,
    account_snapshot,
    execute_paper_order,
    reset_paper_accounts,
)


class IndicatorTests(unittest.TestCase):
    def test_rsi_handles_flat_and_monotonic_series(self):
        flat = pd.DataFrame({"Close": np.full(240, 100.0)})
        rising = pd.DataFrame({"Close": np.arange(1.0, 241.0)})
        self.assertAlmostEqual(float(add_indicators(flat)["RSI14"].iloc[-1]), 50.0)
        self.assertAlmostEqual(float(add_indicators(rising)["RSI14"].iloc[-1]), 100.0)

    def test_drawdown_and_risk_are_bounded_and_finite(self):
        frame = pd.DataFrame({"Close": [100.0, 110.0, 88.0, 99.0]})
        enriched = add_indicators(frame)
        risk = calculate_risk(enriched)
        self.assertAlmostEqual(risk["max_drawdown"], -20.0)
        self.assertTrue(np.isfinite(risk["volatility"]))
        self.assertTrue(np.isfinite(risk["best_day"]))
        self.assertTrue(np.isfinite(risk["worst_day"]))

    def test_empty_summary_is_safe(self):
        result = build_technical_summary(pd.DataFrame())
        self.assertEqual(result["bias"], "Insufficient data")


class SymbolResolutionTests(unittest.TestCase):
    @patch("data_provider_updated.search_companies")
    def test_exchange_qualified_ticker_is_preserved(self, search):
        self.assertEqual(resolve_symbol("RELIANCE.NS", "India"), "RELIANCE.NS")
        search.assert_not_called()

    @patch("data_provider_updated.search_companies", return_value=[{"symbol": "AAPL"}])
    def test_title_case_company_name_uses_search(self, search):
        self.assertEqual(resolve_symbol("Apple", "US"), "AAPL")
        search.assert_called_once()


class PaperTradingTests(unittest.TestCase):
    def setUp(self):
        self.state = {}

    def test_inr_and_usd_cash_are_independent(self):
        ok, _ = execute_paper_order(self.state, "RELIANCE.NS", "Buy", 10, 100.0, "INR")
        self.assertTrue(ok)
        inr_after_buy = account_snapshot(self.state, "INR")["cash"]
        usd_before = account_snapshot(self.state, "USD")["cash"]
        self.assertAlmostEqual(inr_after_buy, STARTING_CASH - 1000.0)
        self.assertAlmostEqual(usd_before, STARTING_CASH)

        ok, _ = execute_paper_order(self.state, "AAPL", "Buy", 2, 100.0, "USD")
        self.assertTrue(ok)
        self.assertAlmostEqual(account_snapshot(self.state, "INR")["cash"], inr_after_buy)
        self.assertAlmostEqual(account_snapshot(self.state, "USD")["cash"], STARTING_CASH - 200.0)

    def test_sell_records_realized_profit_and_keeps_remaining_position(self):
        execute_paper_order(self.state, "RELIANCE.NS", "Buy", 10, 100.0, "INR")
        ok, _ = execute_paper_order(self.state, "RELIANCE.NS", "Sell", 4, 110.0, "INR")
        self.assertTrue(ok)
        snap = account_snapshot(self.state, "INR")
        self.assertEqual(snap["positions"]["RELIANCE.NS"]["qty"], 6)
        self.assertAlmostEqual(snap["unrealized_pnl"], 60.0)
        self.assertAlmostEqual(self.state["trades"][-1]["Realized P/L"], 40.0)

    def test_rejected_orders_do_not_change_balances(self):
        before = account_snapshot(self.state, "INR")["cash"]
        ok, _ = execute_paper_order(self.state, "RELIANCE.NS", "Buy", 100_000, 100.0, "INR")
        self.assertFalse(ok)
        self.assertAlmostEqual(account_snapshot(self.state, "INR")["cash"], before)
        ok, _ = execute_paper_order(self.state, "RELIANCE.NS", "Sell", 1, 100.0, "INR")
        self.assertFalse(ok)
        self.assertAlmostEqual(account_snapshot(self.state, "INR")["cash"], before)

    def test_selling_entire_position_removes_it(self):
        execute_paper_order(self.state, "AAPL", "Buy", 3, 50.0, "USD")
        ok, _ = execute_paper_order(self.state, "AAPL", "Sell", 3, 55.0, "USD")
        self.assertTrue(ok)
        self.assertEqual(account_snapshot(self.state, "USD")["positions"], {})
        self.assertAlmostEqual(account_snapshot(self.state, "USD")["cash"], STARTING_CASH + 15.0)

    def test_reset_restores_both_accounts(self):
        execute_paper_order(self.state, "AAPL", "Buy", 1, 100.0, "USD")
        reset_paper_accounts(self.state)
        self.assertAlmostEqual(account_snapshot(self.state, "INR")["cash"], STARTING_CASH)
        self.assertAlmostEqual(account_snapshot(self.state, "USD")["cash"], STARTING_CASH)
        self.assertEqual(self.state["positions"], {})
        self.assertEqual(self.state["trades"], [])


if __name__ == "__main__":
    unittest.main()
