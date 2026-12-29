"""Streamlit News Desk for Shubh Stocks."""
from __future__ import annotations

import streamlit as st

from news_engine import fetch_market_news


@st.cache_data(ttl=600, show_spinner=False)
def _cached_news(market: str, company: str):
    return fetch_market_news(market=market, company=company, limit=36)


def render_news_desk(market: str, symbol: str = "") -> None:
    st.markdown('<div class="section-kicker">NEWS INTELLIGENCE</div>', unsafe_allow_html=True)
    st.title("Market News Desk")
    st.caption(
        "Explore market and company headlines in one place. News links are discovery results, "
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
        st.caption("Results are cached for up to 10 minutes to reduce repeated feed requests.")
    if refresh:
        _cached_news.clear()

    market_name = "India" if str(market).lower().startswith("india") else "US"
    with st.spinner("Collecting headlines…"):
        result = _cached_news(market_name, company_query.strip())

    articles = result["articles"]
    counts = {
        label: sum(1 for article in articles if article["sentiment"] == label)
        for label in ("Positive", "Negative", "Neutral / unclear")
    }
    st.markdown("---")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Headlines", len(articles))
    m2.metric("Positive tags", counts["Positive"])
    m3.metric("Negative tags", counts["Negative"])
    m4.metric("Feeds reached", f'{result["successful_feeds"]}/{result["feed_count"]}')
    st.caption(f'Market: {market_name} · fetched {result["fetched_at_utc"]} · timestamps in UTC')
    st.info(result["source_note"])

    if result["errors"] and result["successful_feeds"] == 0:
        st.error("The news provider could not be reached. Check network access and retry.")
    elif result["errors"]:
        st.warning(f'{len(result["errors"])} feed query/queries could not be loaded. Showing available results.')

    if not articles:
        st.warning("No headlines were returned. Try a different company filter or refresh later.")
        return

    filter_col, event_col = st.columns(2)
    with filter_col:
        sentiment_choice = st.selectbox(
            "Headline tag",
            ["All", "Positive", "Negative", "Neutral / unclear"],
            key="news_sentiment_filter",
        )
    event_options = ["All"] + sorted({article["event"] for article in articles})
    with event_col:
        event_choice = st.selectbox("Event category", event_options, key="news_event_filter")
    text_query = st.text_input(
        "Find in headlines or publishers",
        placeholder="Search a word, company or publisher",
        key="news_text_filter",
    ).strip().lower()

    shown = []
    for article in articles:
        if sentiment_choice != "All" and article["sentiment"] != sentiment_choice:
            continue
        if event_choice != "All" and article["event"] != event_choice:
            continue
        searchable = f'{article["title"]} {article["source"]}'.lower()
        if text_query and text_query not in searchable:
            continue
        shown.append(article)

    st.caption(f"Showing {len(shown)} of {len(articles)} collected headlines")
    if not shown:
        st.info("No headlines match these filters. Try clearing one of the filters.")
    for article in shown:
        with st.container(border=True):
            top = st.columns([4, 1])
            with top[0]:
                st.markdown(f'**{article["title"]}**')
                st.caption(f'{article["source"]} · {article["published_utc"] or "Time unavailable"} UTC')
            with top[1]:
                sentiment = article["sentiment"]
                if sentiment == "Positive":
                    st.success(sentiment)
                elif sentiment == "Negative":
                    st.error(sentiment)
                else:
                    st.info(sentiment)
            st.markdown(f'**Event:** {article["event"]}')
            matched = article["positive_terms"] + article["negative_terms"]
            if matched:
                st.caption("Matched words: " + ", ".join(matched))
            st.link_button("Open publisher article", article["url"], use_container_width=True)

    st.markdown("---")
    st.warning(
        "Sentiment labels are simple keyword hints. They can miss sarcasm, negation, context, "
        "and whether information was already reflected in prices. Read the original article "
        "and check its date before drawing conclusions."
    )
