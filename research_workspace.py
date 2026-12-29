"""Consolidated stock research view and downloadable report."""
from datetime import datetime
import pandas as pd
import streamlit as st


def build_research_report(symbol, market, data_source, interval, data, latest, change_pct, risk, summary, currency):
    """Create an auditable Markdown snapshot from the data already loaded by the app."""
    bar_date = data.index[-1].strftime("%Y-%m-%d") if len(data) else "Unavailable"
    lines = [
        f"# Shubh Stocks Research Brief — {symbol}",
        "",
        f"- Generated: {datetime.now().astimezone().strftime('%Y-%m-%d %H:%M %Z')}",
        f"- Market: {market}",
        f"- Data source: {data_source}",
        f"- Interval: {interval}",
        f"- Latest available bar: {bar_date}",
        "",
        "## Market snapshot",
        f"- Latest close/reference: {currency}{float(latest['Close']):,.2f}",
        f"- Change vs previous loaded bar: {change_pct:+.2f}%",
        f"- Period high: {currency}{float(data['High'].max()):,.2f}",
        f"- Period low: {currency}{float(data['Low'].min()):,.2f}",
        "",
        "## Technical overview",
        f"- Indicator summary: {summary.get('bias', 'Unavailable')}",
        "",
        "| Indicator | Latest value |",
        "|---|---:|",
    ]
    for label, key in [("SMA 20", "SMA20"), ("SMA 50", "SMA50"), ("SMA 200", "SMA200"), ("RSI (14)", "RSI14"), ("MACD", "MACD"), ("MACD signal", "MACD_signal")]:
        value = latest.get(key)
        rendered = f"{float(value):,.2f}" if pd.notna(value) else "N/A"
        lines.append(f"| {label} | {rendered} |")
    lines.extend(["", "### Evidence"])
    lines.extend(f"- {item}" for item in (summary.get("evidence", []) or ["No technical evidence is available."]))
    lines.extend([
        "",
        "## Historical risk context",
        f"- Annualized volatility: {float(risk.get('volatility', 0)):.2f}%",
        f"- Maximum drawdown: {float(risk.get('max_drawdown', 0)):.2f}%",
        f"- Best observed bar return: {float(risk.get('best_day', 0)):+.2f}%",
        f"- Worst observed bar return: {float(risk.get('worst_day', 0)):+.2f}%",
        "",
        "## Important limitations",
        "- Educational snapshot only; this is not investment advice.",
        "- Provider data may be delayed, incomplete, revised, or subject to provider terms.",
        "- Technical indicators describe historical price behaviour and do not predict future returns.",
        "- Historical risk and performance do not guarantee future outcomes.",
    ])
    return "\n".join(lines) + "\n"


def render_research_workspace(*, symbol, market, data_source, data_note, interval, data, latest, change_pct, risk, summary, currency):
    st.markdown('<p class="section-kicker">RESEARCH · CONTEXT · EXPORT</p>', unsafe_allow_html=True)
    st.title("Research Workspace")
    st.caption("Review a stock's price context, technical evidence and historical risk in one place.")
    if data_source == "demo":
        st.warning("Synthetic demo data is active. This brief is for interface testing only.")
    elif data_note:
        st.caption(data_note)

    st.markdown("### 01 · Market snapshot")
    a, b, c, d = st.columns(4)
    a.metric("Latest close", f"{currency}{float(latest['Close']):,.2f}", f"{change_pct:+.2f}%")
    b.metric("Period high", f"{currency}{float(data['High'].max()):,.2f}")
    c.metric("Period low", f"{currency}{float(data['Low'].min()):,.2f}")
    d.metric("Latest data bar", data.index[-1].strftime("%d %b %Y") if len(data) else "N/A")

    st.markdown("### 02 · Technical evidence")
    left, right = st.columns([1.1, 1])
    with left:
        st.markdown(f"**Indicator summary:** {summary.get('bias', 'Unavailable')}")
        rows = []
        for label, key in [("SMA 20", "SMA20"), ("SMA 50", "SMA50"), ("SMA 200", "SMA200"), ("RSI (14)", "RSI14"), ("MACD", "MACD"), ("MACD signal", "MACD_signal")]:
            value = latest.get(key)
            rows.append({"Indicator": label, "Latest value": f"{float(value):,.2f}" if pd.notna(value) else "N/A"})
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    with right:
        st.markdown("**What the indicators show**")
        for item in (summary.get("evidence", []) or ["More valid price history is needed."]):
            st.write(f"• {item}")
        st.caption("Explainable historical indicators, not a trained predictive AI or a buy/sell recommendation.")

    st.markdown("### 03 · Historical risk context")
    r1, r2, r3, r4 = st.columns(4)
    r1.metric("Annualized volatility", f"{risk.get('volatility', 0):.2f}%")
    r2.metric("Maximum drawdown", f"{risk.get('max_drawdown', 0):.2f}%")
    r3.metric("Best bar return", f"{risk.get('best_day', 0):+.2f}%")
    r4.metric("Worst bar return", f"{risk.get('worst_day', 0):+.2f}%")
    st.caption(f"Risk measures use the loaded {interval} history. Best/worst return refer to one data bar, not necessarily one trading day.")

    st.markdown("### 04 · Export your research")
    report = build_research_report(symbol, market, data_source, interval, data, latest, change_pct, risk, summary, currency)
    safe_symbol = "".join(ch for ch in symbol.upper() if ch.isalnum() or ch in "._-") or "stock"
    st.download_button("Download research brief (.md)", data=report.encode("utf-8"), file_name=f"shubh_stocks_{safe_symbol}_research_brief.md", mime="text/markdown", type="primary", use_container_width=True)
    st.info("The report records the current data snapshot and its limitations. It is not a forecast or a recommendation to buy or sell.")
