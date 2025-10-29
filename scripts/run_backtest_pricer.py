"""
Single Backtest Runner

Run a single backtest with specified parameters.
This script is used for baseline testing and individual parameter configurations.
"""
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv())

from opstrat_backtester.core.engine import Backtester
from opstrat_backtester.data_loader import OplabDataSource
from opstrat_backtester.analytics.plots import plot_pnl

from strategies.empirical_put_selling_old import EmpiricalPricingStrategy
from utils.metrics import calculate_all_metrics, format_metrics_report
from utils.visualization import plot_drawdown, plot_trade_distribution
from utils.reporting import save_results


# print wherecaache will be laooded:
print("Loading cache from:", os.getenv("OPSTRAT_CACHE_DIR"))

def run_single_backtest(
    spot_symbol: str = "BOVA11",
    start_date: str = "2013-01-01",
    end_date: str = "2025-09-30",
    # Strategy parameters
    premium_threshold: float = 0.10,
    option_type: str = "PUT",
    trade_action: str = "SELL",
    trade_structure: str = "credit_spread",
    simulation_method: str = "daily_compounding",
    vol_only: bool = True,
    use_kde: bool = False,
    kde_bandwidth: float = 0.5,
    kde_points: int = 500,
    min_dte: int = 10,
    max_dte: int = 60,
    exit_dte: int = 0,
    lookback_days: int = 252,
    num_simulations: int = 10000,
    top_n_sells: int = 1,
    risk_free_rate: float = 0.10,
    # Output settings
    save_results_flag: bool = True,
    show_plots: bool = True,
    min_fvolume: int = 100000,
    initial_cash: float = 3000,
    output_dir: str = "results/single_backtest"
):
    """
    Run a single backtest with specified parameters.
    
    Parameters
    ----------
    spot_symbol : str
        Underlying asset symbol
    start_date : str
        Backtest start date (YYYY-MM-DD)
    end_date : str
        Backtest end date (YYYY-MM-DD)
    premium_threshold : float
        Minimum premium over model price
    exit_dte : int
        Exit at this DTE
    min_dte : int
        Minimum days to expiration for new positions
    max_dte : int
        Maximum days to expiration for new positions
    lookback_days : int
        Historical window for returns
    num_simulations : int
        Monte Carlo simulations
    top_n_sells : int
        Number of puts to sell
    risk_free_rate : float
        Annual risk-free rate
    save_results_flag : bool
        Whether to save results
    show_plots : bool
        Whether to show plots
    min_fvolume : int
        Minimum financial volume
    output_dir : str
        Output directory for results
    initial_capital : float
        Initial capital for backtest
        
    Returns
    -------
    tuple
        (daily_summary, trades_df, metrics)
    """
    print("="*80)
    print("RUNNING SINGLE BACKTEST")
    print("="*80)
    print(f"\nUnderlying: {spot_symbol}")
    print(f"Period: {start_date} to {end_date}")
    print(f"\nStrategy Parameters:")
    print(f"  premium_threshold:  {premium_threshold}")
    print(f"  exit_dte:           {exit_dte}")
    print(f"  lookback_days:      {lookback_days}")
    print(f"  num_simulations:    {num_simulations}")
    print(f"  top_n_sells:        {top_n_sells}")
    print(f"  risk_free_rate:     {risk_free_rate}")
    print(f"  min_dte:            {min_dte}")
    print(f"  max_dte:            {max_dte}")
    print(f"  min_fvolume:        {min_fvolume}")
    print(f"  option_type:        {option_type}")
    print(f"  trade_action:       {trade_action}")
    print(f"  trade_structure:    {trade_structure}")
    print(f"  simulation_method:  {simulation_method}")
    print(f"  vol_only:           {vol_only}")
    print(f"  use_kde:            {use_kde}")
    print(f"  kde_bandwidth:      {kde_bandwidth}")
    print(f"  kde_points:         {kde_points}")
    print(f"  initial_cash:       {initial_cash}")
    print("\n" + "="*80 + "\n")
    
    # 1. Instantiate Data Source
    print("Initializing data source...")
    data_source = OplabDataSource()
    
    # 2. Instantiate Strategy
    print("Initializing strategy...")
    strategy = EmpiricalPricingStrategy(
        spot_symbol=spot_symbol,
        premium_threshold=premium_threshold,
        exit_dte=exit_dte,
        lookback_days=lookback_days,
        num_simulations=num_simulations,
        top_n_sells=top_n_sells,
        risk_free_rate=risk_free_rate,
        min_dte=min_dte,
        max_dte=max_dte,
        min_fvolume=min_fvolume,
        put_or_call=option_type,
    )
    
    # 3. Set up Backtester
    print("Setting up backtester...")
    backtester = Backtester(
        strategy=strategy,
        start_date=start_date,
        end_date=end_date,
        spot_symbol=spot_symbol,
        initial_cash=initial_cash
    )
    backtester.set_data_source(data_source)
    
    # 4. Run Backtest
    print("\nRunning backtest...")
    print("This may take several minutes depending on the date range and parameters...\n")
    
    daily_summary, trades_df = backtester.run()
    
    print("\nBacktest completed!")
    print(daily_summary)
    print('daily_summary cols:', daily_summary.columns)
    print(trades_df)
    print('trades_df cols:', trades_df.columns)
    
    # 5. Calculate Metrics
    print("\nCalculating performance metrics...")
    metrics = calculate_all_metrics(daily_summary, trades_df, risk_free_rate)
    
    # Print metrics report
    print(format_metrics_report(metrics))
    
    # 6. Save Results
    if save_results_flag:
        config = {
            'spot_symbol': spot_symbol,
            'start_date': start_date,
            'end_date': end_date,
            'premium_threshold': premium_threshold,
            'option_type': option_type,
            'trade_action': trade_action,
            'trade_structure': trade_structure,
            'min_dte': min_dte,
            'max_dte': max_dte,
            'exit_dte': exit_dte,
            'lookback_days': lookback_days,
            'num_simulations': num_simulations,
            'top_n_sells': top_n_sells,
            'risk_free_rate': risk_free_rate,
            'min_fvolume': min_fvolume,
            'simulation_method': simulation_method,
            'vol_only': vol_only,
            'use_kde': use_kde,
            'kde_bandwidth': kde_bandwidth,
            'kde_points': kde_points,
            'initial_cash': initial_cash,
            'output_dir': output_dir,
            'show_plots': show_plots
        }
        
        print("\nSaving results...")
        save_results(
            daily_summary=daily_summary,
            trades_df=trades_df,
            metrics=metrics,
            config=config,
            output_dir=output_dir,
            prefix="single_backtest"
        )
    
    # 7. Generate Plots
    if show_plots:
        print("\nGenerating plots...")
        
        # P&L plot
        plot_pnl(daily_summary, title=f"{spot_symbol} Empirical Put Selling Strategy")
        
        # Drawdown plot
        plot_drawdown(daily_summary, title=f"{spot_symbol} Drawdown Analysis")
        
        # Trade distribution
        if not trades_df.empty:
            plot_trade_distribution(trades_df, title=f"{spot_symbol} Trade P&L Distribution")
    
    print("\n" + "="*80)
    print("BACKTEST COMPLETE")
    print("="*80 + "\n")
    
    return daily_summary, trades_df, metrics


if __name__ == "__main__":
    # Baseline configuration for initial testing
    # Modify these parameters as needed
    
    # In-Sample Period (for initial testing)
    START_DATE = "2018-04-01"
    END_DATE = "2022-12-31"

    # Baseline parameters (educated guesses)
    BASELINE_CONFIG = {
        'spot_symbol': 'BOVA11',
        'start_date': START_DATE,
        'end_date': END_DATE,
        'premium_threshold': 0.0,      # 0% premium over model price
        # Advanced strategy controls
        'option_type': 'CALL',           # PUT, CALL, BOTH
        'trade_action': 'SELL',         # SELL, BUY
        'trade_structure': 'naked',  # naked, credit_spread, debit_spread
        'simulation_method': 'period_sampling',  # daily_compounding, period_sampling
        'vol_only': True,
        'use_kde': False,
        'kde_bandwidth': 0.5,
        'kde_points': 500,
        'exit_dte': 0,                   # Hold to expiration
        'lookback_days': 4*252,            # 4 years of historical data
        'num_simulations': 10000,        # Monte Carlo paths
        'top_n_sells': 1,                # Sell top 3 ranked puts
        'risk_free_rate': 0.0,          # 0% annual rate
        'save_results_flag': True,
        'show_plots': True,
        'min_dte': 0,
        'max_dte': 60,
        'min_fvolume': 10000,
        'output_dir': 'results/single_backtest',
        'initial_cash': 3000,
    }
    
    # Run backtest
    daily_summary, trades_df, metrics = run_single_backtest(**BASELINE_CONFIG)
