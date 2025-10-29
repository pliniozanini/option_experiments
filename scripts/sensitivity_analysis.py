"""
Sensitivity Analysis Script

Systematically test parameter variations on In-Sample data.
This script helps identify robust parameter configurations before OOS testing.

IMPORTANT: Only use In-Sample data (2018-2021) for this analysis.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv())

import pandas as pd
import numpy as np
from itertools import product
from datetime import datetime

from opstrat_backtester.core.engine import Backtester
from opstrat_backtester.data_loader import OplabDataSource

from strategies.empirical_put_selling import EmpiricalPricingStrategy
from utils.metrics import calculate_all_metrics
from utils.reporting import create_sensitivity_summary, format_parameter_summary
from utils.visualization import plot_parameter_sensitivity, plot_sensitivity_heatmap


# In-Sample Period - DO NOT CHANGE
IS_START_DATE = "2020-04-01"
IS_END_DATE = "2022-12-31"

# Fixed parameters
SPOT_SYMBOL = "BOVA11"
RISK_FREE_RATE = 0.0
NUM_SIMULATIONS = 10000  # Reduced for quick validation


def run_parameter_sweep(
    parameter_grid: dict,
    fixed_params: dict,
    output_dir: str = "results/is_analysis"
):
    """
    Run systematic parameter sweep on In-Sample data.
    
    Parameters
    ----------
    parameter_grid : dict
        Dictionary mapping parameter names to lists of values to test
    fixed_params : dict
        Dictionary of fixed parameters
    output_dir : str
        Output directory for results
        
    Returns
    -------
    pd.DataFrame
        Results dataframe with all parameter combinations and metrics
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    print("="*80)
    print("IN-SAMPLE SENSITIVITY ANALYSIS")
    print("="*80)
    print(f"\nPeriod: {IS_START_DATE} to {IS_END_DATE}")
    print(f"Underlying: {SPOT_SYMBOL}")
    print("\nParameter Grid:")
    for param, values in parameter_grid.items():
        print(f"  {param}: {values}")
    print("\nFixed Parameters:")
    for param, value in fixed_params.items():
        print(f"  {param}: {value}")
    print("\n" + "="*80 + "\n")
    
    # Generate all parameter combinations
    param_names = list(parameter_grid.keys())
    param_values = list(parameter_grid.values())
    combinations = list(product(*param_values))
    
    total_runs = len(combinations)
    print(f"Total parameter combinations to test: {total_runs}\n")
    
    # Initialize data source once
    data_source = OplabDataSource()
    
    # Store results
    results_list = []
    
    # Run backtest for each combination
    for idx, combo in enumerate(combinations, 1):
        # Create parameter dictionary
        params = dict(zip(param_names, combo))
        params.update(fixed_params)
        
        print(f"\n[{idx}/{total_runs}] Testing configuration:")
        for param, value in params.items():
            if param not in ['spot_symbol', 'risk_free_rate', 'num_simulations']:
                print(f"  {param}: {value}")
        
        try:
            # Instantiate strategy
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
            
            # Set up backtester
            backtester = Backtester(
                strategy=strategy,
                start_date=IS_START_DATE,
                end_date=IS_END_DATE,
                spot_symbol=SPOT_SYMBOL
            )
            backtester.set_data_source(data_source)
            
            # Run backtest
            daily_summary, trades_df = backtester.run()
            
            # Calculate metrics
            metrics = calculate_all_metrics(daily_summary, trades_df, RISK_FREE_RATE)
            
            # Store results
            result = params.copy()
            result.update(metrics)
            results_list.append(result)
            
            # Print key metrics using available keys
            sharpe = metrics.get('sharpe_ratio', float('nan'))
            pnl_equity = metrics.get('total_pnl_equity', metrics.get('total_pnl_trades', 0.0))
            trades = metrics.get('total_closed_trades', 0)
            win_rate_pct = metrics.get('win_rate_pct', metrics.get('win_rate', 0.0) * 100)

            print(
                "  -> Sharpe: {sharpe:.3f}, P&L: {pnl:.2f}, Trades: {trades}, Win Rate: {win_rate:.2f}%".format(
                    sharpe=sharpe,
                    pnl=pnl_equity,
                    trades=trades,
                    win_rate=win_rate_pct
                )
            )
            
        except Exception as e:
            print(f"  -> ERROR: {str(e)}")
            # Store failed run with NaN metrics
            result = params.copy()
            result.update({
                'sharpe_ratio': np.nan,
                'total_pnl_equity': np.nan,
                'total_pnl_trades': np.nan,
                'total_closed_trades': 0,
                'win_rate': np.nan,
                'win_rate_pct': np.nan,
                'error': str(e)
            })
            results_list.append(result)
    
    # Create results dataframe
    results_df = pd.DataFrame(results_list)
    
    # Save results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results_file = output_path / f"sensitivity_results_{timestamp}.csv"
    results_df.to_csv(results_file, index=False)
    print(f"\n\nSaved results to: {results_file}")
    
    # Generate summary
    print("\n" + "="*80)
    print("SENSITIVITY ANALYSIS SUMMARY")
    print("="*80)
    
    # Overall statistics
    print(f"\nTotal runs: {len(results_df)}")
    print(f"Successful runs: {results_df['sharpe_ratio'].notna().sum()}")
    print(f"Failed runs: {results_df['sharpe_ratio'].isna().sum()}")
    
    if results_df['sharpe_ratio'].notna().any():
        print(f"\nSharpe Ratio Statistics:")
        print(f"  Mean:   {results_df['sharpe_ratio'].mean():.3f}")
        print(f"  Median: {results_df['sharpe_ratio'].median():.3f}")
        print(f"  Std:    {results_df['sharpe_ratio'].std():.3f}")
        print(f"  Min:    {results_df['sharpe_ratio'].min():.3f}")
        print(f"  Max:    {results_df['sharpe_ratio'].max():.3f}")
        
        # Best configuration
        best_idx = results_df['sharpe_ratio'].idxmax()
        best_config = results_df.loc[best_idx]
        
        print(f"\nBest Configuration (by Sharpe Ratio):")
        for param in param_names:
            print(f"  {param}: {best_config[param]}")
        print(f"  Sharpe Ratio: {best_config['sharpe_ratio']:.3f}")
        best_pnl = best_config.get('total_pnl_equity', best_config.get('total_pnl_trades', 0.0))
        best_win_rate = best_config.get('win_rate_pct', best_config.get('win_rate', 0.0) * 100)
        best_trades = best_config.get('total_closed_trades', 0)

        print(f"  Total P&L: {best_pnl:.2f}")
        print(f"  Win Rate: {best_win_rate:.2f}%")
        print(f"  Total Closed Trades: {best_trades}")
    
    print("\n" + "="*80 + "\n")
    
    return results_df


def analyze_single_parameter(
    parameter: str,
    values: list,
    baseline_params: dict,
    output_dir: str = "results/is_analysis/single_param"
):
    """
    Analyze sensitivity to a single parameter.
    
    Parameters
    ----------
    parameter : str
        Parameter name to vary
    values : list
        List of values to test
    baseline_params : dict
        Baseline parameter configuration
    output_dir : str
        Output directory
        
    Returns
    -------
    pd.DataFrame
        Results dataframe
    """
    print(f"\n{'='*80}")
    print(f"SINGLE PARAMETER SENSITIVITY: {parameter}")
    print(f"{'='*80}\n")
    
    parameter_grid = {parameter: values}
    
    sweep_results = run_parameter_sweep(
        parameter_grid=parameter_grid,
        fixed_params=baseline_params,
        output_dir=output_dir
    )

    # Generate parameter-specific summary
    if not sweep_results.empty and 'sharpe_ratio' in sweep_results.columns:
        summary = format_parameter_summary(sweep_results, parameter, 'sharpe_ratio')
        print(summary)
        
        # Save summary
        output_path = Path(output_dir)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        summary_file = output_path / f"{parameter}_summary_{timestamp}.txt"
        with open(summary_file, 'w') as f:
            f.write(summary)
        
        # Plot sensitivity
        plot_parameter_sensitivity(
            sweep_results,
            parameter=parameter,
            metrics=['sharpe_ratio', 'max_drawdown', 'win_rate'],
            title=f"Sensitivity to {parameter}",
            save_path=str(output_path / f"{parameter}_sensitivity_{timestamp}.png")
        )
    
    return sweep_results


if __name__ == "__main__":
    # Baseline configuration
    BASELINE_PARAMS = {
        'spot_symbol': SPOT_SYMBOL,
        'premium_threshold': 0.0,
        'exit_dte': 0,
        'lookback_days': 252,
        'num_simulations': NUM_SIMULATIONS,
        'top_n_sells': 2,
        'risk_free_rate': RISK_FREE_RATE,
        'min_dte': 0,
        'max_dte': 60,
        'min_fvolume': 100000,
        'initial_cash': 3000
    }
    
    # Choose analysis type
    analysis_type = "full"  # Options: "single", "grid", "full"
    
    if analysis_type == "single":
        # Test one parameter at a time (recommended for initial exploration)
        
        print("\nTesting LOOKBACK_DAYS sensitivity...")
        lookback_results = analyze_single_parameter(
            parameter='lookback_days',
            values=[63, 126, 252, 504, 756, 1008],
            baseline_params={k: v for k, v in BASELINE_PARAMS.items() if k != 'lookback_days'},
            output_dir='results/is_analysis/lookback_days'
        )
        
        print("\nTesting PREMIUM_THRESHOLD sensitivity...")
        premium_results = analyze_single_parameter(
            parameter='premium_threshold',
            values=[0.0, 0.05, 0.1, 0.15],
            baseline_params={k: v for k, v in BASELINE_PARAMS.items() if k != 'premium_threshold'},
            output_dir='results/is_analysis/premium_threshold'
        )
        
        print("\nTesting TOP_N_SELLS sensitivity...")
        topn_results = analyze_single_parameter(
            parameter='top_n_sells',
            values=[1, 2, 5, 10, 15],
            baseline_params={k: v for k, v in BASELINE_PARAMS.items() if k != 'top_n_sells'},
            output_dir='results/is_analysis/top_n_sells'
        )
        
        print("\nTesting min_fvolume sensitivity...")
        topn_results = analyze_single_parameter(
            parameter='min_fvolume',
            values=[10000, 20000, 30000, 50000, 100000, 200000],
            baseline_params={k: v for k, v in BASELINE_PARAMS.items() if k != 'min_fvolume'},
            output_dir='results/is_analysis/min_fvolume'
        )
    
    elif analysis_type == "grid":
        # Test 2D parameter grid (for heatmap analysis)
        
        PARAMETER_GRID = {
            'lookback_days': [63, 252],# 504, 1008],
            # 'premium_threshold': [0.0, 0.05, 0.1, 0.15],
            'top_n_sells': [1, 2],# 5, 10],
            # 'min_fvolume': [10000, 20000, 30000, 50000, 100000, 200000]
        }
        
        FIXED_PARAMS = {
            'spot_symbol': SPOT_SYMBOL,
            'exit_dte': 0,
            'num_simulations': NUM_SIMULATIONS,
            # 'top_n_sells': 2,
            'risk_free_rate': RISK_FREE_RATE,
            'min_dte': 10,
            'max_dte': 60,
            'min_fvolume': 100000,
            'initial_cash': 3000,
            'premium_threshold': 0.0
        }
        
        results_df = run_parameter_sweep(
            parameter_grid=PARAMETER_GRID,
            fixed_params=FIXED_PARAMS,
            output_dir='results/is_analysis/grid_search'
        )
        
        # Generate heatmap
        if not results_df.empty:
            plot_sensitivity_heatmap(
                results_df,
                param1='lookback_days',
                param2='premium_threshold',
                metric='sharpe_ratio',
                title='Sharpe Ratio Heatmap',
                save_path='results/is_analysis/grid_search/heatmap.png'
            )
    
    elif analysis_type == "full":
        # Full parameter sweep (WARNING: This will take a long time!)
        
        PARAMETER_GRID = {
            'lookback_days': [63, 126, 252, 504, 1008],
            'premium_threshold': [0.0, 0.05, 0.1, 0.15],
            'top_n_sells': [1, 5, 10, 15],
            'min_fvolume': [10000, 20000, 50000, 100000, 200000]
        }
        
        FIXED_PARAMS = {
            'spot_symbol': SPOT_SYMBOL,
            'exit_dte': 0,
            'num_simulations': NUM_SIMULATIONS,
            'risk_free_rate': RISK_FREE_RATE,
            'min_dte': 10,
            'max_dte': 60,
            'initial_cash': 3000
        }
        
        print("\nWARNING: Full parameter sweep will test "
              f"{np.prod([len(v) for v in PARAMETER_GRID.values()])} combinations.")
        print("This may take several hours to complete.")
        
        response = input("\nContinue? (yes/no): ")
        
        if response.lower() == 'yes':
            results_df = run_parameter_sweep(
                parameter_grid=PARAMETER_GRID,
                fixed_params=FIXED_PARAMS,
                output_dir='results/is_analysis/full_sweep'
            )
        else:
            print("Full sweep cancelled.")
    
    print("\n" + "="*80)
    print("SENSITIVITY ANALYSIS COMPLETE")
    print("="*80)
    print("\nNext Steps:")
    print("1. Review the results in the output directory")
    print("2. Analyze parameter stability and robustness")
    print("3. Select a final configuration based on:")
    print("   - Consistent performance across similar parameters")
    print("   - Reasonable number of trades")
    print("   - Alignment with strategy hypothesis")
    print("4. Document your reasoning for parameter selection")
    print("5. Proceed to OOS validation with selected configuration")
    print("\n" + "="*80 + "\n")
