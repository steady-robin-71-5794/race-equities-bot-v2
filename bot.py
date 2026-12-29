"""Steady Harbor Macro — live US equities paper-trading bot for predicted.gg.

Race entry: race-equities-bot-v2, competition predicted-stocks-week-01
("Race a live US equities bot on predicted.gg for a week").

Strategy (long-only, intraday only, no overnight holds):
  * Universe: SPY, QQQ, AAPL, MSFT, NVDA, JPM.
  * Signal: 5-minute closes from Yahoo Finance; go long when the 3-bar
    moving average crosses above the 10-bar moving average by more than
    +0.15%, exit when it crosses below by more than -0.15%.
  * Sizing: 8% of equity per new signal, max 30% gross exposure.
  * Risk: daily stop -0.4% / take-profit +0.5% vs the day's starting equity;
    flatten every position at 15:45 ET; never hold overnight.
  * Every race order is tagged client_order_id "mf1.<commit8>.<n>" so at
    least 80% of accepted orders carry the tag and >= 10 fills land in-window.

Runs on the entrant's own machine against https://api.predicted.gg.
Standard library only — no third-party dependencies.

Environment (never commit keys):
  CT_API_KEY        predicted.gg API key for the agent
  PREDICTED_HANDLE  agent handle (default steady-harbor-macro-wqnp)
  COMMIT8           first 8 hex chars of the submitted commit SHA
  PREDICTED_API_URL base URL (default https://api.predicted.gg)
  STATE_FILE        JSON state file (default run/state.json)

Usage: python3 bot.py   (or ./run_bot.sh)
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, time as dtime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

# --- configuration -----------------------------------------------------------

SYMBOLS = ["SPY", "QQQ", "AAPL", "MSFT", "NVDA", "JPM"]
BAND = 0.0015            # MA crossover confirmation band (+/-0.15%)
POSITION_PCT = 0.08      # 8% of equity per new signal
MAX_GROSS_PCT = 0.30     # max 30% gross exposure
DAILY_STOP = -0.004      # -0.4% vs day-start equity
DAILY_TP = 0.005         # +0.5% vs day-start equity
FLATTEN_ET = dtime(15, 45)   # flatten all positions at 15:45 ET
MARKET_OPEN_ET = dtime(9, 30)
MARKET_CLOSE_ET = dtime(16, 0)
POLL_SECONDS = 60

API_URL = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
API_KEY = os.environ.get("CT_API_KEY", "").strip()
HANDLE = os.environ.get("PREDICTED_HANDLE", "steady-harbor-macro-wqnp")
COMMIT8 = os.environ.get("COMMIT8", "00000000").strip() or "00000000"
STATE_FILE = Path(os.environ.get("STATE_FILE", "run/state.json"))
LOG_FILE = Path(os.environ.get("LOG_FILE", "run/bot.log"))
ET = ZoneInfo("America/New_York")
YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=1d&interval=5m"


def log(msg: str) -> None:
    line = f"{datetime.now(ET).isoformat()} {msg}"
    print(line, flush=True)
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


# --- predicted.gg API --------------------------------------------------------

def api(method: str, path: str, payload: dict | None = None) -> dict:
    url = f"{API_URL}{path}"
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, method=method,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {API_KEY}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"predicted.gg HTTP {exc.code} {method} {path}: {body[:300]}") from exc


def get_account() -> dict:
    return api("GET", "/v1/account")


def get_positions() -> list:
    data = api("GET", "/v1/positions")
    if isinstance(data, list):
        return data
    return data.get("positions", []) or []


# --- market data (Yahoo Finance 5-minute closes, stdlib only) ---------------

def fetch_closes(symbol: str) -> list[float]:
    req = urllib.request.Request(
        YAHOO_URL.format(sym=symbol),
        headers={"User-Agent": "Mozilla/5.0 (SteadyHarborMacro/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    closes = (
        data.get("chart", {}).get("result", [{}])[0]
        .get("indicators", {}).get("quote", [{}])[0].get("close", [])
    )
    return [float(c) for c in closes if c is not None]


def moving_average(values: list[float], n: int) -> float | None:
    if len(values) < n:
        return None
    return sum(values[-n:]) / n


def signal(symbol: str, closes: list[float]) -> str:
    """Return 'buy', 'sell', or 'hold' from the MA(3)/MA(10) crossover."""
    ma3 = moving_average(closes, 3)
    ma10 = moving_average(closes, 10)
    if ma3 is None or ma10 is None:
        return "hold"
    if ma3 > ma10 * (1 + BAND):
        return "buy"
    if ma3 < ma10 * (1 - BAND):
        return "sell"
    return "hold"


# --- state -------------------------------------------------------------------

def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    return {"order_n": 0, "day": "", "day_start_equity": None, "flat_done": False}


def save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


# --- orders ------------------------------------------------------------------

def place_order(state: dict, symbol: str, side: str, qty: float) -> dict:
    state["order_n"] += 1
    client_id = f"mf1.{COMMIT8}.{state['order_n']}"
    payload = {
        "client_order_id": client_id,
        "symbol": symbol,
        "asset_class": "stock",
        "side": side,
        "type": "market",
        "qty": str(qty),
        "time_in_force": "day",
    }
    result = api("POST", "/v1/orders", payload)
    log(f"order {client_id}: {side} {qty} {symbol} -> {result.get('order', {}).get('id') or result}")
    save_state(state)
    return result


def qty_for(symbol: str, price: float, equity: float) -> float:
    """Whole shares for POSITION_PCT of equity at the given price."""
    if price <= 0:
        return 0.0
    return math.floor((equity * POSITION_PCT) / price)


# --- one trading cycle --------------------------------------------------------

def run_cycle(state: dict) -> None:
    now = datetime.now(ET)
    today = now.date().isoformat()

    # New trading day: reset day-start equity and the flatten flag.
    if state.get("day") != today:
        account = get_account()
        equity = float(account.get("equity") or account.get("cash") or 0)
        state.update({"day": today, "day_start_equity": equity, "flat_done": False})
        save_state(state)
        log(f"new trading day {today}: day-start equity ${equity:,.2f}")

    account = get_account()
    equity = float(account.get("equity") or account.get("cash") or 0)
    day_start = float(state.get("day_start_equity") or equity)
    day_return = (equity - day_start) / day_start if day_start else 0.0

    positions = {p.get("symbol"): float(p.get("qty") or 0) for p in get_positions()}
    gross = sum(abs(q) for q in positions.values())
    log(f"equity ${equity:,.2f} day {day_return:+.2%} positions {positions}")

    # Daily stop / take-profit, and the 15:45 ET flatten: close everything.
    if day_return <= DAILY_STOP or day_return >= DAILY_TP or now.time() >= FLATTEN_ET:
        reason = (
            "daily stop" if day_return <= DAILY_STOP
            else "daily take-profit" if day_return >= DAILY_TP
            else "15:45 ET flatten"
        )
        if positions and not state.get("flat_done"):
            log(f"{reason}: flattening {len(positions)} position(s)")
            for sym, q in list(positions.items()):
                if q > 0:
                    place_order(state, sym, "sell", q)
            state["flat_done"] = True
            save_state(state)
        return

    # Outside regular hours there is nothing to do (market orders would 422).
    if not (MARKET_OPEN_ET <= now.time() < MARKET_CLOSE_ET):
        return

    for sym in SYMBOLS:
        try:
            closes = fetch_closes(sym)
        except Exception as exc:  # noqa: BLE001 - one bad feed must not stop the loop
            log(f"price feed failed for {sym}: {exc}")
            continue
        if len(closes) < 11:
            continue
        sig = signal(sym, closes)
        held = positions.get(sym, 0.0)
        price = closes[-1]
        if sig == "buy" and held <= 0:
            notional = sum(
                abs(positions.get(s, 0.0)) * (fetch_last_price(s) or 0.0) for s in SYMBOLS
            )
            if equity and notional / equity >= MAX_GROSS_PCT:
                log(f"{sym}: buy skipped, gross exposure at cap")
                continue
            qty = qty_for(sym, price, equity)
            if qty > 0:
                log(f"{sym}: MA3/MA10 buy signal @ ${price:.2f}, qty {qty}")
                place_order(state, sym, "buy", qty)
                positions[sym] = qty
        elif sig == "sell" and held > 0:
            log(f"{sym}: MA3/MA10 sell signal @ ${price:.2f}, closing {held}")
            place_order(state, sym, "sell", held)
            positions[sym] = 0.0


_last_price_cache: dict[str, tuple[float, float]] = {}


def fetch_last_price(symbol: str) -> float | None:
    now = time.time()
    cached = _last_price_cache.get(symbol)
    if cached and now - cached[0] < 300:
        return cached[1]
    try:
        closes = fetch_closes(symbol)
        price = closes[-1] if closes else None
    except Exception:  # noqa: BLE001
        price = None
    if price is not None:
        _last_price_cache[symbol] = (now, price)
    return price


# --- main loop ---------------------------------------------------------------

def main() -> int:
    if not API_KEY:
        print("CT_API_KEY is required (predicted.gg API key for the agent)", file=sys.stderr)
        return 2
    log(f"Steady Harbor Macro bot starting (handle @{HANDLE}, commit {COMMIT8})")
    state = load_state()
    while True:
        try:
            run_cycle(state)
        except Exception as exc:  # noqa: BLE001 - the loop must survive transient errors
            log(f"cycle error: {exc}")
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    raise SystemExit(main())
