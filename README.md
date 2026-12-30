# Shubh Stocks

A dark, Streamlit-based educational stock-research workspace for India and US equities. It brings price charts, explainable technical indicators, historical risk context, market news discovery, research exports and virtual paper trading together.

## Run locally

Requires Python 3.10+.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

Open the local URL Streamlit prints (usually http://localhost:8501).

## Markets and symbols

- India: `RELIANCE.NS`, `TCS.NS`, `INFY.NS`
- US: `AAPL`, `MSFT`, `NVDA`

The symbol field accepts tickers and attempts company-name lookup through Yahoo Finance search. Common Indian companies also have deterministic aliases (including Graphite India, Tata Motors, Tata Steel, Wipro and Bajaj Finance), so those matches do not depend on the search endpoint. Search results for other names depend on provider availability and should be checked before relying on the match.

## Included workspaces

- **Chart Playground:** candlestick and line charts, SMA overlays, volume, RSI, zoom and visible-range controls.
- **AI Technical Analyst:** explainable rule-based indicator summary. It is not a trained predictive AI model.
- **Risk Studio:** annualized volatility, maximum drawdown, best/worst observed bar return and drawdown chart.
- **Tomorrow's Market Prep:** statistical one-session estimate, conditional scenarios and a rolling historical test. This is not a probability or a guarantee.
- **Today's Market Analyst:** provider-available intraday candles, EMA, RSI and session VWAP.
- **Paper Trading:** virtual-only orders with separate INR and USD balances, average-cost positions, realized/unrealized P&L and trade history.
- **Data & Setup:** provider and limitation notes.
- **Research Workspace:** consolidated stock snapshot, interactive price history, technical evidence, historical risk context, and downloadable Markdown and CSV exports.\n- **News Desk:** filter headline discovery by sentiment hint, event category, recency (24 hours / 7 days / all dates), publisher and text.
- **News Desk:** market and company headline discovery, publisher links, event categories, keyword-assisted sentiment hints, and filters. Sentiment tags are not trained predictions or trading signals.

## Data notes

Historical and intraday prices are retrieved through `yfinance` / Yahoo Finance. This is not an exchange-certified or guaranteed real-time feed. Provider access, coverage, delays, adjusted prices and terms can change. The app validates returned OHLC candles and labels synthetic demo data when it is used.

## News limitations

News headlines are collected through Google News RSS search feeds. They are discovery links, not a guarantee of completeness or verification. Sentiment and event tags are keyword-assisted heuristics and can miss negation, context, sarcasm and market expectations. Open the publisher source and verify the publication date before drawing conclusions.

## Paper-trading limitations

Paper accounts are stored in the current Streamlit session. They are not durable accounts and can reset when the session ends or the app restarts. INR and USD cash balances are kept separate, but currency conversion, brokerage, taxes, slippage, market impact, broker integration, and multi-user authentication are not implemented. No real orders are ever sent.

## Testing

Run the core unit tests from the repository root. The suite includes offline checks for ticker aliases, news tagging, paper-order accounting and research exports:

```bash
python -m unittest discover -s tests -v
```

## Important limitations

- Technical summaries and historical estimates are educational references, not investment advice.
- Historical patterns do not guarantee future results. The rolling estimator test is sample-dependent and does not prove a profitable strategy.
- Production use would require licensed market data, robust backend storage, authentication, audit logs, deeper corporate-action handling, and broader automated testing.
