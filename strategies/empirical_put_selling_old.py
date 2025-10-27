"""
Empirical Put Selling Strategy

This strategy sells put options that appear overpriced relative to a custom
pricing model based on the empirical distribution of historical returns.

The strategy:
1. Prices puts using Monte Carlo simulation with historical returns
2. Calculates probability of expiring OTM
3. Identifies puts where market price > model price (positive edge)
4. Ranks candidates by prob_OTM * edge
5. Sells top N ranked puts
"""

from typing import Dict, List, Tuple, Optional
import pandas as pd
import numpy as np
from opstrat_backtester.core.strategy import Strategy
from .montecarlo import MonteCarloSimulation


class EmpiricalPricingStrategy(Strategy):
    """
    Strategy that sells puts identified as overpriced by empirical pricing model.
    
    Parameters
    ----------
    spot_symbol : str
        Underlying asset symbol (e.g., 'BOVA11')
    premium_threshold : float
        Minimum premium over model price to consider (e.g., 0.10 = 10%)
    exit_dte : int
        Exit positions when DTE reaches this level (0 = hold to expiration)
    lookback_days : int
        Historical window for return distribution (e.g., 252 for 1 year)
    num_simulations : int
        Number of Monte Carlo paths for pricing
    top_n_sells : int
        Number of top-ranked puts to sell per signal generation
    risk_free_rate : float
        Annual risk-free rate for discounting (default 0.10 = 10% p.a.)
    min_dte : int
        Minimum days to expiration for new positions
    max_dte : int
        Maximum days to expiration for new positions
    min_fvolume : int
        Minimum financial volume
    """
    
    def __init__(
        self,
        spot_symbol: str = "BOVA11",
        premium_threshold: float = 0.10,
        exit_dte: int = 0,
        lookback_days: int = 252,
        num_simulations: int = 10000,
        top_n_sells: int = 3,
        risk_free_rate: float = 0.10,
        min_dte: int = 10,
        max_dte: int = 60,
        min_fvolume: int = 100000
    ):
        super().__init__()
        self.spot_symbol = spot_symbol
        self.premium_threshold = premium_threshold
        self.exit_dte = exit_dte
        self.lookback_days = lookback_days
        self.num_simulations = num_simulations
        self.top_n_sells = top_n_sells
        self.risk_free_rate = risk_free_rate
        self.min_dte = min_dte
        self.max_dte = max_dte
        self.min_fvolume = min_fvolume
    
    def calculate_empirical_option_price(
        self,
        spot_price: float,
        strike: float,
        dte: int,
        historical_returns: np.ndarray,
        option_type: str = 'PUT'
    ) -> Tuple[Optional[float], Optional[float]]:
        """
        Calculate option price using Monte Carlo simulation based on sampling
        historical *period* returns matching the option's DTE.

        Parameters
        ----------
        spot_price : float
            Current underlying price
        strike : float
            Option strike price
        dte : int
            Days to expiration (must be > 0)
        historical_returns : np.ndarray
            Array of historical *daily* percentage returns (e.g., from pct_change())
        option_type : str
            'PUT' or 'CALL'

        Returns
        -------
        tuple
            (model_price, prob_otm) - Model price and prob OTM, or (None, None) if error.
        """
        if dte <= 0:
            return 0.0, (1.0 if (option_type == 'PUT' and strike < spot_price) or \
                          (option_type == 'CALL' and strike > spot_price) else 0.0)  # OTM probability for expired option

        if historical_returns is None or len(historical_returns) < 20:  # Need some minimum returns
             print(f"Warning: Insufficient historical returns ({len(historical_returns)}) for DTE {dte}. Cannot price.")
             return None, None

        try:
            # 1. Instantiate the simulation class with DAILY returns
            mcs = MonteCarloSimulation(historical_returns)

            # 2. Simulate PERIOD returns matching the DTE
            simulated_period_returns = mcs.run_simulation_period_returns(self.num_simulations, dte)

            # 3. Calculate simulated final prices
            final_prices = spot_price * (1 + simulated_period_returns)

        except ValueError as e:
            print(f"Error during MC simulation for DTE {dte}: {e}")
            return None, None  # Indicate pricing failure
        except Exception as e:
             print(f"Unexpected error during MC simulation for DTE {dte}: {e}")
             return None, None

        # 4. Calculate payoffs and OTM probability
        try:
            if option_type == 'PUT':
                payoffs = np.maximum(strike - final_prices, 0)
                prob_otm = np.mean(final_prices >= strike)  # Prob PUT expires OTM (S >= K)
            elif option_type == 'CALL':
                payoffs = np.maximum(final_prices - strike, 0)
                prob_otm = np.mean(final_prices <= strike)  # Prob CALL expires OTM (S <= K)
            else:
                raise ValueError(f"Invalid option type: {option_type}")

            # 5. Discount to present value
            discount_factor = np.exp(-self.risk_free_rate * dte / 252.0)  # Use 252 trading days for annualization
            model_price = np.mean(payoffs) * discount_factor

            # Handle potential NaN in model_price if payoffs calculation had issues
            if np.isnan(model_price):
                 print(f"Warning: Calculated model price is NaN for DTE {dte}, Strike {strike}.")
                 return None, None

            return model_price, prob_otm

        except Exception as e:
             print(f"Error calculating payoffs/discounting for DTE {dte}, Strike {strike}: {e}")
             return None, None
    
    def generate_signals(
        self,
        date: pd.Timestamp,
        daily_options_data: pd.DataFrame,
        stock_history: pd.DataFrame,
        portfolio
    ) -> Tuple[List[Dict], Dict]:
        """
        Generate trading signals based on empirical pricing model.
        
        Returns
        -------
        tuple
            (signals, custom_indicators) - List of trade signals and metrics dict
        """
        signals = []
        custom_indicators = {}

        current_spot = stock_history['close'].iloc[-1]
        
        # --- Exit Logic: Close positions approaching exit_dte ---
        current_positions = portfolio.get_positions()
        # print(f'{date} - current_positions:', current_positions)
        
        for ticker, position in current_positions.items():
            # Find option data for this position
            option_data = daily_options_data[
                daily_options_data['symbol'] == ticker
            ]
            
            if not option_data.empty:
                current_dte = option_data.iloc[0]['days_to_maturity']
                
                # Exit if DTE threshold reached
                if current_dte <= self.exit_dte:
                    signals.append({
                        'ticker': ticker,
                        'quantity': -position['quantity'],  # Close position
                        'action': 'EXIT',
                        'reason': f'DTE={current_dte} <= exit_dte={self.exit_dte}'
                    })
        
        # --- Entry Logic: Find overpriced puts to sell ---        
        
        # for PUT options near target DTE
        candidate_puts = daily_options_data[
            (daily_options_data['type'] == 'PUT') &
            (daily_options_data['days_to_maturity'] >= self.min_dte) &
            (daily_options_data['days_to_maturity'] <= self.max_dte) &
            (daily_options_data['financial_volume'] >= self.min_fvolume) &
            (daily_options_data['close'] > 0)  # Valid market price
            & (daily_options_data['close'] != daily_options_data['open'])
            & (daily_options_data['strike'] < current_spot)  
            # & (daily_options_data['open'] != daily_options_data['low'])  
            # & (daily_options_data['open'] != daily_options_data['high'])  
            # & (daily_options_data['close'] != daily_options_data['low'])  
            # & (daily_options_data['close'] != daily_options_data['high'])
        ].copy()
        
        if candidate_puts.empty:
            print("No candidate puts found")
            # breakpoint()
            return signals, custom_indicators
        
        # Get current spot price
        if stock_history.empty or len(stock_history) < 2:  # Need at least 2 prices for 1 return
            print(f"Warning [{date.date()}]: Not enough stock history ({len(stock_history)}) for returns.")
            return signals, custom_indicators

        # Calculate historical DAILY returns for the lookback period
        if len(stock_history) < self.lookback_days + 1:  # Need +1 price for lookback_days returns
            lookback_data = stock_history['close']
        else:
            lookback_data = stock_history['close'].iloc[-(self.lookback_days + 1):]

        # Calculate daily percentage returns as a NumPy array
        historical_returns = lookback_data.pct_change().dropna().values

        if len(historical_returns) < 20:  # Check if enough returns were generated
            print(f"Warning [{date.date()}]: Insufficient returns ({len(historical_returns)}) after pct_change.")
            return signals, custom_indicators
        
        # Price each candidate put and calculate edge
        candidate_analysis = []
        
        for idx, option in candidate_puts.iterrows():
            strike = option['strike']
            dte = option['days_to_maturity']
            market_price = option['close']
            
            # Call the modified pricing function, passing DAILY returns
            model_price, prob_otm = self.calculate_empirical_option_price(
                spot_price=current_spot,
                strike=strike,
                dte=dte,
                historical_returns=historical_returns,  # Pass daily returns
                option_type='PUT'
            )

            # Skip if pricing failed (None values)
            if model_price is None or prob_otm is None:
                continue

            # Skip if we couldn't calculate a valid price
            if model_price <= 0:
                continue

            # Calculate edge (positive = market overpriced)
            edge = market_price - model_price
            
            # Filter: Only consider if edge > 0 and premium threshold met
            if edge > 0 and market_price > model_price * (1 + self.premium_threshold):
                # Calculate ranking score
                rank_score = prob_otm * edge * market_price / strike
                
                candidate_analysis.append({
                    'ticker': option['symbol'],
                    'strike': strike,
                    'dte': dte,
                    'market_price': market_price,
                    'model_price': model_price,
                    'edge': edge,
                    'prob_otm': prob_otm,
                    'rank_score': rank_score,
                    'moneyness': option.get('moneyness', strike / current_spot)
                })
        
        # Select top N ranked puts
        if candidate_analysis:
            candidates_df = pd.DataFrame(candidate_analysis)
            candidates_df = candidates_df.sort_values('rank_score', ascending=False)
            top_candidates = candidates_df.head(self.top_n_sells)
            
            # Generate sell signals
            for _, candidate in top_candidates.iterrows():
                signals.append({
                    'ticker': candidate['ticker'],
                    'quantity': -1,  # Sell 1 contract
                    'action': 'SELL',
                    'edge': candidate['edge'],
                    'prob_otm': candidate['prob_otm'],
                    'rank_score': candidate['rank_score'],
                    'model_price': candidate['model_price'],
                    'market_price': candidate['market_price']
                })
            
            # Log aggregate metrics
            custom_indicators['avg_edge'] = top_candidates['edge'].mean()
            custom_indicators['avg_prob_otm'] = top_candidates['prob_otm'].mean()
            custom_indicators['avg_rank_score'] = top_candidates['rank_score'].mean()
            custom_indicators['num_candidates'] = len(candidates_df)
            custom_indicators['num_signals'] = len(top_candidates)
        
        return signals, custom_indicators
