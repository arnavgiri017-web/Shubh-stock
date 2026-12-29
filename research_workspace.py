"""Consolidated stock research view and downloadable reports."""
from datetime import datetime
import math

import pandas as pd
import streamlit as st


def _number(value, suffix=""):
    """Format finite numeric values without leaking NaN/inf into user reports."""
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return "N/A"
    if not math.isfinite(parsed):
        return "N/A"
    return f"{parsed:,.2f}{suffix}"


def build_research_report(symbol, market, data_source, interval, data, latest, change_pct, risk, summary, currency):
    """Create an auditable Markdown snapshot from the data already loaded by the app."""
    if data is None or data.empty:
        raise ValueError("A research report needs at least one valid price bar.")

    first_date = data.index[0].strftime("%Y-%m-%d")
    last_date = data.index[-1].strftime("%Y-%m-%d")
    lines = [
        f"# Shubh Stocks Research Brief — {symbol}",
        "",
        f"- Generated: {datetime.now().astimezone().strftime('%Y-%m-%d %H:%M %Z')}",
        f"- Market: {market}",
        f"- Data source: {data_source}",
        f"- Interval: {interval}",
        f"- Loaded range: {first_date} to {last_date}",
        f"- Price bars: {len(data):,}",
        "",
        "## Market snapshot",
        f"- Latest close/reference: {currency}{_number(latest.get('Close'))}",
        f"- Change vs previous loaded bar: {_number(change_pct, '%')}",
        f"- Period high: {currency}{_number(data['High'].max()) if 'High' in data else 'N/A'}",
        f"- Period low: {currency}{_number(data['Low'].min()) if 'Low' in data else 'N/A'}",
        "",
        "## Technical overview",
        f"- Indicator summary: {summary.get('bias', 'Unavailable')}",
        f"- Bullish indicator comparisons: {summary.get('bullish_signals', 'N/A')}",
        f"- Bearish indicator comparisons: {summary.get('bearish_signals', 'N/A')}",
        "",
        "| Indicator | Latest value |",
        "|---|---:|",
    ]
    for label, key in [
        ("SMA 20", "SMA20"), ("SMA 50", "SMA50"), ("SMA 200", "SMA200"),
        ("RSI (14)", "RSI14"), ("MACD", "MACD"), ("MACD signal", "MACD_signal"),
    ]:
        lines.append(f"| {label} | {_number(latest.get(key))} |")
    lines.extend(["", "### Evidence"])
    lines.extend(f"- {item}" for item in (summary.get("evidence", []) or ["No technical evidence is available."]))
    lines.extend([
        "",
        "## Historical risk context",
        f"- Annualized volatility: {_number(risk.get('volatility'), '%')}",
        f"- Maximum drawdown: {_number(risk.get('max_drawdown'), '%')}",
        f"- Best observed bar return: {_number(risk.get('best_day'), '%')}",
        f"- Worst observed bar return: {_number(risk.get('worst_day'), '%')}",
        "",
        "## Important limitations",
        "- Educational snapshot only; this is not investment advice.",
        "- Provider data may be delayed, incomplete, revised, or subject to provider terms.",
        "- Technical indicators describe historical price behaviour and do not predict future returns.",
        "- Historical risk and performance do not guarantee future outcomes.",
        "- Sentiment or technical labels should be checked against original sources and context.",
    ])
    return "\n".join(lines) + "\n"


def render_research_workspace(*, symbol, market, data_source, data_note, interval, data, latest, change_pct, risk, summary, currency):
    """Render a single-stock research overview and downloadable data/report files."""
    st.markdown('<p class="section-kicker">RESEARCH · CONTEXT · EXPORT</p>', unsafe_allow_html=True)
    st.title("Research Workspace")
    st.caption("A single-stock research brief combining price context, technical evidence and historical risk.")

    if data is None or data.empty:
        st.warning("No valid price history is available for this stock yet. Try another ticker or refresh the data.")
        return
    if "Close" not in data.columns:
        st.warning("The data provider returned history without a closing-price column. Try refreshing or selecting another ticker.")
        return
    if data_source == "demo":
        st.warning("Synthetic demo data is active. Use this only to preview the interface; it is not real market data.")
    elif data_note:
        st.caption(data_note)

    st.markdown("### 01 · Market snapshot")
    a, b, c, d = st.columns(4)
    close_value = _number(latest.get("Close"))
    high_value = _number(data["High"].max()) if "High" in data.columns else "N/A"
    low_value = _number(data["Low"].min()) if "Low" in data.columns else "N/A"
    a.metric("Latest close", f"{currency}{close_value}", _number(change_pct, "%"))
    b.metric("Period high", f"{currency}{high_value}")
    c.metric("Period low", f"{currency}{low_value}")
    d.metric("Price bars", f"{len(data):,}")
    st.caption(
        f"Loaded from {data.index[0].strftime('%d %b %Y')} to "
        f"{data.index[-1].strftime('%d %b %Y')} · {interval} interval · {data_source}"
    )

    st.markdown("### 02 · Price history")
    chart_data = data[["Close"]].copy()
    chart_data.columns = ["Close"]
    st.line_chart(chart_data, use_container_width=True, height=260)

    st.markdown("### 03 · Technical evidence")
    left, right = st.columns([1.1, 1])
    with left:
        st.markdown(f"**Indicator summary:** {summary.get('bias', 'Unavailable')}")
        rows = []
        for label, key in [
            ("SMA 20", "SMA20"), ("SMA 50", "SMA50"), ("SMA 200", "SMA200"),
            ("RSI (14)", "RSI14"), ("MACD", "MACD"), ("MACD signal", "MACD_signal"),
        ]:
            rows.append({"Indicator": label, "Latest value": _number(latest.get(key))})
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    with right:
        st.markdown("**What the indicators show**")
        for item in (summary.get("evidence", []) or ["More valid history is needed to calculate indicators."]):
            st.write(f"• {item}")
        st.caption("These are explainable historical indicator comparisons, not a trained predictive AI or a buy/sell recommendation.")

    st.markdown("### 04 · Historical risk context")
    r1, r2, r3, r4 = st.columns(4)
    r1.metric("Annualized volatility", _number((risk or {}).get("volatility"), "%"))
    r2.metric("Maximum drawdown", _number((risk or {}).get("max_drawdown"), "%"))
    r3.metric("Best bar return", _number((risk or {}).get("best_day"), "%"))
    r4.metric("Worst bar return", _number((risk or {}).get("worst_day"), "%"))
    st.caption(f"Risk measures use the loaded {interval} history. Best/worst return refer to one data bar, not necessarily one trading day.")

    st.markdown("### 05 · Export your research")
    report = build_research_report(symbol, market, data_source, interval, data, latest, change_pct, risk, summary, currency)
    safe_symbol = "".join(ch for ch in symbol.upper() if ch.isalnum() or ch in "._-") or "stock"
    report_col, data_col = st.columns(2)
    with report_col:
        st.download_button(
            "Download research brief (.md)", data=report.encode("utf-8"),
            file_name=f"shubh_stocks_{safe_symbol}_research_brief.md",
            mime="text/markdown", type="primary", use_container_width=True,
        )
    with data_col:
        csv_data = data.to_csv(index_label="Date").encode("utf-8")
        st.download_button(
            "Download price data (.csv)", data=csv_data,
            file_name=f"shubh_stocks_{safe_symbol}_history.csv",
            mime="text/csv", use_container_width=True,
        )
    st.info("Exports describe the loaded data snapshot. They are not forecasts or recommendations to buy or sell.")
