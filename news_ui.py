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
        "A research feed for India and US markets. Headlines are discovery links, "
        "not verified facts or automatic trading signals."
    )

    company_query = st.text_input(
        "Optional company filter",
        value=symbol or "",
        placeholder="e.g. RELIANCE.NS or Apple",
        help="Searches headlines mentioning this company or ticker in addition to market-wide news.",
        key="news_company_filter",
    )
    c1, c2 = st.columns([1, 3])
    with c1:
        refresh = st.button("↻ Refresh news", type="primary", use_container_width=True)
    if refresh:
        _cached_news.clear()

    market_name = "India" if str(market).lower().startswith("india") else "US"
    with st.spinner("Collecting headlines…"):
        result = _cached_news(market_name, company_query.strip())

    st.markdown("---")
    m1, m2, m3 = st.columns(3)
    m1.metric("Headlines", len(result["articles"]))
    m2.metric("Feeds reached", f'{result["successful_feeds"]}/{result["feed_count"]}')
    m3.metric("Market", market_name)
    st.caption(f'Fetched {result["fetched_at_utc"]} · timestamps shown in UTC')
    st.info(result["source_note"])

    if result["errors"] and result["successful_feeds"] == 0:
        st.error("The news provider could not be reached. Check the app's network access and retry.")
    elif result["errors"]:
        st.warning(f'{len(result["errors"])} feed query/queries could not be loaded. Showing available results.')

    articles = result["articles"]
    if not articles:
        st.warning("No headlines were returned. Try another company name or refresh later.")
        return

    filter_choice = st.selectbox(
        "Filter by headline sentiment tag",
        ["All", "Positive", "Negative", "Neutral / unclear"],
        key="news_sentiment_filter",
    )
    shown = [a for a in articles if filter_choice == "All" or a["sentiment"] == filter_choice]
    st.caption(f"Showing {len(shown)} of {len(articles)} collected headlines")

    for article in shown:
        with st.container(border=True):
            top = st.columns([4, 1])
            with top[0]:
                st.text(article["title"])
                st.caption(f'{article["source"]} · {article["published_utc"] or "Time unavailable"} UTC')
            with top[1]:
                sentiment = article["sentiment"]
                if sentiment == "Positive":
                    st.success(sentiment)
                elif sentiment == "Negative":
                    st.error(sentiment)
                else:
                    st.info(sentiment)
            st.markdown(
                f'**Event:** {article["event"]}  ·  **Tag method:** {article["method"]}'
            )
            if article["positive_terms"] or article["negative_terms"]:
                st.caption(
                    "Matched words: "
                    + ", ".join(article["positive_terms"] + article["negative_terms"])
                )
            st.link_button("Open article ↗", article["url"], use_container_width=True)

    st.markdown("---")
    st.warning(
        "Sentiment labels are simple keyword hints. They can miss sarcasm, negation, "
        "context and whether news was already priced in. Always read the full source article."
    )
