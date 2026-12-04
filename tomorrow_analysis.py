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


def _forecast_from_history(history, model="adaptive"):
    """One-step estimate using history only; model is selected from prior validation."""
    close = history["Close"].astype(float)
    last = float(close.iloc[-1])
    returns = close.pct_change().dropna()
    if len(returns) < 20:
        return None

    mean5 = float(returns.tail(5).mean())
    mean20 = float(returns.tail(20).mean())
    mean60 = float(returns.tail(60).mean())
    sma20 = float(close.rolling(20).mean().iloc[-1])
    sma50 = float(close.rolling(50).mean().iloc[-1]) if len(close) >= 50 else sma20
    trend = float(np.clip(last / sma20 - 1, -0.04, 0.04)) if sma20 else 0.0
    momentum = float(np.clip(close.pct_change(5).iloc[-1] / 5.0, -0.01, 0.01))

    # Small, deliberately conservative candidate set. "flat" is the no-change baseline.
    drifts = {
        "flat": 0.0,
        "mean_5": float(np.clip(0.35 * mean5, -0.02, 0.02)),
        "mean_20": float(np.clip(0.35 * mean20, -0.02, 0.02)),
        "trend_momentum": float(np.clip(0.20 * mean20 + 0.20 * trend + 0.10 * momentum, -0.02, 0.02)),
        "multi_horizon": float(np.clip(0.15 * mean5 + 0.20 * mean20 + 0.10 * mean60 + 0.10 * trend, -0.02, 0.02)),
    }
    drift = drifts.get(model, drifts["flat"])
    predicted = last * (1 + drift)

    tr = pd.concat([history["High"] - history["Low"],
                    (history["High"] - close.shift()).abs(),
                    (history["Low"] - close.shift()).abs()], axis=1).max(axis=1)
    atr = float(tr.ewm(alpha=1/14, adjust=False, min_periods=14).mean().iloc[-1])
    daily_sigma = float(returns.tail(20).std(ddof=1))
    if not np.isfinite(atr):
        atr = last * 0.015
    if not np.isfinite(daily_sigma):
        daily_sigma = 0.015
    # Calibrate the next-session full-candle envelope from prior observed excursions.
    # Every observation uses only a previous close and its following completed candle.
    previous_close = close.shift(1)
    up_excursion = (history["High"] / previous_close - 1).replace([np.inf, -np.inf], np.nan)
    down_excursion = (1 - history["Low"] / previous_close).replace([np.inf, -np.inf], np.nan)
    full_excursion = pd.concat([up_excursion, down_excursion], axis=1).max(axis=1)
    calibrated = full_excursion.dropna().tail(120)
    empirical_width = float(calibrated.quantile(0.80)) if len(calibrated) >= 30 else np.nan
    # Keep a volatility floor so a quiet sample does not create an implausibly narrow band.
    volatility_floor = max(0.75 * atr / last, 0.75 * daily_sigma, 0.003)
    half_width_pct = max(empirical_width if np.isfinite(empirical_width) else 0.0,
                         volatility_floor)
    half_width = last * half_width_pct
    return {"predicted": predicted, "low": max(0.01, last-half_width),
            "high": last+half_width, "drift_pct": drift*100,
            "atr": atr, "sigma_pct": daily_sigma*100,
            "range_width_pct": half_width_pct*100,
            "range_observations": int(len(calibrated)),
            "sma20": sma20, "sma50": sma50, "model": model}


def _select_model(history, validation_window=60):
    """Choose among a few simple candidates using only prior walk-forward errors."""
    candidates = ("flat", "mean_5", "mean_20", "trend_momentum", "multi_horizon")
    start = max(60, len(history) - validation_window)
    errors = {name: [] for name in candidates}
    for i in range(start, len(history)):
        prior = history.iloc[:i]
        actual = float(history["Close"].iloc[i])
        for name in candidates:
            fc = _forecast_from_history(prior, name)
            if fc is not None and actual > 0:
                errors[name].append(abs(fc["predicted"] / actual - 1) * 100)
    # Avoid selecting a model from a tiny sample. Flat is a conservative fallback.
    eligible = {name: float(np.mean(values)) for name, values in errors.items() if len(values) >= 20}
    if not eligible:
        return "flat"
    return min(eligible, key=eligible.get)


def _adaptive_forecast(history):
    chosen = _select_model(history)
    forecast = _forecast_from_history(history, chosen)
    if forecast is not None:
        forecast["validation_model"] = chosen
    return forecast

def _backtest(x, max_samples=120):
    """Walk-forward test; model selection and forecasts use only earlier rows."""
    start = max(80, len(x) - max_samples)
    actuals, preds, actual_dirs, pred_dirs = [], [], [], []
    baseline_preds, lows, highs, actual_lows, actual_highs, models = [], [], [], [], [], []
    for i in range(start, len(x)):
        hist = x.iloc[:i]
        fc = _adaptive_forecast(hist)
        if fc is None:
            continue
        prev_close = float(hist["Close"].iloc[-1])
        actual = float(x["Close"].iloc[i])
        actual_low = float(x["Low"].iloc[i])
        actual_high = float(x["High"].iloc[i])
        actuals.append(actual)
        preds.append(float(fc["predicted"]))
        baseline_preds.append(prev_close)
        lows.append(float(fc["low"]))
        highs.append(float(fc["high"]))
        actual_lows.append(actual_low)
        actual_highs.append(actual_high)
        models.append(fc.get("model", "flat"))
        actual_dirs.append(np.sign(actual / prev_close - 1))
        pred_dirs.append(np.sign(fc["predicted"] / prev_close - 1))
    if not actuals:
        return {"n": 0}
    actuals, preds = np.asarray(actuals), np.asarray(preds)
    baseline_preds = np.asarray(baseline_preds)
    errors = np.abs(preds / actuals - 1) * 100
    baseline_errors = np.abs(baseline_preds / actuals - 1) * 100
    ad, pdirection = np.asarray(actual_dirs), np.asarray(pred_dirs)
    mask = ad != 0
    directional = float(np.mean(ad[mask] == pdirection[mask]) * 100) if mask.any() else np.nan
    range_coverage = float(np.mean((np.asarray(actual_lows) >= np.asarray(lows)) &
                                   (np.asarray(actual_highs) <= np.asarray(highs))) * 100)
    return {"n": len(actuals), "mae_pct": float(np.mean(errors)),
            "median_error_pct": float(np.median(errors)),
            "baseline_mae_pct": float(np.mean(baseline_errors)),
            "directional_accuracy": directional,
            "range_coverage_pct": range_coverage,
            "selected_models": sorted(set(models))}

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
    forecast = _adaptive_forecast(x)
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
            "forecast_model": forecast.get("validation_model", "flat"),
            "range_high": forecast["high"], "estimated_change": forecast["drift_pct"],
            "range_width_pct": forecast.get("range_width_pct", np.nan),
            "range_observations": forecast.get("range_observations", 0),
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
        b2.metric("Adaptive model error", f"{bt['mae_pct']:.2f}%")
        b3.metric("Directional accuracy", f"{bt['directional_accuracy']:.1f}%" if np.isfinite(bt['directional_accuracy']) else "N/A")
        b4, b5, b6 = st.columns(3)
        b4.metric("No-change baseline error", f"{bt['baseline_mae_pct']:.2f}%")
        b5.metric("Full-candle range coverage", f"{bt['range_coverage_pct']:.1f}%")
        b6.metric("Model selected today", a["forecast_model"].replace("_", " ").title())
        if bt["mae_pct"] > bt["baseline_mae_pct"]:
            st.warning("The adaptive estimate underperformed the simple no-change baseline in this test window.")
        st.caption("Walk-forward historical test: each forecast and model selection uses only earlier sessions. The range is calibrated from the trailing 80th percentile of prior full-candle excursions (with an ATR/volatility floor). Coverage is the share of test candles fully contained by the envelope; it is not directional accuracy or a guaranteed probability.")
    else:
        st.info("Not enough history to calculate a meaningful rolling test yet.")

    st.markdown("### Final analyst conclusion")
    st.write(f"Using the last completed close of {currency}{a['close']:,.2f}, the model's central estimate is {currency}{a['estimate']:,.2f}, with a broad historical range reference of {currency}{a['range_low']:,.2f}–{currency}{a['range_high']:,.2f}. The technical picture is {a['trend'].lower()}. Treat this as an uncertain scenario estimate, not a promise about tomorrow's price.")
    with st.expander("Method, risk notes & limitations"):
        st.write("The central estimate selects among a small set of conservative return/trend candidates using prior walk-forward price errors, with a no-change baseline fallback. The full-candle range uses the trailing empirical 80th percentile of prior one-session high/low excursions, subject to an ATR and realised-volatility floor. Its actual historical coverage is measured separately. The model is not trained to promise a target accuracy. The report also checks SMA 20/50/200, RSI 14, MACD, relative volume and recent swing levels.")
        st.write("The historical test is a rolling one-session backtest that re-selects the candidate using only earlier observations and compares price error with a no-change baseline. It is not proof of a profitable strategy and does not account for fees, slippage, taxes, news or market impact.")
        for warning in a["warnings"]: st.warning(warning)
    st.caption("Educational analysis only · Not investment advice · No real orders are placed.")
