import backtrader as bt
import pandas as pd
import numpy as np
from typing import List, Dict, Tuple, Any
from strategy.strategy import EmaAtrRsiStrategy

class ValueTracker(bt.Analyzer):
    """
    Custom analyzer to track daily portfolio value and dates.
    """
    def __init__(self):
        self.values = []
        self.dates = []
        
    def next(self):
        self.values.append(self.strategy.broker.getvalue())
        self.dates.append(self.strategy.data.datetime.date(0))
        
    def get_analysis(self):
        return {'dates': self.dates, 'values': self.values}


def run_single_backtest(
    df: pd.DataFrame, 
    fast_period: int, 
    slow_period: int, 
    atr_multiplier: float, 
    start_date: str,
    end_date: str,
    starting_capital: float = 100000.0, 
    commission: float = 0.001,
    debug: bool = False
) -> Dict[str, Any]:
    """
    Runs a single Backtrader simulation for a given parameter set with warm-up buffer.
    """
    # Ensure index is sorted datetime
    df = df.sort_index()
    
    # Get data up to end_date
    df_filtered = df.loc[:end_date]
    if df_filtered.empty:
        raise ValueError(f"No historical data found up to end_date {end_date}")
        
    # Find index of first row on or after start_date
    start_dt = pd.to_datetime(start_date)
    active_rows = df_filtered[df_filtered.index >= start_dt]
    if active_rows.empty:
        raise ValueError(f"No trading data available in active range {start_date} to {end_date}")
        
    first_active_idx = df_filtered.index.get_indexer([active_rows.index[0]], method='bfill')[0]
    
    # We want 60 trading days of warm-up before start_date
    start_idx = max(0, first_active_idx - 60)
    df_slice = df_filtered.iloc[start_idx:]
    
    # Initialize Cerebro
    cerebro = bt.Cerebro()
    
    # Add strategy with start_date parameters for active trading guard
    start_date_obj = pd.to_datetime(start_date).date()
    cerebro.addstrategy(
        EmaAtrRsiStrategy,
        fast_period=fast_period,
        slow_period=slow_period,
        atr_multiplier=atr_multiplier,
        start_date=start_date_obj,
        debug=debug
    )
    
    # Define custom Pandas data feed to map columns
    class PandasData(bt.feeds.PandasData):
        params = (
            ('datetime', None),
            ('open', 'open'),
            ('high', 'high'),
            ('low', 'low'),
            ('close', 'close'),
            ('volume', 'volume'),
            ('openinterest', None),
        )
    
    data = PandasData(dataname=df_slice)
    cerebro.adddata(data)
    
    # Set broker configurations
    cerebro.broker.setcash(starting_capital)
    cerebro.broker.setcommission(commission=commission)
    cerebro.addsizer(bt.sizers.PercentSizer, percents=95)
    
    # Add Analyzers
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')
    cerebro.addanalyzer(ValueTracker, _name='value_tracker')
    
    # Run simulation
    results = cerebro.run()
    strat = results[0]
    
    # Daily portfolio values
    vt_analysis = strat.analyzers.value_tracker.get_analysis()
    equity_curve = pd.Series(vt_analysis['values'], index=pd.to_datetime(vt_analysis['dates']))
    
    # Filter equity curve to active period only
    active_equity = equity_curve.loc[start_date:end_date]
    if active_equity.empty:
        active_equity = equity_curve
        
    # Recalculate metrics on active period equity curve
    starting_value = active_equity.iloc[0]
    final_value = active_equity.iloc[-1]
    total_return_pct = (final_value - starting_value) / starting_value * 100.0
    
    # Calculate Max Drawdown
    roll_max = active_equity.cummax()
    drawdown_series = (active_equity - roll_max) / roll_max * 100.0
    max_drawdown_pct = -drawdown_series.min()
    
    # Calculate Sharpe Ratio from daily returns of active period
    daily_returns = active_equity.pct_change().dropna()
    if len(daily_returns) > 1 and daily_returns.std() > 0:
        # Standard annualized Sharpe ratio (assuming 252 trading days)
        # Using risk free rate = 0
        sharpe_ratio = (daily_returns.mean() / daily_returns.std()) * np.sqrt(252)
    else:
        sharpe_ratio = 0.0
        
    # Trade statistics
    trade_analysis = strat.analyzers.trades.get_analysis()
    total_trades = trade_analysis.get('total', {}).get('total', 0)
    won_trades = trade_analysis.get('won', {}).get('total', 0)
    lost_trades = trade_analysis.get('lost', {}).get('total', 0)
    win_rate = (won_trades / total_trades * 100.0) if total_trades > 0 else 0.0
    
    return {
        'starting_capital': starting_value,
        'final_value': final_value,
        'total_return_pct': total_return_pct,
        'sharpe_ratio': sharpe_ratio,
        'max_drawdown_pct': max_drawdown_pct,
        'total_trades': total_trades,
        'win_rate': win_rate,
        'equity_curve': active_equity
    }


def run_walk_forward_analysis(
    df: pd.DataFrame,
    windows: List[Dict[str, str]],
    fast_range: List[int],
    slow_range: List[int],
    atr_range: List[float],
    starting_capital: float = 100000.0,
    commission: float = 0.001
) -> List[Dict[str, Any]]:
    """
    Runs Walk-Forward Analysis across a series of rolling windows.
    Chains capital from one OOS window to the next.
    """
    # Import optimize_parameters locally to avoid circular dependencies
    from walkforward.optimizer import optimize_parameters
    
    wfa_results = []
    current_capital = starting_capital
    
    for i, w in enumerate(windows):
        window_id = i + 1
        is_start, is_end = w['is_start'], w['is_end']
        oos_start, oos_end = w['oos_start'], w['oos_end']
        
        print(f"\n--- Walk-Forward Window {window_id}/{len(windows)} ---")
        print(f"In-Sample (IS)  : {is_start} to {is_end}")
        print(f"Out-of-Sample (OOS): {oos_start} to {oos_end}")
        
        # 1. Optimize on In-Sample data
        print("Optimizing parameters on In-Sample data...")
        best_params, best_is_metrics, is_grid_results = optimize_parameters(
            df=df,
            start_date=is_start,
            end_date=is_end,
            fast_range=fast_range,
            slow_range=slow_range,
            atr_range=atr_range,
            starting_capital=current_capital,
            commission=commission
        )
        
        print(f"Best parameters selected: Fast={best_params[0]}, Slow={best_params[1]}, ATR={best_params[2]:.1f}")
        print(f"In-Sample Sharpe: {best_is_metrics['sharpe_ratio']:.4f}, Return: {best_is_metrics['total_return_pct']:.2f}%")
        
        # 2. Run Out-of-Sample simulation using best parameters
        print("Running Out-of-Sample test...")
        oos_metrics = run_single_backtest(
            df=df,
            start_date=oos_start,
            end_date=oos_end,
            fast_period=best_params[0],
            slow_period=best_params[1],
            atr_multiplier=best_params[2],
            starting_capital=current_capital,
            commission=commission,
            debug=False
        )
        
        print(f"Out-of-Sample Sharpe: {oos_metrics['sharpe_ratio']:.4f}, Return: {oos_metrics['total_return_pct']:.2f}%")
        
        # Roll over the capital to the next window
        previous_capital = current_capital
        current_capital = oos_metrics['final_value']
        
        # Store results
        wfa_results.append({
            'window_id': window_id,
            'is_start': is_start,
            'is_end': is_end,
            'oos_start': oos_start,
            'oos_end': oos_end,
            'best_params': best_params,
            'is_metrics': best_is_metrics,
            'oos_metrics': oos_metrics,
            'is_grid_results': is_grid_results,  # Stored for parameter sensitivity scoring
            'starting_capital': previous_capital,
            'ending_capital': current_capital
        })
        
    return wfa_results
