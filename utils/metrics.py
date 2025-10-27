# metrics.py (Refactored)
import pandas as pd
import numpy as np
from typing import Dict, Tuple, List, Optional

def _get_equity_curve(daily_summary: pd.DataFrame) -> pd.Series:
    """
    Retrieve an equity curve series from daily_summary using robust fallbacks.
    Priority: 'portfolio_value', 'equity', 'total_pnl'.
    Returns empty Series if none found or daily_summary empty.
    """
    if daily_summary is None or len(daily_summary) == 0:
        return pd.Series(dtype=float)

    # Prioritize 'portfolio_value' as it's the standard output of the engine
    for col in ['portfolio_value', 'equity', 'total_pnl', 'cash']:
        if col in daily_summary.columns:
            # Ensure 'date' column exists and set it as index for pct_change
            if 'date' in daily_summary.columns:
                temp_df = daily_summary.set_index('date')
                series = pd.to_numeric(temp_df[col], errors='coerce').sort_index()
                # Check for duplicate indices which can cause issues with pct_change
                if not series.index.is_unique:
                    # Keep the last entry for duplicated dates if needed, or handle as appropriate
                    series = series.loc[~series.index.duplicated(keep='last')]
                return series
            else:
                 # If no date column, cannot reliably calculate returns
                return pd.Series(dtype=float)

    return pd.Series(dtype=float)


def calculate_sharpe_ratio(daily_summary: pd.DataFrame, risk_free_rate: float = 0.10) -> float:
    """
    Calculate annualized Sharpe ratio from daily portfolio values. Assumes 252 trading days.

    Args:
        daily_summary (pd.DataFrame): DataFrame with 'date' and a portfolio value column.
        risk_free_rate (float): Annual risk-free rate.

    Returns:
        float: Annualized Sharpe Ratio. Returns 0.0 if calculation is not possible.
    """
    equity_curve = _get_equity_curve(daily_summary)
    if equity_curve.empty or len(equity_curve) < 2:
        return 0.0

    daily_returns = equity_curve.pct_change().dropna()
    if daily_returns.empty or daily_returns.std() == 0:
        return 0.0

    mean_daily_return = daily_returns.mean()
    std_daily_return = daily_returns.std()
    # Ensure risk_free_rate is treated as annual
    daily_rf_rate = (1 + risk_free_rate)**(1/252) - 1

    sharpe = np.sqrt(252) * (mean_daily_return - daily_rf_rate) / std_daily_return
    return float(sharpe) if not np.isnan(sharpe) else 0.0


def calculate_max_drawdown(daily_summary: pd.DataFrame) -> Tuple[float, float]:
    """
    Calculate maximum drawdown value and maximum drawdown percentage.

    Args:
        daily_summary (pd.DataFrame): DataFrame with 'date' and a portfolio value column.

    Returns:
        Tuple[float, float]: (max_drawdown_value, max_drawdown_percentage). Returns (0.0, 0.0) if calculation not possible.
    """
    equity_curve = _get_equity_curve(daily_summary)
    if equity_curve.empty or len(equity_curve) < 2:
        return 0.0, 0.0

    running_max = equity_curve.cummax()
    drawdown = running_max - equity_curve
    max_drawdown_value = drawdown.max()

    peak_at_max_dd = running_max.iloc[drawdown.argmax()] if not drawdown.empty else 0
    max_drawdown_pct = (max_drawdown_value / peak_at_max_dd) if peak_at_max_dd > 0 else 0.0

    return float(max_drawdown_value), float(max_drawdown_pct)

def _calculate_trade_pnl(trades: pd.DataFrame) -> pd.DataFrame:
    """
    Calculates P&L for closed trades by pairing entry and exit legs.

    Assumes trades_df contains individual legs (buy/sell/expire/exercise)
    sorted by date, with 'ticker', 'quantity', 'cost', and 'action'.

    Returns a DataFrame with one row per closed trade pair, including 'pnl'.
    """
    closed_trades_pnl = []
    open_positions = {} # Store entry trades temporarily

    for _, trade in trades.iterrows():
        ticker = trade['ticker']
        action = trade.get('action', '').upper()
        quantity = trade['quantity']
        cost = trade['cost'] # Cash flow: negative for buy/sell-to-open, positive for sell/buy-to-close

        is_opening_trade = (action in ['SELL', 'SELL_TO_OPEN'] and quantity < 0) or \
                           (action in ['BUY', 'BUY_TO_OPEN'] and quantity > 0)
        is_closing_trade = (action in ['BUY_TO_CLOSE'] and quantity > 0) or \
                           (action in ['SELL_TO_CLOSE'] and quantity < 0) or \
                           action in ['EXPIRE_OTM', 'EXERCISE_ITM']

        if is_opening_trade:
            # Store opening leg (handle multiple contracts later if needed)
            # Simple assumption: one opening trade per ticker active at a time for this P&L calc
            if ticker not in open_positions:
                 open_positions[ticker] = trade.to_dict()
            else:
                # Handle averaging in later if necessary, for now overwrite/ignore complexity
                # print(f"Warning: New opening trade for {ticker} while position already open. P&L calc simplified.")
                open_positions[ticker] = trade.to_dict()


        elif is_closing_trade:
            if ticker in open_positions:
                entry_trade = open_positions.pop(ticker) # Remove from open positions
                entry_cost = entry_trade['cost']
                exit_cost = cost

                # PNL = -(Sum of cash flows). Positive PNL is profit.
                pnl = -(entry_cost + exit_cost)

                closed_trades_pnl.append({
                    'entry_date': entry_trade['date'],
                    'exit_date': trade['date'],
                    'ticker': ticker,
                    'pnl': pnl,
                    'entry_price': entry_trade['price'],
                    'exit_price': trade['price'],
                    'entry_action': entry_trade.get('action', ''),
                    'exit_action': action,
                    'days_held': (trade['date'] - entry_trade['date']).days
                    # Include other relevant metadata if needed
                })
            # else:
                # Closing trade without a matching open - might happen with initial positions or complex logic
                # print(f"Warning: Closing trade for {ticker} found without matching open position.")


    # Note: This simple pairing doesn't handle partial closes or scaling in/out well.
    # A more robust approach would track position quantity and cost basis fully.
    # Also doesn't calculate P&L for positions still open at the end.

    return pd.DataFrame(closed_trades_pnl)


def calculate_trade_statistics(trades_df: pd.DataFrame) -> Dict[str, float | int]:
    """
    Calculate comprehensive trade statistics from paired trade P&L.

    Args:
        trades_df (pd.DataFrame): Raw trades dataframe from the backtester.

    Returns:
        Dict[str, float | int]: Dictionary of trade statistics.
    """
    stats = {
        'total_trades_legs': len(trades_df) if trades_df is not None else 0,
        'total_closed_trades': 0,
        'win_rate': 0.0,
        'num_wins': 0,
        'num_losses': 0,
        'avg_pnl': 0.0,
        'avg_win': 0.0,
        'avg_loss': 0.0,
        'largest_win': 0.0,
        'largest_loss': 0.0,
        'profit_factor': 0.0,
        'total_pnl': 0.0,
        'total_win_pnl': 0.0,
        'total_loss_pnl': 0.0,
        'expectancy': 0.0,
        'avg_days_held': 0.0
    }

    if trades_df is None or trades_df.empty:
        return stats

    # Calculate P&L for closed trade pairs
    closed_trades = _calculate_trade_pnl(trades_df.copy())

    if closed_trades.empty:
        # Update leg count even if no closed trades
        stats['total_trades_legs'] = len(trades_df)
        return stats

    stats['total_closed_trades'] = len(closed_trades)
    stats['total_pnl'] = closed_trades['pnl'].sum()
    stats['avg_pnl'] = closed_trades['pnl'].mean()
    stats['avg_days_held'] = closed_trades['days_held'].mean()

    winning_trades = closed_trades[closed_trades['pnl'] > 0]
    losing_trades = closed_trades[closed_trades['pnl'] <= 0] # Include zero P&L trades as losses

    stats['num_wins'] = len(winning_trades)
    stats['num_losses'] = len(losing_trades)
    stats['win_rate'] = stats['num_wins'] / stats['total_closed_trades'] if stats['total_closed_trades'] > 0 else 0.0

    if not winning_trades.empty:
        stats['avg_win'] = winning_trades['pnl'].mean()
        stats['largest_win'] = winning_trades['pnl'].max()
        stats['total_win_pnl'] = winning_trades['pnl'].sum()

    if not losing_trades.empty:
        # Avg loss should be negative, largest loss the most negative
        stats['avg_loss'] = losing_trades['pnl'].mean()
        stats['largest_loss'] = losing_trades['pnl'].min()
        stats['total_loss_pnl'] = abs(losing_trades['pnl'].sum()) # Use absolute for profit factor calc

    # Profit factor (gross profits / absolute gross losses)
    if stats['total_loss_pnl'] > 0:
        stats['profit_factor'] = stats['total_win_pnl'] / stats['total_loss_pnl']
    elif stats['total_win_pnl'] > 0:
        stats['profit_factor'] = np.inf # Indicate infinite profit factor if only wins
    else:
        stats['profit_factor'] = 0.0

    # Expectancy = (Win Rate * Avg Win) - (Loss Rate * Avg Loss)
    # Ensure avg_loss is positive for this calculation
    stats['expectancy'] = (stats['win_rate'] * stats['avg_win']) + \
                          ((1 - stats['win_rate']) * stats['avg_loss']) # avg_loss is already negative or zero

    return stats


def calculate_all_metrics(daily_summary: pd.DataFrame, trades_df: pd.DataFrame, risk_free_rate: float = 0.10) -> Dict[str, float | int]:
    """
    Calculate and return a comprehensive dictionary of all performance metrics.

    Args:
        daily_summary (pd.DataFrame): Daily summary with 'date' and portfolio value column.
        trades_df (pd.DataFrame): Raw trades dataframe from backtester.
        risk_free_rate (float): Annual risk-free rate.

    Returns:
        Dict[str, float | int]: Dictionary containing all calculated metrics.
    """
    metrics = {}
    initial_cash = 100_000 # Assuming default if not otherwise determinable

    # 1. Calculate equity curve metrics
    equity_curve = _get_equity_curve(daily_summary)
    if not equity_curve.empty:
        metrics['initial_equity'] = float(equity_curve.iloc[0]) if not equity_curve.empty else initial_cash
        metrics['final_equity'] = float(equity_curve.iloc[-1]) if not equity_curve.empty else initial_cash
        metrics['total_pnl_equity'] = metrics['final_equity'] - metrics['initial_equity'] # PnL based on equity curve
        metrics['total_return_pct'] = (metrics['total_pnl_equity'] / metrics['initial_equity']) * 100 if metrics['initial_equity'] != 0 else 0.0

        daily_returns = equity_curve.pct_change().dropna()

        metrics['sharpe_ratio'] = calculate_sharpe_ratio(daily_summary, risk_free_rate)
        metrics['max_drawdown'], metrics['max_drawdown_pct'] = calculate_max_drawdown(daily_summary)
        metrics['volatility_ann'] = daily_returns.std() * np.sqrt(252) * 100 if not daily_returns.empty else 0.0 # Annualized % Vol

        # Calculate annualized return (CAGR)
        if len(daily_returns) > 0 and 'date' in daily_summary.columns:
             start_date = pd.to_datetime(daily_summary['date'].iloc[0])
             end_date = pd.to_datetime(daily_summary['date'].iloc[-1])
             years = (end_date - start_date).days / 365.25
             metrics['cagr'] = ((metrics['final_equity'] / metrics['initial_equity']) ** (1/years) - 1) * 100 if years > 0 and metrics['initial_equity'] != 0 else 0.0
        else:
             metrics['cagr'] = 0.0
    else:
        # Initialize equity metrics if equity curve is empty
        metrics.update({
            'initial_equity': initial_cash, 'final_equity': initial_cash, 'total_pnl_equity': 0.0,
            'total_return_pct': 0.0, 'sharpe_ratio': 0.0, 'max_drawdown': 0.0,
            'max_drawdown_pct': 0.0, 'volatility_ann': 0.0, 'cagr': 0.0
        })

    # 2. Calculate trade statistics
    trade_stats = calculate_trade_statistics(trades_df)
    metrics.update(trade_stats) # Merges trade stats into the main metrics dict

    # 3. Calculate additional derived metrics
    # Use PnL from trades if available, otherwise fallback to equity curve PnL
    net_profit = metrics.get('total_pnl', metrics.get('total_pnl_equity', 0.0))

    if metrics.get('total_closed_trades', 0) > 0:
        metrics['win_rate_pct'] = metrics.get('win_rate', 0.0) * 100

        # Risk-reward ratio (average win / absolute average loss)
        avg_loss = metrics.get('avg_loss', 0.0)
        metrics['risk_reward_ratio'] = abs(metrics.get('avg_win', 0.0) / avg_loss) if avg_loss != 0 else 0.0

    else:
         metrics['win_rate_pct'] = 0.0
         metrics['risk_reward_ratio'] = 0.0

    # Recovery factor (net profit / max drawdown value)
    max_dd_value = metrics.get('max_drawdown', 0.0)
    metrics['recovery_factor'] = net_profit / max_dd_value if max_dd_value > 0 else 0.0

    # Ensure keys exist even if no trades
    metrics.setdefault('expectancy', 0.0)
    metrics.setdefault('profit_factor', 0.0)

    # Rename total_pnl from trades for clarity in report
    metrics['total_pnl_trades'] = metrics.pop('total_pnl', 0.0)

    return metrics


def format_metrics_report(metrics: Dict[str, float | int]) -> str:
    """
    Format metrics dictionary into a readable report string using f-strings.

    Args:
        metrics (Dict[str, float | int]): Dictionary of performance metrics.

    Returns:
        str: Formatted report string.
    """
    report = f"\n{'='*60}\n"
    report += f"{'PERFORMANCE METRICS REPORT':^60}\n"
    report += f"{'='*60}\n\n"

    report += "Equity Curve Metrics:\n"
    report += f"  Initial Equity:     {metrics.get('initial_equity', 0):>12,.2f}\n"
    report += f"  Final Equity:       {metrics.get('final_equity', 0):>12,.2f}\n"
    report += f"  Net P&L (Equity):   {metrics.get('total_pnl_equity', 0):>12,.2f}\n"
    report += f"  Total Return %:     {metrics.get('total_return_pct', 0):>12.2f}%\n"
    report += f"  CAGR %:             {metrics.get('cagr', 0):>12.2f}%\n"
    report += f"  Annual Volatility %:{metrics.get('volatility_ann', 0):>12.2f}%\n"
    report += f"  Max Drawdown $:     {metrics.get('max_drawdown', 0):>12,.2f}\n"
    report += f"  Max Drawdown %:     {metrics.get('max_drawdown_pct', 0):>12.2f}%\n\n"

    report += "Risk-Adjusted Metrics:\n"
    report += f"  Sharpe Ratio:       {metrics.get('sharpe_ratio', 0):>12.3f}\n"
    report += f"  Recovery Factor:    {metrics.get('recovery_factor', 0):>12.3f}\n\n"

    report += "Trade Metrics (Based on Closed Trades):\n"
    report += f"  Total Trade Legs:   {metrics.get('total_trades_legs', 0):>12}\n"
    report += f"  Total Closed Trades:{metrics.get('total_closed_trades', 0):>12}\n"
    report += f"  Net P&L (Trades):   {metrics.get('total_pnl_trades', 0):>12,.2f}\n"
    report += f"  Win Rate %:         {metrics.get('win_rate_pct', 0):>12.2f}%\n"
    report += f"  Num Wins:           {metrics.get('num_wins', 0):>12}\n"
    report += f"  Num Losses:         {metrics.get('num_losses', 0):>12}\n"
    report += f"  Avg P&L / Trade:    {metrics.get('avg_pnl', 0):>12,.2f}\n"
    report += f"  Avg Win P&L:        {metrics.get('avg_win', 0):>12,.2f}\n"
    report += f"  Avg Loss P&L:       {metrics.get('avg_loss', 0):>12,.2f}\n"
    report += f"  Largest Win:        {metrics.get('largest_win', 0):>12,.2f}\n"
    report += f"  Largest Loss:       {metrics.get('largest_loss', 0):>12,.2f}\n"
    report += f"  Profit Factor:      {metrics.get('profit_factor', 0):>12.3f}\n"
    report += f"  Expectancy:         {metrics.get('expectancy', 0):>12.3f}\n"
    report += f"  Risk/Reward Ratio:  {metrics.get('risk_reward_ratio', 0):>12.3f}\n"
    report += f"  Avg Days Held:      {metrics.get('avg_days_held', 0):>12.1f}\n"

    report += f"\n{'='*60}\n"

    return report