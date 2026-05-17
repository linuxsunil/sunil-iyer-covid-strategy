"""
demo_trader.py — Simulate the AI Trader WITHOUT a real Zerodha account
=======================================================================
Uses mock historical price data so anyone can run this and see how
Claude makes BUY / SELL / HOLD decisions based on RSI + Moving Averages.

Run: python src/demo_trader.py
Run N days: python src/demo_trader.py --days 30
"""

import os
import json
import argparse
import datetime
import csv
import random
import math
from anthropic import Anthropic

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "your_claude_key_here")
STARTING_CAPITAL  = 100_000
SHARES_PER_TRADE  = 1
LOG_FILE          = os.path.join(os.path.dirname(__file__), "..", "logs", "demo_trade_log.csv")


# ── MOCK PRICE GENERATOR ──────────────────────────────────────────────────

def generate_mock_prices(symbol: str, days: int = 35) -> list:
    """
    Generate realistic-looking mock daily close prices using a random walk.
    Different stocks have different base prices.
    """
    base_prices = {
        "RELIANCE": 2600, "TCS": 3800, "INFY": 1400,
        "HDFCBANK": 1580, "WIPRO": 520
    }
    start = base_prices.get(symbol, 1000)

    # Seed by symbol so prices are consistent per run
    random.seed(hash(symbol) % 9999)

    prices  = [start]
    volumes = [random.randint(500000, 2000000)]

    for _ in range(days - 1):
        # Random daily move: ±0 to ±2%
        change  = random.uniform(-0.02, 0.02)
        # Add a slight sine wave trend for realism
        trend   = 0.001 * math.sin(_ / 5)
        new_price = round(prices[-1] * (1 + change + trend), 2)
        prices.append(max(new_price, 10))  # Can't go below ₹10
        volumes.append(random.randint(300000, 3000000))

    return prices, volumes


def mock_compute_indicators(prices: list, volumes: list) -> dict:
    """Compute RSI and MAs from a simple list of prices."""
    import statistics

    def rsi(closes, period=14):
        if len(closes) < period + 1:
            return 50.0
        deltas = [closes[i] - closes[i-1] for i in range(1, len(closes))]
        gains  = [d if d > 0 else 0 for d in deltas[-period:]]
        losses = [-d if d < 0 else 0 for d in deltas[-period:]]
        avg_g  = sum(gains) / period
        avg_l  = sum(losses) / period
        if avg_l == 0:
            return 100.0
        rs = avg_g / avg_l
        return round(100 - (100 / (1 + rs)), 2)

    def ma(closes, window):
        if len(closes) < window:
            return closes[-1]
        return round(sum(closes[-window:]) / window, 2)

    current = prices[-1]
    prev    = prices[-2]
    rsi_val = rsi(prices)
    ma_10   = ma(prices, 10)
    ma_20   = ma(prices, 20)
    avg_vol = int(sum(volumes[-10:]) / 10)
    cur_vol = volumes[-1]

    return {
        "current_price":  round(current, 2),
        "prev_close":     round(prev, 2),
        "change_pct":     round((current - prev) / prev * 100, 2),
        "rsi":            rsi_val,
        "rsi_signal":     "OVERSOLD" if rsi_val < 30 else ("OVERBOUGHT" if rsi_val > 70 else "NEUTRAL"),
        "ma_10":          ma_10,
        "ma_20":          ma_20,
        "ma_signal":      "BULLISH" if ma_10 > ma_20 else "BEARISH",
        "volume":         cur_vol,
        "avg_volume_10d": avg_vol,
        "volume_signal":  "HIGH" if cur_vol > avg_vol else "NORMAL",
    }


# ── CLAUDE DECISION ───────────────────────────────────────────────────────

def ask_claude(symbol, indicators, holdings, cash):
    client = Anthropic(api_key=ANTHROPIC_API_KEY)
    shares_held = holdings.get(symbol, 0)

    prompt = f"""
You are a disciplined paper trading bot. Decide based purely on these technical signals.

Stock: {symbol}
Cash available: ₹{cash:,.2f}
Shares held: {shares_held}

Technical indicators:
{json.dumps(indicators, indent=2)}

Rules:
- RSI < 30 + BULLISH MA → BUY
- RSI > 70 + BEARISH MA → SELL
- BULLISH MA + HIGH volume → consider BUY
- BEARISH MA → consider SELL if holding
- Otherwise → HOLD

Only BUY if cash >= price × {SHARES_PER_TRADE}
Only SELL if shares_held > 0

Respond ONLY with this JSON (no markdown, no extra text):
{{
  "action": "BUY" or "SELL" or "HOLD",
  "shares": {SHARES_PER_TRADE} if trading else 0,
  "reasoning": "2-3 sentences citing specific indicator values",
  "confidence": "HIGH" or "MEDIUM" or "LOW",
  "key_signal": "most important indicator"
}}
"""
    resp = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}]
    )
    try:
        return json.loads(resp.content[0].text.strip())
    except Exception:
        return {"action": "HOLD", "shares": 0,
                "reasoning": "Parse error", "confidence": "LOW", "key_signal": "N/A"}


# ── PAPER TRADE EXECUTION ─────────────────────────────────────────────────

def execute(symbol, decision, indicators, holdings, cash, sim_date):
    action = decision["action"]
    shares = decision.get("shares", 0)
    price  = indicators["current_price"]
    value  = price * shares

    record = {
        "date": sim_date, "symbol": symbol, "action": action,
        "shares": shares, "price": price, "value": 0,
        "cash_after": cash, "confidence": decision["confidence"],
        "key_signal": decision["key_signal"], "reasoning": decision["reasoning"]
    }

    if action == "BUY" and cash >= value and shares > 0:
        holdings[symbol] = holdings.get(symbol, 0) + shares
        cash -= value
        record["value"] = value
        record["cash_after"] = cash
        print(f"    ✅ BUY  {shares}×{symbol} @ ₹{price} = ₹{value:,.2f}")
    elif action == "SELL" and holdings.get(symbol, 0) >= shares and shares > 0:
        holdings[symbol] -= shares
        if holdings[symbol] == 0:
            del holdings[symbol]
        cash += value
        record["value"] = -value
        record["cash_after"] = cash
        print(f"    ✅ SELL {shares}×{symbol} @ ₹{price} = ₹{value:,.2f}")
    else:
        print(f"    ⏸️  HOLD {symbol}")

    return holdings, cash, record


def log_trade(record):
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    exists = os.path.exists(LOG_FILE)
    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=record.keys())
        if not exists:
            writer.writeheader()
        writer.writerow(record)


# ── MAIN SIMULATION ───────────────────────────────────────────────────────

WATCHLIST = ["RELIANCE", "TCS", "INFY", "HDFCBANK", "WIPRO"]

def main():
    parser = argparse.ArgumentParser(description="AI Trader Demo")
    parser.add_argument("--days", type=int, default=5,
                        help="Number of trading days to simulate (default: 5)")
    args = parser.parse_args()

    print(f"\n🤖 Zerodha AI Trader — Demo Mode ({args.days} days)")
    print(f"💰 Starting capital: ₹{STARTING_CAPITAL:,.0f}")
    print("=" * 60)

    holdings  = {}
    cash      = float(STARTING_CAPITAL)

    # Pre-generate price histories for all stocks
    all_prices  = {s: generate_mock_prices(s, days=35 + args.days) for s in WATCHLIST}

    for day in range(args.days):
        # Simulate a trading date (skip weekends for realism)
        sim_date = (datetime.date.today() - datetime.timedelta(days=args.days - day)).isoformat()

        print(f"\n📅 Day {day+1}: {sim_date}")
        print("-" * 60)

        day_prices = {}

        for symbol in WATCHLIST:
            prices, volumes = all_prices[symbol]
            # Use a rolling 35-day window
            window_prices  = prices[day: day + 35]
            window_volumes = volumes[day: day + 35]

            indicators = mock_compute_indicators(window_prices, window_volumes)
            day_prices[symbol] = indicators["current_price"]

            print(f"\n  📈 {symbol}: ₹{indicators['current_price']} | "
                  f"RSI {indicators['rsi']} ({indicators['rsi_signal']}) | "
                  f"MA {indicators['ma_signal']} | Vol {indicators['volume_signal']}")

            decision = ask_claude(symbol, indicators, holdings, cash)
            print(f"  🤖 Claude: {decision['action']} — {decision['reasoning'][:70]}...")

            holdings, cash, record = execute(symbol, decision, indicators, holdings, cash, sim_date)
            log_trade(record)

        # End of day summary
        stock_value = sum(day_prices.get(s, 0) * q for s, q in holdings.items())
        total       = cash + stock_value
        pnl         = total - STARTING_CAPITAL
        print(f"\n  💼 End of day: Cash ₹{cash:,.0f} | Stocks ₹{stock_value:,.0f} | "
              f"Total ₹{total:,.0f} | P&L {pnl:+,.0f} ({pnl/STARTING_CAPITAL*100:+.2f}%)")

    # Final summary
    print("\n" + "="*60)
    print("🏁 FINAL PORTFOLIO")
    print("="*60)
    for symbol, shares in holdings.items():
        price = all_prices[symbol][0][args.days + 34]
        print(f"  {symbol}: {shares} shares @ ₹{price:,.2f}")

    last_prices = {s: all_prices[s][0][args.days + 34] for s in WATCHLIST}
    stock_value = sum(last_prices.get(s, 0) * q for s, q in holdings.items())
    total       = cash + stock_value
    pnl         = total - STARTING_CAPITAL

    print(f"\n  Cash:          ₹{cash:>12,.2f}")
    print(f"  Stock value:   ₹{stock_value:>12,.2f}")
    print(f"  TOTAL:         ₹{total:>12,.2f}")
    print(f"  P&L:           ₹{pnl:>+12,.2f} ({pnl/STARTING_CAPITAL*100:+.2f}%)")
    print(f"\n  📝 Full log → {LOG_FILE}")
    print("="*60)


if __name__ == "__main__":
    main()
