"""
zerodha-ai-trader: Claude Simulated Trader (Paper Trading, No Real Money)
=========================================================================
How it works:
1. Fetches real historical/live price data from Kite Connect
2. Calculates technical indicators: RSI and Moving Averages
3. Passes that data to Claude AI, which reasons about what to do
4. Claude decides: BUY, SELL, or HOLD — with an explanation
5. All trades are SIMULATED — logged to CSV, never executed on Zerodha

Think of it as a trading strategy journal powered by AI.
"""

import os
import json
import datetime
import csv
from kiteconnect import KiteConnect
from anthropic import Anthropic
import pandas as pd           # For data manipulation and indicator calculation


# ─────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────

KITE_API_KEY      = os.getenv("KITE_API_KEY", "your_api_key_here")
KITE_ACCESS_TOKEN = os.getenv("KITE_ACCESS_TOKEN", "your_access_token_here")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "your_claude_key_here")

# Starting virtual money (paper trading capital)
STARTING_CAPITAL = 100_000   # ₹1,00,000

# Stocks Claude will watch and trade (NSE symbols)
WATCHLIST = ["RELIANCE", "TCS", "INFY", "HDFCBANK", "WIPRO"]

# How many shares Claude can buy per trade (keep it simple)
SHARES_PER_TRADE = 1

# Log file path
LOG_FILE = os.path.join(os.path.dirname(__file__), "..", "logs", "trade_log.csv")


# ─────────────────────────────────────────────
# STEP 1: FETCH PRICE HISTORY FROM ZERODHA
# ─────────────────────────────────────────────

def fetch_price_history(kite: KiteConnect, symbol: str, days: int = 30) -> pd.DataFrame:
    """
    Fetch the last `days` days of daily candle data for a symbol.
    Returns a DataFrame with columns: date, open, high, low, close, volume
    """
    # Get the instrument token for NSE
    instruments = kite.instruments("NSE")
    token = None
    for inst in instruments:
        if inst["tradingsymbol"] == symbol:
            token = inst["instrument_token"]
            break

    if token is None:
        print(f"⚠️  Could not find instrument token for {symbol}")
        return pd.DataFrame()

    # Date range
    to_date   = datetime.date.today()
    from_date = to_date - datetime.timedelta(days=days)

    # Fetch daily candles
    candles = kite.historical_data(
        instrument_token=token,
        from_date=from_date,
        to_date=to_date,
        interval="day"
    )

    df = pd.DataFrame(candles)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)
    return df


# ─────────────────────────────────────────────
# STEP 2: CALCULATE TECHNICAL INDICATORS
# ─────────────────────────────────────────────

def calculate_rsi(prices: pd.Series, period: int = 14) -> float:
    """
    Calculate RSI (Relative Strength Index).
    RSI > 70 = overbought (possibly sell)
    RSI < 30 = oversold (possibly buy)
    Returns the latest RSI value.
    """
    # Price changes day over day
    delta = prices.diff()

    # Separate gains and losses
    gains  = delta.clip(lower=0)
    losses = -delta.clip(upper=0)

    # Average gain and loss over the period
    avg_gain = gains.rolling(window=period).mean()
    avg_loss = losses.rolling(window=period).mean()

    # Relative strength
    rs  = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))

    # Return the most recent RSI value
    return round(float(rsi.iloc[-1]), 2)


def calculate_moving_averages(prices: pd.Series) -> dict:
    """
    Calculate short-term (10-day) and long-term (20-day) moving averages.
    If short MA > long MA → uptrend (bullish signal)
    If short MA < long MA → downtrend (bearish signal)
    """
    ma_10 = round(float(prices.rolling(window=10).mean().iloc[-1]), 2)
    ma_20 = round(float(prices.rolling(window=20).mean().iloc[-1]), 2)
    return {"ma_10": ma_10, "ma_20": ma_20}


def compute_indicators(df: pd.DataFrame) -> dict:
    """
    Given a price history DataFrame, compute all indicators.
    Returns a neat dict Claude can read.
    """
    close_prices = df["close"]

    current_price = round(float(close_prices.iloc[-1]), 2)
    prev_price    = round(float(close_prices.iloc[-2]), 2)
    change_pct    = round((current_price - prev_price) / prev_price * 100, 2)

    rsi  = calculate_rsi(close_prices)
    ma   = calculate_moving_averages(close_prices)

    # Simple trend signal from moving averages
    ma_signal = "BULLISH" if ma["ma_10"] > ma["ma_20"] else "BEARISH"

    # Volume check (is today's volume higher than average?)
    avg_volume = round(float(df["volume"].rolling(10).mean().iloc[-1]), 0)
    curr_volume = int(df["volume"].iloc[-1])
    volume_signal = "HIGH" if curr_volume > avg_volume else "NORMAL"

    return {
        "current_price":  current_price,
        "prev_close":     prev_price,
        "change_pct":     change_pct,
        "rsi":            rsi,
        "rsi_signal":     "OVERSOLD" if rsi < 30 else ("OVERBOUGHT" if rsi > 70 else "NEUTRAL"),
        "ma_10":          ma["ma_10"],
        "ma_20":          ma["ma_20"],
        "ma_signal":      ma_signal,
        "volume":         curr_volume,
        "avg_volume_10d": int(avg_volume),
        "volume_signal":  volume_signal,
    }


# ─────────────────────────────────────────────
# STEP 3: ASK CLAUDE TO MAKE A DECISION
# ─────────────────────────────────────────────

def ask_claude_for_decision(
    symbol: str,
    indicators: dict,
    current_holdings: dict,
    cash_balance: float
) -> dict:
    """
    Send all the market data to Claude.
    Claude returns: action (BUY/SELL/HOLD), reasoning, confidence.
    """
    client = Anthropic(api_key=ANTHROPIC_API_KEY)

    # How many shares we currently hold
    shares_held = current_holdings.get(symbol, 0)

    prompt = f"""
You are a disciplined paper trading bot making decisions based purely on technical indicators.
You are managing a simulated portfolio of ₹{STARTING_CAPITAL:,.0f} starting capital.

Current portfolio status:
- Cash available: ₹{cash_balance:,.2f}
- Shares of {symbol} currently held: {shares_held}

Today's technical data for {symbol}:
{json.dumps(indicators, indent=2)}

Technical rules to follow:
1. RSI < 30 (oversold) + MA signal BULLISH → Strong BUY signal
2. RSI > 70 (overbought) + MA signal BEARISH → Strong SELL signal
3. MA signal BULLISH + volume HIGH → Moderate BUY signal
4. MA signal BEARISH → Consider SELL if holding shares
5. Otherwise → HOLD

You must respond in this EXACT JSON format and nothing else:
{{
  "action": "BUY" or "SELL" or "HOLD",
  "shares": {SHARES_PER_TRADE} if BUY or SELL, 0 if HOLD,
  "reasoning": "2-3 sentences explaining your decision based on the indicators",
  "confidence": "HIGH" or "MEDIUM" or "LOW",
  "key_signal": "The single most important indicator driving this decision"
}}

Rules:
- Only BUY if cash_balance >= current_price × shares
- Only SELL if you currently hold shares (shares_held > 0)
- Be disciplined — don't trade just to trade
- Output ONLY the JSON. No markdown, no explanation outside the JSON.
"""

    response = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}]
    )

    raw = response.content[0].text.strip()

    # Parse Claude's JSON response
    try:
        decision = json.loads(raw)
    except json.JSONDecodeError:
        # If parsing fails, default to HOLD
        print(f"⚠️  Could not parse Claude's response for {symbol}. Defaulting to HOLD.")
        decision = {
            "action": "HOLD", "shares": 0,
            "reasoning": "Parse error — defaulting to HOLD",
            "confidence": "LOW", "key_signal": "N/A"
        }

    return decision


# ─────────────────────────────────────────────
# STEP 4: EXECUTE THE SIMULATED TRADE
# ─────────────────────────────────────────────

def execute_paper_trade(
    symbol: str,
    decision: dict,
    indicators: dict,
    holdings: dict,
    cash: float
) -> tuple[dict, float, dict]:
    """
    Update the simulated portfolio based on Claude's decision.
    Returns updated (holdings, cash, trade_record).
    """
    action      = decision["action"]
    shares      = decision["shares"]
    price       = indicators["current_price"]
    trade_value = price * shares

    trade_record = {
        "date":       datetime.date.today().isoformat(),
        "symbol":     symbol,
        "action":     action,
        "shares":     shares,
        "price":      price,
        "value":      0,
        "cash_after": cash,
        "confidence": decision["confidence"],
        "key_signal": decision["key_signal"],
        "reasoning":  decision["reasoning"],
    }

    if action == "BUY" and cash >= trade_value and shares > 0:
        holdings[symbol] = holdings.get(symbol, 0) + shares
        cash            -= trade_value
        trade_record["value"]      =  trade_value
        trade_record["cash_after"] = cash
        print(f"  ✅ BUY  {shares} × {symbol} @ ₹{price} = ₹{trade_value:,.2f}")

    elif action == "SELL" and holdings.get(symbol, 0) >= shares and shares > 0:
        holdings[symbol] -= shares
        if holdings[symbol] == 0:
            del holdings[symbol]
        cash            += trade_value
        trade_record["value"]      = -trade_value
        trade_record["cash_after"] = cash
        print(f"  ✅ SELL {shares} × {symbol} @ ₹{price} = ₹{trade_value:,.2f}")

    else:
        print(f"  ⏸️  HOLD {symbol} (no trade)")

    return holdings, cash, trade_record


# ─────────────────────────────────────────────
# STEP 5: LOG THE TRADE TO CSV
# ─────────────────────────────────────────────

def log_trade(trade_record: dict):
    """Append trade to the CSV log file."""
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)

    # Write header only if file doesn't exist
    file_exists = os.path.exists(LOG_FILE)

    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=trade_record.keys())
        if not file_exists:
            writer.writeheader()
        writer.writerow(trade_record)


# ─────────────────────────────────────────────
# STEP 6: PORTFOLIO SUMMARY
# ─────────────────────────────────────────────

def print_portfolio_summary(holdings: dict, cash: float, prices: dict):
    """Print a clean summary of current simulated portfolio."""
    print("\n" + "="*55)
    print("📊 SIMULATED PORTFOLIO SUMMARY")
    print("="*55)

    total_stock_value = 0
    for symbol, shares in holdings.items():
        price = prices.get(symbol, 0)
        value = price * shares
        total_stock_value += value
        print(f"  {symbol:<15} {shares} shares × ₹{price:,.2f} = ₹{value:,.2f}")

    total_value = cash + total_stock_value
    pnl         = total_value - STARTING_CAPITAL
    pnl_pct     = (pnl / STARTING_CAPITAL) * 100

    print(f"\n  Cash balance:   ₹{cash:>12,.2f}")
    print(f"  Stock value:    ₹{total_stock_value:>12,.2f}")
    print(f"  TOTAL VALUE:    ₹{total_value:>12,.2f}")
    print(f"  P&L vs start:   ₹{pnl:>12,.2f}  ({pnl_pct:+.2f}%)")
    print("="*55 + "\n")


# ─────────────────────────────────────────────
# MAIN — run one trading session
# ─────────────────────────────────────────────

def main():
    print("\n🤖 Zerodha AI Trader — Paper Trading Simulation")
    print("=" * 55)
    print(f"💰 Starting capital: ₹{STARTING_CAPITAL:,.0f}")
    print(f"📋 Watchlist: {', '.join(WATCHLIST)}")
    print("=" * 55 + "\n")

    # Load previous portfolio state (if any)
    state_file = os.path.join(os.path.dirname(__file__), "..", "data", "portfolio_state.json")
    os.makedirs(os.path.dirname(state_file), exist_ok=True)

    if os.path.exists(state_file):
        with open(state_file) as f:
            state    = json.load(f)
            holdings = state.get("holdings", {})
            cash     = state.get("cash", STARTING_CAPITAL)
        print(f"📂 Loaded previous state. Cash: ₹{cash:,.2f}, Holdings: {holdings}\n")
    else:
        holdings = {}
        cash     = float(STARTING_CAPITAL)
        print("🆕 Starting fresh portfolio.\n")

    # Connect to Kite
    kite = KiteConnect(api_key=KITE_API_KEY)
    kite.set_access_token(KITE_ACCESS_TOKEN)

    current_prices = {}

    # Process each stock in the watchlist
    for symbol in WATCHLIST:
        print(f"\n📈 Analysing {symbol}...")

        # Fetch price history
        df = fetch_price_history(kite, symbol, days=30)
        if df.empty or len(df) < 21:
            print(f"  ⚠️  Not enough data for {symbol}, skipping.")
            continue

        # Calculate indicators
        indicators = compute_indicators(df)
        current_prices[symbol] = indicators["current_price"]

        print(f"  Price: ₹{indicators['current_price']} | RSI: {indicators['rsi']} ({indicators['rsi_signal']}) | "
              f"MA Signal: {indicators['ma_signal']} | Volume: {indicators['volume_signal']}")

        # Ask Claude for a decision
        decision = ask_claude_for_decision(symbol, indicators, holdings, cash)
        print(f"  🤖 Claude says: {decision['action']} — {decision['reasoning'][:80]}...")

        # Execute the simulated trade
        holdings, cash, trade_record = execute_paper_trade(
            symbol, decision, indicators, holdings, cash
        )

        # Log the trade
        log_trade(trade_record)

    # Save updated portfolio state
    with open(state_file, "w") as f:
        json.dump({"holdings": holdings, "cash": cash, "last_run": datetime.date.today().isoformat()}, f, indent=2)

    # Print final portfolio summary
    print_portfolio_summary(holdings, cash, current_prices)
    print(f"📝 Trade log saved → {LOG_FILE}")
    print("✅ Session complete!\n")


if __name__ == "__main__":
    main()
