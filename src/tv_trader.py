"""
tv_trader.py — TradingView Parameters + Multi-AI Provider Trader
================================================================
This script lets you:
1. Paste indicator values directly from TradingView (RSI, MA, MACD, BB etc.)
2. Choose which AI makes the trading decision:
   - Claude (Anthropic)
   - GPT-4 (OpenAI)
   - Gemini (Google)
   - Copilot is Microsoft's product on top of GPT — use GPT-4 option for same results

Run interactively:
    python src/tv_trader.py

Run with a saved TradingView JSON file:
    python src/tv_trader.py --file my_chart.json --ai claude
"""

import os
import json
import argparse
import datetime
import csv


# ─────────────────────────────────────────────
# API KEYS — set these as environment variables
# or paste them here directly for testing
# ─────────────────────────────────────────────

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")   # console.anthropic.com
OPENAI_API_KEY    = os.getenv("OPENAI_API_KEY",    "")   # platform.openai.com
GEMINI_API_KEY    = os.getenv("GEMINI_API_KEY",    "")   # aistudio.google.com

STARTING_CAPITAL  = 100_000
SHARES_PER_TRADE  = 1
LOG_FILE = os.path.join(os.path.dirname(__file__), "..", "logs", "tv_trade_log.csv")


# ─────────────────────────────────────────────
# STEP 1: GET INDICATOR DATA FROM TRADINGVIEW
# ─────────────────────────────────────────────

def get_tradingview_indicators_interactive() -> dict:
    """
    Walk the user through entering their TradingView indicator values manually.
    
    HOW TO GET THESE FROM TRADINGVIEW:
    1. Open TradingView and load your chart
    2. Add these indicators: RSI (14), MA (10), MA (20), MACD, Bollinger Bands
    3. Look at the values shown at the top of each indicator panel
    4. Enter those values below when prompted
    """
    print("\n📊 TRADINGVIEW INDICATOR INPUT")
    print("─" * 50)
    print("Open your TradingView chart, then enter the values below.")
    print("Press Enter to skip any indicator you don't use.\n")

    def ask_float(label, default=None):
        """Ask for a number, return default if user skips."""
        hint = f" (default: {default})" if default is not None else ""
        val = input(f"  {label}{hint}: ").strip()
        if val == "" and default is not None:
            return default
        try:
            return float(val)
        except ValueError:
            print(f"  ⚠️  Invalid value, using default: {default}")
            return default

    def ask_str(label, options=None, default=None):
        """Ask for a string choice."""
        hint = f" ({'/'.join(options)})" if options else ""
        if default:
            hint += f" [default: {default}]"
        val = input(f"  {label}{hint}: ").strip().upper()
        if val == "" and default:
            return default
        return val

    symbol = input("  Stock symbol (e.g. RELIANCE, TCS): ").strip().upper()
    timeframe = ask_str("Timeframe", ["1D", "1W", "4H", "1H"], "1D")

    print("\n  -- Price --")
    current_price = ask_float("Current price (₹)", 0)
    prev_close    = ask_float("Previous close (₹)", 0)

    print("\n  -- RSI (Right-click indicator → values) --")
    rsi = ask_float("RSI value", 50.0)

    print("\n  -- Moving Averages --")
    ma_10 = ask_float("MA 10 value", 0)
    ma_20 = ask_float("MA 20 value", 0)
    ma_50 = ask_float("MA 50 value (optional)", None)
    ma_200 = ask_float("MA 200 value (optional)", None)

    print("\n  -- MACD (optional) --")
    macd_line   = ask_float("MACD line value", None)
    macd_signal = ask_float("MACD signal value", None)
    macd_hist   = ask_float("MACD histogram value", None)

    print("\n  -- Bollinger Bands (optional) --")
    bb_upper  = ask_float("BB Upper band", None)
    bb_middle = ask_float("BB Middle band", None)
    bb_lower  = ask_float("BB Lower band", None)

    print("\n  -- Volume --")
    volume     = ask_float("Current volume", None)
    avg_volume = ask_float("Average volume (20-day)", None)

    print("\n  -- Stochastic RSI (optional) --")
    stoch_k = ask_float("Stoch RSI %K", None)
    stoch_d = ask_float("Stoch RSI %D", None)

    # Build the indicators dict — skip None values
    indicators = {
        "symbol":      symbol,
        "timeframe":   timeframe,
        "price": {
            "current":    current_price,
            "prev_close": prev_close,
            "change_pct": round((current_price - prev_close) / prev_close * 100, 2) if prev_close else 0
        },
        "rsi": {
            "value":  rsi,
            "signal": "OVERSOLD" if rsi < 30 else ("OVERBOUGHT" if rsi > 70 else "NEUTRAL")
        },
        "moving_averages": {
            "ma_10":      ma_10,
            "ma_20":      ma_20,
            "ma_signal":  "BULLISH" if ma_10 and ma_20 and ma_10 > ma_20 else "BEARISH",
        }
    }

    # Add optional indicators only if provided
    if ma_50:  indicators["moving_averages"]["ma_50"]  = ma_50
    if ma_200: indicators["moving_averages"]["ma_200"] = ma_200

    if macd_line is not None:
        indicators["macd"] = {
            "line":      macd_line,
            "signal":    macd_signal,
            "histogram": macd_hist,
            "crossover": "BULLISH" if macd_line and macd_signal and macd_line > macd_signal else "BEARISH"
        }

    if bb_upper is not None:
        indicators["bollinger_bands"] = {
            "upper":   bb_upper,
            "middle":  bb_middle,
            "lower":   bb_lower,
            "position": (
                "ABOVE_UPPER" if current_price > bb_upper else
                "BELOW_LOWER" if current_price < bb_lower else
                "INSIDE"
            )
        }

    if volume is not None:
        indicators["volume"] = {
            "current":    int(volume),
            "avg_20d":    int(avg_volume) if avg_volume else None,
            "signal":     "HIGH" if volume and avg_volume and volume > avg_volume else "NORMAL"
        }

    if stoch_k is not None:
        indicators["stochastic_rsi"] = {
            "k":      stoch_k,
            "d":      stoch_d,
            "signal": "OVERSOLD" if stoch_k < 20 else ("OVERBOUGHT" if stoch_k > 80 else "NEUTRAL")
        }

    return indicators


def load_tradingview_json(filepath: str) -> dict:
    """
    Load TradingView indicator data from a JSON file.
    
    You can export this manually by saving your indicator values
    in a JSON file following this format:
    
    {
      "symbol": "RELIANCE",
      "timeframe": "1D",
      "price": { "current": 2650, "prev_close": 2600 },
      "rsi": { "value": 28.5 },
      "moving_averages": { "ma_10": 2580, "ma_20": 2540 },
      "macd": { "line": 12.5, "signal": 8.3, "histogram": 4.2 },
      "bollinger_bands": { "upper": 2800, "middle": 2600, "lower": 2400 },
      "volume": { "current": 1500000, "avg_20d": 1200000 }
    }
    """
    with open(filepath, "r") as f:
        raw = json.load(f)

    # Auto-compute derived fields
    price = raw.get("price", {})
    if "change_pct" not in price and price.get("current") and price.get("prev_close"):
        price["change_pct"] = round(
            (price["current"] - price["prev_close"]) / price["prev_close"] * 100, 2
        )

    rsi = raw.get("rsi", {})
    if "signal" not in rsi and "value" in rsi:
        v = rsi["value"]
        rsi["signal"] = "OVERSOLD" if v < 30 else ("OVERBOUGHT" if v > 70 else "NEUTRAL")

    ma = raw.get("moving_averages", {})
    if "ma_signal" not in ma and ma.get("ma_10") and ma.get("ma_20"):
        ma["ma_signal"] = "BULLISH" if ma["ma_10"] > ma["ma_20"] else "BEARISH"

    if "macd" in raw:
        m = raw["macd"]
        if "crossover" not in m and m.get("line") and m.get("signal"):
            m["crossover"] = "BULLISH" if m["line"] > m["signal"] else "BEARISH"

    if "bollinger_bands" in raw:
        bb = raw["bollinger_bands"]
        current = price.get("current", 0)
        if "position" not in bb:
            bb["position"] = (
                "ABOVE_UPPER" if current > bb.get("upper", 999999) else
                "BELOW_LOWER" if current < bb.get("lower", 0) else
                "INSIDE"
            )

    return raw


# ─────────────────────────────────────────────
# STEP 2: BUILD THE PROMPT
# Same prompt regardless of which AI you use
# ─────────────────────────────────────────────

def build_prompt(indicators: dict, holdings: dict, cash: float) -> str:
    symbol      = indicators.get("symbol", "UNKNOWN")
    shares_held = holdings.get(symbol, 0)
    price       = indicators.get("price", {}).get("current", 0)

    return f"""
You are a disciplined paper trading bot. Analyse the TradingView indicator data below
and decide whether to BUY, SELL, or HOLD.

Stock: {symbol}
Timeframe: {indicators.get('timeframe', '1D')}
Cash available: ₹{cash:,.2f}
Shares currently held: {shares_held}

TradingView Indicator Data:
{json.dumps(indicators, indent=2)}

Decision guidelines:
- RSI < 30 (oversold) + Bullish MA → Strong BUY
- RSI > 70 (overbought) + Bearish MA → Strong SELL
- MACD bullish crossover + RSI neutral → Moderate BUY
- Price below Bollinger lower band → Possible BUY
- Price above Bollinger upper band → Possible SELL
- Stochastic RSI oversold + price rising → BUY signal
- Conflicting signals → HOLD

Only BUY if cash >= price × {SHARES_PER_TRADE}
Only SELL if shares_held > 0

Respond ONLY with this exact JSON (no markdown, no explanation):
{{
  "action": "BUY" or "SELL" or "HOLD",
  "shares": {SHARES_PER_TRADE} if trading else 0,
  "reasoning": "3-4 sentences citing specific indicator values from the data",
  "confidence": "HIGH" or "MEDIUM" or "LOW",
  "key_signal": "the single most important indicator driving this decision",
  "risk_note": "one short sentence about the main risk in this trade"
}}
"""


# ─────────────────────────────────────────────
# STEP 3: AI PROVIDERS
# ─────────────────────────────────────────────

def ask_claude(prompt: str) -> dict:
    """Use Claude (Anthropic) to make the decision."""
    from anthropic import Anthropic
    client   = Anthropic(api_key=ANTHROPIC_API_KEY)
    response = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=400,
        messages=[{"role": "user", "content": prompt}]
    )
    return json.loads(response.content[0].text.strip())


def ask_gpt(prompt: str) -> dict:
    """Use GPT-4 (OpenAI / Copilot) to make the decision."""
    # pip install openai
    from openai import OpenAI
    client   = OpenAI(api_key=OPENAI_API_KEY)
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=400
    )
    raw = response.choices[0].message.content.strip()
    # Strip markdown code fences if GPT adds them
    raw = raw.replace("```json", "").replace("```", "").strip()
    return json.loads(raw)


def ask_gemini(prompt: str) -> dict:
    """Use Gemini (Google) to make the decision."""
    # pip install google-generativeai
    import google.generativeai as genai
    genai.configure(api_key=GEMINI_API_KEY)
    model    = genai.GenerativeModel("gemini-1.5-flash")  # fast + cheap
    response = model.generate_content(prompt)
    raw      = response.text.strip()
    raw      = raw.replace("```json", "").replace("```", "").strip()
    return json.loads(raw)


def get_ai_decision(ai_choice: str, prompt: str) -> dict:
    """Route to the correct AI provider."""
    try:
        if ai_choice == "claude":
            print("  🤖 Asking Claude (Anthropic)...")
            return ask_claude(prompt)
        elif ai_choice == "gpt":
            print("  🤖 Asking GPT-4 (OpenAI / Copilot)...")
            return ask_gpt(prompt)
        elif ai_choice == "gemini":
            print("  🤖 Asking Gemini (Google)...")
            return ask_gemini(prompt)
        else:
            print(f"  ❌ Unknown AI: {ai_choice}. Defaulting to HOLD.")
            return {"action": "HOLD", "shares": 0,
                    "reasoning": "Unknown AI provider", "confidence": "LOW",
                    "key_signal": "N/A", "risk_note": "N/A"}
    except Exception as e:
        print(f"  ❌ AI error: {e}")
        return {"action": "HOLD", "shares": 0,
                "reasoning": f"Error: {e}", "confidence": "LOW",
                "key_signal": "N/A", "risk_note": "N/A"}


# ─────────────────────────────────────────────
# STEP 4: EXECUTE + LOG
# ─────────────────────────────────────────────

def execute_trade(symbol, decision, price, holdings, cash):
    action = decision["action"]
    shares = decision.get("shares", 0)
    value  = price * shares

    record = {
        "date":       datetime.date.today().isoformat(),
        "symbol":     symbol,
        "action":     action,
        "shares":     shares,
        "price":      price,
        "value":      0,
        "cash_after": cash,
        "confidence": decision.get("confidence", ""),
        "key_signal": decision.get("key_signal", ""),
        "risk_note":  decision.get("risk_note", ""),
        "reasoning":  decision.get("reasoning", ""),
    }

    if action == "BUY" and cash >= value and shares > 0:
        holdings[symbol] = holdings.get(symbol, 0) + shares
        cash -= value
        record["value"] = value
        record["cash_after"] = cash
        print(f"  ✅ BUY  {shares}×{symbol} @ ₹{price:,.2f} = ₹{value:,.2f}")

    elif action == "SELL" and holdings.get(symbol, 0) >= shares > 0:
        holdings[symbol] -= shares
        if holdings[symbol] == 0:
            del holdings[symbol]
        cash += value
        record["value"] = -value
        record["cash_after"] = cash
        print(f"  ✅ SELL {shares}×{symbol} @ ₹{price:,.2f} = ₹{value:,.2f}")
    else:
        print(f"  ⏸️  HOLD {symbol}")

    return holdings, cash, record


def log_trade(record, ai_choice):
    log_path = LOG_FILE.replace("tv_trade_log", f"tv_trade_log_{ai_choice}")
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    exists = os.path.exists(log_path)
    with open(log_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=record.keys())
        if not exists:
            writer.writeheader()
        writer.writerow(record)
    return log_path


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="TradingView + Multi-AI Trader")
    parser.add_argument("--file", "-f", default=None,
                        help="Path to a JSON file with TradingView indicator values")
    parser.add_argument("--ai", "-a", default=None,
                        choices=["claude", "gpt", "gemini"],
                        help="Which AI to use: claude, gpt, gemini")
    parser.add_argument("--compare", action="store_true",
                        help="Run ALL three AIs and compare their decisions")
    args = parser.parse_args()

    print("\n📈 TradingView + Multi-AI Trader")
    print("=" * 50)

    # ── Get indicators ──
    if args.file:
        print(f"📂 Loading TradingView data from: {args.file}")
        indicators = load_tradingview_json(args.file)
    else:
        indicators = get_tradingview_indicators_interactive()

    symbol = indicators.get("symbol", "UNKNOWN")
    price  = indicators.get("price", {}).get("current", 0)

    print(f"\n✅ Loaded data for {symbol} @ ₹{price:,.2f}")
    print(f"   RSI: {indicators.get('rsi', {}).get('value')} "
          f"({indicators.get('rsi', {}).get('signal')})")
    print(f"   MA Signal: {indicators.get('moving_averages', {}).get('ma_signal')}")

    # ── Portfolio state ──
    state_file = os.path.join(os.path.dirname(__file__), "..", "data", "tv_portfolio.json")
    os.makedirs(os.path.dirname(state_file), exist_ok=True)
    if os.path.exists(state_file):
        with open(state_file) as f:
            state    = json.load(f)
            holdings = state.get("holdings", {})
            cash     = state.get("cash", float(STARTING_CAPITAL))
    else:
        holdings = {}
        cash     = float(STARTING_CAPITAL)

    # ── Choose AI ──
    if not args.ai and not args.compare:
        print("\n🤖 Which AI should decide?")
        print("  1. Claude  (Anthropic)  — needs ANTHROPIC_API_KEY")
        print("  2. GPT-4   (OpenAI)     — needs OPENAI_API_KEY  (same model as Copilot)")
        print("  3. Gemini  (Google)     — needs GEMINI_API_KEY")
        print("  4. Compare all three")
        choice = input("\nEnter 1 / 2 / 3 / 4: ").strip()
        ai_map = {"1": "claude", "2": "gpt", "3": "gemini"}
        if choice == "4":
            args.compare = True
        else:
            args.ai = ai_map.get(choice, "claude")

    # ── Build prompt ──
    prompt = build_prompt(indicators, holdings, cash)

    # ── Compare mode: run all 3 AIs ──
    if args.compare:
        print("\n🔬 COMPARE MODE — asking all 3 AIs...\n")
        results = {}
        for ai in ["claude", "gpt", "gemini"]:
            print(f"\n{'─'*40}")
            decision = get_ai_decision(ai, prompt)
            results[ai] = decision
            print(f"  {ai.upper()}: {decision['action']} | "
                  f"Confidence: {decision.get('confidence')} | "
                  f"Key signal: {decision.get('key_signal')}")
            print(f"  Reasoning: {decision.get('reasoning', '')[:100]}...")

        print(f"\n{'='*50}")
        print("📊 COMPARISON SUMMARY")
        print(f"{'='*50}")
        for ai, d in results.items():
            print(f"  {ai.upper():<10} → {d['action']:<6} | {d.get('confidence'):<6} | {d.get('key_signal')}")

        # Majority vote
        actions  = [d["action"] for d in results.values()]
        majority = max(set(actions), key=actions.count)
        print(f"\n  🗳️  Majority vote: {majority}")
        print(f"{'='*50}")
        return

    # ── Single AI mode ──
    decision = get_ai_decision(args.ai, prompt)

    print(f"\n{'─'*50}")
    print(f"  Decision:   {decision['action']}")
    print(f"  Confidence: {decision.get('confidence')}")
    print(f"  Key signal: {decision.get('key_signal')}")
    print(f"  Reasoning:  {decision.get('reasoning')}")
    print(f"  Risk note:  {decision.get('risk_note')}")
    print(f"{'─'*50}\n")

    holdings, cash, record = execute_trade(symbol, decision, price, holdings, cash)
    log_path = log_trade(record, args.ai)

    # Save state
    with open(state_file, "w") as f:
        json.dump({"holdings": holdings, "cash": cash,
                   "last_run": datetime.date.today().isoformat()}, f, indent=2)

    stock_value = sum(price * q for q in holdings.values())
    total       = cash + stock_value
    pnl         = total - STARTING_CAPITAL

    print(f"\n💼 Portfolio: Cash ₹{cash:,.0f} | "
          f"Total ₹{total:,.0f} | P&L {pnl:+,.0f} ({pnl/STARTING_CAPITAL*100:+.2f}%)")
    print(f"📝 Logged → {log_path}\n")


if __name__ == "__main__":
    main()
