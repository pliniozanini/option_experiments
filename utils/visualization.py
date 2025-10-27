"""
Visualization Utilities

Functions for creating plots and charts for strategy analysis.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from typing import Dict, List, Optional, Tuple, Union
import matplotlib.dates as mdates
from datetime import datetime

# Set style
sns.set_theme(style="whitegrid")
plt.style.use('seaborn-v0_8')  # Use the correct style name for newer matplotlib

# Constants
FIGSIZE = (14, 7)
COLORS = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b', '#e377c2', '#7f7f7f', '#bcbd22', '#17becf']

def _get_equity_curve(daily_summary: pd.DataFrame) -> pd.Series:
    """
    Retrieve an equity curve series from daily_summary using robust fallbacks.
    
    Priority:
    1) 'total_pnl' (if represents cumulative equity)
    2) 'portfolio_value'
    3) 'equity'
    Returns empty Series if none found or daily_summary empty.
    """
    if daily_summary is None or len(daily_summary) == 0:
        return pd.Series(dtype=float)

    for col in ['total_pnl', 'portfolio_value', 'equity', 'cash']:
        if col in daily_summary.columns:
            series = pd.to_numeric(daily_summary[col], errors='coerce')
            return series

    return pd.Series(dtype=float)


def plot_pnl_comparison(
    results: Dict[str, pd.DataFrame],
    title: str = "Strategy P&L Comparison",
    save_path: Optional[str] = None
):
    """
    Plot P&L curves for multiple strategies.
    
    Parameters
    ----------
    results : dict
        Dictionary mapping strategy names to daily_summary DataFrames
    title : str
        Plot title
    save_path : str, optional
        Path to save figure
    """
    fig, ax = plt.subplots(figsize=(14, 7))
    
    for strategy_name, daily_summary in results.items():
        equity = _get_equity_curve(daily_summary)
        if not equity.empty:
            ax.plot(
                daily_summary.index,
                equity,
                label=strategy_name,
                linewidth=2
            )
    
    ax.set_xlabel('Date', fontsize=12)
    ax.set_ylabel('Cumulative P&L', fontsize=12)
    ax.set_title(title, fontsize=14, fontweight='bold')
    ax.legend(loc='best', fontsize=10)
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
    
    plt.show()


def plot_drawdown(
    daily_summary: pd.DataFrame,
    title: str = "Drawdown Analysis",
    save_path: Optional[str] = None
):
    """
    Plot the drawdown analysis for a strategy.
    
    Parameters
    ----------
    daily_summary : pd.DataFrame
        Daily summary DataFrame with at least one of: 'total_pnl', 'portfolio_value', 'equity'
    title : str, optional
        Plot title, by default "Drawdown Analysis"
    save_path : Optional[str], optional
        If provided, save the plot to this path, by default None
    """
    equity = _get_equity_curve(daily_summary)
    if equity.empty or len(equity) < 2:
        print("Insufficient data for drawdown analysis")
        return
        
    cumulative_pnl = equity.values
    running_max = np.maximum.accumulate(cumulative_pnl)
    drawdown = running_max - cumulative_pnl
    drawdown_pct = np.where(running_max != 0, drawdown / running_max, 0)
    
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 10))
    
    # P&L with running max
    ax1.plot(daily_summary.index, cumulative_pnl, label='Cumulative P&L', linewidth=2)
    ax1.plot(daily_summary.index, running_max, label='Running Maximum', 
             linewidth=2, linestyle='--', alpha=0.7)
    ax1.fill_between(daily_summary.index, cumulative_pnl, running_max, 
                      alpha=0.3, color='red', label='Drawdown')
    ax1.set_ylabel('P&L', fontsize=12)
    ax1.set_title(title, fontsize=14, fontweight='bold')
    ax1.legend(loc='best')
    ax1.grid(True, alpha=0.3)
    
    # Drawdown percentage
    ax2.fill_between(daily_summary.index, 0, -drawdown_pct * 100, 
                      alpha=0.5, color='red')
    ax2.plot(daily_summary.index, -drawdown_pct * 100, 
             color='darkred', linewidth=1.5)
    ax2.set_xlabel('Date', fontsize=12)
    ax2.set_ylabel('Drawdown (%)', fontsize=12)
    ax2.set_title('Drawdown Percentage', fontsize=12)
    ax2.grid(True, alpha=0.3)
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
    
    plt.show()


def plot_trade_distribution(
    trades_df: pd.DataFrame,
    title: str = "Trade P&L Distribution",
    save_path: Optional[str] = None
):
    """
    Plot distribution of trade P&L.
    
    Parameters
    ----------
    trades_df : pd.DataFrame
        Trades dataframe with 'pnl' column
    title : str
        Plot title
    save_path : str, optional
        Path to save figure
    """
    if trades_df.empty or 'pnl' not in trades_df.columns:
        print("No trade data available for distribution plot")
        return
    
    closed_trades = trades_df[trades_df['pnl'] != 0]
    
    if len(closed_trades) == 0:
        print("No closed trades available")
        return
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
    
    # Histogram
    ax1.hist(closed_trades['pnl'], bins=30, edgecolor='black', alpha=0.7)
    ax1.axvline(0, color='red', linestyle='--', linewidth=2, label='Break-even')
    ax1.axvline(closed_trades['pnl'].mean(), color='green', 
                linestyle='--', linewidth=2, label='Mean P&L')
    ax1.set_xlabel('P&L', fontsize=12)
    ax1.set_ylabel('Frequency', fontsize=12)
    ax1.set_title('P&L Distribution', fontsize=12)
    ax1.legend()
    ax1.grid(True, alpha=0.3)
    
    # Box plot
    ax2.boxplot([closed_trades['pnl']], vert=True, patch_artist=True)
    ax2.axhline(0, color='red', linestyle='--', linewidth=2)
    ax2.set_ylabel('P&L', fontsize=12)
    ax2.set_title('P&L Box Plot', fontsize=12)
    ax2.grid(True, alpha=0.3)
    
    fig.suptitle(title, fontsize=14, fontweight='bold', y=1.02)
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
    
    plt.show()


def plot_sensitivity_heatmap(
    results_df: pd.DataFrame,
    param1: str,
    param2: str,
    metric: str = 'sharpe_ratio',
    title: Optional[str] = None,
    save_path: Optional[str] = None
):
    """
    Plot heatmap for 2D parameter sensitivity analysis.
    
    Parameters
    ----------
    results_df : pd.DataFrame
        Results dataframe with parameter columns and metric column
    param1 : str
        First parameter name (x-axis)
    param2 : str
        Second parameter name (y-axis)
    metric : str
        Metric to plot (default 'sharpe_ratio')
    title : str, optional
        Plot title
    save_path : str, optional
        Path to save figure
    """
    if param1 not in results_df.columns or param2 not in results_df.columns:
        print(f"Parameters {param1} or {param2} not found in results")
        return
    
    if metric not in results_df.columns:
        print(f"Metric {metric} not found in results")
        return
    
    # Pivot data for heatmap
    pivot_data = results_df.pivot(index=param2, columns=param1, values=metric)
    
    fig, ax = plt.subplots(figsize=(10, 8))
    
    sns.heatmap(
        pivot_data,
        annot=True,
        fmt='.3f',
        cmap='RdYlGn',
        center=0,
        ax=ax,
        cbar_kws={'label': metric}
    )
    
    if title is None:
        title = f'{metric} Sensitivity: {param1} vs {param2}'
    
    ax.set_title(title, fontsize=14, fontweight='bold')
    ax.set_xlabel(param1, fontsize=12)
    ax.set_ylabel(param2, fontsize=12)
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
    
    plt.show()


def plot_parameter_sensitivity(
    results_df: pd.DataFrame,
    parameter: str,
    metrics: List[str] = ['sharpe_ratio', 'max_drawdown', 'win_rate'],
    title: Optional[str] = None,
    save_path: Optional[str] = None
):
    """
    Plot multiple metrics vs a single parameter.
    
    Parameters
    ----------
    results_df : pd.DataFrame
        Results dataframe
    parameter : str
        Parameter name to plot on x-axis
    metrics : list
        List of metric names to plot
    title : str, optional
        Plot title
    save_path : str, optional
        Path to save figure
    """
    if parameter not in results_df.columns:
        print(f"Parameter {parameter} not found in results")
        return
    
    n_metrics = len(metrics)
    fig, axes = plt.subplots(n_metrics, 1, figsize=(12, 4*n_metrics))
    
    if n_metrics == 1:
        axes = [axes]
    
    for ax, metric in zip(axes, metrics):
        if metric in results_df.columns:
            ax.plot(results_df[parameter], results_df[metric], 
                   marker='o', linewidth=2, markersize=8)
            ax.set_xlabel(parameter, fontsize=12)
            ax.set_ylabel(metric, fontsize=12)
            ax.set_title(f'{metric} vs {parameter}', fontsize=12)
            ax.grid(True, alpha=0.3)
    
    if title:
        fig.suptitle(title, fontsize=14, fontweight='bold', y=1.00)
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
    
    plt.show()


def plot_custom_indicators(
    daily_summary: pd.DataFrame,
    indicators: List[str],
    title: str = "Custom Indicators",
    save_path: Optional[str] = None
):
    """
    Plot custom indicators over time.
    
    Parameters
    ----------
    daily_summary : pd.DataFrame
        Daily summary with custom indicator columns
    indicators : list
        List of indicator column names to plot
    title : str
        Plot title
    save_path : str, optional
        Path to save figure
    """
    available_indicators = [ind for ind in indicators if ind in daily_summary.columns]
    
    if not available_indicators:
        print("No indicators found in daily summary")
        return
    
    n_indicators = len(available_indicators)
    fig, axes = plt.subplots(n_indicators, 1, figsize=(14, 4*n_indicators))
    
    if n_indicators == 1:
        axes = [axes]
    
    for ax, indicator in zip(axes, available_indicators):
        data = daily_summary[indicator].dropna()
        ax.plot(data.index, data.values, linewidth=2)
        ax.set_ylabel(indicator, fontsize=12)
        ax.set_title(indicator, fontsize=12)
        ax.grid(True, alpha=0.3)
    
    axes[-1].set_xlabel('Date', fontsize=12)
    fig.suptitle(title, fontsize=14, fontweight='bold', y=1.00)
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
    
    plt.show()
