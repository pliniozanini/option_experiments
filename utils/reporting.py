"""Reporting utilities for backtest outputs."""

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd


def save_results(
    daily_summary: pd.DataFrame,
    trades_df: pd.DataFrame,
    metrics: Dict,
    config: Dict,
    output_dir: str,
    prefix: str = "backtest",
) -> None:
    """Persist backtest artifacts: daily summary, trades, metrics, config, report."""

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    daily_summary_to_save = daily_summary.copy()
    if 'date' in daily_summary_to_save.columns:
        daily_summary_to_save['date'] = pd.to_datetime(
            daily_summary_to_save['date'],
            errors='coerce',
        )
        daily_summary_to_save = daily_summary_to_save.set_index(
            'date',
            drop=False,
        ).sort_index()

    daily_summary_file = output_path / f"{prefix}_daily_summary_{timestamp}.csv"
    daily_summary_to_save.to_csv(daily_summary_file, index=True)
    print(f"Saved daily summary to: {daily_summary_file}")

    trades_file = output_path / f"{prefix}_trades_{timestamp}.csv"
    trades_df.to_csv(trades_file, index=False)
    print(f"Saved trades to: {trades_file}")

    metrics_file = output_path / f"{prefix}_metrics_{timestamp}.json"
    with open(metrics_file, 'w', encoding='utf-8') as file_handle:
        json.dump(metrics, file_handle, indent=4, default=str)
    print(f"Saved metrics to: {metrics_file}")

    config_file = output_path / f"{prefix}_config_{timestamp}.json"
    with open(config_file, 'w', encoding='utf-8') as file_handle:
        json.dump(config, file_handle, indent=4, default=str)
    print(f"Saved configuration to: {config_file}")

    report_file = output_path / f"{prefix}_report_{timestamp}.txt"
    with open(report_file, 'w', encoding='utf-8') as file_handle:
        file_handle.write("=" * 80 + "\n")
        file_handle.write("BACKTEST RESULTS REPORT\n")
        file_handle.write("=" * 80 + "\n\n")
        file_handle.write(f"Timestamp: {timestamp}\n\n")
        file_handle.write("CONFIGURATION:\n")
        file_handle.write("-" * 80 + "\n")
        for key, value in config.items():
            file_handle.write(f"  {key:30s}: {value}\n")
        file_handle.write("\n")
        file_handle.write("PERFORMANCE METRICS:\n")
        file_handle.write("-" * 80 + "\n")
        for key, value in metrics.items():
            if isinstance(value, float):
                file_handle.write(f"  {key:30s}: {value:>15.4f}\n")
            else:
                file_handle.write(f"  {key:30s}: {value:>15}\n")
        file_handle.write("\n")
        file_handle.write("=" * 80 + "\n")

    print(f"Saved report to: {report_file}")


def create_comparison_table(
    results_dict: Dict[str, Dict],
    metrics: list = None,
    save_path: Optional[str] = None
) -> pd.DataFrame:
    """
    Create comparison table for multiple strategy results.
    
    Parameters
    ----------
    results_dict : dict
        Dictionary mapping strategy names to metrics dictionaries
    metrics : list, optional
        List of metrics to include (default: all)
    save_path : str, optional
        Path to save comparison table
        
    Returns
    -------
    pd.DataFrame
        Comparison table
    """
    comparison_data = []
    
    for strategy_name, strategy_metrics in results_dict.items():
        row = {'strategy': strategy_name}
        row.update(strategy_metrics)
        comparison_data.append(row)
    
    comparison_df = pd.DataFrame(comparison_data)
    
    # Filter metrics if specified
    if metrics:
        available_metrics = ['strategy'] + [m for m in metrics if m in comparison_df.columns]
        comparison_df = comparison_df[available_metrics]
    
    # Sort by Sharpe ratio if available
    if 'sharpe_ratio' in comparison_df.columns:
        comparison_df = comparison_df.sort_values('sharpe_ratio', ascending=False)
    
    if save_path:
        comparison_df.to_csv(save_path, index=False)
        print(f"Saved comparison table to: {save_path}")
    
    return comparison_df


def create_sensitivity_summary(
    results_list: list,
    parameter_cols: list,
    metric_cols: list = None,
    save_path: Optional[str] = None
) -> pd.DataFrame:
    """
    Create summary table for sensitivity analysis results.
    
    Parameters
    ----------
    results_list : list
        List of dictionaries containing parameters and metrics
    parameter_cols : list
        List of parameter column names
    metric_cols : list, optional
        List of metric column names to include
    save_path : str, optional
        Path to save summary table
        
    Returns
    -------
    pd.DataFrame
        Sensitivity analysis summary
    """
    if not results_list:
        return pd.DataFrame()

    summary_df = pd.DataFrame(results_list)
    
    # Filter columns if specified
    if metric_cols:
        available_cols = parameter_cols + [m for m in metric_cols if m in summary_df.columns]
        summary_df = summary_df[available_cols]
    
    # Sort by Sharpe ratio if available
    if 'sharpe_ratio' in summary_df.columns:
        summary_df = summary_df.sort_values('sharpe_ratio', ascending=False)
    
    if save_path:
        summary_df.to_csv(save_path, index=False)
        print(f"Saved sensitivity summary to: {save_path}")
    
    return summary_df


def format_parameter_summary(
    results_df: pd.DataFrame,
    parameter: str,
    metric: str = 'sharpe_ratio'
) -> str:
    """
    Format summary statistics for parameter sensitivity.
    
    Parameters
    ----------
    results_df : pd.DataFrame
        Results dataframe
    parameter : str
        Parameter name
    metric : str
        Metric to summarize
        
    Returns
    -------
    str
        Formatted summary
    """
    if parameter not in results_df.columns or metric not in results_df.columns:
        return "Parameter or metric not found in results"
    
    summary = f"\n{'='*60}\n"
    summary += f"PARAMETER SENSITIVITY SUMMARY: {parameter}\n"
    summary += f"{'='*60}\n\n"
    
    grouped = results_df.groupby(parameter)[metric].agg(['mean', 'std', 'min', 'max'])
    
    summary += f"Metric: {metric}\n\n"
    summary += f"{'Parameter Value':<20} {'Mean':<12} {'Std':<12} {'Min':<12} {'Max':<12}\n"
    summary += f"{'-'*68}\n"
    
    for param_value, row in grouped.iterrows():
        summary += f"{str(param_value):<20} "
        summary += f"{row['mean']:>11.4f} "
        summary += f"{row['std']:>11.4f} "
        summary += f"{row['min']:>11.4f} "
        summary += f"{row['max']:>11.4f}\n"
    
    summary += f"\n{'='*60}\n"
    
    return summary


def log_experiment(
    experiment_name: str,
    config: Dict,
    metrics: Dict,
    notes: str = "",
    log_file: str = "experiments_log.csv"
):
    """
    Log experiment to a CSV file for tracking.
    
    Parameters
    ----------
    experiment_name : str
        Name/ID of the experiment
    config : dict
        Configuration dictionary
    metrics : dict
        Metrics dictionary
    notes : str
        Additional notes
    log_file : str
        Path to log file
    """
    log_path = Path(log_file)
    
    log_entry = {
        'timestamp': datetime.now().isoformat(),
        'experiment_name': experiment_name,
        'notes': notes
    }

    def _coerce_scalar(value):
        if isinstance(value, np.generic):
            return value.item()
        return value

    log_entry.update({k: _coerce_scalar(v) for k, v in config.items()})
    log_entry.update({k: _coerce_scalar(v) for k, v in metrics.items()})
    
    # Append to log file
    log_df = pd.DataFrame([log_entry])
    
    if log_path.exists():
        existing_log = pd.read_csv(log_path)
        log_df = pd.concat([existing_log, log_df], ignore_index=True)
    
    log_df.to_csv(log_path, index=False)
    print(f"Logged experiment to: {log_path}")
