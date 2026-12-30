"""Streamlit News Desk for Shubh Stocks."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from html import escape

import streamlit as st

from news_engine import fetch_market_news


@st.cache_data(ttl=600, show_spinner=False)
def _cached_news(market: str, company: str):
    return fetch_market_news(market=market, company=company, limit=36)


def _safe_label(value: object, fallback: str = "Not available") -> str:
    text = str(value or "").strip()
    return escape(text) if text else fallback


def render_news_desk(market: str, symbol: str = "") -> None:
    st.markdown('<div class="section-kicker">NEWS INTELLIGENCE</div>', unsafe_allow_html=True)
    st.title("Market News Desk")
    st.caption(
        "A focused feed for market and company headlines. Headlines are discovery results, "
        "not verified facts or automatic trading signals."
    )

    company_query = st.text_input(
        "Company filter",
        value=symbol or "",
        placeholder="e.g. RELIANCE.NS or Apple",
        help="Adds a company-specific headline search alongside market-wide news.",
        key="news_company_filter",
    )
    controls = st.columns([1, 2])
    with controls[0]:
        refresh = st.button("Refresh headlines", type="primary", use_container_width=True)
    with controls[1]:
        st.caption("Feeds are cached for up to 10 minutes. Refresh to request a new collection.")
    if refresh:
        _cached_news.clear()

    market_name = "India" if str(market).lower().startswith("india") else "US"
    try:
        with st.spinner("Collecting headlines…"):
            result = _cached_news(market_name, company_query.strip())
    except Exception:
        st.error("The news feed could not be loaded right now. Please retry in a little while.")
        st.caption("Price charts and the other research tools are separate from this feed.")
        return

    articles = result.get("articles") or []
    counts = {
        label: sum(1 for article in articles if article.get("sentiment") == label)
        for label in ("Positive", "Negative", "Neutral / unclear")
    }
    st.markdown("---")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Headlines", len(articles))
    m2.metric("Positive tags", counts["Positive"])
    m3.metric("Negative tags", counts["Negative"])
    m4.metric("Feeds reached", f'{result.get("successful_feeds", 0)}/{result.get("feed_count", 0)}')
    st.caption(
        f'Market: {market_name} · fetched {result.get("fetched_at_utc", "time unavailable")} · timestamps in UTC'
    )
    st.info(result.get("source_note") or "Headlines are collected from external RSS search feeds.")

    errors = result.get("errors") or []
    if errors and result.get("successful_feeds", 0) == 0:
        st.error("The news provider could not be reached. Check network access and retry.")
    elif errors:
        st.warning(f"{len(errors)} feed query/queries could not be loaded. Showing available results.")

    if not articles:
        st.warning("No headlines were returned. Try a company name or ticker, or refresh later.")
        st.caption("A quiet feed does not mean there is no news; provider coverage may be incomplete.")
        return

    filter_col, event_col, time_col = st.columns(3)
    with filter_col:
        sentiment_choice = st.selectbox(
            "Headline tag",
            ["All", "Positive", "Negative", "Neutral / unclear"],
            key="news_sentiment_filter",
        )
    event_options = ["All"] + sorted({article.get("event", "General market") for article in articles})
    with event_col:
        event_choice = st.selectbox("Event category", event_options, key="news_event_filter")
    with time_col:
        recency_choice = st.selectbox(
            "Published",
            ["Any date", "Last 24 hours", "Last 7 days"],
            key="news_recency_filter",
        )
    text_query = st.text_input(
        "Find in headlines or publishers",
        placeholder="Search a word, company or publisher",
        key="news_text_filter",
    ).strip().lower()

    shown = []
    for article in articles:
        if sentiment_choice != "All" and article.get("sentiment") != sentiment_choice:
            continue
        if event_choice != "All" and article.get("event", "General market") != event_choice:
            continue
        if recency_choice != "Any date":
            try:
                published = datetime.fromisoformat(str(article.get("published_utc", "")).replace("Z", "+00:00"))
                if published.tzinfo is None:
                    published = published.replace(tzinfo=timezone.utc)
                age_limit = timedelta(hours=24) if recency_choice == "Last 24 hours" else timedelta(days=7)
                age = datetime.now(timezone.utc) - published.astimezone(timezone.utc)
                if age < timedelta(0) or age > age_limit:
                    continue
            except (TypeError, ValueError, OverflowError):
                continue
        searchable = f'{article.get("title", "")} {article.get("source", "")}'.lower()
        if text_query and text_query not in searchable:
            continue
        shown.append(article)

    st.caption(f"Showing {len(shown)} of {len(articles)} collected headlines")
    if not shown:
        st.info("No headlines match these filters. Clear a filter or try a broader search.")
    for article in shown:
        with st.container(border=True):
            title = _safe_label(article.get("title"), "Untitled headline")
            source = _safe_label(article.get("source"), "Publisher not identified")
            published = _safe_label(article.get("published_utc"), "Time unavailable")
            event = _safe_label(article.get("event"), "General market")
            top = st.columns([4, 1])
            with top[0]:
                # Render external feed strings as plain text, not Markdown or HTML.
                st.text(title)
                st.text(f"{source} · {published} UTC")
            with top[1]:
                sentiment = article.get("sentiment", "Neutral / unclear")
                if sentiment == "Positive":
                    st.success(sentiment)
                elif sentiment == "Negative":
                    st.error(sentiment)
                else:
                    st.info("Neutral / unclear")
            st.caption("Event: " + event)
            matched = article.get("positive_terms", []) + article.get("negative_terms", [])
            if matched:
                st.caption("Matched words: " + ", ".join(_safe_label(term, "") for term in matched))
            url = article.get("url", "")
            if url.startswith(("https://", "http://")):
                st.link_button("Open publisher article", url, use_container_width=True)
            else:
                st.caption("Publisher link unavailable for this headline.")

    st.markdown("---")
    st.warning(
        "Sentiment labels are simple keyword hints, not a measure of whether a stock will rise or fall. "
        "They can miss sarcasm, negation, context and market expectations. Read the original article "
        "and verify its date before drawing conclusions."
    )
