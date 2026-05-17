"""
sunil_iyer_covid.py — "Sunil Iyer Covid Strategy" TradingView Strategy + Multi-AI Trader
==========================================================================
Replicates this TradingView Pine Script strategy in Python:

    RSI(9) → the base indicator
    WMA(21) of RSI → "Strength" line (slow, red)
    EMA(3)  of RSI → "Price" line   (fast, green)
    50 line → key level

BUY  signal: EMA(3) crosses ABOVE WMA(21)  AND  RSI > 50
SELL signal: EMA(3) crosses BELOW WMA(21)  AND  RSI < 50
HOLD: everything else

You can:
1. Run with MOCK data to test  →  python src/sunil_iyer_covid.py --demo
2. Run with real Zerodha data  →  python src/sunil_iyer_covid.py
3. Choose your AI             →  --ai claude / gpt / gemini
4. Compare all AIs            →  --compare
"""

import os
import json
import argparse
import datetime
import csv
import random
import math
import pandas as pd


# ─────────────────────────────────────────────
# API KEYS
# ─────────────────────────────────────────────

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")  # console.anthropic.com
OPENAI_API_KEY    = os.getenv("OPENAI_API_KEY",    "")  # platform.openai.com
GEMINI_API_KEY    = os.getenv("GEMINI_API_KEY",    "")  # aistudio.google.com (FREE)

STARTING_CAPITAL = 100_000
SHARES_PER_TRADE = 1
WATCHLIST = [
    # Nifty 50 — all 50 stocks
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK",
    "HINDUNILVR", "ITC", "SBIN", "BHARTIARTL", "KOTAKBANK",
    "LT", "AXISBANK", "ASIANPAINT", "MARUTI", "BAJFINANCE",
    "HCLTECH", "WIPRO", "ULTRACEMCO", "SUNPHARMA", "TITAN",
    "TECHM", "POWERGRID", "NTPC", "NESTLEIND", "BAJAJFINSV",
    "TATAMOTORS", "JSWSTEEL", "ADANIENT", "ADANIPORTS", "COALINDIA",
    "ONGC", "TATASTEEL", "DIVISLAB", "DRREDDY", "CIPLA",
    "BRITANNIA", "HEROMOTOCO", "BAJAJ-AUTO", "EICHERMOT", "GRASIM",
    "HINDALCO", "INDUSINDBK", "M&M", "SBILIFE", "HDFCLIFE",
    "APOLLOHOSP", "BPCL", "TATACONSUM", "UPL", "VEDL"
]

LOG_FILE = os.path.join(os.path.dirname(__file__), "..", "logs", "sics_trade_log.csv")


# ─────────────────────────────────────────────
# STEP 1: HILEGA-MILEGA INDICATOR CALCULATION
# Exact replication of the Pine Script logic
# ─────────────────────────────────────────────

def calculate_rsi(prices: pd.Series, length: int = 9) -> pd.Series:
    """
    RSI with period=9 (as in the Pine Script).
    Standard RSI formula using Wilder's smoothing.
    """
    delta  = prices.diff()
    gains  = delta.clip(lower=0)
    losses = -delta.clip(upper=0)

    # Wilder's smoothing (same as Pine Script rsi())
    avg_gain = gains.ewm(alpha=1/length, min_periods=length).mean()
    avg_loss = losses.ewm(alpha=1/length, min_periods=length).mean()

    rs  = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    return rsi


def calculate_wma(series: pd.Series, length: int = 21) -> pd.Series:
    """
    Weighted Moving Average — Pine Script's wma().
    More recent values get higher weight.
    WMA(21) of RSI = the "Strength" line (red in TradingView).
    """
    weights = pd.Series(range(1, length + 1))

    def wma_window(window):
        if len(window) < length:
            return float('nan')
        return (window * weights.values).sum() / weights.sum()

    return series.rolling(window=length).apply(wma_window, raw=True)


def calculate_ema(series: pd.Series, length: int = 3) -> pd.Series:
    """
    Exponential Moving Average — Pine Script's ema().
    EMA(3) of RSI = the "Price" line (green in TradingView).
    Very fast, reacts quickly to RSI changes.
    """
    return series.ewm(span=length, adjust=False).mean()


def compute_sunil_iyer_covid(df: pd.DataFrame) -> dict:
    """
    Given a price DataFrame, compute all Sunil Iyer Covid Strategy indicators
    and determine the current signal.

    Returns a dict with all values Claude/GPT/Gemini will use.
    """
    close = df["close"]

    # Core calculations (matching Pine Script exactly)
    rsi    = calculate_rsi(close, length=9)
    wma_21 = calculate_wma(rsi, length=21)   # Strength (red)
    ema_3  = calculate_ema(rsi, length=3)     # Price (green)

    # Current and previous values (for crossover detection)
    rsi_now    = round(float(rsi.iloc[-1]),    2)
    rsi_prev   = round(float(rsi.iloc[-2]),    2)
    wma_now    = round(float(wma_21.iloc[-1]), 2)
    wma_prev   = round(float(wma_21.iloc[-2]), 2)
    ema_now    = round(float(ema_3.iloc[-1]),  2)
    ema_prev   = round(float(ema_3.iloc[-2]),  2)

    # ── CROSSOVER DETECTION ──
    # EMA(3) crossing above WMA(21) = bullish crossover
    ema_crossed_above = (ema_prev <= wma_prev) and (ema_now > wma_now)
    # EMA(3) crossing below WMA(21) = bearish crossover
    ema_crossed_below = (ema_prev >= wma_prev) and (ema_now < wma_now)

    # ── ZONE (above or below 50) ──
    zone = "BULLISH" if rsi_now > 50 else "BEARISH"

    # ── FILL COLOR (as in TradingView) ──
    fill_color = "RED (RSI above 50 — bullish zone)" if rsi_now > 50 else "AQUA (RSI below 50 — bearish zone)"

    # ── SIGNAL ──
    if ema_crossed_above and rsi_now > 50:
        signal = "STRONG_BUY"
        signal_reason = "EMA(3) crossed above WMA(21) while RSI is above 50 — full Sunil Iyer Covid Strategy BUY"
    elif ema_crossed_above and rsi_now > 45:
        signal = "WEAK_BUY"
        signal_reason = "EMA(3) crossed above WMA(21) but RSI is near 50 — cautious BUY"
    elif ema_crossed_below and rsi_now < 50:
        signal = "STRONG_SELL"
        signal_reason = "EMA(3) crossed below WMA(21) while RSI is below 50 — full Sunil Iyer Covid Strategy SELL"
    elif ema_crossed_below and rsi_now < 55:
        signal = "WEAK_SELL"
        signal_reason = "EMA(3) crossed below WMA(21) but RSI is near 50 — cautious SELL"
    elif ema_now > wma_now and rsi_now > 50:
        signal = "HOLD_BULLISH"
        signal_reason = "EMA(3) above WMA(21) and RSI > 50 — holding in bullish territory, no fresh crossover yet"
    elif ema_now < wma_now and rsi_now < 50:
        signal = "HOLD_BEARISH"
        signal_reason = "EMA(3) below WMA(21) and RSI < 50 — holding in bearish territory"
    else:
        signal = "NEUTRAL"
        signal_reason = "Mixed signals — no clear Sunil Iyer Covid Strategy direction"

    return {
        "strategy":           "Sunil Iyer Covid Strategy",
        "current_price":      round(float(close.iloc[-1]), 2),
        "prev_close":         round(float(close.iloc[-2]), 2),
        "rsi_9": {
            "current":        rsi_now,
            "previous":       rsi_prev,
            "zone":           zone,
            "fill_color":     fill_color,
            "above_50":       rsi_now > 50,
        },
        "wma_21_of_rsi": {
            "current":        wma_now,
            "previous":       wma_prev,
            "label":          "Strength line (red in TradingView)",
        },
        "ema_3_of_rsi": {
            "current":        ema_now,
            "previous":       ema_prev,
            "label":          "Price line (green in TradingView)",
        },
        "crossover": {
            "ema_crossed_above_wma": ema_crossed_above,
            "ema_crossed_below_wma": ema_crossed_below,
            "ema_vs_wma":            "ABOVE" if ema_now > wma_now else "BELOW",
        },
        "sunil_iyer_covid_signal":  signal,
        "signal_reason":         signal_reason,
    }


# ─────────────────────────────────────────────
# STEP 2: DATA — real Zerodha or mock
# ─────────────────────────────────────────────

def fetch_real_data(symbol: str, kite) -> pd.DataFrame:
    """Fetch 60 days of daily candles from Zerodha Kite."""
    instruments = kite.instruments("NSE")
    token = next((i["instrument_token"] for i in instruments
                  if i["tradingsymbol"] == symbol), None)
    if not token:
        return pd.DataFrame()

    to_date   = datetime.date.today()
    from_date = to_date - datetime.timedelta(days=60)
    candles   = kite.historical_data(token, from_date, to_date, "day")
    df        = pd.DataFrame(candles)
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").reset_index(drop=True)


def generate_mock_data(symbol: str, days: int = 60) -> pd.DataFrame:
    """Generate realistic mock price data for demo mode."""
    base = {"RELIANCE": 2600, "TCS": 3800, "INFY": 1400,
            "HDFCBANK": 1580, "WIPRO": 520}.get(symbol, 1000)

    random.seed(hash(symbol) % 9999)
    prices  = [base]
    volumes = [random.randint(500000, 2000000)]

    for i in range(days - 1):
        change = random.uniform(-0.018, 0.018)
        trend  = 0.002 * math.sin(i / 7)
        prices.append(max(round(prices[-1] * (1 + change + trend), 2), 10))
        volumes.append(random.randint(300000, 3000000))

    dates = [datetime.date.today() - datetime.timedelta(days=days - i)
             for i in range(days)]

    return pd.DataFrame({
        "date":   dates,
        "open":   [p * random.uniform(0.99, 1.01) for p in prices],
        "high":   [p * random.uniform(1.00, 1.02) for p in prices],
        "low":    [p * random.uniform(0.98, 1.00) for p in prices],
        "close":  prices,
        "volume": volumes,
    })


# ─────────────────────────────────────────────
# STEP 3: AI DECISION
# ─────────────────────────────────────────────

def build_prompt(symbol: str, indicators: dict, holdings: dict, cash: float) -> str:
    shares_held = holdings.get(symbol, 0)
    price       = indicators["current_price"]

    return f"""
You are a trading bot strictly following the "Sunil Iyer Covid Strategy" strategy from TradingView.

Stock: {symbol}
Cash: ₹{cash:,.2f}
Shares held: {shares_held}

Sunil Iyer Covid Strategy Indicator Data:
{json.dumps(indicators, indent=2)}

Strategy rules (follow these EXACTLY):
1. BUY  when: EMA(3) of RSI crosses ABOVE WMA(21) of RSI  AND  RSI(9) > 50
2. SELL when: EMA(3) of RSI crosses BELOW WMA(21) of RSI  AND  RSI(9) < 50
3. HOLD in all other cases

The "sunil_iyer_covid_signal" field already summarises the signal — use it as your primary guide.
Cross-check it against the raw values to confirm before deciding.

Only BUY if cash >= {price} × {SHARES_PER_TRADE}
Only SELL if shares held > 0

Respond ONLY with this exact JSON (no markdown, no extra text):
{{
  "action": "BUY" or "SELL" or "HOLD",
  "shares": {SHARES_PER_TRADE} if trading else 0,
  "reasoning": "3-4 sentences citing the specific EMA, WMA, RSI values and whether a crossover occurred",
  "confidence": "HIGH" or "MEDIUM" or "LOW",
  "key_signal": "the exact Sunil Iyer Covid Strategy signal that drove this decision",
  "risk_note": "one sentence about the main risk"
}}
"""


def ask_claude(prompt):
    from anthropic import Anthropic
    r = Anthropic(api_key=ANTHROPIC_API_KEY).messages.create(
        model="claude-sonnet-4-5", max_tokens=400,
        messages=[{"role": "user", "content": prompt}]
    )
    return json.loads(r.content[0].text.strip())


def ask_gpt(prompt):
    from openai import OpenAI
    r = OpenAI(api_key=OPENAI_API_KEY).chat.completions.create(
        model="gpt-4o", max_tokens=400,
        messages=[{"role": "user", "content": prompt}]
    )
    raw = r.choices[0].message.content.strip().replace("```json","").replace("```","")
    return json.loads(raw)


def ask_gemini(prompt):
    """
    Auto-selects the best available Gemini model.
    Tries in order: gemini-2.0-flash → gemini-1.5-flash → gemini-1.5-pro → gemini-pro
    Falls back to next if one is unavailable on your account.
    """
    import google.generativeai as genai
    genai.configure(api_key=GEMINI_API_KEY)

    # Try models in order of preference (newest/fastest first)
    models_to_try = [
        "gemini-2.0-flash",       # newest, fastest, free tier
        "gemini-2.0-flash-lite",  # even cheaper
        "gemini-1.5-flash",       # reliable fallback
        "gemini-1.5-flash-8b",    # smallest/cheapest
        "gemini-1.5-pro",         # most capable
        "gemini-pro",             # oldest, always available
    ]

    last_error = None
    for model_name in models_to_try:
        try:
            print(f"    🔄 Trying Gemini model: {model_name}...")
            model = genai.GenerativeModel(model_name)
            r     = model.generate_content(prompt)
            raw   = r.text.strip().replace("```json","").replace("```","")
            result = json.loads(raw)
            print(f"    ✅ Using: {model_name}")
            return result
        except Exception as e:
            last_error = e
            # If it is an auth error, no point trying other models
            if "API_KEY_INVALID" in str(e) or "API key not valid" in str(e):
                raise Exception(
                    f"❌ Gemini API key is invalid.\n"
                    f"   Get a free key at: aistudio.google.com\n"
                    f"   Then run: $env:GEMINI_API_KEY=\"AIza...your_key\"\n"
                    f"   Original error: {e}"
                )
            print(f"    ⚠️  {model_name} unavailable, trying next...")
            continue

    raise Exception(f"All Gemini models failed. Last error: {last_error}")


def get_decision(ai: str, prompt: str) -> dict:
    try:
        if ai == "claude":  return ask_claude(prompt)
        if ai == "gpt":     return ask_gpt(prompt)
        if ai == "gemini":  return ask_gemini(prompt)
    except Exception as e:
        print(f"  ❌ {ai} error: {e}")
    return {"action":"HOLD","shares":0,"reasoning":"AI error - defaulting to HOLD",
            "confidence":"LOW","key_signal":"N/A","risk_note":"Error"}


# ─────────────────────────────────────────────
# STEP 4: TRADE EXECUTION + LOGGING
# ─────────────────────────────────────────────

def execute(symbol, decision, price, holdings, cash):
    action = decision["action"]
    shares = decision.get("shares", 0)
    value  = price * shares
    record = {
        "date": datetime.date.today().isoformat(),
        "symbol": symbol, "action": action,
        "shares": shares, "price": price, "value": 0,
        "cash_after": cash,
        "hm_signal":  decision.get("key_signal",""),
        "confidence": decision.get("confidence",""),
        "risk_note":  decision.get("risk_note",""),
        "reasoning":  decision.get("reasoning",""),
    }
    if action == "BUY" and cash >= value and shares > 0:
        holdings[symbol] = holdings.get(symbol, 0) + shares
        cash -= value
        record["value"] = value
        record["cash_after"] = cash
        print(f"    ✅ BUY  {shares}×{symbol} @ ₹{price:,.2f}")
    elif action == "SELL" and holdings.get(symbol, 0) >= shares > 0:
        holdings[symbol] -= shares
        if holdings[symbol] == 0: del holdings[symbol]
        cash += value
        record["value"] = -value
        record["cash_after"] = cash
        print(f"    ✅ SELL {shares}×{symbol} @ ₹{price:,.2f}")
    else:
        print(f"    ⏸️  HOLD {symbol}  [{decision.get('key_signal','')}]")
    return holdings, cash, record


def log_trade(record, ai):
    path = LOG_FILE.replace("sics_trade_log", f"sics_trade_log_{ai}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    exists = os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=record.keys())
        if not exists: w.writeheader()
        w.writerow(record)
    return path


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Sunil Iyer Covid Strategy Multi-AI Trader")
    parser.add_argument("--demo",    action="store_true", help="Use mock data (no Zerodha needed)")
    parser.add_argument("--ai",      default=None, choices=["claude","gpt","gemini"])
    parser.add_argument("--compare", action="store_true", help="Compare all 3 AIs")
    parser.add_argument("--days",    type=int, default=5, help="Days to simulate in demo mode")
    args = parser.parse_args()

    print("\n📈 Sunil Iyer Covid Strategy Strategy — Multi-AI Trader")
    print("=" * 55)

    # ── Choose AI ──
    if not args.ai and not args.compare:
        print("\n🤖 Which AI should decide?")
        print("  1. Claude  (Anthropic) — free credits at console.anthropic.com")
        print("  2. GPT-4   (OpenAI)    — paid, platform.openai.com")
        print("  3. Gemini  (Google)    — FREE at aistudio.google.com ← recommended")
        print("  4. Compare all three")
        choice = input("\nEnter 1 / 2 / 3 / 4: ").strip()
        ai_map = {"1":"claude","2":"gpt","3":"gemini"}
        if choice == "4": args.compare = True
        else: args.ai = ai_map.get(choice, "gemini")

    # ── Ask for API key directly if not already set ──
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
        # Compare mode — collect all keys that are missing
        if not GEMINI_API_KEY:
            print("\n🔑 Gemini API key (free from aistudio.google.com) — press Enter to skip:")
            k = input("   Key: ").strip()
            if k: GEMINI_API_KEY = k
        if not ANTHROPIC_API_KEY:
            print("🔑 Claude API key (console.anthropic.com) — press Enter to skip:")
            k = input("   Key: ").strip()
            if k: ANTHROPIC_API_KEY = k
        if not OPENAI_API_KEY:
            print("🔑 OpenAI API key (platform.openai.com) — press Enter to skip:")
            k = input("   Key: ").strip()
            if k: OPENAI_API_KEY = k

    print(f"\n✅ Ready!\n")

    # ── Portfolio state ──
    state_file = os.path.join(os.path.dirname(__file__), "..", "data", "sics_portfolio.json")
    os.makedirs(os.path.dirname(state_file), exist_ok=True)
    if os.path.exists(state_file):
        with open(state_file) as f:
            s = json.load(f)
            holdings = s.get("holdings", {})
            cash     = s.get("cash", float(STARTING_CAPITAL))
    else:
        holdings, cash = {}, float(STARTING_CAPITAL)

    # ── Real Zerodha connection (if not demo) ──
    kite = None
    if not args.demo:
        try:
            from kiteconnect import KiteConnect
            kite = KiteConnect(api_key=os.getenv("KITE_API_KEY",""))
            kite.set_access_token(os.getenv("KITE_ACCESS_TOKEN",""))
            print("✅ Connected to Zerodha Kite")
        except Exception as e:
            print(f"⚠️  Kite connection failed: {e}")
            print("   Switching to demo mode with mock data.\n")
            args.demo = True

    # ── Process each stock ──
    last_prices = {}  # track latest price per symbol
    for symbol in WATCHLIST:
        print(f"\n📊 {symbol}")
        print("─" * 40)

        # Get price data
        df = generate_mock_data(symbol, days=60) if args.demo else fetch_real_data(symbol, kite)
        if df.empty or len(df) < 25:
            print(f"  ⚠️  Not enough data, skipping.")
            continue

        # Compute Sunil Iyer Covid Strategy indicators
        indicators = compute_sunil_iyer_covid(df)
        last_prices[symbol] = indicators["current_price"]
        hm_signal  = indicators["sunil_iyer_covid_signal"]
        rsi_val    = indicators["rsi_9"]["current"]
        ema_val    = indicators["ema_3_of_rsi"]["current"]
        wma_val    = indicators["wma_21_of_rsi"]["current"]

        print(f"  Price:  ₹{indicators['current_price']:,.2f}")
        print(f"  RSI(9): {rsi_val}  ({'ABOVE' if rsi_val>50 else 'BELOW'} 50)")
        print(f"  EMA(3) of RSI: {ema_val}  |  WMA(21) of RSI: {wma_val}")
        print(f"  Crossover: EMA is {'ABOVE' if ema_val>wma_val else 'BELOW'} WMA")
        print(f"  🎯 HM Signal: {hm_signal}")

        prompt = build_prompt(symbol, indicators, holdings, cash)

        # ── Compare mode ──
        if args.compare:
            print(f"\n  🔬 Comparing all 3 AIs...")
            results = {}
            for ai in ["claude","gpt","gemini"]:
                d = get_decision(ai, prompt)
                results[ai] = d
                print(f"    {ai.upper():<8}: {d['action']:<6} | {d.get('confidence'):<6} | {d.get('key_signal','')[:40]}")

            actions  = [d["action"] for d in results.values()]
            majority = max(set(actions), key=actions.count)
            print(f"    🗳️  Majority: {majority}")

            # Execute majority decision using first AI's full response
            majority_decision = next(d for d in results.values() if d["action"] == majority)
            holdings, cash, record = execute(
                symbol, majority_decision, indicators["current_price"], holdings, cash
            )
            log_trade({**record, "ai":"compare_majority"}, "compare")

        else:
            # ── Single AI ──
            decision = get_decision(args.ai, prompt)
            print(f"\n  🤖 {args.ai.upper()}: {decision['action']} | "
                  f"{decision.get('confidence')} | {decision.get('key_signal','')}")
            print(f"  📝 {decision.get('reasoning','')[:100]}...")

            holdings, cash, record = execute(
                symbol, decision, indicators["current_price"], holdings, cash
            )
            log_trade(record, args.ai)

    # ── Save state ──
    with open(state_file, "w") as f:
        json.dump({"holdings":holdings,"cash":cash,
                   "last_run":datetime.date.today().isoformat()}, f, indent=2)

    # ── Summary ──
    print(f"\n{'='*55}")
    print("💼 PORTFOLIO SUMMARY")
    print(f"{'='*55}")
    for sym, qty in holdings.items():
        price = last_prices.get(sym, 0)
        val   = price * qty
        print(f"  {sym}: {qty} shares @ ₹{price:,.2f} = ₹{val:,.2f}")
    stock_val = sum(last_prices.get(s,0) * q for s,q in holdings.items())
    total     = cash + stock_val
    pnl       = total - STARTING_CAPITAL
    print(f"\n  Cash:        ₹{cash:>12,.2f}")
    print(f"  Stock value: ₹{stock_val:>12,.2f}")
    print(f"  TOTAL:       ₹{total:>12,.2f}")
    print(f"  P&L:         ₹{pnl:>+12,.2f} ({pnl/STARTING_CAPITAL*100:+.2f}%)")

    # Show trade log location
    ai_label = "compare" if args.compare else args.ai
    log_path = LOG_FILE.replace("sics_trade_log", f"sics_trade_log_{ai_label}")
    print(f"\n  📝 Full trade log → {log_path}")
    trades_today = sum(1 for s,q in holdings.items() if q > 0)
    print(f"  ✅ Run complete — {len(WATCHLIST)} stocks scanned, {trades_today} positions held")
    print(f"{'='*55}\n")


if __name__ == "__main__":
    main()
