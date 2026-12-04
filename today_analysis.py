"""Today's Market Analyst for Shubh Stocks.

Educational intraday technical-analysis dashboard. Data is supplied by Yahoo
Finance via yfinance and may be delayed, incomplete, or unavailable.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

import numpy as np
import pandas as pd
import streamlit as st


def _currency_for_symbol(symbol: str, currency: Optional[str] = None) -> str:
    if currency:
        return currency
    s = symbol.upper().strip()
    return "₹" if s.endswith((".NS", ".BO")) else "$"


def load_intraday_data(symbol: str, period: str = "1d", interval: str = "5m"):
    """Return (dataframe, note); use the latest provider-available intraday bars."""
    try:
        import yfinance as yf
    except ImportError:
        return pd.DataFrame(), "The yfinance package is not installed. Add yfinance to requirements.txt."

    try:
        ticker = yf.Ticker(symbol.strip())
        data = ticker.history(period=period, interval=interval, auto_adjust=True, prepost=False)
        if data is None or data.empty:
            return pd.DataFrame(), (
                "No intraday data was returned. The symbol may be incorrect, the market may be closed, "
                "or the data provider may not offer intraday history for it."
            )
        data = data.rename_axis("Time").reset_index()
        data.columns = [str(c).title() for c in data.columns]
        required = {"Open", "High", "Low", "Close", "Volume"}
        if not required.issubset(data.columns):
            return pd.DataFrame(), "The data provider returned an unexpected data format."
        data = data.dropna(subset=["Open", "High", "Low", "Close"]).copy()
        for column in ["Open", "High", "Low", "Close", "Volume"]:
            data[column] = pd.to_numeric(data[column], errors="coerce")
        data = data.replace([np.inf, -np.inf], np.nan).dropna(subset=["Open", "High", "Low", "Close"])
        data = data[(data[["Open", "High", "Low", "Close"]] > 0).all(axis=1)]
        time_col = "Datetime" if "Datetime" in data.columns else "Date" if "Date" in data.columns else None
        if time_col:
            data[time_col] = pd.to_datetime(data[time_col], errors="coerce")
            data = data.dropna(subset=[time_col]).sort_values(time_col)
            data = data.drop_duplicates(subset=[time_col], keep="last")
        data["Volume"] = data["Volume"].fillna(0).clip(lower=0)
        if data.empty:
            return pd.DataFrame(), "The provider returned no valid intraday OHLC candles."
        return data, "Showing the latest intraday candles currently available from Yahoo Finance. Data may be delayed."
    except Exception as exc:
        return pd.DataFrame(), f"Could not load intraday data: {exc}"


def calculate_intraday_indicators(data: pd.DataFrame) -> pd.DataFrame:
    """Add commonly used intraday indicators without making price predictions."""
    df = data.copy()
    close = df["Close"].astype(float)
    high = df["High"].astype(float)
    low = df["Low"].astype(float)
    volume = df["Volume"].fillna(0).astype(float)

    df["EMA 9"] = close.ewm(span=9, adjust=False).mean()
    df["EMA 20"] = close.ewm(span=20, adjust=False).mean()

    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    rsi = rsi.mask((loss == 0) & (gain > 0), 100)
    rsi = rsi.mask((gain == 0) & (loss > 0), 0)
    rsi = rsi.mask((gain == 0) & (loss == 0), 50)
    df["RSI 14"] = rsi.clip(0, 100)

    typical = (high + low + close) / 3
    time_col = "Datetime" if "Datetime" in df.columns else "Date" if "Date" in df.columns else None
    if time_col:
        session = pd.to_datetime(df[time_col], errors="coerce").dt.date
        cumulative_volume = volume.groupby(session).cumsum()
        cumulative_value = (typical * volume).groupby(session).cumsum()
    else:
        cumulative_volume = volume.cumsum()
        cumulative_value = (typical * volume).cumsum()
    df["VWAP"] = cumulative_value / cumulative_volume.replace(0, np.nan)
    df["VWAP"] = df["VWAP"].fillna(close)

    df["Bar Change %"] = close.pct_change() * 100
    df["Volume Average 20"] = volume.rolling(20, min_periods=1).mean()
    return df


def _trend_label(latest: pd.Series) -> tuple[str, str]:
    above_emas = latest["Close"] > latest["EMA 9"] > latest["EMA 20"]
    below_emas = latest["Close"] < latest["EMA 9"] < latest["EMA 20"]
    if above_emas:
        return "Short-term upward alignment", "success"
    if below_emas:
        return "Short-term downward alignment", "error"
    return "Mixed / sideways alignment", "warning"


def _technical_alignment(df: pd.DataFrame) -> dict:
    """Summarise independent intraday factors; this is not a prediction-accuracy score."""
    latest = df.iloc[-1]
    factors = []
    score = 0
    if latest["EMA 9"] > latest["EMA 20"]:
        score += 1
        factors.append(("EMA structure", "Positive: EMA 9 is above EMA 20."))
    elif latest["EMA 9"] < latest["EMA 20"]:
        score -= 1
        factors.append(("EMA structure", "Negative: EMA 9 is below EMA 20."))
    else:
        factors.append(("EMA structure", "Neutral: the two EMAs are equal."))

    if latest["Close"] > latest["VWAP"]:
        score += 1
        factors.append(("VWAP position", "Positive: price is above session VWAP."))
    elif latest["Close"] < latest["VWAP"]:
        score -= 1
        factors.append(("VWAP position", "Negative: price is below session VWAP."))
    else:
        factors.append(("VWAP position", "Neutral: price is at session VWAP."))

    rsi = float(latest["RSI 14"]) if pd.notna(latest["RSI 14"]) else np.nan
    if np.isfinite(rsi):
        if rsi > 55:
            score += 1
            factors.append(("RSI momentum", f"Positive: RSI is {rsi:.1f}, above the middle zone."))
        elif rsi < 45:
            score -= 1
            factors.append(("RSI momentum", f"Negative: RSI is {rsi:.1f}, below the middle zone."))
        else:
            factors.append(("RSI momentum", f"Neutral: RSI is {rsi:.1f}."))
    else:
        factors.append(("RSI momentum", "Unavailable: more candles are needed."))

    if len(df) >= 4:
        momentum = float(latest["Close"] / df["Close"].iloc[-4] - 1)
        if momentum > 0.001:
            score += 1
            factors.append(("Recent momentum", f"Positive: last three-bar move is {momentum*100:+.2f}%."))
        elif momentum < -0.001:
            score -= 1
            factors.append(("Recent momentum", f"Negative: last three-bar move is {momentum*100:+.2f}%."))
        else:
            factors.append(("Recent momentum", f"Neutral: last three-bar move is {momentum*100:+.2f}%."))
    else:
        factors.append(("Recent momentum", "Unavailable: more candles are needed."))

    label = ("Bullish factor alignment" if score >= 2 else
             "Bearish factor alignment" if score <= -2 else
             "Mixed / neutral factors")
    return {"score": score, "label": label, "factors": factors}


def render_today_analyst(symbol: str, currency: Optional[str] = None) -> None:
    """Render the Today's Market Analyst page inside the Shubh Stocks app."""
    symbol = (symbol or "").strip()
    st.subheader("Today's Market Analyst")
    st.caption("Intraday technical snapshot · Educational analysis, not investment advice")

    if not symbol:
        st.info("Choose a company or ticker in Market & instrument before opening this page.")
        return

    interval = st.selectbox(
        "Intraday candle interval",
        options=["1m", "2m", "5m", "15m", "30m", "60m"],
        index=2,
        key="today_analyst_interval",
        help="Shorter intervals show more detail but can be noisier. Availability depends on the provider.",
    )
    period = "1d" if interval in ("1m", "2m", "5m", "15m", "30m") else "5d"
    with st.spinner(f"Loading intraday data for {symbol}..."):
        raw, note = load_intraday_data(symbol, period=period, interval=interval)

    st.caption(note)
    if raw.empty:
        st.warning(note)
        st.info("Check the ticker format. Examples: RELIANCE.NS for NSE, TCS.NS for NSE, or AAPL for a US listing.")
        return

    df = calculate_intraday_indicators(raw)
    latest = df.iloc[-1]
    previous_close = float(df.iloc[-2]["Close"]) if len(df) > 1 else float(latest["Open"])
    change = float(latest["Close"] - previous_close)
    change_pct = (change / previous_close * 100) if previous_close else 0.0
    cur = _currency_for_symbol(symbol, currency)
    trend, trend_state = _trend_label(latest)
    alignment = _technical_alignment(df)

    timestamp_col = "Datetime" if "Datetime" in df.columns else "Date" if "Date" in df.columns else None
    if timestamp_col:
        last_time = pd.to_datetime(df[timestamp_col].iloc[-1], errors="coerce")
        if pd.notna(last_time):
            st.caption(f"Latest returned candle: {last_time.strftime('%d %b %Y, %H:%M')} · {len(df)} candles loaded")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Latest price", f"{cur}{latest['Close']:,.2f}", f"{change:+.2f} ({change_pct:+.2f}%)")
    c2.metric("RSI (14)", f"{latest['RSI 14']:.1f}")
    c3.metric("VWAP", f"{cur}{latest['VWAP']:,.2f}")
    c4.metric("Volume", f"{latest['Volume']:,.0f}")

    st.markdown("#### Intraday price chart")
    chart_data = df.set_index(timestamp_col) if timestamp_col else df
    st.line_chart(chart_data[["Close", "EMA 9", "EMA 20", "VWAP"]], use_container_width=True)

    st.markdown("#### Session snapshot")
    session_high = float(df["High"].max())
    session_low = float(df["Low"].min())
    first_open = float(df["Open"].iloc[0])
    session_change = ((float(latest["Close"]) / first_open) - 1) * 100 if first_open else 0
    a, b, c = st.columns(3)
    a.metric("Loaded-period high", f"{cur}{session_high:,.2f}")
    b.metric("Loaded-period low", f"{cur}{session_low:,.2f}")
    c.metric("Change from first candle", f"{session_change:+.2f}%")

    st.markdown("#### Technical reading")
    st.metric("Multi-factor alignment (not accuracy)", alignment["label"],
              f"Net factor score: {alignment['score']:+d} / 4")
    if trend_state == "success":
        st.success(trend)
    elif trend_state == "error":
        st.error(trend)
    else:
        st.warning(trend)

    rsi = float(latest["RSI 14"])
    if rsi >= 70:
        rsi_text = "RSI is in a traditionally high zone; this alone does not confirm a reversal."
    elif rsi <= 30:
        rsi_text = "RSI is in a traditionally low zone; this alone does not confirm a rebound."
    else:
        rsi_text = "RSI is between the commonly watched 30 and 70 levels."

    price_vwap = "above" if latest["Close"] >= latest["VWAP"] else "below"
    ema_alignment = "above" if latest["EMA 9"] >= latest["EMA 20"] else "below"
    for factor_name, factor_text in alignment["factors"]:
        st.write(f"- **{factor_name}:** {factor_text}")
    st.caption("The factor score describes current indicator agreement only. It is not a probability, backtested hit rate, or forecast of the next move.")
    st.caption("These are indicator observations, not buy/sell signals or a forecast of the closing price.")

    with st.expander("View latest indicator values"):
        cols = [c for c in ["Open", "High", "Low", "Close", "Volume", "EMA 9", "EMA 20", "RSI 14", "VWAP", "Bar Change %"] if c in df.columns]
        st.dataframe(df[cols].tail(15).iloc[::-1], use_container_width=True, hide_index=True)

    st.info("Provider data can be delayed, revised, or missing. When the market is closed, this page shows the latest intraday candles the provider returns—not a guaranteed live feed.")
