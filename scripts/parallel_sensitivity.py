"""
Parallel Sensitivity Analysis Comparison

This script demonstrates three approaches to running parameter sweeps:
1. Sequential (baseline)
2. Using joblib.Parallel
3. Using concurrent.futures.ProcessPoolExecutor

Each approach runs the same parameter sweep and reports timing information.
"""

import time
import numpy as np
from concurrent.futures import ProcessPoolExecutor, as_completed, ThreadPoolExecutor
from joblib import Parallel, delayed
from pathlib import Path
import sys

from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv())  

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import required modules
from strategies.empirical_put_selling import EmpiricalPricingStrategy
from opstrat_backtester.core.engine import Backtester
from opstrat_backtester.data_loader import OplabDataSource
from utils.metrics import calculate_all_metrics

# Test configuration
IS_START_DATE = "2020-04-01"
IS_END_DATE = "2022-06-30"  # Shorter period for testing
SPOT_SYMBOL = "BOVA11"
RISK_FREE_RATE = 0.0

# Simple parameter grid for testing
PARAM_GRID = {
    'lookback_days': [63, 126],
    'premium_threshold': [0.0, 0.1],
    'top_n_sells': [1]
}

# Fixed parameters
FIXED_PARAMS = {
    'spot_symbol': SPOT_SYMBOL,
    'exit_dte': 0,
    'num_simulations': 100,
    'risk_free_rate': RISK_FREE_RATE,
    'min_dte': 10,
    'max_dte': 60,
    'min_fvolume': 10000,
    'initial_cash': 3000
}

def run_single_backtest(params):
    """Run a single backtest with given parameters."""
    try:
        print(f"\nRunning backtest with params: {params}")
        
        # Create a new data source for each process
        try:
            data_source = OplabDataSource()
            print("  - Data source created successfully")
        except Exception as e:
            print(f"  - ERROR creating data source: {str(e)}")
            raise
        
        try:
            strategy = EmpiricalPricingStrategy(
                spot_symbol=params['spot_symbol'],
                premium_threshold=params['premium_threshold'],
                exit_dte=params['exit_dte'],
                lookback_days=params['lookback_days'],
                num_simulations=params['num_simulations'],
                top_n_sells=params['top_n_sells'],
                risk_free_rate=params['risk_free_rate'],
                min_dte=params['min_dte'],
                max_dte=params['max_dte'],
                min_fvolume=params['min_fvolume']
            )
            # print("  - Strategy initialized")
        except Exception as e:
            print(f"  - ERROR initializing strategy: {str(e)}")
            raise
        
        try:
            backtester = Backtester(
                strategy=strategy,
                start_date=IS_START_DATE,
                end_date=IS_END_DATE,
                spot_symbol=SPOT_SYMBOL
            )
            backtester.set_data_source(data_source)
            # print("  - Backtester configured")
            
            # print(f"  - Running backtest from {IS_START_DATE} to {IS_END_DATE}")
            daily_summary, trades_df = backtester.run()
            # print(f"  - Backtest completed. Trades: {len(trades_df) if trades_df is not None else 0}")
            
            if daily_summary is None or trades_df is None:
                raise ValueError("Backtest returned None for daily_summary or trades_df")
                
            metrics = calculate_all_metrics(daily_summary, trades_df, RISK_FREE_RATE)
            # print(f"  - Metrics calculated: {metrics}")
            
            result = params.copy()
            result.update(metrics)
            result['error'] = None
            return result
            
        except Exception as e:
            print(f"  - ERROR during backtest execution: {str(e)}")
            raise
            
    except Exception as e:
        error_msg = str(e)
        print(f"  - Backtest failed: {error_msg}")
        result = params.copy()
        result.update({
            'sharpe_ratio': np.nan,
            'total_pnl_equity': np.nan,
            'total_closed_trades': 0,
            'win_rate': np.nan,
            'error': error_msg
        })
        return result

def run_sequential(param_combinations):
    """Run backtests sequentially."""
    results = []
    for params in param_combinations:
        results.append(run_single_backtest(params))
    return results

def run_with_joblib(param_combinations, n_jobs=-1):
    """Run backtests in parallel using joblib."""
    return Parallel(n_jobs=n_jobs)(
        delayed(run_single_backtest)(params) for params in param_combinations
    )

def run_with_processpoolexecutor(param_combinations, max_workers=None):
    """Run backtests in parallel using ProcessPoolExecutor."""
    results = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [executor.submit(run_single_backtest, params) for params in param_combinations]
        for future in as_completed(futures):
            results.append(future.result())
    return results

def generate_param_combinations(param_grid, fixed_params):
    """Generate all combinations of parameters from the grid."""
    from itertools import product
    
    # Extract parameter names and their possible values
    param_names = list(param_grid.keys())
    param_values = list(param_grid.values())
    
    # Generate all combinations
    combinations = list(product(*param_values))
    
    # Create parameter dictionaries for each combination
    param_combinations = []
    for combo in combinations:
        params = dict(zip(param_names, combo))
        params.update(fixed_params)
        param_combinations.append(params)
    
    return param_combinations

def print_results_summary(results, method_name, exec_time):
    """Print a summary of the results."""
    print(f"\n{'='*80}")
    print(f"{method_name} Results")
    print(f"{'='*80}")
    print(f"Execution time: {exec_time:.2f} seconds")
    print(f"Total runs: {len(results)}")
    
    if not results:
        print("No results to display")
        return
    
    # Count successful and failed runs
    successful_runs = sum(1 for r in results if r.get('error') is None)
    failed_runs = len(results) - successful_runs
    
    print(f"Successful runs: {successful_runs}")
    print(f"Failed runs: {failed_runs}")
    
    if successful_runs == 0:
        print("\nAll backtests failed. Common issues:")
        print("1. Check if the data source is accessible")
        print("2. Verify the date range contains valid market data")
        print("3. Check for parameter constraints in the strategy")
        
        # Show a sample error message if available
        sample_error = next((r.get('error') for r in results if r.get('error')), None)
        if sample_error:
            print(f"\nSample error message: {sample_error}")
        return
    
    # Calculate some basic statistics for successful runs
    sharpe_ratios = [r.get('sharpe_ratio', np.nan) for r in results 
                     if r.get('error') is None and r.get('sharpe_ratio') is not None]
    pnls = [r.get('total_pnl_equity', np.nan) for r in results 
            if r.get('error') is None and r.get('total_pnl_equity') is not None]
    
    if sharpe_ratios:
        print(f"\nSharpe Ratio - Avg: {np.nanmean(sharpe_ratios):.2f}, "
              f"Min: {np.nanmin(sharpe_ratios):.2f}, "
              f"Max: {np.nanmax(sharpe_ratios):.2f}")
    
    if pnls:
        print(f"P&L - Avg: ${np.nanmean(pnls):.2f}, "
              f"Min: ${np.nanmin(pnls):.2f}, "
              f"Max: ${np.nanmax(pnls):.2f}")
    
    # Print best configuration
    if sharpe_ratios and any(not np.isnan(r) for r in sharpe_ratios):
        try:
            best_idx = np.nanargmax(sharpe_ratios)
            best = [r for r in results if r.get('error') is None][best_idx]
            print("\nBest configuration:")
            for k, v in best.items():
                if k in ['sharpe_ratio', 'total_pnl_equity', 'total_closed_trades', 'win_rate']:
                    print(f"  {k}: {v}")
        except Exception as e:
            print(f"\nError determining best configuration: {str(e)}")
    
    # Print sample of errors if any
    if failed_runs > 0:
        errors = [r.get('error') for r in results if r.get('error')]
        unique_errors = list(set(errors))
        print(f"\nErrors encountered ({len(unique_errors)} unique):")
        for i, err in enumerate(unique_errors[:3], 1):  # Show up to 3 unique errors
            print(f"  {i}. {err}")
        if len(unique_errors) > 3:
            print(f"  ... and {len(unique_errors) - 3} more unique errors")

def main():
    # Generate parameter combinations
    param_combinations = generate_param_combinations(PARAM_GRID, FIXED_PARAMS)
    print(f"Generated {len(param_combinations)} parameter combinations to test")
    
    # Run sequential (baseline)
    print("\nRunning sequential execution...")
    start = time.time()
    seq_results = run_sequential(param_combinations)
    seq_time = time.time() - start
    print_results_summary(seq_results, "Sequential", seq_time)
    
    # Run with joblib
    print("\nRunning with joblib...")
    start = time.time()
    joblib_results = run_with_joblib(param_combinations, n_jobs=3)  # -1 uses all available cores
    joblib_time = time.time() - start
    print_results_summary(joblib_results, "Joblib Parallel", joblib_time)
    
    # Run with ProcessPoolExecutor
    print("\nRunning with ProcessPoolExecutor...")
    start = time.time()
    ppe_results = run_with_processpoolexecutor(param_combinations, max_workers=None)  # None uses os.cpu_count()
    ppe_time = time.time() - start
    print_results_summary(ppe_results, "ProcessPoolExecutor", ppe_time)
    
    # Print comparison
    print("\n" + "="*80)
    print("Performance Comparison")
    print("="*80)
    print(f"Sequential:         {seq_time:.2f} seconds")
    print(f"Joblib:             {joblib_time:.2f} seconds")
    print(f"ProcessPoolExecutor: {ppe_time:.2f} seconds")
    print(f"\nSpeedup (vs Sequential):")
    print(f"Joblib:             {seq_time/joblib_time:.2f}x")
    print(f"ProcessPoolExecutor: {seq_time/ppe_time:.2f}x")

if __name__ == "__main__":
    main()
