"""Explainable next-session price estimate for Shubh Stocks.

Uses completed daily OHLCV bars only. Estimates are statistical references,
not guarantees, probabilities, or instructions to trade.
"""
from datetime import datetime, time
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import streamlit as st

MARKET_CLOCKS = {
    "india": ("Asia/Kolkata", time(15, 45)),
    "us": ("America/New_York", time(16, 15)),
}


def _market_key(symbol, market=None):
    if market:
        return "india" if str(market).lower().startswith("india") else "us"
    return "india" if str(symbol).upper().endswith((".NS", ".BO")) else "us"


def _clean_ohlcv(data):
    if data is None or data.empty:
        return pd.DataFrame()
    x = data.copy()
    x.columns = [str(c).title() for c in x.columns]
    required = ["Open", "High", "Low", "Close"]
    if any(c not in x.columns for c in required):
        return pd.DataFrame()
    if "Volume" not in x:
        x["Volume"] = np.nan
    x = x[["Open", "High", "Low", "Close", "Volume"]]
    for c in x.columns:
        x[c] = pd.to_numeric(x[c], errors="coerce")
    x = x.replace([np.inf, -np.inf], np.nan).dropna(subset=required)
    x = x[(x[required] > 0).all(axis=1)]
    x = x[~x.index.duplicated(keep="last")].sort_index()
    valid = ((x["High"] >= x[["Open", "Close", "Low"]].max(axis=1)) &
             (x["Low"] <= x[["Open", "Close", "High"]].min(axis=1)))
    return x.loc[valid]


def _completed_bars(data, symbol, market=None):
    x = _clean_ohlcv(data)
    if x.empty:
        return x, "No valid OHLCV data was returned."
    tz_name, close_buffer = MARKET_CLOCKS[_market_key(symbol, market)]
    now = datetime.now(ZoneInfo(tz_name))
    last_date = pd.Timestamp(x.index[-1]).date()
    if last_date == now.date() and now.time() < close_buffer:
        x = x.iloc[:-1]
        note = "Today's daily candle was excluded because the exchange session may still be forming."
    else:
        note = "Uses the latest provider bar treated as completed. Provider delays or corrections are possible."
    return x, note


def _rsi(close, n=14):
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/n, adjust=False, min_periods=n).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/n, adjust=False, min_periods=n).mean()
    rs = gain / loss.replace(0, np.nan)
    out = 100 - 100 / (1 + rs)
    out = out.mask((loss == 0) & (gain > 0), 100)
    out = out.mask((gain == 0) & (loss > 0), 0)
    return out


def _features(x):
    x = x.copy()
    c = x["Close"]
    for n in (20, 50, 200):
        x[f"SMA{n}"] = c.rolling(n, min_periods=n).mean()
    x["RSI14"] = _rsi(c)
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    x["MACD"] = macd
    x["MACDSignal"] = macd.ewm(span=9, adjust=False).mean()
    tr = pd.concat([x["High"] - x["Low"], (x["High"] - c.shift()).abs(),
                    (x["Low"] - c.shift()).abs()], axis=1).max(axis=1)
    x["ATR14"] = tr.ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    x["Return"] = c.pct_change()
    x["VolAvg20"] = x["Volume"].rolling(20, min_periods=10).mean()
    x["RelVol"] = x["Volume"] / x["VolAvg20"].replace(0, np.nan)
    return x


def _levels(x, price):
    recent = x.tail(90)
    h, lo = recent["High"], recent["Low"]
    ph = h[(h > h.shift(1)) & (h > h.shift(2)) & (h > h.shift(-1)) & (h > h.shift(-2))]
    pl = lo[(lo < lo.shift(1)) & (lo < lo.shift(2)) & (lo < lo.shift(-1)) & (lo < lo.shift(-2))]
    above, below = ph[ph > price], pl[pl < price]
    resistance = float(above.min()) if not above.empty else float(x["High"].tail(20).max())
    support = float(below.max()) if not below.empty else float(x["Low"].tail(20).min())
    if resistance <= price:
        resistance = float(x["High"].tail(20).max())
    if support >= price:
        support = float(x["Low"].tail(20).min())
    return support, resistance


def _forecast_from_history(history):
    """One-step forecast using only history supplied; no future rows are read."""
    close = history["Close"].astype(float)
    last = float(close.iloc[-1])
    returns = close.pct_change().dropna()
    if len(returns) < 20:
        return None
    recent_mean = float(returns.tail(20).mean())
    recent_momentum = float(close.pct_change(5).iloc[-1]) if len(close) >= 6 else 0.0
    sma20 = float(close.rolling(20).mean().iloc[-1])
    sma50 = float(close.rolling(50).mean().iloc[-1]) if len(close) >= 50 else sma20
    trend_component = np.clip((last / sma20 - 1), -0.04, 0.04) if sma20 else 0.0
    momentum_component = np.clip(recent_momentum / 5.0, -0.01, 0.01)
    drift = 0.25 * recent_mean + 0.20 * trend_component + 0.15 * momentum_component
    # Shrink the noisy historical drift so the estimate stays conservative.
    drift = float(np.clip(drift, -0.025, 0.025))
    predicted = last * (1 + drift)
    tr = pd.concat([history["High"] - history["Low"],
                    (history["High"] - close.shift()).abs(),
                    (history["Low"] - close.shift()).abs()], axis=1).max(axis=1)
    atr = float(tr.ewm(alpha=1/14, adjust=False, min_periods=14).mean().iloc[-1])
    daily_sigma = float(returns.tail(20).std(ddof=1))
    # Blend ATR and realised daily volatility; floor avoids false precision in very quiet data.
    half_width = max(0.80 * atr, last * daily_sigma * 0.80, last * 0.003) if np.isfinite(atr) and np.isfinite(daily_sigma) else last * 0.015
    return {"predicted": predicted, "low": max(0.01, predicted-half_width),
            "high": predicted+half_width, "drift_pct": drift*100,
            "atr": atr, "sigma_pct": daily_sigma*100,
            "sma20": sma20, "sma50": sma50}


def _backtest(x, max_samples=120):
    """Rolling one-day-ahead test. Each forecast sees only earlier rows."""
    start = max(60, len(x) - max_samples - 1)
    actuals, preds, actual_dirs, pred_dirs = [], [], [], []
    for i in range(start, len(x)):
        hist = x.iloc[:i]
        fc = _forecast_from_history(hist)
        if fc is None:
            continue
        prev_close = float(hist["Close"].iloc[-1])
        actual = float(x["Close"].iloc[i])
        predicted = float(fc["predicted"])
        actuals.append(actual)
        preds.append(predicted)
        actual_dirs.append(np.sign(actual / prev_close - 1))
        pred_dirs.append(np.sign(predicted / prev_close - 1))
    if not actuals:
        return {"n": 0}
    actuals, preds = np.asarray(actuals), np.asarray(preds)
    errors = np.abs(preds / actuals - 1) * 100
    # Direction accuracy excludes unchanged sessions to avoid arbitrary zero labels.
    ad, pdirection = np.asarray(actual_dirs), np.asarray(pred_dirs)
    mask = ad != 0
    directional = float(np.mean(ad[mask] == pdirection[mask]) * 100) if mask.any() else np.nan
    return {"n": len(actuals), "mae_pct": float(np.mean(errors)),
            "median_error_pct": float(np.median(errors)),
            "directional_accuracy": directional}


def analyse_next_session(data, symbol, market=None, data_source="Yahoo Finance"):
    if str(data_source).lower() == "demo":
        return {"ok": False, "message": "Forecasting is disabled for synthetic demo data."}
    x, candle_note = _completed_bars(data, symbol, market)
    if x.empty:
        return {"ok": False, "message": "No valid daily OHLCV data is available."}
    if len(x) < 60:
        return {"ok": False, "message": f"Only {len(x)} completed daily bars are available. At least 60 are required for this estimator."}
    x = _features(x)
    r = x.iloc[-1]
    close = float(r["Close"])
    forecast = _forecast_from_history(x)
    if forecast is None:
        return {"ok": False, "message": "Not enough clean daily returns to estimate a range."}
    support, resistance = _levels(x, close)
    rsi = float(r["RSI14"]) if pd.notna(r["RSI14"]) else np.nan
    macd = float(r["MACD"]) if pd.notna(r["MACD"]) else np.nan
    signal = float(r["MACDSignal"]) if pd.notna(r["MACDSignal"]) else np.nan
    relvol = float(r["RelVol"]) if pd.notna(r["RelVol"]) else np.nan
    score, evidence = 0, []
    if close > forecast["sma20"] > forecast["sma50"]:
        score += 2; evidence.append("Close > SMA 20 > SMA 50: positive short/medium trend alignment.")
    elif close < forecast["sma20"] < forecast["sma50"]:
        score -= 2; evidence.append("Close < SMA 20 < SMA 50: negative short/medium trend alignment.")
    else:
        evidence.append("Price and moving averages are mixed; trend alignment is not decisive.")
    if pd.notna(r["SMA200"]):
        score += 1 if close > float(r["SMA200"]) else -1
        evidence.append("Price is above SMA 200." if close > float(r["SMA200"]) else "Price is below SMA 200.")
    if np.isfinite(macd) and np.isfinite(signal):
        score += 1 if macd > signal else -1
        evidence.append("MACD is above its signal line." if macd > signal else "MACD is below its signal line.")
    if np.isfinite(rsi):
        if rsi >= 70: evidence.append(f"RSI {rsi:.1f}: high momentum; not an automatic reversal signal.")
        elif rsi <= 30: evidence.append(f"RSI {rsi:.1f}: low momentum; not automatic rebound confirmation.")
        elif rsi >= 55: score += 1; evidence.append(f"RSI {rsi:.1f}: moderately positive momentum.")
        elif rsi <= 45: score -= 1; evidence.append(f"RSI {rsi:.1f}: moderately weak momentum.")
        else: evidence.append(f"RSI {rsi:.1f}: near the middle of its usual range.")
    if np.isfinite(relvol): evidence.append(f"Latest volume is {relvol:.2f}× its 20-session average.")
    trend = "Positive technical alignment" if score >= 3 else "Negative technical alignment" if score <= -3 else "Mixed / neutral alignment"
    prev_close = float(x["Close"].iloc[-2])
    day_change = (close / prev_close - 1) * 100
    tz_name, _ = MARKET_CLOCKS[_market_key(symbol, market)]
    today = datetime.now(ZoneInfo(tz_name)).date()
    bar_date = pd.Timestamp(x.index[-1]).date()
    age = (today - bar_date).days
    backtest = _backtest(x)
    warnings = ["This is a conservative statistical estimate, not a trained AI forecast or a probability of direction.",
                "Unexpected news, market gaps, events, liquidity and provider errors can move prices outside the estimated range."]
    if age > 5: warnings.append(f"Latest completed bar is {age} calendar days old; verify provider freshness and exchange holidays.")
    if len(x) < 200: warnings.append("Fewer than 200 completed bars: long-term trend context is limited.")
    if backtest.get("n", 0) < 30: warnings.append("Fewer than 30 out-of-sample test sessions; historical performance is highly uncertain.")
    return {"ok": True, "symbol": symbol, "bar_date": bar_date, "bars": len(x),
            "close": close, "day_change": day_change, "support": support, "resistance": resistance,
            "support_gap": (close-support)/close*100, "resistance_gap": (resistance-close)/close*100,
            "rsi": rsi, "atr": forecast["atr"], "atr_pct": forecast["atr"]/close*100,
            "vol20": forecast["sigma_pct"]*np.sqrt(252), "daily_vol": forecast["sigma_pct"],
            "relvol": relvol, "trend": trend, "score": score, "evidence": evidence,
            "estimate": forecast["predicted"], "range_low": forecast["low"],
            "range_high": forecast["high"], "estimated_change": forecast["drift_pct"],
            "backtest": backtest, "candle_note": candle_note, "warnings": warnings}


def render_tomorrow_prep(data, symbol, currency="₹", market=None, data_source="Yahoo Finance"):
    st.subheader("Tomorrow's Market Prep")
    st.caption("A one-session price estimate and conditional scenarios based only on completed daily data.")
    a = analyse_next_session(data, symbol, market, data_source)
    if not a["ok"]:
        st.warning(a["message"])
        return
    st.caption(f"{a['symbol']} · Last completed candle: {a['bar_date']:%d %b %Y} · {a['bars']:,} daily bars")
    st.info(a["candle_note"])

    st.markdown("### Tomorrow's estimated price")
    p1, p2, p3 = st.columns(3)
    p1.metric("Estimated low", f"{currency}{a['range_low']:,.2f}")
    p2.metric("Estimated close", f"{currency}{a['estimate']:,.2f}", f"{a['estimated_change']:+.2f}% vs last close")
    p3.metric("Estimated high", f"{currency}{a['range_high']:,.2f}")
    st.caption("The range is a model-based planning estimate, not a guaranteed high/low or a target. Actual prices can fall outside it.")

    st.markdown("### Market risk & context")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Last completed close", f"{currency}{a['close']:,.2f}")
    c2.metric("Previous session", f"{a['day_change']:+.2f}%")
    c3.metric("RSI (14)", f"{a['rsi']:.1f}" if np.isfinite(a['rsi']) else "N/A")
    c4.metric("20-session annualized volatility", f"{a['vol20']:.1f}%" if np.isfinite(a['vol20']) else "N/A")

    st.markdown("### Technical conclusion")
    st.markdown(f"**{a['trend']}**")
    for item in a["evidence"]: st.write(f"• {item}")
    l1, l2, l3 = st.columns(3)
    l1.metric("Support reference", f"{currency}{a['support']:,.2f}", f"{a['support_gap']:.2f}% below close")
    l2.metric("Last close", f"{currency}{a['close']:,.2f}")
    l3.metric("Resistance reference", f"{currency}{a['resistance']:,.2f}", f"{a['resistance_gap']:.2f}% above close")

    st.markdown("### Conditional scenarios")
    bull, bear, side = st.columns(3)
    with bull:
        st.markdown("**Bullish condition**")
        st.write(f"A completed close above resistance ({currency}{a['resistance']:,.2f}) would strengthen the upside case; volume confirmation matters.")
    with bear:
        st.markdown("**Bearish condition**")
        st.write(f"A completed close below support ({currency}{a['support']:,.2f}) would strengthen the downside case.")
    with side:
        st.markdown("**Sideways condition**")
        st.write("If price remains between the reference levels, the range remains intact.")

    st.markdown("### Historical forecast test")
    bt = a["backtest"]
    if bt.get("n", 0):
        b1, b2, b3 = st.columns(3)
        b1.metric("Test sessions", str(bt['n']))
        b2.metric("Average absolute price error", f"{bt['mae_pct']:.2f}%")
        b3.metric("Directional accuracy", f"{bt['directional_accuracy']:.1f}%" if np.isfinite(bt['directional_accuracy']) else "N/A")
        st.caption("Rolling historical test: each estimate uses only earlier sessions. Results are historical, sample-dependent and not a guarantee of future accuracy.")
    else:
        st.info("Not enough history to calculate a meaningful rolling test yet.")

    st.markdown("### Final analyst conclusion")
    st.write(f"Using the last completed close of {currency}{a['close']:,.2f}, the model's central estimate is {currency}{a['estimate']:,.2f}, with a broad historical range reference of {currency}{a['range_low']:,.2f}–{currency}{a['range_high']:,.2f}. The technical picture is {a['trend'].lower()}. Treat this as an uncertain scenario estimate, not a promise about tomorrow's price.")
    with st.expander("Method, risk notes & limitations"):
        st.write("The central estimate shrinks recent average return, short-term momentum and moving-average trend toward zero. The range blends ATR and recent realised volatility. The report also checks SMA 20/50/200, RSI 14, MACD, relative volume and recent swing levels.")
        st.write("The historical test is a simple rolling one-session backtest of the same estimator. It is not proof of a profitable strategy and does not account for fees, slippage, taxes, news or market impact.")
        for warning in a["warnings"]: st.warning(warning)
    st.caption("Educational analysis only · Not investment advice · No real orders are placed.")
