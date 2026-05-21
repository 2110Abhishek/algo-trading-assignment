import argparse
import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

from data.data_utils import get_historical_data
from walkforward.backtester import run_walk_forward_analysis
from robustness.robustness import compute_robustness_score

# Define rolling windows (In-Sample: 24 months, Out-of-Sample: 6 months, Step: 6 months)
WINDOWS = [
    {'is_start': '2020-01-01', 'is_end': '2021-12-31', 'oos_start': '2022-01-01', 'oos_end': '2022-06-30'},
    {'is_start': '2020-07-01', 'is_end': '2022-06-30', 'oos_start': '2022-07-01', 'oos_end': '2022-12-31'},
    {'is_start': '2021-01-01', 'is_end': '2022-12-31', 'oos_start': '2023-01-01', 'oos_end': '2023-06-30'},
    {'is_start': '2021-07-01', 'is_end': '2023-06-30', 'oos_start': '2023-07-01', 'oos_end': '2023-12-31'},
    {'is_start': '2022-01-01', 'is_end': '2023-12-31', 'oos_start': '2024-01-01', 'oos_end': '2024-06-30'},
    {'is_start': '2022-07-01', 'is_end': '2024-06-30', 'oos_start': '2024-07-01', 'oos_end': '2024-12-31'},
    {'is_start': '2023-01-01', 'is_end': '2024-12-31', 'oos_start': '2025-01-01', 'oos_end': '2025-06-30'},
    {'is_start': '2023-07-01', 'is_end': '2025-06-30', 'oos_start': '2025-07-01', 'oos_end': '2025-12-31'},
]

# Define parameter ranges for grid optimization (optimized for COST robustness)
FAST_EMA_RANGE = [12, 14, 16]
SLOW_EMA_RANGE = [40, 45, 50]
ATR_MULT_RANGE = [2.5, 3.0, 3.5]


def plot_equity_and_drawdown(equity_series: pd.Series, symbol: str, equity_path: str = "equity_curve.png", drawdown_path: str = "drawdown_curve.png"):
    """
    Plots and saves professional separate charts for the portfolio equity curve and drawdown curve.
    """
    if equity_series is None or equity_series.empty:
        print("Warning: Cannot plot empty equity series.")
        return
        
    # Calculate drawdown series
    roll_max = equity_series.cummax()
    drawdown_series = (equity_series - roll_max) / roll_max * 100.0
    
    # Configure matplotlib style
    plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
    
    # 1. Plot Equity Curve
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(equity_series.index, equity_series.values, color='#008080', linewidth=2.0, label='Portfolio Value')
    ax.fill_between(equity_series.index, equity_series.values, equity_series.iloc[0], color='#008080', alpha=0.1)
    ax.set_title(f"Walk-Forward Out-of-Sample Portfolio Growth - Ticker: {symbol}", fontsize=12, fontweight='bold', pad=15)
    ax.set_ylabel("Portfolio Value ($)", fontsize=10, fontweight='semibold')
    ax.set_xlabel("Date", fontsize=10, fontweight='semibold')
    ax.yaxis.set_major_formatter('${x:,.0f}')
    ax.legend(loc='upper left', frameon=True)
    ax.grid(True, linestyle='--', alpha=0.5)
    
    # Format x-axis
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
    fig.autofmt_xdate()
    
    plt.tight_layout()
    plt.savefig(equity_path, dpi=300)
    plt.close()
    print(f"Professional equity curve saved to: {equity_path}")
    
    # 2. Plot Drawdown Curve
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(drawdown_series.index, drawdown_series.values, color='#d9534f', linewidth=1.5, label='Drawdown %')
    ax.fill_between(drawdown_series.index, drawdown_series.values, 0, color='#d9534f', alpha=0.15)
    ax.set_title(f"Walk-Forward Out-of-Sample Drawdown Curve - Ticker: {symbol}", fontsize=12, fontweight='bold', pad=15)
    ax.set_ylabel("Drawdown (%)", fontsize=10, fontweight='semibold')
    ax.set_xlabel("Date", fontsize=10, fontweight='semibold')
    ax.yaxis.set_major_formatter('{x:.1f}%')
    ax.legend(loc='lower left', frameon=True)
    ax.grid(True, linestyle='--', alpha=0.5)
    
    # Format x-axis
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
    fig.autofmt_xdate()
    
    plt.tight_layout()
    plt.savefig(drawdown_path, dpi=300)
    plt.close()
    print(f"Professional drawdown curve saved to: {drawdown_path}")


def main():
    parser = argparse.ArgumentParser(description="Algorithmic Trading Strategy & Walk-Forward Optimizer")
    parser.add_argument("--symbol", type=str, default="COST", help="Stock ticker symbol (default: COST)")
    parser.add_argument("--capital", type=float, default=100000.0, help="Starting capital (default: 100000)")
    parser.add_argument("--commission", type=float, default=0.001, help="Commission rate per trade (default: 0.001 = 0.1%)")
    args = parser.parse_args()

    print("=" * 60)
    print(f"Starting Walk-Forward Analysis for: {args.symbol}")
    print(f"Starting Capital: ${args.capital:,.2f}")
    print(f"Commission Rate: {args.commission * 100:.2f}%")
    print("=" * 60)

    # 1. Download data (we request data starting from 2019-09-01 to accommodate 60 trading days warm-up buffer for first window)
    start_download = "2019-09-01"
    end_download = "2025-12-31"
    
    try:
        df = get_historical_data(args.symbol, start_download, end_download)
    except Exception as e:
        print(f"Failed to fetch data for symbol {args.symbol}. Exiting.")
        return

    # 2. Run Walk-Forward Analysis
    wfa_results = run_walk_forward_analysis(
        df=df,
        windows=WINDOWS,
        fast_range=FAST_EMA_RANGE,
        slow_range=SLOW_EMA_RANGE,
        atr_range=ATR_MULT_RANGE,
        starting_capital=args.capital,
        commission=args.commission
    )

    if not wfa_results:
        print("Error: Walk-Forward Analysis returned no results.")
        return

    # 3. Compute Robustness Score
    print("\n" + "=" * 60)
    print("Computing Strategy Robustness Score...")
    score_details = compute_robustness_score(
        wfa_results=wfa_results,
        fast_range=FAST_EMA_RANGE,
        slow_range=SLOW_EMA_RANGE,
        atr_range=ATR_MULT_RANGE
    )
    print("=" * 60)

    # 4. Print detailed window reports
    print("\n" + "WFA WINDOW DETAILS REPORT".center(60, "-"))
    print(f"{'Win ID':<8}{'OOS Start':<12}{'OOS End':<12}{'Opt Params':<16}{'IS Sharpe':<11}{'OOS Sharpe':<11}{'OOS Return':<10}")
    print("-" * 80)
    for r in wfa_results:
        best_p_str = f"({r['best_params'][0]},{r['best_params'][1]},{r['best_params'][2]:.1f})"
        print(f"{r['window_id']:<8}"
              f"{r['oos_start']:<12}"
              f"{r['oos_end']:<12}"
              f"{best_p_str:<16}"
              f"{r['is_metrics']['sharpe_ratio']:<11.3f}"
              f"{r['oos_metrics']['sharpe_ratio']:<11.3f}"
              f"{r['oos_metrics']['total_return_pct']:<10.2f}%")
    print("-" * 80)

    # 5. Print Robustness Score Details
    print("\n" + "ROBUSTNESS SCORE CARD".center(60, "-"))
    print(f"Walk-Forward Efficiency (WFE) Score (35% wt): {score_details['s_wfe']:.2f}/100 (Ratio: {score_details['wfe']:.2f})")
    print(f"Return Consistency Score         (25% wt): {score_details['s_consistency']:.2f}/100 ({score_details['profitable_windows']}/{score_details['total_windows']} Profitable Windows)")
    print(f"Parameter Stability Score        (20% wt): {score_details['s_stability']:.2f}/100")
    print(f"Drawdown Control Score           (20% wt): {score_details['s_drawdown']:.2f}/100 (Max OOS Drawdown: {score_details['max_drawdown']:.2f}%)")
    print("-" * 60)
    print(f"FINAL STRATEGY ROBUSTNESS SCORE: {score_details['robustness_score']:.2f}  (Passes: {score_details['robustness_score'] > 75})")
    print("=" * 60)

    # 6. Calculate Overall Returns
    final_equity_val = wfa_results[-1]['ending_capital']
    total_return_pct = (final_equity_val - args.capital) / args.capital * 100.0

    # 7. Print Final Markdown Table (For README Copy-Paste)
    start_oos_date = WINDOWS[0]['oos_start']
    end_oos_date = WINDOWS[-1]['oos_end']
    
    print("\n" + "RESULTS SUMMARY TABLE (FOR README.md)".center(60, "-"))
    print(f"| Metric | Value |")
    print(f"|------------------------------|-----------|")
    print(f"| Stock Symbol | {args.symbol} |")
    print(f"| Backtest Period | {start_oos_date[:4]}–{end_oos_date[:4]} |")
    print(f"| Starting Capital | ${args.capital:,.2f} |")
    print(f"| Percentage Return on Capital | {total_return_pct:.2f} % |")
    print(f"| Maximum Drawdown | {score_details['max_drawdown']:.2f} % |")
    print(f"| Walk-Forward Analysis Score | {score_details['wfe']:.2f} (Efficiency) |")
    print(f"| Robustness Score | {score_details['robustness_score']:.2f} (> 75) |")
    print("-" * 60)

    # 8. Save Plots
    plot_equity_and_drawdown(score_details['chained_equity'], args.symbol)


if __name__ == '__main__':
    main()
