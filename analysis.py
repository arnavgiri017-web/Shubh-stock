"""Transparent historical indicators and risk statistics for Shubh Stocks."""
from __future__ import annotations

import numpy as np
import pandas as pd


def _clean_close(df: pd.DataFrame) -> pd.Series:
    if df is None or df.empty or "Close" not in df.columns:
        raise ValueError("Price data must contain at least one Close value.")
    close = pd.to_numeric(df["Close"], errors="coerce").replace([np.inf, -np.inf], np.nan)
    if close.dropna().empty or (close.dropna() <= 0).any():
        raise ValueError("Close prices must contain positive finite values.")
    return close


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy with SMA, Wilder-style RSI, MACD, returns and drawdown."""
    if df is None or df.empty:
        raise ValueError("Cannot calculate indicators without price history.")
    out = df.copy()
    close = _clean_close(out)
    out["Close"] = close
    for n in (20, 50, 200):
        out[f"SMA{n}"] = close.rolling(n, min_periods=n).mean()

    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    rsi = rsi.mask((loss == 0) & (gain > 0), 100)
    rsi = rsi.mask((gain == 0) & (loss > 0), 0)
    rsi = rsi.mask((gain == 0) & (loss == 0), 50)
    out["RSI14"] = rsi.clip(0, 100)

    ema12 = close.ewm(span=12, adjust=False, min_periods=12).mean()
    ema26 = close.ewm(span=26, adjust=False, min_periods=26).mean()
    out["MACD"] = ema12 - ema26
    out["MACD_signal"] = out["MACD"].ewm(span=9, adjust=False, min_periods=9).mean()
    out["DailyReturn"] = close.pct_change()
    out["Drawdown"] = close / close.cummax() - 1
    return out


def calculate_risk(df: pd.DataFrame, periods_per_year: int = 252) -> dict:
    """Calculate historical risk measures for the supplied bar frequency."""
    close = _clean_close(df)
    returns = close.pct_change().replace([np.inf, -np.inf], np.nan).dropna()
    if returns.empty:
        return {"volatility": 0.0, "max_drawdown": 0.0, "best_day": 0.0, "worst_day": 0.0}
    annualizer = max(1, int(periods_per_year))
    volatility = float(returns.std(ddof=1) * np.sqrt(annualizer) * 100) if len(returns) > 1 else 0.0
    drawdown = (close / close.cummax() - 1).min() * 100
    return {
        "volatility": volatility,
        "max_drawdown": float(drawdown),
        "best_day": float(returns.max() * 100),
        "worst_day": float(returns.min() * 100),
    }


def build_technical_summary(df: pd.DataFrame) -> dict:
    """Build an explainable indicator tally; it is not a forecast or trade signal."""
    if df is None or df.empty:
        return {
            "bias": "Insufficient data", "bullish_signals": 0,
            "bearish_signals": 0, "evidence": ["No price history is available."],
        }
    row = df.iloc[-1]
    evidence = []
    bullish = bearish = 0

    if pd.notna(row.get("SMA20")) and pd.notna(row.get("SMA50")):
        if row["SMA20"] > row["SMA50"]:
            bullish += 1
            evidence.append("SMA 20 is above SMA 50, indicating positive short-to-medium-term trend structure.")
        elif row["SMA20"] < row["SMA50"]:
            bearish += 1
            evidence.append("SMA 20 is below SMA 50, indicating weaker short-to-medium-term trend structure.")
        else:
            evidence.append("SMA 20 and SMA 50 are equal; this comparison is neutral.")
    if pd.notna(row.get("SMA200")):
        if row["Close"] > row["SMA200"]:
            bullish += 1
            evidence.append("Price is above SMA 200, a commonly watched long-term trend filter.")
        elif row["Close"] < row["SMA200"]:
            bearish += 1
            evidence.append("Price is below SMA 200, suggesting the long-term trend filter is not positive.")
        else:
            evidence.append("Price is equal to SMA 200; this comparison is neutral.")
    rsi = row.get("RSI14", np.nan)
    if pd.notna(rsi):
        if rsi >= 70:
            bearish += 1
            evidence.append(f"RSI is {rsi:.1f}, in a commonly used high zone; this does not by itself predict a reversal.")
        elif rsi <= 30:
            bullish += 1
            evidence.append(f"RSI is {rsi:.1f}, in a commonly used low zone; this does not by itself predict a rebound.")
        else:
            evidence.append(f"RSI is {rsi:.1f}, between the common 30/70 reference levels.")

    macd, signal = row.get("MACD", np.nan), row.get("MACD_signal", np.nan)
    if pd.notna(macd) and pd.notna(signal):
        if macd > signal:
            bullish += 1
            evidence.append("MACD is above its signal line, indicating positive momentum by this indicator.")
        elif macd < signal:
            bearish += 1
            evidence.append("MACD is below its signal line, indicating weaker momentum by this indicator.")
        else:
            evidence.append("MACD equals its signal line; this comparison is neutral.")

    bias = (
        "Bullish bias" if bullish >= bearish + 2
        else "Bearish bias" if bearish >= bullish + 2
        else "Mixed / neutral"
    )
    if not evidence:
        evidence.append("There is not yet enough history to calculate the selected indicators.")
    return {"bias": bias, "bullish_signals": bullish, "bearish_signals": bearish, "evidence": evidence}
