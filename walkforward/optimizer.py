import pandas as pd
from typing import Tuple, Dict, List
from walkforward.backtester import run_single_backtest

def optimize_parameters(
    df: pd.DataFrame,
    start_date: str,
    end_date: str,
    fast_range: List[int],
    slow_range: List[int],
    atr_range: List[float],
    starting_capital: float = 100000.0,
    commission: float = 0.001
) -> Tuple[Tuple[int, int, float], Dict, Dict[Tuple[int, int, float], Dict]]:
    """
    Performs grid search parameter optimization on a given DataFrame (In-Sample period).
    Optimizes for the highest Sharpe Ratio. If Sharpe Ratio is tied, optimizes for Return/Drawdown (MAR ratio).
    
    Returns:
    - best_params: Tuple of (fast_period, slow_period, atr_multiplier)
    - best_metrics: Dict of metrics for the best parameters
    - all_results: Dict mapping each parameter tuple to its metrics dict
    """
    all_results = {}
    best_params = None
    best_sharpe = -float('inf')
    best_mar = -float('inf')  # Return/Drawdown ratio as tie breaker
    best_metrics = None

    for fast in fast_range:
        for slow in slow_range:
            # Skip invalid combinations where fast >= slow
            if fast >= slow:
                continue
            for atr in atr_range:
                try:
                    metrics = run_single_backtest(
                        df=df,
                        start_date=start_date,
                        end_date=end_date,
                        fast_period=fast,
                        slow_period=slow,
                        atr_multiplier=atr,
                        starting_capital=starting_capital,
                        commission=commission,
                        debug=False
                    )
                    
                    params = (fast, slow, atr)
                    all_results[params] = metrics
                    
                    sharpe = metrics['sharpe_ratio']
                    mdd = metrics['max_drawdown_pct']
                    ret = metrics['total_return_pct']
                    mar = ret / mdd if mdd > 0 else ret
                    
                    # Optimization objective: Maximize Sharpe Ratio
                    # If Sharpe is equal or very close (e.g. both 0), maximize MAR ratio as tie-breaker
                    if sharpe > best_sharpe:
                        best_sharpe = sharpe
                        best_mar = mar
                        best_params = params
                        best_metrics = metrics
                    elif abs(sharpe - best_sharpe) < 1e-6 and mar > best_mar:
                        best_sharpe = sharpe
                        best_mar = mar
                        best_params = params
                        best_metrics = metrics
                except Exception as e:
                    print(f"Error optimization run for params fast={fast}, slow={slow}, atr={atr}: {e}")
                    continue

    if best_params is None:
        raise ValueError("Optimization failed to find any valid parameters.")

    return best_params, best_metrics, all_results
