"""
Out-of-Sample (OOS) Validation Script

Run the selected strategy configuration on unseen OOS data.

CRITICAL RULES:
1. Only run this ONCE with the final configuration selected from IS analysis
2. Do NOT modify parameters based on OOS results
3. Document the results honestly, even if poor
4. Compare IS vs OOS performance critically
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
from opstrat_backtester.analytics.plots import plot_pnl

from strategies.empirical_put_selling import EmpiricalPricingStrategy
from utils.metrics import calculate_all_metrics, format_metrics_report
from utils.visualization import plot_drawdown, plot_trade_distribution, plot_pnl_comparison
from utils.reporting import save_results


# Out-of-Sample Period - DO NOT CHANGE
OOS_START_DATE = "2022-01-01"
OOS_END_DATE = "2023-12-31"

# In-Sample Period (for comparison)
IS_START_DATE = "2018-01-01"
IS_END_DATE = "2021-12-31"

# Fixed parameters
SPOT_SYMBOL = "BOVA11"
RISK_FREE_RATE = 0.10


def run_oos_validation(
    final_config: dict,
    run_is_comparison: bool = True,
    output_dir: str = "results/oos_validation"
):
    """
    Run OOS validation with final selected configuration.
    
    Parameters
    ----------
    final_config : dict
        Final strategy configuration selected from IS analysis
    run_is_comparison : bool
        Whether to also run IS period for comparison
    output_dir : str
        Output directory
        
    Returns
    -------
    dict
        Dictionary with OOS and optionally IS results
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    print("="*80)
    print("OUT-OF-SAMPLE VALIDATION")
    print("="*80)
    print("\n⚠️  CRITICAL REMINDER ⚠️")
    print("This validation should be run ONLY ONCE with the final configuration.")
    print("Do NOT adjust parameters based on these results.")
    print("\n" + "="*80 + "\n")
    
    print(f"OOS Period: {OOS_START_DATE} to {OOS_END_DATE}")
    print(f"Underlying: {SPOT_SYMBOL}")
    print("\nFinal Configuration:")
    for param, value in final_config.items():
        print(f"  {param}: {value}")
    print("\n" + "="*80 + "\n")
    
    # Confirm with user
    response = input("Proceed with OOS validation? (yes/no): ")
    if response.lower() != 'yes':
        print("OOS validation cancelled.")
        return None
    
    # Initialize data source
    data_source = OplabDataSource()
    
    results = {}
    
    # --- Run OOS Backtest ---
    print("\n" + "="*80)
    print("RUNNING OOS BACKTEST")
    print("="*80 + "\n")
    
    strategy_oos = EmpiricalPricingStrategy(
        spot_symbol=final_config['spot_symbol'],
        premium_threshold=final_config['premium_threshold'],
        target_dte=final_config['target_dte'],
        exit_dte=final_config['exit_dte'],
        lookback_days=final_config['lookback_days'],
        num_simulations=final_config['num_simulations'],
        top_n_sells=final_config['top_n_sells'],
        risk_free_rate=final_config['risk_free_rate']
    )
    
    backtester_oos = Backtester(
        strategy=strategy_oos,
        start_date=OOS_START_DATE,
        end_date=OOS_END_DATE,
        spot_symbol=SPOT_SYMBOL
    )
    backtester_oos.set_data_source(data_source)
    
    print("Running OOS backtest...")
    daily_summary_oos, trades_df_oos = backtester_oos.run()
    
    print("\nOOS backtest completed!")
    
    # Calculate OOS metrics
    metrics_oos = calculate_all_metrics(daily_summary_oos, trades_df_oos, RISK_FREE_RATE)
    
    print("\n" + "="*80)
    print("OOS RESULTS")
    print("="*80)
    print(format_metrics_report(metrics_oos))
    
    results['oos'] = {
        'daily_summary': daily_summary_oos,
        'trades': trades_df_oos,
        'metrics': metrics_oos
    }
    
    # --- Run IS Backtest for Comparison ---
    if run_is_comparison:
        print("\n" + "="*80)
        print("RUNNING IS BACKTEST FOR COMPARISON")
        print("="*80 + "\n")
        
        strategy_is = EmpiricalPricingStrategy(
            spot_symbol=final_config['spot_symbol'],
            premium_threshold=final_config['premium_threshold'],
            target_dte=final_config['target_dte'],
            exit_dte=final_config['exit_dte'],
            lookback_days=final_config['lookback_days'],
            num_simulations=final_config['num_simulations'],
            top_n_sells=final_config['top_n_sells'],
            risk_free_rate=final_config['risk_free_rate']
        )
        
        backtester_is = Backtester(
            strategy=strategy_is,
            start_date=IS_START_DATE,
            end_date=IS_END_DATE,
            spot_symbol=SPOT_SYMBOL
        )
        backtester_is.set_data_source(data_source)
        
        print("Running IS backtest...")
        daily_summary_is, trades_df_is = backtester_is.run()
        
        print("\nIS backtest completed!")
        
        # Calculate IS metrics
        metrics_is = calculate_all_metrics(daily_summary_is, trades_df_is, RISK_FREE_RATE)
        
        print("\n" + "="*80)
        print("IS RESULTS (for comparison)")
        print("="*80)
        print(format_metrics_report(metrics_is))
        
        results['is'] = {
            'daily_summary': daily_summary_is,
            'trades': trades_df_is,
            'metrics': metrics_is
        }
        
        # --- IS vs OOS Comparison ---
        print("\n" + "="*80)
        print("IS vs OOS COMPARISON")
        print("="*80 + "\n")
        
        comparison_metrics = [
            'sharpe_ratio', 'final_pnl', 'max_drawdown', 'max_drawdown_pct',
            'win_rate', 'total_trades', 'avg_pnl', 'profit_factor'
        ]
        
        print(f"{'Metric':<25} {'IS':>15} {'OOS':>15} {'Change':>15}")
        print("-" * 72)
        
        for metric in comparison_metrics:
            is_val = metrics_is.get(metric, 0)
            oos_val = metrics_oos.get(metric, 0)
            
            if isinstance(is_val, (int, float)) and isinstance(oos_val, (int, float)):
                if is_val != 0:
                    change = (oos_val - is_val) / abs(is_val) * 100
                    change_str = f"{change:+.1f}%"
                else:
                    change_str = "N/A"
                
                if isinstance(is_val, float):
                    print(f"{metric:<25} {is_val:>15.4f} {oos_val:>15.4f} {change_str:>15}")
                else:
                    print(f"{metric:<25} {is_val:>15} {oos_val:>15} {change_str:>15}")
        
        print("\n" + "="*80 + "\n")
        
        # Critical assessment
        print("CRITICAL ASSESSMENT:")
        print("-" * 80)
        
        sharpe_drop = metrics_oos['sharpe_ratio'] - metrics_is['sharpe_ratio']
        dd_increase = metrics_oos['max_drawdown_pct'] - metrics_is['max_drawdown_pct']
        
        if sharpe_drop < -0.5:
            print("⚠️  WARNING: Significant Sharpe ratio degradation (>0.5 drop)")
            print("   This suggests potential overfitting to IS data.")
        
        if dd_increase > 0.1:
            print("⚠️  WARNING: Maximum drawdown increased by >10%")
            print("   Risk profile is worse in OOS period.")
        
        if metrics_oos['sharpe_ratio'] < 0:
            print("❌ FAILURE: Negative Sharpe ratio in OOS period")
            print("   Strategy does not demonstrate positive edge on unseen data.")
        elif metrics_oos['sharpe_ratio'] < 0.5:
            print("⚠️  WEAK: Low Sharpe ratio (<0.5) in OOS period")
            print("   Risk-adjusted returns are marginal.")
        elif abs(sharpe_drop) < 0.3:
            print("✓ STABLE: Sharpe ratio relatively stable between IS and OOS")
            print("  Strategy shows consistent performance.")
        
        if metrics_oos['total_trades'] < 10:
            print("⚠️  WARNING: Very few trades in OOS period")
            print("   Results may not be statistically significant.")
        
        print("\n" + "="*80 + "\n")
        
        # Plot comparison
        print("Generating comparison plots...")
        
        plot_pnl_comparison(
            results={
                'In-Sample': daily_summary_is,
                'Out-of-Sample': daily_summary_oos
            },
            title=f"{SPOT_SYMBOL} IS vs OOS Performance",
            save_path=str(output_path / "is_vs_oos_comparison.png")
        )
    
    # --- Save Results ---
    print("\nSaving OOS validation results...")
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Save OOS results
    save_results(
        daily_summary=daily_summary_oos,
        trades_df=trades_df_oos,
        metrics=metrics_oos,
        config=final_config,
        output_dir=str(output_path / "oos"),
        prefix="oos_validation"
    )
    
    if run_is_comparison:
        # Save IS results
        save_results(
            daily_summary=daily_summary_is,
            trades_df=trades_df_is,
            metrics=metrics_is,
            config=final_config,
            output_dir=str(output_path / "is"),
            prefix="is_comparison"
        )
        
        # Save comparison report
        comparison_file = output_path / f"is_vs_oos_comparison_{timestamp}.txt"
        with open(comparison_file, 'w') as f:
            f.write("="*80 + "\n")
            f.write("IN-SAMPLE vs OUT-OF-SAMPLE COMPARISON REPORT\n")
            f.write("="*80 + "\n\n")
            
            f.write("Configuration:\n")
            f.write("-"*80 + "\n")
            for param, value in final_config.items():
                f.write(f"  {param}: {value}\n")
            f.write("\n")
            
            f.write("Periods:\n")
            f.write(f"  IS:  {IS_START_DATE} to {IS_END_DATE}\n")
            f.write(f"  OOS: {OOS_START_DATE} to {OOS_END_DATE}\n\n")
            
            f.write("Metrics Comparison:\n")
            f.write("-"*80 + "\n")
            f.write(f"{'Metric':<25} {'IS':>15} {'OOS':>15} {'Change':>15}\n")
            f.write("-"*80 + "\n")
            
            for metric in comparison_metrics:
                is_val = metrics_is.get(metric, 0)
                oos_val = metrics_oos.get(metric, 0)
                
                if isinstance(is_val, (int, float)) and isinstance(oos_val, (int, float)):
                    if is_val != 0:
                        change = (oos_val - is_val) / abs(is_val) * 100
                        change_str = f"{change:+.1f}%"
                    else:
                        change_str = "N/A"
                    
                    if isinstance(is_val, float):
                        f.write(f"{metric:<25} {is_val:>15.4f} {oos_val:>15.4f} {change_str:>15}\n")
                    else:
                        f.write(f"{metric:<25} {is_val:>15} {oos_val:>15} {change_str:>15}\n")
            
            f.write("\n" + "="*80 + "\n")
        
        print(f"Saved comparison report to: {comparison_file}")
    
    # Generate plots
    print("\nGenerating OOS plots...")
    
    plot_pnl(daily_summary_oos, title=f"{SPOT_SYMBOL} OOS Performance")
    plot_drawdown(daily_summary_oos, title=f"{SPOT_SYMBOL} OOS Drawdown Analysis")
    
    if not trades_df_oos.empty:
        plot_trade_distribution(trades_df_oos, title=f"{SPOT_SYMBOL} OOS Trade Distribution")
    
    print("\n" + "="*80)
    print("OOS VALIDATION COMPLETE")
    print("="*80)
    print("\nNext Steps:")
    print("1. Review the IS vs OOS comparison critically")
    print("2. Document your findings and assessment")
    print("3. If OOS results are poor, acknowledge potential overfitting")
    print("4. Proceed to benchmark comparison")
    print("5. Write final report with honest conclusions")
    print("\n" + "="*80 + "\n")
    
    return results


if __name__ == "__main__":
    # FINAL CONFIGURATION
    # Replace these values with your selected configuration from IS analysis
    
    FINAL_CONFIG = {
        'spot_symbol': SPOT_SYMBOL,
        'premium_threshold': 0.10,      # Selected from IS analysis
        'target_dte': 30,                # Selected from IS analysis
        'exit_dte': 0,                   # Selected from IS analysis
        'lookback_days': 252,            # Selected from IS analysis
        'num_simulations': 10000,
        'top_n_sells': 3,                # Selected from IS analysis
        'risk_free_rate': RISK_FREE_RATE
    }
    
    print("\n" + "="*80)
    print("IMPORTANT: Document your parameter selection reasoning")
    print("="*80)
    print("\nBefore running OOS validation, document WHY you selected these parameters:")
    print("- What did the IS sensitivity analysis reveal?")
    print("- Which parameters showed stable performance?")
    print("- Did the strategy generate sufficient trades?")
    print("- Does the configuration align with your hypothesis?")
    print("\nThis documentation is crucial for demonstrating rigor.")
    print("="*80 + "\n")
    
    # Run OOS validation
    results = run_oos_validation(
        final_config=FINAL_CONFIG,
        run_is_comparison=True,
        output_dir='results/oos_validation'
    )
