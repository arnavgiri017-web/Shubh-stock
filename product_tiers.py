"""Plan entitlements for Shubh Stocks' future hybrid free/paid experience.

This module defines product access only. It deliberately does not process
payments, identify users, or persist subscriptions. A trusted billing and
account layer must supply the verified plan before these checks are used to
protect paid features.
"""
from __future__ import annotations

from typing import Final

FREE: Final = "free"
PRO: Final = "pro"

FEATURES: Final = {
    "stock_search": "Search stocks and resolve company tickers.",
    "basic_charts": "Use price charts and standard indicators.",
    "basic_technical_analysis": "Read explainable technical evidence.",
    "paper_trading": "Practice with virtual-only trades.",
    "news_discovery": "Browse market and company headlines.",
    "advanced_news_filters": "Use expanded news filters and research views.",
    "advanced_risk_context": "Access expanded historical risk context.",
    "research_exports": "Export research briefs and loaded history.",
    "saved_research": "Save and revisit research workspaces.",
}

PLAN_FEATURES: Final = {
    FREE: frozenset({
        "stock_search",
        "basic_charts",
        "basic_technical_analysis",
        "paper_trading",
        "news_discovery",
    }),
    PRO: frozenset(FEATURES),
}

PLAN_LABELS: Final = {
    FREE: "Free",
    PRO: "Pro",
}


def normalize_plan(plan: str | None) -> str:
    """Return a known plan key; unknown or missing values fail closed to free."""
    value = str(plan or FREE).strip().lower()
    return value if value in PLAN_FEATURES else FREE


def has_feature(plan: str | None, feature: str) -> bool:
    """Check a feature entitlement. Unknown features are never granted."""
    return feature in PLAN_FEATURES[normalize_plan(plan)]


def plan_features(plan: str | None) -> frozenset[str]:
    """Return immutable feature keys available to the normalized plan."""
    return PLAN_FEATURES[normalize_plan(plan)]


def plan_label(plan: str | None) -> str:
    """Return a safe display label for the normalized plan."""
    return PLAN_LABELS[normalize_plan(plan)]
