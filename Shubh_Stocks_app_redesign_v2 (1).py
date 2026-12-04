import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from data_provider_updated import load_stock_data, resolve_symbol, get_company_logo
from analysis import add_indicators, calculate_risk, build_technical_summary
from tomorrow_analysis import render_tomorrow_prep
from today_analysis import render_today_analyst

# ---------------------------------------------------------
# PAGE + THEME
# ---------------------------------------------------------
st.set_page_config(
    page_title="Shubh Stocks",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    :root { color-scheme: dark; }
    .stApp { background: #070b09; color: #edf7f1; }
    [data-testid="stSidebar"] {
        background: #0a120e;
        border-right: 1px solid #1a3829;
    }
    .block-container { padding-top: 1.25rem; max-width: 1750px; }
    h1, h2, h3 { color: #f1fff7; }
    [data-testid="stMetric"] {
        background: linear-gradient(145deg, #101c15, #0b130f);
        border: 1px solid #1c3b2b;
        padding: 13px 15px;
        border-radius: 13px;
    }
    [data-testid="stMetricLabel"] { color: #9bb5a5; }
    [data-testid="stMetricValue"] { color: #c5ffdf; }
    .stButton button {
        border-radius: 9px;
        border: 1px solid #28543d;
        font-weight: 650;
    }
    .stButton button[kind="primary"] {
        background: #6cebb0;
        color: #06130c;
        border: 0;
    }
    div[data-testid="stTabs"] button[aria-selected="true"] {
        color: #75f5b9;
    }
    div[data-testid="stExpander"] {
        border: 1px solid #1b3829;
        border-radius: 12px;
        background: #0b130f;
    }
    .brand { display:flex; gap:12px; align-items:center; margin-bottom:5px; }
    .brand-mark {
        width:43px; height:43px; border-radius:12px;
        background:linear-gradient(135deg,#0d5c3c,#71ffc0);
        display:flex; align-items:center; justify-content:center;
        color:#03110a; font-size:27px; font-weight:900;
    }
    .brand-title { font-size:1.5rem; font-weight:850; letter-spacing:.05em; }
    .brand-sub { font-size:.72rem; letter-spacing:.16em; color:#71eeb0; }
    .muted { color:#91a99a; font-size:.86rem; }
    .section-kicker {
        color:#70e8ad; font-size:.72rem; letter-spacing:.16em;
        font-weight:750; text-transform:uppercase;
    }
    hr { border-color:#1a3829; }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------
# SESSION STATE
# ---------------------------------------------------------
if "cash" not in st.session_state:
    st.session_state.cash = 1_000_000.0
if "positions" not in st.session_state:
    st.session_state.positions = {}
if "trades" not in st.session_state:
    st.session_state.trades = []
if "workspace" not in st.session_state:
    st.session_state.workspace = "Chart Playground"


def money(value, currency):
    return f"{currency}{value:,.2f}"


@st.cache_data(ttl=900, show_spinner=False)
def cached_load(symbol, period, interval):
    return load_stock_data(symbol.strip().upper(), period, interval)


# ---------------------------------------------------------
# SIDEBAR: NAVIGATION + DATA SETTINGS
# ---------------------------------------------------------
with st.sidebar:
    st.markdown(
        """
        <div class="brand">
          <div class="brand-mark">↗</div>
          <div>
            <div class="brand-title">SHUBH</div>
            <div class="brand-sub">STOCKS WORKSPACE</div>
          </div>
        </div>
        <p class="muted">ANALYZE · EXPLORE · PRACTICE</p>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("---")

    page = st.radio(
        "Workspace",
        [
            "Chart Playground",
            "AI Technical Analyst",
            "Risk Studio",
            "Tomorrow's Market Prep",
           "Today's Market Analyst",
            "Paper Trading",
            "Data & Setup",
        ],
        key="workspace",
        label_visibility="collapsed",
    )

    st.markdown("---")
    st.markdown('<p class="section-kicker">Market & instrument</p>', unsafe_allow_html=True)
    market = st.selectbox("Market", ["India (NSE)", "US (NASDAQ / NYSE)"])
    default_symbol = "RELIANCE.NS" if market.startswith("India") else "AAPL"
    symbol = st.text_input(
        "Company name or ticker",
        value=default_symbol,
        help="Examples: RELIANCE.NS, TCS.NS, INFY.NS, AAPL, MSFT",
    ).strip()

    st.markdown('<p class="section-kicker">Historical data</p>', unsafe_allow_html=True)
    period = st.selectbox("History to load", ["1y", "3y", "5y", "10y"], index=3)
    interval = st.selectbox("Data interval", ["1d", "1wk", "1mo"], index=0)
    refresh = st.button("↻  Refresh market data", use_container_width=True)

    st.caption("Data coverage depends on the symbol and provider.")
    st.markdown("---")
    st.caption("Shubh Stocks is an educational analysis and paper-trading workspace. No real orders are placed.")


if refresh:
    cached_load.clear()

requested_name = symbol
symbol = resolve_symbol(requested_name, market)

with st.spinner(f"Loading {requested_name or 'market'} data…"):
    df, data_source, data_note = cached_load(symbol, period, interval)

if df is None or df.empty:
    st.markdown(
        '<div class="brand"><div class="brand-mark">↗</div><div><div class="brand-title">SHUBH STOCKS</div><div class="brand-sub">YOUR MARKET WORKSPACE</div></div></div>',
        unsafe_allow_html=True,
    )
    st.error(data_note or "No price data was returned. Check the symbol and data-provider connection.")
    st.info("Try an exchange ticker such as RELIANCE.NS, TCS.NS, AAPL or MSFT.")
    st.stop()

df = add_indicators(df)
currency = "₹" if symbol.endswith((".NS", ".BO")) else ("$" if market.startswith("US") else "₹")
latest = df.iloc[-1]
previous = df.iloc[-2] if len(df) > 1 else latest
change = ((float(latest["Close"]) / float(previous["Close"])) - 1) * 100 if float(previous["Close"]) else 0
risk = calculate_risk(df)
summary = build_technical_summary(df)

# Update the currently selected holding's mark-to-market price.
if symbol in st.session_state.positions:
    st.session_state.positions[symbol]["last_price"] = float(latest["Close"])


# ---------------------------------------------------------
# HEADER + MARKET SNAPSHOT
# ---------------------------------------------------------
head_left, head_right = st.columns([3.4, 1])
with head_left:
    st.markdown(
        """
        <div class="brand">
          <div class="brand-mark">↗</div>
          <div>
            <div class="brand-title">SHUBH STOCKS</div>
            <div class="brand-sub">TECHNICAL INTELLIGENCE · PAPER TRADING</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption("A premium workspace to explore price action, indicators and simulated trades.")
with head_right:
    logo_url = get_company_logo(symbol)
    if logo_url:
        st.image(logo_url, width=54)

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
    st.caption(f"DATA · {data_source}")

if data_source == "demo":
    st.warning("DEMO DATA MODE — prices are synthetic and must not be used for investment decisions.")
elif data_note:
    st.caption(data_note)

name_col, price_col = st.columns([1.3, 3])
with name_col:
    st.markdown(f"### {symbol}")
    st.caption("Selected instrument")
with price_col:
    st.markdown(
        f"<div style='text-align:right;font-size:1.85rem;font-weight:800;color:#c5ffdf'>{money(float(latest['Close']), currency)}</div>"
        f"<div style='text-align:right;color:{'#70e6a9' if change >= 0 else '#ff7888'}'>{change:+.2f}% · latest interval change</div>",
        unsafe_allow_html=True,
    )

m1, m2, m3, m4 = st.columns(4)
m1.metric("Period high", money(float(df["High"].max()), currency))
m2.metric("Period low", money(float(df["Low"].min()), currency))
m3.metric("Annualized volatility", f"{risk['volatility']:.1f}%")
m4.metric("Technical bias", str(summary.get("bias", "N/A")))

st.markdown("---")


# ---------------------------------------------------------
# CHART PLAYGROUND
# ---------------------------------------------------------
def render_chart_playground(chart_data, key_prefix="main"):
    # Left: chart tools. Centre: main chart. Right: expandable analysis panels.
    tools_col, chart_col, insight_col = st.columns([0.82, 3.35, 1.18], gap="medium")

    with tools_col:
        st.markdown('<p class="section-kicker">Chart tools</p>', unsafe_allow_html=True)
        chart_style = st.radio(
            "Display",
            ["Candles", "Line"],
            key=f"{key_prefix}_style",
            label_visibility="collapsed",
        )
        overlays = st.multiselect(
            "Overlays",
            ["SMA 20", "SMA 50", "SMA 200"],
            default=["SMA 20", "SMA 50"],
            key=f"{key_prefix}_overlays",
        )
        show_volume = st.toggle("Volume", value=True, key=f"{key_prefix}_volume")
        show_rsi = st.toggle("RSI panel", value=False, key=f"{key_prefix}_rsi")
        chart_range = st.selectbox(
            "Visible range",
            ["1M", "3M", "6M", "1Y", "3Y", "5Y", "All"],
            index=3,
            key=f"{key_prefix}_range",
        )
        st.caption("Use the chart toolbar to zoom, pan and reset the view.")

    range_days = {
        "1M": 31, "3M": 92, "6M": 183, "1Y": 366,
        "3Y": 1096, "5Y": 1826, "All": None,
    }[chart_range]
    visible = chart_data.copy()
    if range_days is not None and len(visible):
        cutoff = visible.index.max() - pd.Timedelta(days=range_days)
        visible = visible.loc[visible.index >= cutoff]
    if visible.empty:
        visible = chart_data.tail(100)

    rows = 1 + int(show_volume) + int(show_rsi)
    heights = [0.68]
    if show_volume:
        heights.append(0.19 if show_rsi else 0.25)
    if show_rsi:
        heights.append(0.19 if show_volume else 0.25)

    with chart_col:
        st.markdown('<p class="section-kicker">Price action</p>', unsafe_allow_html=True)
        fig = make_subplots(
            rows=rows,
            cols=1,
            shared_xaxes=True,
            vertical_spacing=0.035,
            row_heights=heights,
        )

        if chart_style == "Candles":
            fig.add_trace(
                go.Candlestick(
                    x=visible.index,
                    open=visible["Open"],
                    high=visible["High"],
                    low=visible["Low"],
                    close=visible["Close"],
                    name="Price",
                    increasing_line_color="#65e6a8",
                    decreasing_line_color="#ff7184",
                    increasing_fillcolor="#173f2c",
                    decreasing_fillcolor="#48212a",
                ),
                row=1, col=1,
            )
        else:
            fig.add_trace(
                go.Scatter(
                    x=visible.index,
                    y=visible["Close"],
                    mode="lines",
                    name="Close",
                    line=dict(color="#70efb5", width=2.3),
                ),
                row=1, col=1,
            )

        overlay_specs = [
            ("SMA 20", "SMA20", "#e9c66e"),
            ("SMA 50", "SMA50", "#70baff"),
            ("SMA 200", "SMA200", "#c19bff"),
        ]
        for label, column, line_color in overlay_specs:
            if label in overlays and column in visible.columns and visible[column].notna().any():
                fig.add_trace(
                    go.Scatter(
                        x=visible.index,
                        y=visible[column],
                        mode="lines",
                        name=label,
                        line=dict(color=line_color, width=1.35),
                    ),
                    row=1, col=1,
                )

        row = 2
        if show_volume and "Volume" in visible.columns:
            bar_colors = np.where(
                visible["Close"].fillna(0) >= visible["Open"].fillna(0),
                "#287d59",
                "#9c4050",
            )
            fig.add_trace(
                go.Bar(
                    x=visible.index,
                    y=visible["Volume"],
                    name="Volume",
                    marker_color=bar_colors,
                    opacity=0.8,
                ),
                row=row, col=1,
            )
            row += 1

        if show_rsi and "RSI14" in visible.columns:
            fig.add_trace(
                go.Scatter(
                    x=visible.index,
                    y=visible["RSI14"],
                    name="RSI 14",
                    line=dict(color="#c19bff", width=1.5),
                ),
                row=row, col=1,
            )
            fig.add_hline(y=70, line_dash="dot", line_color="#a85c68", row=row, col=1)
            fig.add_hline(y=30, line_dash="dot", line_color="#4d9b78", row=row, col=1)
            fig.update_yaxes(range=[0, 100], title_text="RSI", row=row, col=1)

        fig.update_layout(
            template="plotly_dark",
            paper_bgcolor="#070b09",
            plot_bgcolor="#0a120e",
            font_color="#dce9e1",
            height=610 if show_rsi and show_volume else 540,
            margin=dict(l=8, r=8, t=18, b=8),
            legend=dict(orientation="h", y=1.02, x=0),
            xaxis_rangeslider_visible=False,
            hovermode="x unified",
            showlegend=True,
        )
        fig.update_xaxes(showgrid=True, gridcolor="#182b20", showspikes=True, spikemode="across")
        fig.update_yaxes(showgrid=True, gridcolor="#182b20", title_text=f"Price ({currency})", row=1, col=1)
        st.plotly_chart(fig, use_container_width=True, config={"displaylogo": False, "scrollZoom": True})

        st.caption(
            f"Showing {len(visible):,} data points · {visible.index.min().strftime('%d %b %Y')} – "
            f"{visible.index.max().strftime('%d %b %Y')}"
        )

    with insight_col:
        st.markdown('<p class="section-kicker">Quick intelligence</p>', unsafe_allow_html=True)
        with st.expander("Trend snapshot", expanded=True):
            st.metric("Technical bias", str(summary.get("bias", "N/A")))
            rsi_value = latest.get("RSI14", np.nan)
            st.metric("RSI (14)", f"{rsi_value:.1f}" if pd.notna(rsi_value) else "N/A")
            macd_value = latest.get("MACD", np.nan)
            signal_value = latest.get("MACD_signal", np.nan)
            if pd.notna(macd_value) and pd.notna(signal_value):
                st.write("MACD is above signal." if macd_value > signal_value else "MACD is below signal.")
            else:
                st.write("MACD is not available for this history range.")
        with st.expander("Indicator values"):
            rows_data = []
            for label, col in [
                ("SMA 20", "SMA20"), ("SMA 50", "SMA50"),
                ("SMA 200", "SMA200"), ("MACD", "MACD"),
                ("MACD signal", "MACD_signal"),
            ]:
                value = latest.get(col, np.nan)
                rows_data.append({"Indicator": label, "Value": f"{value:,.2f}" if pd.notna(value) else "N/A"})
            st.dataframe(pd.DataFrame(rows_data), hide_index=True, use_container_width=True)
        with st.expander("Risk glance"):
            st.metric("Volatility", f"{risk['volatility']:.2f}%")
            st.metric("Maximum drawdown", f"{risk['max_drawdown']:.2f}%")
        with st.expander("What the signals mean"):
            st.write("Moving averages smooth historical prices. RSI describes recent momentum. MACD compares moving-average trends.")
            st.caption("These are historical indicators, not predictions or instructions to trade.")


# ---------------------------------------------------------
# ANALYST, RISK, PAPER TRADING
# ---------------------------------------------------------
def render_analyst():
    st.subheader("Technical analyst")
    a, b, c = st.columns(3)
    a.metric("Technical bias", str(summary.get("bias", "N/A")))
    rsi_value = latest.get("RSI14", np.nan)
    b.metric("RSI (14)", f"{rsi_value:.1f}" if pd.notna(rsi_value) else "N/A")
    macd_value = latest.get("MACD", np.nan)
    signal_value = latest.get("MACD_signal", np.nan)
    macd_label = "Above signal" if pd.notna(macd_value) and pd.notna(signal_value) and macd_value > signal_value else "Below signal"
    c.metric("MACD", macd_label)
    st.markdown("#### Evidence")
    evidence = summary.get("evidence", [])
    if evidence:
        for item in evidence:
            st.write(f"• {item}")
    else:
        st.info("The analysis module did not return evidence for this symbol.")
    st.info("This is a rule-based technical summary, not a trained predictive AI. Historical patterns do not guarantee future results.")
    st.markdown("#### Indicator snapshot")
    snap = pd.DataFrame({
        "Indicator": ["SMA 20", "SMA 50", "SMA 200", "RSI (14)", "MACD", "MACD signal"],
        "Latest value": [
            latest.get("SMA20", np.nan), latest.get("SMA50", np.nan),
            latest.get("SMA200", np.nan), latest.get("RSI14", np.nan),
            latest.get("MACD", np.nan), latest.get("MACD_signal", np.nan),
        ],
    })
    st.dataframe(snap, hide_index=True, use_container_width=True)


def render_risk():
    st.subheader("Risk studio")
    a, b, c, d = st.columns(4)
    a.metric("Annualized volatility", f"{risk['volatility']:.2f}%")
    b.metric("Maximum drawdown", f"{risk['max_drawdown']:.2f}%")
    c.metric("Best daily return", f"{risk['best_day']:.2f}%")
    d.metric("Worst daily return", f"{risk['worst_day']:.2f}%")
    st.markdown("#### Historical drawdown")
    if "Drawdown" in df.columns:
        drawdown_fig = go.Figure()
        drawdown_fig.add_trace(
            go.Scatter(
                x=df.index,
                y=df["Drawdown"] * 100,
                fill="tozeroy",
                mode="lines",
                line=dict(color="#70e6ad", width=1.5),
                name="Drawdown",
            )
        )
        drawdown_fig.update_layout(
            template="plotly_dark", paper_bgcolor="#070b09",
            plot_bgcolor="#0a120e", height=300,
            margin=dict(l=8, r=8, t=15, b=8),
        )
        drawdown_fig.update_yaxes(title_text="Drawdown (%)", gridcolor="#182b20")
        drawdown_fig.update_xaxes(gridcolor="#182b20")
        st.plotly_chart(drawdown_fig, use_container_width=True)
    st.caption("Risk statistics describe the selected historical period. They are not forecasts or guarantees.")


def render_paper():
    st.subheader("Paper trading desk")
    st.caption("Practice with virtual funds only. No real orders are sent to a broker.")

    positions = st.session_state.positions
    total_unrealized = sum(
        pos["qty"] * (pos.get("last_price", pos["avg_price"]) - pos["avg_price"])
        for pos in positions.values()
    )
    total_market_value = sum(
        pos["qty"] * pos.get("last_price", pos["avg_price"])
        for pos in positions.values()
    )
    portfolio_value = st.session_state.cash + total_market_value

    a, b, c, d = st.columns(4)
    a.metric("Virtual cash", money(st.session_state.cash, currency))
    b.metric("Positions", len(positions))
    c.metric("Unrealized P/L", money(total_unrealized, currency))
    d.metric("Portfolio value", money(portfolio_value, currency))

    st.markdown("#### Simulated order")
    order_col, detail_col = st.columns([1, 1.3])
    with order_col:
        side = st.radio("Order side", ["Buy", "Sell"], horizontal=True)
        qty = st.number_input("Quantity", min_value=1, max_value=1_000_000, value=1, step=1)
        execution_price = float(latest["Close"])
        st.write(f"Indicative price: **{money(execution_price, currency)}**")
        order_total = qty * execution_price
        st.caption(f"Estimated order value: {money(order_total, currency)}")
        submit = st.button(f"Simulate {side.lower()} order", type="primary", use_container_width=True)

    with detail_col:
        st.info(
            "Paper trades are recorded in this browser session. The displayed price is the latest "
            "loaded close, not a live execution quote."
        )

    if submit:
        current = st.session_state.positions.get(
            symbol, {"qty": 0, "avg_price": 0.0, "last_price": execution_price}
        )
        if side == "Buy":
            if order_total > st.session_state.cash:
                st.error("Not enough virtual cash for this order.")
            else:
                new_qty = current["qty"] + int(qty)
                current["avg_price"] = (
                    current["qty"] * current["avg_price"] + order_total
                ) / new_qty
                current["qty"] = new_qty
                current["last_price"] = execution_price
                st.session_state.cash -= order_total
                st.session_state.positions[symbol] = current
                st.session_state.trades.append({
                    "Time": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "Symbol": symbol, "Side": "BUY", "Qty": int(qty), "Price": execution_price,
                    "Value": order_total,
                })
                st.success("Simulated buy recorded.")
                st.rerun()
        else:
            if int(qty) > current["qty"]:
                st.error("You cannot sell more shares than you hold.")
            else:
                current["qty"] -= int(qty)
                current["last_price"] = execution_price
                st.session_state.cash += order_total
                if current["qty"] == 0:
                    st.session_state.positions.pop(symbol, None)
                else:
                    st.session_state.positions[symbol] = current
                st.session_state.trades.append({
                    "Time": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "Symbol": symbol, "Side": "SELL", "Qty": int(qty), "Price": execution_price,
                    "Value": order_total,
                })
                st.success("Simulated sell recorded.")
                st.rerun()

    if positions:
        st.markdown("#### Open positions")
        position_rows = []
        for held_symbol, pos in positions.items():
            last_price = pos.get("last_price", pos["avg_price"])
            position_rows.append({
                "Symbol": held_symbol,
                "Quantity": pos["qty"],
                "Average price": pos["avg_price"],
                "Last price": last_price,
                "Market value": pos["qty"] * last_price,
                "Unrealized P/L": (last_price - pos["avg_price"]) * pos["qty"],
            })
        st.dataframe(pd.DataFrame(position_rows), hide_index=True, use_container_width=True)

    if st.session_state.trades:
        st.markdown("#### Trade history")
        st.dataframe(
            pd.DataFrame(st.session_state.trades[::-1]),
            hide_index=True,
            use_container_width=True,
        )

    with st.expander("Reset paper account"):
        st.warning("This clears all virtual cash, positions and trade history for this session.")
        if st.button("Confirm reset paper account"):
            st.session_state.cash = 1_000_000.0
            st.session_state.positions = {}
            st.session_state.trades = []
            st.rerun()



# ---------------------------------------------------------
# WORKSPACE ROUTING
# ---------------------------------------------------------


elif page == "AI Technical Analyst":
    render_analyst()
    st.markdown("---")
    st.markdown("#### Price context")
    render_chart_playground(
        df.tail(min(len(df), 750)),
        key_prefix="analyst"
    )

elif page == "Risk Studio":
    render_risk()

elif page == "Tomorrow's Market Prep":
    render_tomorrow_prep(
        df,
        symbol,
        currency=currency,
        market=market,
        data_source=data_source
    )

elif page == "Today's Market Analyst":
    render_today_analyst(symbol)

elif page == "Paper Trading":
    render_paper()

elif page == "Data & Setup":
    st.subheader("Data coverage & setup")
    st.write(f"**Selected symbol:** {symbol}")
    st.write(f"**Market:** {market}")
    st.write(f"**Currency:** {currency}")
    st.write(f"**Data source:** {data_source}")

if page == "Chart Playground":
    render_chart_playground(df)
elif page == "AI Technical Analyst":
    render_analyst()
    st.markdown("---")
    st.markdown("#### Price context")
    render_chart_playground(df.tail(min(len(df), 750)), key_prefix="analyst")
elif page == "Risk Studio":
    render_risk()
elif page == "Tomorrow's Market Prep":
    elif page == "Tomorrow's Market Prep":
    render_tomorrow_prep(df, symbol, currency=currency, market=market, data_source=data_source)
elif page == "Today's Market Analyst":
    render_today_analyst(symbol)
elif page == "Paper Trading":
    st.subheader("Data coverage & setup")
    st.write(
        "The starter app retrieves historical prices through the configured data provider. "
        "Provider availability, symbol coverage, terms and adjusted data can vary."
    )
    st.write(
        "The app can request up to 10 years of history. SMA, RSI, MACD, volatility and drawdown "
        "are calculated locally by the analysis module."
    )
    st.markdown("#### Example symbols")
    st.code("India: RELIANCE.NS, TCS.NS, INFY.NS\nUS: AAPL, MSFT, NVDA", language="text")
    st.warning(
        "The rule-based analyst is not a trained model and does not establish predictive accuracy. "
        "Do not treat its outputs as investment advice."
    )
    st.markdown("#### Next engineering steps")
    st.write(
        "- Add company-name-to-ticker search and exchange-aware symbol validation in data_provider.py.\n"
        "- Add company logos from a reliable, permitted source.\n"
        "- Add persistent paper-trading storage if trades should survive sessions/devices.\n"
        "- Add tests for indicator calculations and simulated order accounting."
    )
