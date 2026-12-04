import re
import numpy as np
import pandas as pd


INDIA_EXCHANGES = {"NSI", "BSE", "NSE"}
US_EXCHANGES = {"NMS", "NGM", "NCM", "NYQ", "ASE", "NASDAQ", "NYSE"}


def _normalise_symbol(value: str) -> str:
    """Clean a user-entered ticker without changing its exchange suffix."""
    return str(value or "").strip().upper().replace(" ", "")


def search_companies(query: str, market: str = "India"):
    """
    Search Yahoo Finance for company names or ticker symbols.

    Returns a list of dictionaries containing symbol, name, exchange and type.
    Results are ranked toward the requested market when possible.
    """
    query = str(query or "").strip()
    if not query:
        return []

    try:
        import yfinance as yf

        market_hint = "India NSE" if str(market).lower().startswith("india") else "US stock"
        search = yf.Search(f"{query} {market_hint}", max_results=12, news_count=0)
        quotes = getattr(search, "quotes", None) or []

        results = []
        seen = set()

        for item in quotes:
            quote_type = str(item.get("quoteType", "")).upper()
            if quote_type and quote_type not in {"EQUITY"}:
                continue

            symbol = str(item.get("symbol", "")).strip().upper()
            if not symbol or symbol in seen:
                continue

            exchange = str(
                item.get("exchange") or item.get("exchDisp") or ""
            ).strip()
            name = str(
                item.get("longname") or item.get("shortname") or symbol
            ).strip()

            # Keep results aligned with the market selected in the app.
            if str(market).lower().startswith("india"):
                if not (symbol.endswith((".NS", ".BO")) or exchange.upper() in INDIA_EXCHANGES):
                    continue
            else:
                if symbol.endswith((".NS", ".BO")):
                    continue

            seen.add(symbol)
            results.append({
                "symbol": symbol,
                "name": name,
                "exchange": exchange or "Yahoo Finance",
                "quote_type": quote_type or "EQUITY",
            })

        return results[:10]

    except Exception:
        # Search may be unavailable even when direct ticker history works.
        return []


def resolve_symbol(symbol_or_name: str, market: str = None) -> str:
    """
    Resolve a ticker or company name to a Yahoo Finance symbol.

    Explicit ticker formats (for example RELIANCE.NS or AAPL) are kept.
    Company-name searches use Yahoo Finance search results.
    """
    raw = str(symbol_or_name or "").strip()
    if not raw:
        return ""

    cleaned = _normalise_symbol(raw)

    # Explicit exchange suffix or ticker-like input: don't reinterpret it.
    if "." in cleaned or re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,9}", cleaned):
        # For plain words such as GRAPHITE, try company lookup first.
        # Common short ticker forms remain valid if lookup finds nothing.
        if "." in cleaned or len(cleaned) <= 5:
            if market:
                matches = search_companies(raw, market)
                if matches:
                    return matches[0]["symbol"]
            return cleaned

    if market:
        matches = search_companies(raw, market)
        if matches:
            return matches[0]["symbol"]

    matches = search_companies(raw, "India")
    if matches:
        return matches[0]["symbol"]
    matches = search_companies(raw, "US")
    if matches:
        return matches[0]["symbol"]

    return cleaned


def load_stock_data(
    symbol: str,
    period: str = "10y",
    interval: str = "1d",
    market: str = None,
):
    """
    Return (DataFrame, source_name, note).

    Accepts either a Yahoo Finance ticker or a company name. Company-name
    resolution is best-effort and depends on Yahoo Finance search availability.
    """
    try:
        import yfinance as yf

        resolved_symbol = resolve_symbol(symbol, market)
        if not resolved_symbol:
            return pd.DataFrame(), "Yahoo Finance", "Enter a company name or ticker symbol."

        ticker = yf.Ticker(resolved_symbol)
        data = ticker.history(period=period, interval=interval, auto_adjust=True)

        if data is None or data.empty:
            return (
                pd.DataFrame(),
                "Yahoo Finance",
                f"No data found for {symbol} (resolved as {resolved_symbol}). Check the company name or ticker.",
            )

        data = data.rename(columns={c: c.title() for c in data.columns})
        required = ["Open", "High", "Low", "Close", "Volume"]
        if not all(c in data.columns for c in required):
            return (
                pd.DataFrame(),
                "Yahoo Finance",
                "The provider response did not include all required OHLCV columns.",
            )

        data = data[required].copy()
        for column in required:
            data[column] = pd.to_numeric(data[column], errors="coerce")
        data = data.replace([np.inf, -np.inf], np.nan)
        data = data.dropna(subset=["Open", "High", "Low", "Close"])
        data = data[(data[["Open", "High", "Low", "Close"]] > 0).all(axis=1)]
        data.index = pd.to_datetime(data.index)
        if getattr(data.index, "tz", None) is not None:
            data.index = data.index.tz_localize(None)
        data = data[~data.index.duplicated(keep="last")].sort_index()

        # Reject malformed candles instead of plotting impossible OHLC ranges.
        valid_ohlc = (
            (data["High"] >= data[["Open", "Close", "Low"]].max(axis=1))
            & (data["Low"] <= data[["Open", "Close", "High"]].min(axis=1))
        )
        data = data.loc[valid_ohlc]
        if data.empty:
            return pd.DataFrame(), "Yahoo Finance", "The provider returned no valid OHLC price bars."

        data["Volume"] = data["Volume"].fillna(0).clip(lower=0)

        note = (
            "Historical data is provider-sourced and may be delayed, incomplete, "
            "or subject to provider terms."
        )
        if resolved_symbol != _normalise_symbol(symbol):
            note = f"Matched “{symbol}” to {resolved_symbol}. " + note

        return data, "Yahoo Finance (yfinance)", note

    except ImportError:
        return (
            demo_data(),
            "demo",
            "Install yfinance and ensure internet access for provider data. Synthetic demo values are shown instead.",
        )
    except Exception as exc:
        return pd.DataFrame(), "Yahoo Finance", f"Could not retrieve data: {exc}"


def get_company_logo(symbol: str):
    """
    Best-effort company logo URL from Yahoo Finance metadata.

    Logo availability varies by company and provider. Returns None when absent.
    """
    try:
        import yfinance as yf

        info = yf.Ticker(_normalise_symbol(symbol)).get_info()
        return info.get("logo_url") or None
    except Exception:
        return None


def demo_data():
    """Clearly synthetic fallback so the UI can be previewed offline."""
    rng = np.random.default_rng(42)
    idx = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=900)
    returns = rng.normal(0.00035, 0.014, len(idx))
    close = 100 * np.exp(np.cumsum(returns))
    open_ = close * (1 + rng.normal(0, 0.004, len(idx)))
    high = np.maximum(open_, close) * (1 + rng.uniform(0, 0.012, len(idx)))
    low = np.minimum(open_, close) * (1 - rng.uniform(0, 0.012, len(idx)))
    volume = rng.integers(100_000, 3_000_000, len(idx))
    return pd.DataFrame(
        {
            "Open": open_,
            "High": high,
            "Low": low,
            "Close": close,
            "Volume": volume,
        },
        index=idx,
    )


def get_market_options():
    return {
        "India": ["RELIANCE.NS", "TCS.NS", "INFY.NS"],
        "US": ["AAPL", "MSFT", "NVDA"],
    }
