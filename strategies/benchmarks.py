"""
Benchmark Strategies for Comparison

Simple strategies to compare against the empirical pricing strategy:
1. Random Put Selling: Randomly select puts to sell
2. High IV Put Selling: Sell puts with highest implied volatility
3. ATM Put Selling: Sell at-the-money puts
"""

from typing import Dict, List, Tuple
import pandas as pd
import numpy as np
from opstrat_backtester.core.strategy import Strategy


class RandomPutSellingStrategy(Strategy):
    """
    Benchmark: Randomly select puts to sell with target DTE.
    
    Parameters
    ----------
    spot_symbol : str
        Underlying asset symbol
    target_dte : int
        Target days to expiration
    exit_dte : int
        Exit positions at this DTE
    num_puts : int
        Number of puts to sell per day
    dte_tolerance : int
        Tolerance for matching target DTE
    """
    
    def __init__(
        self,
        spot_symbol: str = "BOVA11",
        target_dte: int = 30,
        exit_dte: int = 0,
        num_puts: int = 3,
        dte_tolerance: int = 5,
        random_seed: int = 42
    ):
        super().__init__()
        self.spot_symbol = spot_symbol
        self.target_dte = target_dte
        self.exit_dte = exit_dte
        self.num_puts = num_puts
        self.dte_tolerance = dte_tolerance
        np.random.seed(random_seed)
    
    def generate_signals(
        self,
        date: pd.Timestamp,
        daily_options_data: pd.DataFrame,
        stock_history: pd.DataFrame,
        portfolio
    ) -> Tuple[List[Dict], Dict]:
        """Generate random put selling signals."""
        signals = []
        custom_indicators = {}
        
        # Exit logic
        current_positions = portfolio.get_positions()
        for position in current_positions:
            ticker = position['ticker']
            option_data = daily_options_data[
                daily_options_data['symbol'] == ticker
            ]
            
            if not option_data.empty:
                current_dte = option_data.iloc[0]['days_to_maturity']
                if current_dte <= self.exit_dte:
                    signals.append({
                        'ticker': ticker,
                        'quantity': -position['quantity'],
                        'action': 'EXIT'
                    })
        
        # Entry logic: Random selection
        candidate_puts = daily_options_data[
            (daily_options_data['type'] == 'PUT') &
            (daily_options_data['days_to_maturity'] >= self.target_dte - self.dte_tolerance) &
            (daily_options_data['days_to_maturity'] <= self.target_dte + self.dte_tolerance) &
            (daily_options_data['close'] > 0)
        ]
        
        if not candidate_puts.empty and len(candidate_puts) >= self.num_puts:
            # Randomly select puts
            selected = candidate_puts.sample(n=min(self.num_puts, len(candidate_puts)))
            
            for _, option in selected.iterrows():
                signals.append({
                    'ticker': option['symbol'],
                    'quantity': -1,
                    'action': 'SELL'
                })
            
            custom_indicators['num_candidates'] = len(candidate_puts)
            custom_indicators['num_signals'] = len(selected)
        
        return signals, custom_indicators


class HighIVPutSellingStrategy(Strategy):
    """
    Benchmark: Sell puts with highest implied volatility.
    
    Parameters
    ----------
    spot_symbol : str
        Underlying asset symbol
    target_dte : int
        Target days to expiration
    exit_dte : int
        Exit positions at this DTE
    num_puts : int
        Number of puts to sell per day
    dte_tolerance : int
        Tolerance for matching target DTE
    """
    
    def __init__(
        self,
        spot_symbol: str = "BOVA11",
        target_dte: int = 30,
        exit_dte: int = 0,
        num_puts: int = 3,
        dte_tolerance: int = 5
    ):
        super().__init__()
        self.spot_symbol = spot_symbol
        self.target_dte = target_dte
        self.exit_dte = exit_dte
        self.num_puts = num_puts
        self.dte_tolerance = dte_tolerance
    
    def generate_signals(
        self,
        date: pd.Timestamp,
        daily_options_data: pd.DataFrame,
        stock_history: pd.DataFrame,
        portfolio
    ) -> Tuple[List[Dict], Dict]:
        """Generate signals to sell highest IV puts."""
        signals = []
        custom_indicators = {}
        
        # Exit logic
        current_positions = portfolio.get_positions()
        for position in current_positions:
            ticker = position['ticker']
            option_data = daily_options_data[
                daily_options_data['symbol'] == ticker
            ]
            
            if not option_data.empty:
                current_dte = option_data.iloc[0]['days_to_maturity']
                if current_dte <= self.exit_dte:
                    signals.append({
                        'ticker': ticker,
                        'quantity': -position['quantity'],
                        'action': 'EXIT'
                    })
        
        # Entry logic: Select highest IV puts
        candidate_puts = daily_options_data[
            (daily_options_data['type'] == 'PUT') &
            (daily_options_data['days_to_maturity'] >= self.target_dte - self.dte_tolerance) &
            (daily_options_data['days_to_maturity'] <= self.target_dte + self.dte_tolerance) &
            (daily_options_data['close'] > 0) &
            (daily_options_data['volatility'].notna())
        ].copy()
        
        if not candidate_puts.empty:
            # Sort by IV and select top N
            candidate_puts = candidate_puts.sort_values('volatility', ascending=False)
            selected = candidate_puts.head(self.num_puts)
            
            for _, option in selected.iterrows():
                signals.append({
                    'ticker': option['symbol'],
                    'quantity': -1,
                    'action': 'SELL',
                    'iv': option['volatility']
                })
            
            custom_indicators['avg_iv'] = selected['volatility'].mean()
            custom_indicators['num_candidates'] = len(candidate_puts)
            custom_indicators['num_signals'] = len(selected)
        
        return signals, custom_indicators


class ATMPutSellingStrategy(Strategy):
    """
    Benchmark: Sell at-the-money puts.
    
    Parameters
    ----------
    spot_symbol : str
        Underlying asset symbol
    target_dte : int
        Target days to expiration
    exit_dte : int
        Exit positions at this DTE
    num_puts : int
        Number of puts to sell per day
    dte_tolerance : int
        Tolerance for matching target DTE
    moneyness_tolerance : float
        Tolerance for ATM selection (e.g., 0.05 = within 5% of spot)
    """
    
    def __init__(
        self,
        spot_symbol: str = "BOVA11",
        target_dte: int = 30,
        exit_dte: int = 0,
        num_puts: int = 3,
        dte_tolerance: int = 5,
        moneyness_tolerance: float = 0.05
    ):
        super().__init__()
        self.spot_symbol = spot_symbol
        self.target_dte = target_dte
        self.exit_dte = exit_dte
        self.num_puts = num_puts
        self.dte_tolerance = dte_tolerance
        self.moneyness_tolerance = moneyness_tolerance
    
    def generate_signals(
        self,
        date: pd.Timestamp,
        daily_options_data: pd.DataFrame,
        stock_history: pd.DataFrame,
        portfolio
    ) -> Tuple[List[Dict], Dict]:
        """Generate signals to sell ATM puts."""
        signals = []
        custom_indicators = {}
        
        # Exit logic
        current_positions = portfolio.get_positions()
        for position in current_positions:
            ticker = position['ticker']
            option_data = daily_options_data[
                daily_options_data['symbol'] == ticker
            ]
            
            if not option_data.empty:
                current_dte = option_data.iloc[0]['days_to_maturity']
                if current_dte <= self.exit_dte:
                    signals.append({
                        'ticker': ticker,
                        'quantity': -position['quantity'],
                        'action': 'EXIT'
                    })
        
        # Entry logic: Select ATM puts
        if stock_history.empty:
            return signals, custom_indicators
        
        current_spot = stock_history['close'].iloc[-1]
        
        candidate_puts = daily_options_data[
            (daily_options_data['type'] == 'PUT') &
            (daily_options_data['days_to_maturity'] >= self.target_dte - self.dte_tolerance) &
            (daily_options_data['days_to_maturity'] <= self.target_dte + self.dte_tolerance) &
            (daily_options_data['close'] > 0)
        ].copy()
        
        if not candidate_puts.empty:
            # Calculate distance from ATM
            candidate_puts['atm_distance'] = abs(
                candidate_puts['strike'] / current_spot - 1.0
            )
            
            # Filter for near-ATM options
            atm_puts = candidate_puts[
                candidate_puts['atm_distance'] <= self.moneyness_tolerance
            ]
            
            if not atm_puts.empty:
                # Sort by ATM distance and select closest
                atm_puts = atm_puts.sort_values('atm_distance')
                selected = atm_puts.head(self.num_puts)
                
                for _, option in selected.iterrows():
                    signals.append({
                        'ticker': option['symbol'],
                        'quantity': -1,
                        'action': 'SELL',
                        'moneyness': option['strike'] / current_spot
                    })
                
                custom_indicators['avg_moneyness'] = (
                    selected['strike'] / current_spot
                ).mean()
                custom_indicators['num_candidates'] = len(candidate_puts)
                custom_indicators['num_signals'] = len(selected)
        
        return signals, custom_indicators
