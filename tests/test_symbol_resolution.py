"""Offline regression tests for deterministic company-to-ticker aliases."""
import unittest

from data_provider_updated import resolve_symbol


class SymbolResolutionTests(unittest.TestCase):
    def test_known_indian_company_aliases(self):
        cases = {
            "Reliance Industries": "RELIANCE.NS",
            "Tata Consultancy Services": "TCS.NS",
            "Graphite": "GRAPHITE.NS",
            "Graphite India Limited": "GRAPHITE.NS",
            "Tata Motors": "TATAMOTORS.NS",
            "Tata Steel": "TATASTEEL.NS",
            "Hindustan Unilever": "HINDUNILVR.NS",
            "Bajaj Finance": "BAJFINANCE.NS",
            "Bharti Airtel": "BHARTIARTL.NS",
        }
        for company, expected in cases.items():
            with self.subTest(company=company):
                self.assertEqual(resolve_symbol(company, "India"), expected)

    def test_explicit_exchange_symbol_is_preserved(self):
        self.assertEqual(resolve_symbol("GRAPHITE.NS", "India"), "GRAPHITE.NS")

    def test_us_ticker_is_not_given_indian_suffix(self):
        self.assertEqual(resolve_symbol("AAPL", "US"), "AAPL")


if __name__ == "__main__":
    unittest.main()
