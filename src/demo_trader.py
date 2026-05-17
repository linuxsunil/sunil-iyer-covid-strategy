"""
demo_trader.py — Simulate the AI Trader WITHOUT a real Zerodha account
=======================================================================
Uses mock historical price data. YOU choose which AI makes the decisions:
  - Claude  (Anthropic) — ANTHROPIC_API_KEY
  - GPT-4   (OpenAI)    — OPENAI_API_KEY
  - Gemini  (Google)    — GEMINI_API_KEY  ← FREE at aistudio.google.com

Run interactively (asks you to pick AI):
    python src/demo_trader.py

Run with specific AI:
    python src/demo_trader.py --days 30 --ai gemini
    python src/demo_trader.py --days 30 --ai claude
    python src/demo_trader.py --days 30 --ai gpt

Compare all 3 AIs on the same data:
    python src/demo_trader.py --days 5 --compare
"""

import os
import json
import argparse
import datetime
import csv
import random
import math

# API keys — set these as environment variables
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")  # console.anthropic.com
OPENAI_API_KEY    = os.getenv("OPENAI_API_KEY",    "")  # platform.openai.com
GEMINI_API_KEY    = os.getenv("GEMINI_API_KEY",    "")  # aistudio.google.com (FREE)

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


# ── AI DECISION ENGINE ───────────────────────────────────────────────────

def build_prompt(symbol, indicators, holdings, cash):
    """Same prompt sent to whichever AI the user picks."""
    shares_held = holdings.get(symbol, 0)
    return f"""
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
{{{{
  "action": "BUY" or "SELL" or "HOLD",
  "shares": {SHARES_PER_TRADE} if trading else 0,
  "reasoning": "2-3 sentences citing specific indicator values",
  "confidence": "HIGH" or "MEDIUM" or "LOW",
  "key_signal": "most important indicator"
}}}}
"""


def ask_claude(prompt):
    """Use Claude (Anthropic) to decide."""
    from anthropic import Anthropic
    resp = Anthropic(api_key=ANTHROPIC_API_KEY).messages.create(
        model="claude-sonnet-4-5", max_tokens=300,
        messages=[{"role": "user", "content": prompt}]
    )
    return json.loads(resp.content[0].text.strip())


def ask_gpt(prompt):
    """Use GPT-4 (OpenAI / Copilot) to decide."""
    from openai import OpenAI
    resp = OpenAI(api_key=OPENAI_API_KEY).chat.completions.create(
        model="gpt-4o", max_tokens=300,
        messages=[{"role": "user", "content": prompt}]
    )
    raw = resp.choices[0].message.content.strip().replace("```json","").replace("```","")
    return json.loads(raw)


def ask_gemini(prompt):
    """Use Gemini (Google) to decide. Auto-picks best available model."""
    import google.generativeai as genai
    genai.configure(api_key=GEMINI_API_KEY)
    for model_name in ["gemini-2.0-flash","gemini-1.5-flash","gemini-1.5-pro","gemini-pro"]:
        try:
            r   = genai.GenerativeModel(model_name).generate_content(prompt)
            raw = r.text.strip().replace("```json","").replace("```","")
            return json.loads(raw)
        except Exception as e:
            if "API_KEY_INVALID" in str(e) or "API key not valid" in str(e):
                raise Exception(f"Gemini key invalid. Get one free at aistudio.google.com")
            continue
    raise Exception("All Gemini models failed.")


def get_decision(ai: str, prompt: str) -> dict:
    """Route to the correct AI. Falls back to HOLD on any error."""
    try:
        if ai == "claude":  return ask_claude(prompt)
        if ai == "gpt":     return ask_gpt(prompt)
        if ai == "gemini":  return ask_gemini(prompt)
    except Exception as e:
        print(f"  ❌ {ai} error: {e}")
    return {"action":"HOLD","shares":0,"reasoning":"AI error — defaulting to HOLD",
            "confidence":"LOW","key_signal":"N/A"}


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
    parser.add_argument("--days",    type=int, default=5,
                        help="Number of trading days to simulate (default: 5)")
    parser.add_argument("--ai",      default=None, choices=["claude","gpt","gemini"],
                        help="Which AI to use: claude, gpt, gemini")
    parser.add_argument("--compare", action="store_true",
                        help="Run all 3 AIs and compare their decisions")
    args = parser.parse_args()

    print(f"\n🤖 Zerodha AI Trader — Demo Mode ({args.days} days)")
    print(f"💰 Starting capital: ₹{STARTING_CAPITAL:,.0f}")
    print("=" * 60)

    # ── Ask user to pick AI if not passed as argument ──
    if not args.ai and not args.compare:
        print("\n🤖 Which AI should make the trading decisions?")
        print("  1. Claude  (Anthropic) — free credits at console.anthropic.com")
        print("  2. GPT-4   (OpenAI)    — paid, platform.openai.com")
        print("  3. Gemini  (Google)    — FREE at aistudio.google.com ← recommended")
        print("  4. Compare all three   — shows all 3 decisions side by side")
        choice = input("\nEnter 1 / 2 / 3 / 4: ").strip()
        ai_map = {"1":"claude", "2":"gpt", "3":"gemini"}
        if choice == "4":
            args.compare = True
        else:
            args.ai = ai_map.get(choice, "gemini")

    # ── Ask for API key right here — no environment variables needed ──
    global ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY

    if not args.compare:
        if args.ai == "gemini" and not GEMINI_API_KEY:
            print("\n🔑 Paste your Gemini API key (free from aistudio.google.com):")
            GEMINI_API_KEY = input("   Key: ").strip()
        elif args.ai == "claude" and not ANTHROPIC_API_KEY:
            print("\n🔑 Paste your Claude API key (console.anthropic.com):")
            ANTHROPIC_API_KEY = input("   Key: ").strip()
        elif args.ai == "gpt" and not OPENAI_API_KEY:
            print("\n🔑 Paste your OpenAI API key (platform.openai.com):")
            OPENAI_API_KEY = input("   Key: ").strip()
    else:
        if not GEMINI_API_KEY:
            print("\n🔑 Gemini key (press Enter to skip):")
            k = input("   Key: ").strip()
            if k: GEMINI_API_KEY = k
        if not ANTHROPIC_API_KEY:
            print("🔑 Claude key (press Enter to skip):")
            k = input("   Key: ").strip()
            if k: ANTHROPIC_API_KEY = k
        if not OPENAI_API_KEY:
            print("🔑 OpenAI key (press Enter to skip):")
            k = input("   Key: ").strip()
            if k: OPENAI_API_KEY = k

    print(f"\n✅ Using: {args.ai.upper() if args.ai else 'Compare mode'}\n")

    holdings  = {}
    cash      = float(STARTING_CAPITAL)
    all_prices = {s: generate_mock_prices(s, days=35 + args.days) for s in WATCHLIST}

    for day in range(args.days):
        sim_date = (datetime.date.today() - datetime.timedelta(days=args.days - day)).isoformat()
        print(f"\n📅 Day {day+1}: {sim_date}")
        print("-" * 60)

        day_prices = {}

        for symbol in WATCHLIST:
            prices, volumes = all_prices[symbol]
            window_prices   = prices[day: day + 35]
            window_volumes  = volumes[day: day + 35]

            indicators = mock_compute_indicators(window_prices, window_volumes)
            day_prices[symbol] = indicators["current_price"]

            print(f"\n  📈 {symbol}: ₹{indicators['current_price']} | "
                  f"RSI {indicators['rsi']} ({indicators['rsi_signal']}) | "
                  f"MA {indicators['ma_signal']} | Vol {indicators['volume_signal']}")

            prompt = build_prompt(symbol, indicators, holdings, cash)

            if args.compare:
                # ── Show all 3 AIs deciding on the same stock ──
                print("  🔬 Comparing all 3 AIs:")
                results = {}
                for ai in ["claude", "gpt", "gemini"]:
                    d = get_decision(ai, prompt)
                    results[ai] = d
                    print(f"    {ai.upper():<8}: {d['action']:<6} | {d.get('confidence'):<6} | {d.get('key_signal','')[:35]}")

                # Majority vote decides the actual trade
                actions  = [d["action"] for d in results.values()]
                majority = max(set(actions), key=actions.count)
                print(f"    🗳️  Majority vote → {majority}")
                decision = next(d for d in results.values() if d["action"] == majority)
                ai_label = "majority"
            else:
                decision = get_decision(args.ai, prompt)
                ai_label = args.ai
                print(f"  🤖 {ai_label.upper()}: {decision['action']} — {decision.get('reasoning','')[:70]}...")

            holdings, cash, record = execute(symbol, decision, indicators, holdings, cash, sim_date)
            record["ai"] = ai_label
            log_trade(record)

        # End of day summary
        stock_value = sum(day_prices.get(s, 0) * q for s, q in holdings.items())
        total       = cash + stock_value
        pnl         = total - STARTING_CAPITAL
        print(f"\n  💼 End of day: Cash ₹{cash:,.0f} | Stocks ₹{stock_value:,.0f} | "
              f"Total ₹{total:,.0f} | P&L {pnl:+,.0f} ({pnl/STARTING_CAPITAL*100:+.2f}%)")

    # ── Final summary ──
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
