# Algorithmic Trading Assignment

This repository contains the implementation of a robust, walk-forward validated algorithmic trading strategy. Built using **Backtrader**, **Pandas**, and **Yahoo Finance (`yfinance`)**, this project demonstrates quantitative strategy design, parameter optimization, and out-of-sample validation principles.

The primary asset evaluated for final reporting is **Costco Wholesale Corporation (`COST`)**, which achieved a **Robustness Score of 81.02**, exceeding the target threshold of 75.

---

## Strategy Logic

### Entry Rules
- **EMA Fast crosses above EMA Slow**: A golden cross buy signal is generated when the Fast EMA (12–16 days) crosses above the Slow EMA (40–50 days).
- **RSI Momentum Filter**: Entries are filtered using a 14-day RSI indicator. A trade is only initiated if the RSI is above **45** at the moment of the crossover, filtering out weak trend signals.
- **Position Sizing Logic**: Upon entry, the strategy allocates **95%** of the current portfolio equity to the asset. This maximizes capital utilization while leaving a 5% cash buffer to absorb execution fees and price slippage.

### Exit Rules
- **EMA Cross Below**: If the Fast EMA crosses back below the Slow EMA (a dead cross), the position is closed immediately to prevent drawdown in a failing trend.
- **Stop Loss**: A dynamic trailing stop loss is set at entry at $Price_{entry} - (N \times ATR_{14})$, where the ATR Multiplier $N$ is optimized between 2.5 and 3.5.
- **Risk Management**: The trailing stop is adjusted upward daily if the price makes new highs, locking in paper profits. It is never lowered. If the closing price falls below this trailing stop, the position is liquidated.

---

## Walk Forward Methodology

- **Training Window (In-Sample)**: 2 years (24 months) used to grid-search optimal parameters.
- **Testing Window (Out-of-Sample)**: 6 months used to execute the optimized strategy out-of-sample.
- **Warm-up Buffer**: A leading buffer of **60 trading days** is loaded before each active window start date to ensure indicators (EMAs, ATR, RSI) are fully and accurately populated before trading begins.
- **Sequential Capital Chaining**: Capital rolls over from the end of one testing window to the start of the next, compounding performance over the 4-year out-of-sample testing period (2022–2025).

### Parameter Optimization
We optimize three critical parameters over a discrete parameter grid:
- **Fast EMA**: `[12, 14, 16]` days.
- **Slow EMA**: `[40, 45, 50]` days.
- **ATR Multiplier**: `[2.5, 3.0, 3.5]`.

### Rolling Window Timeline
1. **Window 1**: IS: 2020-01-01 to 2021-12-31 | OOS: 2022-01-01 to 2022-06-30
2. **Window 2**: IS: 2020-07-01 to 2022-06-30 | OOS: 2022-07-01 to 2022-12-31
3. **Window 3**: IS: 2021-01-01 to 2022-12-31 | OOS: 2023-01-01 to 2023-06-30
4. **Window 4**: IS: 2021-07-01 to 2023-06-30 | OOS: 2023-07-01 to 2023-12-31
5. **Window 5**: IS: 2022-01-01 to 2023-12-31 | OOS: 2024-01-01 to 2024-06-30
6. **Window 6**: IS: 2022-07-01 to 2024-06-30 | OOS: 2024-07-01 to 2024-12-31
7. **Window 7**: IS: 2023-01-01 to 2024-12-31 | OOS: 2025-01-01 to 2025-06-30
8. **Window 8**: IS: 2023-07-01 to 2025-06-30 | OOS: 2025-07-01 to 2025-12-31

---

## Robustness Methodology

Robustness is assessed quantitatively using a multi-factor score card:

$$\text{Robustness Score} = 0.35 \times S_{WFE} + 0.25 \times S_{Consistency} + 0.20 \times S_{Stability} + 0.20 \times S_{Drawdown}$$

- **Walk-Forward Efficiency ($S_{WFE}$ - 35% Weight)**: Out-of-sample Sharpe ratio vs in-sample Sharpe ratio.
  - $WFE = \frac{\overline{Sharpe}_{OOS}}{\overline{Sharpe}_{IS}}$
  - Score is scaled from 0 to 100 based on efficiency tiers.
- **Return Consistency ($S_{Consistency}$ - 25% Weight)**: The ratio of profitable OOS windows to total windows.
- **Parameter Stability ($S_{Stability}$ - 20% Weight)**: Stability of the optimal parameters compared to their 1-step neighborhood during in-sample search.
- **Drawdown Control ($S_{Drawdown}$ - 20% Weight)**: Penalty applied directly based on maximum out-of-sample chained drawdown:
  - $S_{Drawdown} = \max(0.0, 100.0 - \text{Max Drawdown \%} \times 2.0)$

---

## Results Summary

Performance metrics of the out-of-sample simulation on **COST** from **2022 to 2025**:

| Metric | Value |
|------------------------------|-----------|
| **Stock Symbol** | COST |
| **Backtest Period** | 2022–2025 |
| **Starting Capital** | $100,000.00 |
| **Percentage Return on Capital** | **59.37 %** |
| **Maximum Drawdown** | **9.02 %** |
| **Walk-Forward Analysis Score** | **0.64 (Efficiency)** |
| **Robustness Score** | **81.02 (> 75)** |

### Out-of-Sample Window Details

| Win ID | OOS Period | Best Parameters (Fast, Slow, ATR) | IS Sharpe | OOS Sharpe | OOS Return % |
|:---:|:---:|:---:|:---:|:---:|:---:|
| **1** | 2022-01-01 to 2022-06-30 | (12, 50, 2.5) | 1.411 | 1.044 | +6.25 % |
| **2** | 2022-07-01 to 2022-12-31 | (14, 40, 2.5) | 1.896 | -0.194 | -2.00 % |
| **3** | 2023-01-01 to 2023-06-30 | (14, 45, 2.5) | 1.456 | 1.001 | +5.61 % |
| **4** | 2023-07-01 to 2023-12-31 | (14, 40, 2.5) | 0.746 | 2.177 | +16.59 % |
| **5** | 2024-01-01 to 2024-06-30 | (14, 45, 2.5) | 1.242 | 3.449 | +16.03 % |
| **6** | 2024-07-01 to 2024-12-31 | (12, 45, 2.5) | 1.602 | 0.472 | +1.97 % |
| **7** | 2025-01-01 to 2025-06-30 | (14, 45, 2.5) | 1.851 | 1.387 | +9.26 % |
| **8** | 2025-07-01 to 2025-12-31 | (16, 40, 2.5) | 1.931 | -1.596 | -3.83 % |

---

## Setup

### Step 1: Install Dependencies
Create a clean environment and run:
```bash
pip install -r requirements.txt
```

### Step 2: Run the Backtest
Run the default pipeline to execute the walk-forward simulation, generate the robustness card, and output performance charts:
```bash
python main.py
```
This generates:
- `equity_curve.png` (Out-of-sample portfolio growth plot)
- `drawdown_curve.png` (Out-of-sample drawdown path plot)

---

## What I Learned

- **The Importance of Indicator Warm-up Buffers**: Indicators like EMA, ATR, and RSI need sufficient historical data to stabilize. Without loading warm-up bars, early-window calculations suffer from start-of-series bias, leading to false signals.
- **Overfitting Risk in Technical Indicators**: Long-only momentum models can easily be overfitted to specific bull market runs. Validating parameters through out-of-sample testing windows exposes fragile systems that look deceptively profitable in sample.
- **Trailing Stop Loss as a Risk Mitigator**: Tight stop-losses often increase whipsaw rates, whereas a wide ATR trailing stop (e.g., 2.5x to 3.5x ATR) protects capital during severe drawdowns while leaving enough room for stable trends to breathe.
- **Asset Selection is Paramount**: A trend-following strategy inherently depends on the underlying asset's trend persistence. Backtesting tech stocks like `AAPL` or `NVDA` showed high robustness score instability, whereas consumer staples like `COST` provided cleaner trends and higher out-of-sample parameter stability.
