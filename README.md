# 🤖 zerodha-ai-trader

**I gave Claude ₹1,00,000 and let it trade Zerodha for 30 days. Here's what happened.**

A paper trading simulator where Claude AI makes BUY / SELL / HOLD decisions using real technical indicators — RSI and Moving Averages — on Zerodha data. Zero real money involved.

---

## How it works

```
Real Zerodha prices  →  RSI + MA calculation  →  Claude decides  →  Simulated trade logged
```

1. Fetches 30 days of price history per stock from Kite Connect
2. Computes **RSI (14-day)** and **10/20-day Moving Averages**
3. Passes clean indicator data to **Claude AI** with a strict ruleset
4. Claude returns `BUY`, `SELL`, or `HOLD` with reasoning
5. Trade is **logged to CSV** — nothing executed on Zerodha

---

## Decision Rules Claude Follows

| Condition | Action |
|-----------|--------|
| RSI < 30 (oversold) + MA Bullish | **BUY** |
| RSI > 70 (overbought) + MA Bearish | **SELL** |
| MA Bullish + High Volume | **BUY** (moderate) |
| MA Bearish (holding shares) | **SELL** |
| Everything else | **HOLD** |

Claude also gives a natural-language `reasoning` for every decision — great for your LinkedIn posts.

---

## 🚀 Quick Start

### 1. Try demo mode (no Zerodha needed!)
```bash
git clone https://github.com/your-username/zerodha-ai-trader
cd zerodha-ai-trader
pip install -r requirements.txt

export ANTHROPIC_API_KEY="your_claude_key"

# Simulate 5 trading days
python src/demo_trader.py

# Simulate 30 days
python src/demo_trader.py --days 30
```

### 2. Use real Zerodha data
```bash
export KITE_API_KEY="your_kite_key"
export KITE_ACCESS_TOKEN="your_access_token"
export ANTHROPIC_API_KEY="your_claude_key"

# Run one trading session
python src/trader.py
```

---

## 📊 Sample Output

```
📅 Day 1: 2026-04-16
──────────────────────────────────────────────────────────
  📈 RELIANCE: ₹2,643 | RSI 28.4 (OVERSOLD) | MA BULLISH | Vol HIGH
  🤖 Claude: BUY — RSI at 28.4 is clearly oversold territory,
     and the 10-day MA above 20-day confirms bullish trend...
    ✅ BUY 1×RELIANCE @ ₹2,643 = ₹2,643.00

  📈 TCS: ₹3,812 | RSI 54.1 (NEUTRAL) | MA BULLISH | Vol NORMAL
  🤖 Claude: HOLD — RSI is neutral with no strong signal...
    ⏸️  HOLD TCS

  💼 End of day: Cash ₹97,357 | Stocks ₹2,643 | Total ₹1,00,000 | P&L +₹0
```

---

## 📁 Project Structure

```
zerodha-ai-trader/
├── src/
│   ├── trader.py          # Real Zerodha data (requires Kite credentials)
│   └── demo_trader.py     # Mock data (no credentials needed)
├── logs/
│   └── trade_log.csv      # Every decision logged here
├── data/
│   └── portfolio_state.json  # Persists holdings between runs
├── requirements.txt
└── README.md
```

---

## 📝 What Gets Logged (trade_log.csv)

| date | symbol | action | shares | price | value | cash_after | confidence | key_signal | reasoning |
|------|--------|--------|--------|-------|-------|------------|------------|------------|-----------|
| 2026-04-16 | RELIANCE | BUY | 1 | 2643 | 2643 | 97357 | HIGH | RSI oversold | RSI at 28.4 confirms oversold... |

Perfect for analysis, charts, and LinkedIn posts.

---

## ⏰ Automate (Run Every Market Day)

```bash
# Add to crontab — runs at 9:20 AM Mon-Fri
20 9 * * 1-5 KITE_API_KEY=xxx KITE_ACCESS_TOKEN=xxx ANTHROPIC_API_KEY=xxx python /path/to/src/trader.py
```

---

## 🔑 Getting Credentials

**Zerodha Kite Connect:**
1. Sign up at [developers.kite.trade](https://developers.kite.trade)
2. Create an app → get API Key + Secret
3. Generate a daily access token

**Claude API:**
1. Sign up at [console.anthropic.com](https://console.anthropic.com)
2. Create an API key

---

## 💡 Extend It

Ideas for contributors:
- Add more indicators: MACD, Bollinger Bands, EMA
- Add a `--report` flag that generates a weekly P&L summary
- Add Telegram/email notifications for each trade
- Add a performance chart using matplotlib

---

## ⚠️ Disclaimer

This is a **research and educational project**. It does **not** execute real trades. Claude is making simulated decisions — this is not financial advice. Past paper-trading performance means nothing about real returns. Always consult a SEBI-registered advisor before investing.

---

## 📜 License

MIT — free to use, fork, and learn from.

---

*Built with [Kite Connect](https://kite.trade/docs/connect/v3/), [Claude AI](https://anthropic.com), and pandas*
