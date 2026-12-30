"""Session-scoped, currency-separated paper-trading utilities.

This module never sends orders to a broker. It only updates an in-memory
simulation stored in Streamlit session state.
"""
from __future__ import annotations

from datetime import datetime
import math

STARTING_CASH = 100_000.0
CURRENCIES = ("INR", "USD")


def currency_for_symbol(symbol: str) -> str:
    return "INR" if str(symbol).upper().strip().endswith((".NS", ".BO")) else "USD"


def ensure_paper_state(state) -> None:
    """Create separate INR/USD accounts and migrate the older single balance."""
    if "cash_by_currency" not in state:
        legacy_cash = state.get("cash", STARTING_CASH)
        try:
            legacy_cash = float(legacy_cash)
        except (TypeError, ValueError):
            legacy_cash = STARTING_CASH
        if not math.isfinite(legacy_cash) or legacy_cash < 0:
            legacy_cash = STARTING_CASH
        state["cash_by_currency"] = {"INR": legacy_cash, "USD": 0.0}
    else:
        balances = dict(state["cash_by_currency"])
        for code in CURRENCIES:
            value = balances.get(code, STARTING_CASH if code == "INR" else 0.0)
            try:
                value = float(value)
            except (TypeError, ValueError):
                value = STARTING_CASH
            balances[code] = value if math.isfinite(value) and value >= 0 else STARTING_CASH
        state["cash_by_currency"] = balances
    if "positions" not in state or not isinstance(state["positions"], dict):
        state["positions"] = {}
    if "trades" not in state or not isinstance(state["trades"], list):
        state["trades"] = []

    # One-time migration from the previous default ₹10,00,000 wallet.
    # Preserve any account that already has positions or a trade journal.
    if state.get("paper_wallet_version") != 2:
        if not state["positions"] and not state["trades"]:
            balances = dict(state["cash_by_currency"])
            if float(balances.get("INR", 0.0)) == 1_000_000.0:
                balances["INR"] = STARTING_CASH
            if float(balances.get("USD", 0.0)) == 1_000_000.0:
                balances["USD"] = 0.0
            state["cash_by_currency"] = balances
        state["paper_wallet_version"] = 2


def account_snapshot(state, currency_code: str) -> dict:
    ensure_paper_state(state)
    code = "INR" if currency_code == "INR" else "USD"
    held = {
        ticker: dict(position)
        for ticker, position in state["positions"].items()
        if position.get("currency", currency_for_symbol(ticker)) == code and int(position.get("qty", 0)) > 0
    }
    market_value = sum(int(p["qty"]) * float(p.get("last_price", p["avg_price"])) for p in held.values())
    unrealized = sum(
        int(p["qty"]) * (float(p.get("last_price", p["avg_price"])) - float(p["avg_price"]))
        for p in held.values()
    )
    cash = float(state["cash_by_currency"][code])
    return {
        "currency": code, "cash": cash, "positions": held,
        "position_count": len(held), "market_value": market_value,
        "unrealized_pnl": unrealized, "portfolio_value": cash + market_value,
    }


def execute_paper_order(state, symbol: str, side: str, quantity: int, price: float,
                        currency_code: str | None = None, reason: str = "", horizon: str = "Not specified") -> tuple[bool, str]:
    """Validate and record a simulated buy/sell. Returns (success, message)."""
    ensure_paper_state(state)
    ticker = str(symbol or "").strip().upper()
    action = str(side or "").strip().upper()
    code = currency_code or currency_for_symbol(ticker)
    code = "INR" if code == "INR" else "USD"
    try:
        qty = int(quantity)
        execution_price = float(price)
    except (TypeError, ValueError, OverflowError):
        return False, "Enter a valid whole-number quantity and price."
    if not ticker:
        return False, "Choose a valid ticker before placing a paper order."
    if action not in {"BUY", "SELL"}:
        return False, "Order side must be Buy or Sell."
    if qty <= 0 or qty != quantity:
        return False, "Quantity must be a positive whole number."
    if not math.isfinite(execution_price) or execution_price <= 0:
        return False, "The reference price is invalid; refresh market data and try again."

    value = qty * execution_price
    positions = dict(state["positions"])
    current = dict(positions.get(ticker, {"qty": 0, "avg_price": 0.0, "last_price": execution_price}))
    balances = dict(state["cash_by_currency"])
    if action == "BUY":
        if value > float(balances[code]) + 1e-9:
            return False, f"Not enough virtual {code} cash for this order."
        old_qty = int(current.get("qty", 0))
        new_qty = old_qty + qty
        old_cost = old_qty * float(current.get("avg_price", 0.0))
        current.update({"qty": new_qty, "avg_price": (old_cost + value) / new_qty, "last_price": execution_price, "currency": code})
        balances[code] = float(balances[code]) - value
        realised = 0.0
    else:
        held_qty = int(current.get("qty", 0))
        if qty > held_qty:
            return False, "You cannot sell more shares than you hold in this paper account."
        realised = (execution_price - float(current["avg_price"])) * qty
        remaining = held_qty - qty
        balances[code] = float(balances[code]) + value
        current.update({"qty": remaining, "last_price": execution_price, "currency": code})
        if remaining:
            positions[ticker] = current
        else:
            positions.pop(ticker, None)

    if action == "BUY":
        positions[ticker] = current
    state["positions"] = positions
    state["cash_by_currency"] = balances
    trades = list(state["trades"])
    trades.append({
        "Time": datetime.now().astimezone().isoformat(timespec="seconds"),
        "Symbol": ticker, "Currency": code, "Side": action, "Qty": qty,
        "Price": execution_price, "Value": value, "Realized P/L": realised,
        "Reason": str(reason).strip()[:240], "Time horizon": str(horizon)[:40],
    })
    state["trades"] = trades
    return True, f"Simulated {action.lower()} recorded in the {code} account."


def reset_paper_accounts(state) -> None:
    state["cash_by_currency"] = {"INR": STARTING_CASH, "USD": 0.0}
    state["positions"] = {}
    state["trades"] = []
    state["paper_wallet_version"] = 2


def trade_reflection(state, symbol: str, side: str, quantity: int, price: float,
                     currency_code: str, reason: str = "") -> list[str]:
    """Return educational portfolio checks; never recommends a trade."""
    ensure_paper_state(state)
    notes = []
    code = "INR" if currency_code == "INR" else "USD"
    value = max(0, int(quantity)) * max(0.0, float(price))
    account = account_snapshot(state, code)
    portfolio_value = max(account["portfolio_value"], 1.0)
    exposure = value / portfolio_value * 100
    if exposure >= 25:
        notes.append(f"Concentration check: this order is about {exposure:.1f}% of the current {code} portfolio value. Consider how much depends on one company.")
    elif exposure >= 10:
        notes.append(f"Position-size check: this order is about {exposure:.1f}% of the current {code} portfolio value.")
    if not str(reason).strip():
        notes.append("Reflection check: add one sentence explaining why you chose this trade and what would make you review that idea.")
    if str(side).upper() == "SELL":
        notes.append("Decision check: record whether this sale follows your original plan or is a reaction to a short-term price move.")
    if not notes:
        notes.append("Good practice: keep a written reason and review the decision later, separately from whether the price went up or down.")
    return notes


def paper_performance_summary(state, currency_code: str) -> dict:
    """Summarise completed simulated sells for one currency account."""
    ensure_paper_state(state)
    code = "INR" if currency_code == "INR" else "USD"
    sells = [
        trade for trade in state["trades"]
        if trade.get("Currency") == code and str(trade.get("Side", "")).upper() == "SELL"
    ]
    realised_values = []
    for trade in sells:
        try:
            value = float(trade.get("Realized P/L", 0.0))
        except (TypeError, ValueError):
            continue
        if math.isfinite(value):
            realised_values.append(value)
    winners = sum(value > 0 for value in realised_values)
    losers = sum(value < 0 for value in realised_values)
    return {
        "realized_pnl": sum(realised_values),
        "closed_sell_count": len(realised_values),
        "winning_sells": winners,
        "losing_sells": losers,
        "win_rate": (winners / len(realised_values) * 100) if realised_values else None,
    }


def realized_pnl_history(state, currency_code: str) -> list[dict]:
    """Return cumulative realized P/L after each simulated sell, in journal order."""
    ensure_paper_state(state)
    code = "INR" if currency_code == "INR" else "USD"
    history = []
    running_total = 0.0
    close_number = 0
    for trade in state["trades"]:
        if trade.get("Currency") != code or str(trade.get("Side", "")).upper() != "SELL":
            continue
        try:
            realized = float(trade.get("Realized P/L", 0.0))
        except (TypeError, ValueError):
            continue
        if not math.isfinite(realized):
            continue
        running_total += realized
        close_number += 1
        history.append({
            "Close": close_number,
            "Time": trade.get("Time", ""),
            "Symbol": trade.get("Symbol", ""),
            "Realized P/L": realized,
            "Cumulative realized P/L": running_total,
        })
    return history
