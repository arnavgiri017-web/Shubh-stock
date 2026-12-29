"""Regression tests for the paper-trading practice account."""
import unittest

from paper_trading import (
    account_snapshot,
    execute_paper_order,
    paper_performance_summary,
    realized_pnl_history,
    reset_paper_accounts,
)


class PaperTradingTests(unittest.TestCase):
    def setUp(self):
        self.state = {}
        reset_paper_accounts(self.state)

    def test_buy_and_sell_update_cash_and_realized_result(self):
        ok, _ = execute_paper_order(self.state, "TCS.NS", "BUY", 10, 100.0, "INR", reason="Practice entry")
        self.assertTrue(ok)
        ok, _ = execute_paper_order(self.state, "TCS.NS", "SELL", 4, 120.0, "INR", reason="Practice exit")
        self.assertTrue(ok)

        snapshot = account_snapshot(self.state, "INR")
        self.assertEqual(snapshot["cash"], 99_480.0)
        self.assertEqual(snapshot["positions"]["TCS.NS"]["qty"], 6)
        self.assertAlmostEqual(snapshot["unrealized_pnl"], 120.0)

        summary = paper_performance_summary(self.state, "INR")
        self.assertAlmostEqual(summary["realized_pnl"], 80.0)
        self.assertEqual(summary["closed_sell_count"], 1)
        self.assertEqual(summary["winning_sells"], 1)
        self.assertEqual(summary["losing_sells"], 0)
        self.assertEqual(summary["win_rate"], 100.0)

    def test_summary_is_separated_by_currency(self):
        execute_paper_order(self.state, "AAPL", "BUY", 2, 50.0, "USD")
        execute_paper_order(self.state, "AAPL", "SELL", 1, 45.0, "USD")

        inr = paper_performance_summary(self.state, "INR")
        usd = paper_performance_summary(self.state, "USD")
        self.assertEqual(inr["closed_sell_count"], 0)
        self.assertIsNone(inr["win_rate"])
        self.assertEqual(usd["closed_sell_count"], 1)
        self.assertEqual(usd["losing_sells"], 1)
        self.assertAlmostEqual(usd["realized_pnl"], -5.0)

    def test_realized_pnl_history_is_cumulative_and_currency_separated(self):
        execute_paper_order(self.state, "TCS.NS", "BUY", 5, 100.0, "INR")
        execute_paper_order(self.state, "TCS.NS", "SELL", 2, 110.0, "INR")
        execute_paper_order(self.state, "TCS.NS", "SELL", 1, 90.0, "INR")

        history = realized_pnl_history(self.state, "INR")
        self.assertEqual(len(history), 2)
        self.assertAlmostEqual(history[0]["Cumulative realized P/L"], 20.0)
        self.assertAlmostEqual(history[1]["Cumulative realized P/L"], 10.0)
        self.assertEqual(realized_pnl_history(self.state, "USD"), [])

    def test_no_sell_orders_returns_neutral_empty_summary(self):
        summary = paper_performance_summary(self.state, "INR")
        self.assertEqual(summary["realized_pnl"], 0)
        self.assertEqual(summary["closed_sell_count"], 0)
        self.assertIsNone(summary["win_rate"])


if __name__ == "__main__":
    unittest.main()
