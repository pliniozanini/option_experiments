"""
Benchmark Comparison Script

Compare the empirical pricing strategy against simple benchmark strategies
on the OOS period to validate that it provides genuine edge.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv())

import pandas as pd
from datetime import datetime

from opstrat_backtester.core.engine import Backtester
from opstrat_backtester.data_loader import OplabDataSource

from strategies.empirical_put_selling import EmpiricalPricingStrategy
from strategies.benchmarks import (
    RandomPutSellingStrategy,
    HighIVPutSellingStrategy,
    ATMPutSellingStrategy
)
from utils.metrics import calculate_all_metrics
from utils.visualization import plot_pnl_comparison
from utils.reporting import create_comparison_table, save_results


# OOS Period for comparison
OOS_START_DATE = "2022-01-01"
OOS_END_DATE = "2023-12-31"

SPOT_SYMBOL = "BOVA11"
RISK_FREE_RATE = 0.10


def run_benchmark_comparison(
    empirical_config: dict,
    benchmark_configs: dict,
    output_dir: str = "results/benchmark_comparison"
):
    """
    Run benchmark comparison on OOS data.
    
    Parameters
    ----------
    empirical_config : dict
        Configuration for empirical pricing strategy
    benchmark_configs : dict
        Dictionary mapping benchmark names to their configurations
    output_dir : str
        Output directory
        
    Returns
    -------
    dict
        Dictionary with results for all strategies
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    print("="*80)
    print("BENCHMARK COMPARISON")
    print("="*80)
    print(f"\nPeriod: {OOS_START_DATE} to {OOS_END_DATE}")
    print(f"Underlying: {SPOT_SYMBOL}")
    print("\nStrategies to compare:")
    print("  1. Empirical Pricing Strategy (main)")
    for name in benchmark_configs.keys():
        print(f"  2. {name}")
    print("\n" + "="*80 + "\n")
    
    # Initialize data source
    data_source = OplabDataSource()
    
    all_results = {}
    all_metrics = {}
    
    # --- Run Empirical Strategy ---
    print("\n" + "-"*80)
    print("Running Empirical Pricing Strategy...")
    print("-"*80 + "\n")
    
    strategy_empirical = EmpiricalPricingStrategy(
        spot_symbol=empirical_config['spot_symbol'],
        premium_threshold=empirical_config['premium_threshold'],
        target_dte=empirical_config['target_dte'],
        exit_dte=empirical_config['exit_dte'],
        lookback_days=empirical_config['lookback_days'],
        num_simulations=empirical_config['num_simulations'],
        top_n_sells=empirical_config['top_n_sells'],
        risk_free_rate=empirical_config['risk_free_rate']
    )
    
    backtester_empirical = Backtester(
        strategy=strategy_empirical,
        start_date=OOS_START_DATE,
        end_date=OOS_END_DATE,
        spot_symbol=SPOT_SYMBOL
    )
    backtester_empirical.set_data_source(data_source)
    
    daily_summary_emp, trades_df_emp = backtester_empirical.run()
    metrics_emp = calculate_all_metrics(daily_summary_emp, trades_df_emp, RISK_FREE_RATE)
    
    all_results['Empirical Pricing'] = {
        'daily_summary': daily_summary_emp,
        'trades': trades_df_emp,
        'metrics': metrics_emp,
        'config': empirical_config
    }
    all_metrics['Empirical Pricing'] = metrics_emp
    
    print(f"Sharpe: {metrics_emp['sharpe_ratio']:.3f}, "
          f"P&L: {metrics_emp['final_pnl']:.2f}, "
          f"Trades: {metrics_emp['total_trades']}")
    
    # --- Run Benchmark Strategies ---
    for benchmark_name, benchmark_config in benchmark_configs.items():
        print("\n" + "-"*80)
        print(f"Running {benchmark_name}...")
        print("-"*80 + "\n")
        
        # Instantiate appropriate strategy
        if benchmark_name == "Random Put Selling":
            strategy = RandomPutSellingStrategy(**benchmark_config)
        elif benchmark_name == "High IV Put Selling":
            strategy = HighIVPutSellingStrategy(**benchmark_config)
        elif benchmark_name == "ATM Put Selling":
            strategy = ATMPutSellingStrategy(**benchmark_config)
        else:
            print(f"Unknown benchmark: {benchmark_name}")
            continue
        
        backtester = Backtester(
            strategy=strategy,
            start_date=OOS_START_DATE,
            end_date=OOS_END_DATE,
            spot_symbol=SPOT_SYMBOL
        )
        backtester.set_data_source(data_source)
        
        daily_summary, trades_df = backtester.run()
        metrics = calculate_all_metrics(daily_summary, trades_df, RISK_FREE_RATE)
        
        all_results[benchmark_name] = {
            'daily_summary': daily_summary,
            'trades': trades_df,
            'metrics': metrics,
            'config': benchmark_config
        }
        all_metrics[benchmark_name] = metrics
        
        print(f"Sharpe: {metrics['sharpe_ratio']:.3f}, "
              f"P&L: {metrics['final_pnl']:.2f}, "
              f"Trades: {metrics['total_trades']}")
    
    # --- Create Comparison Table ---
    print("\n" + "="*80)
    print("COMPARISON RESULTS")
    print("="*80 + "\n")
    
    comparison_df = create_comparison_table(
        all_metrics,
        metrics=[
            'sharpe_ratio', 'final_pnl', 'max_drawdown', 'max_drawdown_pct',
            'win_rate', 'total_trades', 'avg_pnl', 'profit_factor'
        ],
        save_path=str(output_path / "benchmark_comparison.csv")
    )
    
    print(comparison_df.to_string(index=False))
    print("\n")
    
    # --- Analysis ---
    print("="*80)
    print("BENCHMARK ANALYSIS")
    print("="*80 + "\n")
    
    emp_sharpe = metrics_emp['sharpe_ratio']
    benchmark_sharpes = [
        metrics['sharpe_ratio'] 
        for name, metrics in all_metrics.items() 
        if name != 'Empirical Pricing'
    ]
    
    if benchmark_sharpes:
        best_benchmark_sharpe = max(benchmark_sharpes)
        
        print(f"Empirical Strategy Sharpe: {emp_sharpe:.3f}")
        print(f"Best Benchmark Sharpe:     {best_benchmark_sharpe:.3f}")
        print(f"Difference:                {emp_sharpe - best_benchmark_sharpe:+.3f}\n")
        
        if emp_sharpe > best_benchmark_sharpe + 0.2:
            print("✓ STRONG: Empirical strategy significantly outperforms benchmarks")
            print("  The strategy demonstrates genuine edge over simple alternatives.")
        elif emp_sharpe > best_benchmark_sharpe:
            print("✓ MODERATE: Empirical strategy outperforms benchmarks")
            print("  The strategy shows some edge, but margin is modest.")
        else:
            print("❌ WEAK: Empirical strategy does not outperform benchmarks")
            print("  The complexity of empirical pricing may not be justified.")
            print("  Consider whether simpler approaches are more practical.")
    
    print("\n" + "="*80 + "\n")
    
    # --- Save Results ---
    print("Saving benchmark comparison results...")
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    for strategy_name, result in all_results.items():
        strategy_dir = output_path / strategy_name.lower().replace(" ", "_")
        save_results(
            daily_summary=result['daily_summary'],
            trades_df=result['trades'],
            metrics=result['metrics'],
            config=result['config'],
            output_dir=str(strategy_dir),
            prefix=strategy_name.lower().replace(" ", "_")
        )
    
    # --- Generate Comparison Plots ---
    print("\nGenerating comparison plots...")
    
    plot_pnl_comparison(
        results={
            name: result['daily_summary'] 
            for name, result in all_results.items()
        },
        title=f"{SPOT_SYMBOL} Strategy Comparison (OOS)",
        save_path=str(output_path / f"strategy_comparison_{timestamp}.png")
    )
    
    # Save comprehensive report
    report_file = output_path / f"benchmark_report_{timestamp}.txt"
    with open(report_file, 'w') as f:
        f.write("="*80 + "\n")
        f.write("BENCHMARK COMPARISON REPORT\n")
        f.write("="*80 + "\n\n")
        
        f.write(f"Period: {OOS_START_DATE} to {OOS_END_DATE}\n")
        f.write(f"Underlying: {SPOT_SYMBOL}\n\n")
        
        f.write("Strategies Compared:\n")
        f.write("-"*80 + "\n")
        for strategy_name in all_results.keys():
            f.write(f"  - {strategy_name}\n")
        f.write("\n")
        
        f.write("Performance Comparison:\n")
        f.write("-"*80 + "\n")
        f.write(comparison_df.to_string(index=False))
        f.write("\n\n")
        
        f.write("="*80 + "\n")
    
    print(f"Saved comprehensive report to: {report_file}")
    
    print("\n" + "="*80)
    print("BENCHMARK COMPARISON COMPLETE")
    print("="*80)
    print("\nNext Steps:")
    print("1. Analyze whether empirical strategy justifies its complexity")
    print("2. Consider risk-adjusted returns (Sharpe ratio) not just P&L")
    print("3. Document findings in final report")
    print("4. Make honest assessment of strategy viability")
    print("\n" + "="*80 + "\n")
    
    return all_results


if __name__ == "__main__":
    # Configuration for empirical strategy (use final OOS-validated config)
    EMPIRICAL_CONFIG = {
        'spot_symbol': SPOT_SYMBOL,
        'premium_threshold': 0.10,
        'target_dte': 30,
        'exit_dte': 0,
        'lookback_days': 252,
        'num_simulations': 10000,
        'top_n_sells': 3,
        'risk_free_rate': RISK_FREE_RATE
    }
    
    # Benchmark configurations (use similar parameters for fair comparison)
    BENCHMARK_CONFIGS = {
        'Random Put Selling': {
            'spot_symbol': SPOT_SYMBOL,
            'target_dte': 30,
            'exit_dte': 0,
            'num_puts': 3,
            'dte_tolerance': 5,
            'random_seed': 42
        },
        'High IV Put Selling': {
            'spot_symbol': SPOT_SYMBOL,
            'target_dte': 30,
            'exit_dte': 0,
            'num_puts': 3,
            'dte_tolerance': 5
        },
        'ATM Put Selling': {
            'spot_symbol': SPOT_SYMBOL,
            'target_dte': 30,
            'exit_dte': 0,
            'num_puts': 3,
            'dte_tolerance': 5,
            'moneyness_tolerance': 0.05
        }
    }
    
    # Run comparison
    results = run_benchmark_comparison(
        empirical_config=EMPIRICAL_CONFIG,
        benchmark_configs=BENCHMARK_CONFIGS,
        output_dir='results/benchmark_comparison'
    )
