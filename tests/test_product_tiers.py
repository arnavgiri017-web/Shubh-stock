"""Tests for Shubh Stocks plan entitlements."""
import unittest

from product_tiers import FREE, PRO, has_feature, normalize_plan, plan_features, plan_label


class ProductTierTests(unittest.TestCase):
    def test_free_plan_keeps_core_learning_features(self):
        for feature in ("stock_search", "basic_charts", "basic_technical_analysis",
                        "paper_trading", "news_discovery"):
            with self.subTest(feature=feature):
                self.assertTrue(has_feature(FREE, feature))

    def test_pro_includes_all_declared_features(self):
        self.assertEqual(plan_features(PRO), frozenset({
            "stock_search", "basic_charts", "basic_technical_analysis",
            "paper_trading", "news_discovery", "advanced_news_filters",
            "advanced_risk_context", "research_exports", "saved_research",
        }))

    def test_paid_features_are_not_available_on_free(self):
        for feature in ("advanced_news_filters", "advanced_risk_context",
                        "research_exports", "saved_research"):
            with self.subTest(feature=feature):
                self.assertFalse(has_feature(FREE, feature))
                self.assertTrue(has_feature(PRO, feature))

    def test_unknown_plan_fails_closed_to_free(self):
        self.assertEqual(normalize_plan("enterprise"), FREE)
        self.assertFalse(has_feature("enterprise", "research_exports"))

    def test_unknown_feature_is_never_granted(self):
        self.assertFalse(has_feature(PRO, "broker_orders"))

    def test_plan_labels_are_stable(self):
        self.assertEqual(plan_label(FREE), "Free")
        self.assertEqual(plan_label(PRO), "Pro")


if __name__ == "__main__":
    unittest.main()
