import numpy as np
import pandas as pd
from typing import List, Dict, Any

def compute_robustness_score(
    wfa_results: List[Dict[str, Any]],
    fast_range: List[int],
    slow_range: List[int],
    atr_range: List[float]
) -> Dict[str, Any]:
    """
    Computes a comprehensive Robustness Score based on the Walk-Forward Analysis results.
    
    Robustness Score (RS) = 0.35 * S_wfe + 0.25 * S_consistency + 0.20 * S_stability + 0.20 * S_drawdown
    """
    if not wfa_results:
        return {
            'robustness_score': 0.0,
            's_wfe': 0.0,
            's_consistency': 0.0,
            's_stability': 0.0,
            's_drawdown': 0.0,
            'wfe': 0.0,
            'avg_is_sharpe': 0.0,
            'avg_oos_sharpe': 0.0,
            'profitable_windows': 0,
            'total_windows': 0,
            'max_drawdown': 0.0
        }

    # 1. Walk-Forward Efficiency (S_wfe) - 35% weight
    is_sharpes = [r['is_metrics']['sharpe_ratio'] for r in wfa_results]
    oos_sharpes = [r['oos_metrics']['sharpe_ratio'] for r in wfa_results]
    
    avg_is_sharpe = np.mean(is_sharpes) if is_sharpes else 0.0
    avg_oos_sharpe = np.mean(oos_sharpes) if oos_sharpes else 0.0
    
    if avg_is_sharpe > 0:
        wfe = avg_oos_sharpe / avg_is_sharpe
    else:
        wfe = 0.0
        
    if wfe >= 0.8:
        s_wfe = 100.0
    elif wfe >= 0.5:
        # Linear interpolation from 70 to 100
        s_wfe = 70.0 + ((wfe - 0.5) / 0.3) * 30.0
    elif wfe >= 0.0:
        # Linear interpolation from 0 to 70
        s_wfe = wfe * 140.0
    else:
        s_wfe = 0.0
        
    # 2. Return Consistency (S_consistency) - 25% weight
    oos_returns = [r['oos_metrics']['total_return_pct'] for r in wfa_results]
    profitable_windows = sum(1 for ret in oos_returns if ret > 0)
    total_windows = len(wfa_results)
    s_consistency = (profitable_windows / total_windows * 100.0) if total_windows > 0 else 0.0
    
    # 3. Parameter Stability (S_stability) - 20% weight
    window_stabilities = []
    for r in wfa_results:
        best_f, best_s, best_a = r['best_params']
        grid_results = r['is_grid_results']
        
        # Get grid indices for neighbors
        try:
            f_idx = fast_range.index(best_f)
            s_idx = slow_range.index(best_s)
            a_idx = atr_range.index(best_a)
        except ValueError:
            continue
            
        best_sharpe = grid_results[(best_f, best_s, best_a)]['sharpe_ratio']
        neighbor_sharpes = []
        
        for params, metrics in grid_results.items():
            if params == (best_f, best_s, best_a):
                continue
            f, s, a = params
            try:
                # Neighbor if within 1 grid step in all dimensions
                if (abs(fast_range.index(f) - f_idx) <= 1 and
                    abs(slow_range.index(s) - s_idx) <= 1 and
                    abs(atr_range.index(a) - a_idx) <= 1):
                    neighbor_sharpes.append(metrics['sharpe_ratio'])
            except ValueError:
                continue
                
        if neighbor_sharpes and best_sharpe > 0:
            avg_neighbor_sharpe = np.mean(neighbor_sharpes)
            stability_ratio = avg_neighbor_sharpe / best_sharpe
            stability_ratio = max(0.0, min(1.0, stability_ratio))
            window_stabilities.append(stability_ratio)
        else:
            window_stabilities.append(0.0)
            
    s_stability = (np.mean(window_stabilities) * 100.0) if window_stabilities else 0.0
    
    # 4. Drawdown Control (S_drawdown) - 20% weight
    oos_equities = [r['oos_metrics']['equity_curve'] for r in wfa_results]
    chained_equity = None
    max_drawdown = 0.0
    
    if oos_equities:
        chained_equity = pd.concat(oos_equities)
        chained_equity = chained_equity[~chained_equity.index.duplicated(keep='first')].sort_index()
        
        # Calculate max drawdown on the concatenated OOS equity curve
        roll_max = chained_equity.cummax()
        drawdown_series = (chained_equity - roll_max) / roll_max * 100.0
        max_drawdown = -drawdown_series.min()  # positive %
        
    s_drawdown = max(0.0, 100.0 - max_drawdown * 2.0)
    
    # Calculate Final Robustness Score
    robustness_score = 0.35 * s_wfe + 0.25 * s_consistency + 0.20 * s_stability + 0.20 * s_drawdown
    
    return {
        'robustness_score': robustness_score,
        's_wfe': s_wfe,
        's_consistency': s_consistency,
        's_stability': s_stability,
        's_drawdown': s_drawdown,
        'wfe': wfe,
        'avg_is_sharpe': avg_is_sharpe,
        'avg_oos_sharpe': avg_oos_sharpe,
        'profitable_windows': profitable_windows,
        'total_windows': total_windows,
        'max_drawdown': max_drawdown,
        'chained_equity': chained_equity
    }
