"""
Monte Carlo Simulation for Option Pricing

This module provides a Monte Carlo simulation class for option pricing
using historical return distributions.
"""

import numpy as np
import pandas as pd
from scipy.stats import gaussian_kde
from typing import Optional, Union, List, Tuple


class MonteCarloSimulation:
    """
    A class for performing Monte Carlo simulations using historical return distributions.
    
    This class is designed to simulate asset price paths and calculate option prices
    using empirical return distributions.
    """
    
    def __init__(self, returns: Union[np.ndarray, pd.Series, List[float]]):
        """
        Initialize the MonteCarloSimulation with historical returns.
        
        Args:
            returns: Array-like object containing historical returns (daily recommended)
        """
        # Set the random seed for reproducibility
        self.seed = 42
        np.random.seed(self.seed)
        # Convert input to numpy array if needed
        if isinstance(returns, pd.Series):
            self.returns = returns.values
        elif isinstance(returns, list):
            self.returns = np.array(returns)
        else:
            self.returns = returns  # Assume it's already a NumPy array or compatible

        # Input validation
        if not isinstance(self.returns, np.ndarray):
            raise TypeError("Returns must be convertible to a NumPy array.")
            
        if len(self.returns) == 0:
            raise ValueError("Input returns cannot be empty.")
            
        # Clean the returns data
        valid_returns = self.returns[~np.isnan(self.returns) & ~np.isinf(self.returns)]
        
        if len(valid_returns) < len(self.returns):
            print(f"Warning: Removed {len(self.returns) - len(valid_returns)} NaN/Inf values from returns.")
            self.returns = valid_returns
            
        if len(self.returns) < 20:
            print("Warning: Very few data points for reliable simulation.")

    def run_simulation_period_returns(self, num_simulations: int, num_periods: int) -> np.ndarray:
        """
        Simulate period returns by sampling from historical period returns.
        
        This method calculates historical period returns matching the specified
        number of periods and then samples from them to generate simulations.

        Args:
            num_simulations: Number of simulation paths to generate
            num_periods: Number of periods (days) for the return calculation

        Returns:
            np.ndarray: Array of simulated period returns

        Raises:
            ValueError: If num_periods is not positive or insufficient data
        """
        num_periods = int(num_periods)
        if num_periods <= 0:
            raise ValueError("num_periods must be positive.")
            
        if len(self.returns) < num_periods + 1:  # Need at least num_periods + 1 prices
            raise ValueError(
                f"Insufficient data: Need at least {num_periods + 1} data points "
                f"for {num_periods}-period returns, got {len(self.returns)}."
            )

        # Calculate rolling period returns
        # rolling_returns = []
        # for i in range(len(self.returns) - num_periods + 1):
        #     period_return = np.prod(1 + self.returns[i:i+num_periods]) - 1
        #     rolling_returns.append(period_return)
            
        # rolling_returns = np.array(rolling_returns)
        growth_factors = 1 + self.returns
    
        # Calculate cumulative product with a rolling window
        # Using log/exp to avoid numerical instability with large windows
        log_returns = np.log(growth_factors)
        log_rolling = np.convolve(log_returns, np.ones(num_periods), 'valid')
        rolling_returns = np.exp(log_rolling) - 1
        
        # Filter out any invalid values
        valid_returns = rolling_returns[~np.isnan(rolling_returns) & ~np.isinf(rolling_returns)]
        
        if len(valid_returns) == 0:
            raise ValueError("No valid period returns could be calculated.")
            
        # Sample from the valid period returns
        return valid_returns# np.random.choice(valid_returns, size=num_simulations, replace=True)

    def run_simulation_daily_compounding(
        self, 
        num_simulations: int, 
        num_periods: int, 
        vol_only: bool = False
    ) -> np.ndarray:
        """
        Simulates by sampling and compounding *daily* returns (Method 1's logic).
        """
        num_periods = int(num_periods)
        if num_periods <= 0:
            raise ValueError("num_periods must be positive.")

        return_source = self.returns # _get_return_source(vol_only)
        
        if len(return_source) == 0:
            raise ValueError("Return source is empty.")

        # Sample daily returns
        daily_sims = np.random.choice(
            return_source, 
            size=(num_periods, num_simulations), 
            replace=True
        )
        
        # Calculate compounded return over the period for each simulation path
        total_returns = np.prod(1 + daily_sims, axis=0) - 1
        return total_returns

    def calculate_expected_values(
        self,
        options_df: pd.DataFrame,
        stock_price: float,
        num_simulations: int = 10000,
        risk_free_rate: float = 0.0
    ) -> pd.DataFrame:
        """
        Calculate expected option values using Monte Carlo simulation.
        
        Args:
            options_df: DataFrame containing option data with columns:
                       - 'strike': Option strike price
                       - 'type': 'PUT' or 'CALL'
                       - 'days_to_maturity': Time to expiration in days
            stock_price: Current underlying asset price
            num_simulations: Number of simulation paths
            risk_free_rate: Annual risk-free rate (default: 0.0)
            
        Returns:
            DataFrame with added columns:
            - 'expected_value': Expected option value
            - 'prob_otm': Probability of expiring out of the money
        """
        if options_df.empty:
            return options_df
            
        # Group by days to maturity to optimize simulations
        results = []
        
        for dte, group in options_df.groupby('days_to_maturity'):
            if dte <= 0:
                # Handle expired options
                for _, row in group.iterrows():
                    if row['type'].upper() == 'CALL':
                        payoff = max(0, stock_price - row['strike'])
                        prob_otm = 1.0 if stock_price < row['strike'] else 0.0
                    else:  # PUT
                        payoff = max(0, row['strike'] - stock_price)
                        prob_otm = 1.0 if stock_price > row['strike'] else 0.0
                    
                    results.append({
                        'symbol': row.get('symbol', ''),
                        'expected_value': payoff,
                        'prob_otm': prob_otm
                    })
                continue
                
            # Simulate future prices
            try:
                # Get period returns for the DTE
                period_returns = self.run_simulation_period_returns(
                    num_simulations=num_simulations,
                    num_periods=int(dte)
                )
                
                # Calculate future prices
                future_prices = stock_price * (1 + period_returns)
                
                # Calculate option payoffs and probabilities
                for _, row in group.iterrows():
                    strike = row['strike']
                    is_call = row['type'].upper() == 'CALL'
                    
                    if is_call:
                        payoffs = np.maximum(future_prices - strike, 0)
                        prob_otm = np.mean(future_prices < strike)
                    else:  # PUT
                        payoffs = np.maximum(strike - future_prices, 0)
                        prob_otm = np.mean(future_prices > strike)
                    
                    # Discount to present value
                    discount_factor = np.exp(-risk_free_rate * dte / 252.0)  # 252 trading days
                    expected_value = np.mean(payoffs) * discount_factor
                    
                    results.append({
                        'symbol': row.get('symbol', ''),
                        'expected_value': expected_value,
                        'prob_otm': prob_otm
                    })
                    
            except Exception as e:
                print(f"Error processing DTE {dte}: {str(e)}")
                # Add NaN values for failed calculations
                for _ in group.index:
                    results.append({
                        'symbol': '',
                        'expected_value': np.nan,
                        'prob_otm': np.nan
                    })
        
        # Merge results back to original DataFrame
        if results:
            results_df = pd.DataFrame(results)
            if 'symbol' in results_df.columns and 'symbol' in options_df.columns:
                return options_df.merge(
                    results_df,
                    on='symbol',
                    how='left'
                )
        
        return options_df