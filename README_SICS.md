# 📈 Sunil Iyer Covid Strategy

**My personal TradingView strategy — now powered by AI. Claude, GPT-4, and Gemini decide BUY/SELL/HOLD on all 50 Nifty stocks.**

> Built by [Sunil Kumar Iyer](https://github.com/linuxsunil) • Paper trading only • No real money involved

---

## The Strategy

Originally written as a TradingView Pine Script during COVID, this strategy uses three layers of RSI to filter noise and find high-probability entries:

```
RSI(9)         → base momentum indicator
WMA(21) of RSI → "Strength" line  (slow, red  in TradingView)
EMA(3)  of RSI → "Price"    line  (fast, green in TradingView)
50 line        → the key level — above is bullish, below is bearish
```

**BUY**  when EMA(3) crosses **above** WMA(21) AND RSI > 50
**SELL** when EMA(3) crosses **below** WMA(21) AND RSI < 50
**HOLD** everything else

---

## What this repo does

Runs the Sunil Iyer Covid Strategy on all **50 Nifty stocks** and lets an AI make the trading decision:

```
Price history → RSI(9) + WMA(21) + EMA(3) → Signal detected → AI decides → Trade logged
```

You pick the AI:
- 🤖 **Claude**  (Anthropic) — `ANTHROPIC_API_KEY`
- 🤖 **GPT-4**   (OpenAI)    — `OPENAI_API_KEY`
- 🤖 **Gemini**  (Google)    — `GEMINI_API_KEY` ← **FREE** at aistudio.google.com
- 🔬 **Compare** — all 3 AIs look at the same chart and vote

---

## 🚀 Quick Start

### 1. Clone
```bash
git clone https://github.com/linuxsunil/sunil-iyer-covid-strategy
cd sunil-iyer-covid-strategy
```

### 2. Install
```bash
pip install -r requirements.txt
```

### 3. Set your API key (Gemini is free!)
```bash
# Windows
$env:GEMINI_API_KEY="AIza...your_key"

# Mac/Linux
export GEMINI_API_KEY="AIza...your_key"
```
Get a free Gemini key at **aistudio.google.com** → Get API Key

### 4. Run
```bash
# Demo mode — no Zerodha account needed
python src/sunil_iyer_covid.py --demo --ai gemini

# Compare all 3 AIs on the same data
python src/sunil_iyer_covid.py --demo --compare

# Real Zerodha data
python src/sunil_iyer_covid.py --ai claude
```

---

## 📊 Sample Output

```
📊 RELIANCE
────────────────────────────────────────
  Price:  ₹2,643.00
  RSI(9): 28.4  (ABOVE 50 ✅)
  EMA(3) of RSI: 31.2  |  WMA(21) of RSI: 29.8
  Crossover: EMA is ABOVE WMA ✅
  🎯 HM Signal: STRONG_BUY

  🤖 GEMINI: BUY | HIGH | EMA crossed above WMA with RSI in bullish zone
    ✅ BUY 1×RELIANCE @ ₹2,643.00

════════════════════════════════════════
💼 PORTFOLIO SUMMARY
════════════════════════════════════════
  TCS:        1 share  @ ₹3,955 = ₹3,955
  RELIANCE:   3 shares @ ₹2,643 = ₹7,929
  KOTAKBANK: 80 shares @ ₹1,136 = ₹90,880

  Cash:        ₹  1,948.80
  Stock value: ₹ 97,878.97
  TOTAL:       ₹ 99,827.77
  P&L:         ₹   -172.23 (-0.17%)

✅ Run complete — 50 stocks scanned, 5 positions held
```

---

## 🔬 Compare Mode — 3 AIs, 1 Chart

```bash
python src/sunil_iyer_covid.py --demo --compare
```

```
  CLAUDE  : BUY   | HIGH   | EMA(3) crossed above WMA(21)...
  GPT     : BUY   | MEDIUM | RSI above 50 confirms bullish...
  GEMINI  : HOLD  | LOW    | Waiting for stronger confirmation...
  🗳️  Majority vote → BUY
```

---

## 📁 Project Structure

```
sunil-iyer-covid-strategy/
├── src/
│   ├── sunil_iyer_covid.py   # Main strategy — 50 Nifty stocks, multi-AI
│   ├── tv_trader.py          # Paste values directly from TradingView
│   ├── demo_trader.py        # Basic RSI+MA demo trader
│   └── trader.py             # Real Zerodha live data
├── data/
│   └── my_chart.json         # TradingView indicator template
├── logs/                     # All trade decisions logged here as CSV
├── requirements.txt
└── README.md
```

---

## 🔑 Getting API Keys

| AI | Where | Cost |
|----|-------|------|
| Gemini | aistudio.google.com | **FREE** |
| Claude | console.anthropic.com | Free credits on signup |
| GPT-4 | platform.openai.com | Paid |

---

## ⚠️ Disclaimer

This is a **personal research project** for educational purposes only. This is **not financial advice**. The Sunil Iyer Covid Strategy is shared as-is for learning. Always consult a SEBI-registered advisor before investing real money.

---

## 📜 License

MIT — free to use, fork, and build on.

---

*Strategy by Sunil Kumar Iyer • Built with [Kite Connect](https://kite.trade), [Claude AI](https://anthropic.com), and Python*
