import unittest

from news_engine import classify_headline, _parse_date


class NewsEngineTests(unittest.TestCase):
    def test_positive_keyword_tag_is_explainable(self):
        result = classify_headline("Company reports record profit growth")
        self.assertEqual(result["sentiment"], "Positive")
        self.assertIn("profit", result["positive_terms"])

    def test_negative_keyword_tag_is_explainable(self):
        result = classify_headline("Regulator opens fraud investigation after losses")
        self.assertEqual(result["sentiment"], "Negative")
        self.assertEqual(result["event"], "regulation")

    def test_neutral_headline_does_not_force_a_direction(self):
        result = classify_headline("Markets await company quarterly update")
        self.assertEqual(result["sentiment"], "Neutral / unclear")

    def test_date_parser_handles_rss_date(self):
        parsed = _parse_date("Thu, 25 Dec 2026 10:00:00 GMT")
        self.assertTrue(parsed.startswith("2026-12-25T10:00"))

    def test_date_parser_handles_missing_value(self):
        self.assertEqual(_parse_date(""), "")


if __name__ == "__main__":
    unittest.main()
