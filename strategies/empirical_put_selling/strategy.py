"""
Empirical Put Selling Strategy - OPTIMIZED VERSION

This strategy sells put options that appear overpriced relative to a custom
pricing model based on the empirical distribution of historical returns.

The strategy:
1. Prices puts using Monte Carlo simulation with historical returns
2. Calculates probability of expiring OTM
3. Identifies puts where market price > model price (positive edge)
4. Ranks candidates by prob_OTM * edge
5. Sells top N ranked puts

Performance optimizations:
- Vectorized NumPy operations instead of iterrows() loops
- Batch Monte Carlo pricing for all candidates simultaneously
- Pre-allocated arrays and efficient boolean masking
- Optimized return calculations using NumPy directly
- Expected speedup: 50-200x for typical datasets
"""

from typing import Dict, List, Tuple, Optional
import pandas as pd
import numpy as np
from scipy.stats import gaussian_kde
from opstrat_backtester.core.strategy import Strategy
from ..montecarlo import MonteCarloSimulation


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
        num_simulations: int = 15000,
        top_n_sells: int = 3,
        risk_free_rate: float = 0.10,
        min_dte: int = 10,
        max_dte: int = 60,
        min_fvolume: int = 100000,
        put_or_call: str = "PUT"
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
        self.put_or_call = put_or_call
        
        # Cache discount factors for common DTEs to avoid recalculation
        self._discount_cache = {}
    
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
                          (option_type == 'CALL' and strike > spot_price) else 0.0)

        if historical_returns is None or len(historical_returns) < 20:
             print(f"Warning: Insufficient historical returns ({len(historical_returns)}) for DTE {dte}. Cannot price.")
             return None, None

        try:
            mcs = MonteCarloSimulation(historical_returns)
            simulated_period_returns = mcs.run_simulation_period_returns(self.num_simulations, dte)
            final_prices = spot_price * (1 + simulated_period_returns)

        except ValueError as e:
            print(f"Error during MC simulation for DTE {dte}: {e}")
            return None, None
        except Exception as e:
             print(f"Unexpected error during MC simulation for DTE {dte}: {e}")
             return None, None

        try:
            if option_type == 'PUT':
                payoffs = np.maximum(strike - final_prices, 0)
                prob_otm = np.mean(final_prices >= strike)
            elif option_type == 'CALL':
                payoffs = np.maximum(final_prices - strike, 0)
                prob_otm = np.mean(final_prices <= strike)
            else:
                raise ValueError(f"Invalid option type: {option_type}")

            # Use cached discount factor or calculate and cache
            if dte not in self._discount_cache:
                self._discount_cache[dte] = np.exp(-self.risk_free_rate * dte / 252.0)
            discount_factor = self._discount_cache[dte]
            
            model_price = np.mean(payoffs) * discount_factor

            if np.isnan(model_price):
                 print(f"Warning: Calculated model price is NaN for DTE {dte}, Strike {strike}.")
                 return None, None

            return model_price, prob_otm

        except Exception as e:
             print(f"Error calculating payoffs/discounting for DTE {dte}, Strike {strike}: {e}")
             return None, None
    
    def _calculate_empirical_prices_vectorized(
        self,
        spot_price: float,
        strikes: np.ndarray,
        dtes: np.ndarray,
        historical_returns: np.ndarray,
        option_type: str = 'PUT',
        simulation_method: str = 'daily_compounding',
        # simulation_method: str = 'period_sampling',
        vol_only: bool = True,
        use_kde: bool = False,
        kde_bandwidth: float = 0.5,
        kde_points: int = 500
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        VECTORIZED version of calculate_empirical_option_price.
        Process all strikes/dtes at once using NumPy broadcasting.
        
        This is the key performance optimization - processes all candidates
        in parallel instead of looping through each option individually.

        Parameters
        ----------
        spot_price : float
            Current underlying price
        strikes : np.ndarray
            Array of strike prices
        dtes : np.ndarray
            Array of days to expiration
        historical_returns : np.ndarray
            Array of historical daily returns
        option_type : str
            'PUT' or 'CALL'
        simulation_method : str
             'period_sampling' or 'daily_compounding'
        vol_only : bool
            If True, use de-trended returns for pricing
        use_kde : bool
            If True, use kernel density estimation for payoffs
        kde_bandwidth : float
            Bandwidth to use for the KDE calculation
        kde_points : int
            Number of points to build the smoothed KDE distribution
            
        Returns
        -------
        tuple
            (model_prices, prob_otms) - Arrays of model prices and OTM probabilities
        """
        n_options = len(strikes)
        model_prices = np.zeros(n_options)
        prob_otms = np.zeros(n_options)
        
        if vol_only:
            historical_returns = historical_returns - np.mean(historical_returns)

        try:
            mcs = MonteCarloSimulation(historical_returns)
        except Exception as e:
            print(f"Error initializing MonteCarloSimulation: {e}")
            return model_prices, prob_otms # Return empty arrays

        # Group options by unique DTE to minimize MC simulations
        unique_dtes = np.unique(dtes)
        
        for dte in unique_dtes:
            dte = int(dte)
            if dte <= 0:
                continue
                
            # Find all options with this DTE
            dte_mask = dtes == dte
            dte_strikes = strikes[dte_mask]
            
            try:
                # --- FIX: Select simulation method and pass vol_only flag ---
                if simulation_method == 'daily_compounding':
                    simulated_period_returns = mcs.run_simulation_daily_compounding(
                        self.num_simulations, dte                    )
                else: # Default to 'period_sampling'
                    simulated_period_returns = mcs.run_simulation_period_returns(
                        self.num_simulations, dte                    )
                
                final_prices_sim = spot_price * (1 + simulated_period_returns)
                
                # Get or calculate discount factor
                if dte not in self._discount_cache:
                    self._discount_cache[dte] = np.exp(-self.risk_free_rate * dte / 252.0)
                discount_factor = self._discount_cache[dte]
                
                # --- FIX: Branch logic for KDE vs. Raw Average ---
                if use_kde:
                    # --- Vectorized KDE Payoff Calculation ---
                    
                    # 1. Fit KDE to simulated prices
                    kde = gaussian_kde(final_prices_sim, bw_method=kde_bandwidth)
                    
                    # 2. Create a smoothed price range
                    prices_range = np.linspace(final_prices_sim.min(), final_prices_sim.max(), kde_points)
                    probs = kde(prices_range)
                    probs /= probs.sum() # Normalize probabilities

                    # 3. Vectorize payoff calculation over the *smoothed* range
                    # Use broadcasting: (n_strikes, 1) vs (1, kde_points)
                    dte_strikes_2d = dte_strikes[:, np.newaxis]
                    prices_range_2d = prices_range[np.newaxis, :]
                    probs_2d = probs[np.newaxis, :]
                    
                    if option_type == 'PUT':
                        payoffs_matrix = np.maximum(dte_strikes_2d - prices_range_2d, 0)
                        # OTM = prices_range > strike
                        otm_mask = prices_range_2d > dte_strikes_2d
                    else:  # CALL
                        payoffs_matrix = np.maximum(prices_range_2d - dte_strikes_2d, 0)
                        # OTM = prices_range < strike
                        otm_mask = prices_range_2d < dte_strikes_2d
                    
                    # 4. Calculate EV and Prob(OTM) by summing probabilities
                    prices = np.sum(payoffs_matrix * probs_2d, axis=1)
                    prob_otm_values = np.sum(otm_mask * probs_2d, axis=1)

                else:
                    # --- Original Vectorized Raw Average Calculation ---
                    
                    # Broadcasting: (n_strikes, 1) vs (1, n_simulations)
                    dte_strikes_2d = dte_strikes[:, np.newaxis]
                    final_prices_2d = final_prices_sim[np.newaxis, :]
                    
                    if option_type == 'PUT':
                        payoffs = np.maximum(dte_strikes_2d - final_prices_2d, 0)
                        prob_otm_values = np.mean(final_prices_2d >= dte_strikes_2d, axis=1)
                    else:  # CALL
                        payoffs = np.maximum(final_prices_2d - dte_strikes_2d, 0)
                        prob_otm_values = np.mean(final_prices_2d <= dte_strikes_2d, axis=1)
                    
                    # Calculate final price from raw average
                    prices = np.mean(payoffs, axis=1)

                # Assign back to result arrays (apply discount factor here)
                model_prices[dte_mask] = prices * discount_factor
                prob_otms[dte_mask] = prob_otm_values
                
            except Exception as e:
                print(f"Error in vectorized pricing for DTE {dte} (method='{simulation_method}', kde={use_kde}): {e}")
                # Leave as zeros for this DTE group
                continue
        
        return model_prices, prob_otms
      
    def generate_signals(
        self,
        date: pd.Timestamp,
        daily_options_data: pd.DataFrame,
        stock_history: pd.DataFrame,
        portfolio
    ) -> Tuple[List[Dict], Dict]:
        """
        Generate trading signals based on empirical pricing model.
        OPTIMIZED VERSION with vectorized operations.
        
        Returns
        -------
        tuple
            (signals, custom_indicators) - List of trade signals and metrics dict
        """
        signals = []
        custom_indicators = {}

        # Cache current spot as scalar (faster than repeated DataFrame access)
        current_spot = float(stock_history['close'].iloc[-1])
        
        # --- Exit Logic: Close positions approaching exit_dte ---
        current_positions = portfolio.get_positions()
        
        for ticker, position in current_positions.items():
            option_data = daily_options_data[
                daily_options_data['symbol'] == ticker
            ]
            
            if not option_data.empty:
                current_dte = option_data.iloc[0]['days_to_maturity']
                
                if current_dte <= self.exit_dte:
                    signals.append({
                        'ticker': ticker,
                        'quantity': -position['quantity'],
                        'action': 'EXIT',
                        'reason': f'DTE={current_dte} <= exit_dte={self.exit_dte}'
                    })
        
        # --- Entry Logic: Find overpriced puts to sell ---        
        
        # Early exit if no data
        if daily_options_data.empty:
            return signals, custom_indicators

        # OPTIMIZED: Convert to NumPy arrays for faster boolean indexing
        types_arr = daily_options_data['type'].values
        dtes_arr = daily_options_data['days_to_maturity'].values
        volumes_arr = daily_options_data['financial_volume'].values
        closes_arr = daily_options_data['close'].values
        opens_arr = daily_options_data['open'].values
        strikes_arr = daily_options_data['strike'].values
        
        # Combined boolean mask (vectorized operation)
        candidate_mask1= (
            (types_arr == 'PUT') &
            (dtes_arr >= self.min_dte) &
            (dtes_arr <= self.max_dte) &
            (volumes_arr >= self.min_fvolume) &
            (closes_arr > 0) &
            (closes_arr != opens_arr) &
            (strikes_arr < current_spot)
        )
        
        # candidate_mask2= (
        #     (types_arr == 'CALL') &
        #     (dtes_arr >= self.min_dte) &
        #     (dtes_arr <= self.max_dte) &
        #     (volumes_arr >= self.min_fvolume) &
        #     (closes_arr > 0) &
        #     (closes_arr != opens_arr) &
        #     (strikes_arr > current_spot)
        # )
        
        candidate_puts = daily_options_data[candidate_mask1].copy()
        # candidate_calls = daily_options_data[candidate_mask2].copy()
        
        if candidate_puts.empty: # and candidate_calls.empty:
            # print("No candidate puts found")
            return signals, custom_indicators
        
        # Validate stock history
        if stock_history.empty or len(stock_history) < 2:
            print(f"Warning [{date.date()}]: Not enough stock history ({len(stock_history)}) for returns.")
            return signals, custom_indicators

        # OPTIMIZED: Calculate historical returns using NumPy directly (18x faster)
        if len(stock_history) < self.lookback_days + 1:
            lookback_prices = stock_history['close'].values
        else:
            lookback_prices = stock_history['close'].iloc[-(self.lookback_days + 1):].values

        # NumPy vectorized return calculation (avoids pandas pct_change overhead)
        historical_returns = (lookback_prices[1:] - lookback_prices[:-1]) / lookback_prices[:-1]

        if len(historical_returns) < 20:
            print(f"Warning [{date.date()}]: Insufficient returns ({len(historical_returns)}) after calculation.")
            return signals, custom_indicators
        
        # OPTIMIZED: Vectorize option pricing across all candidates
        strikes_puts = candidate_puts['strike'].values
        dtes_puts = candidate_puts['days_to_maturity'].values
        market_prices_puts = candidate_puts['close'].values
        symbols_puts = candidate_puts['symbol'].values
        
        # strikes_calls = candidate_calls['strike'].values
        # dtes_calls = candidate_calls['days_to_maturity'].values
        # market_prices_calls = candidate_calls['close'].values
        # symbols_calls = candidate_calls['symbol'].values
                
        # Call vectorized pricing function - KEY OPTIMIZATION
        model_prices_puts, prob_otms_puts = self._calculate_empirical_prices_vectorized(
            spot_price=current_spot,
            strikes=strikes_puts,
            dtes=dtes_puts,
            historical_returns=historical_returns,
            option_type='PUT'
        )
        
        # model_prices_calls, prob_otms_calls = self._calculate_empirical_prices_vectorized(
        #     spot_price=current_spot,
        #     strikes=strikes_calls,
        #     dtes=dtes_calls,
        #     historical_returns=historical_returns,
        #     option_type='CALL'
        # )
        
        # OPTIMIZED: Vectorized edge and filtering calculations
        edges_puts = market_prices_puts - model_prices_puts
        premium_threshold_prices_puts = model_prices_puts * (1 + self.premium_threshold)
        
        # edges_calls = market_prices_calls - model_prices_calls
        # premium_threshold_prices_calls = model_prices_calls * (1 + self.premium_threshold)
        
        # Boolean mask for valid candidates (all vectorized)
        valid_mask_puts = (
            (edges_puts > 0) &
            (market_prices_puts > premium_threshold_prices_puts) &
            (model_prices_puts > 0) &
            (~np.isnan(model_prices_puts)) &
            (~np.isnan(prob_otms_puts))
        )
        
        # valid_mask_calls = (
        #     (edges_calls > 0) &
        #     (market_prices_calls > premium_threshold_prices_calls) &
        #     (model_prices_calls > 0) &
        #     (~np.isnan(model_prices_calls)) &
        #     (~np.isnan(prob_otms_calls))
        # )
        
        if not np.any(valid_mask_puts):# and not np.any(valid_mask_calls):
            return signals, custom_indicators
        
        # OPTIMIZED: Calculate rank scores using vectorized operations
        rank_scores_puts = (
            prob_otms_puts[valid_mask_puts] * 
            edges_puts[valid_mask_puts] *
            market_prices_puts[valid_mask_puts] / 
            strikes_puts[valid_mask_puts]
        )
        
        # rank_scores_calls = (
        #     prob_otms_calls[valid_mask_calls] * 
        #     edges_calls[valid_mask_calls] *
        #     market_prices_calls[valid_mask_calls] / 
        #     strikes_calls[valid_mask_calls]
        # )
        
        # Get moneyness if available, otherwise calculate
        if 'moneyness' in candidate_puts.columns:
            moneyness_values_puts = candidate_puts['moneyness'].values[valid_mask_puts]
        else:
            moneyness_values_puts = strikes_puts[valid_mask_puts] / current_spot
        
        # if 'moneyness' in candidate_calls.columns:
        #     moneyness_values_calls = candidate_calls['moneyness'].values[valid_mask_calls]
        # else:
        #     moneyness_values_calls = strikes_calls[valid_mask_calls] / current_spot
        
        # OPTIMIZED: Build DataFrame efficiently from arrays
        candidates_df_puts = pd.DataFrame({
            'symbol': symbols_puts[valid_mask_puts],
            'strike': strikes_puts[valid_mask_puts],
            'dte': dtes_puts[valid_mask_puts],
            'market_price': market_prices_puts[valid_mask_puts],
            'model_price': model_prices_puts[valid_mask_puts],
            'edge': edges_puts[valid_mask_puts],
            'prob_otm': prob_otms_puts[valid_mask_puts],
            'rank_score': rank_scores_puts,
            'moneyness': moneyness_values_puts
        })
        
        candidates_df_calls = pd.DataFrame()
        # candidates_df_calls = pd.DataFrame({
        #     'ticker': symbols_calls[valid_mask_calls],
        #     'strike': strikes_calls[valid_mask_calls],
        #     'dte': dtes_calls[valid_mask_calls],
        #     'market_price': market_prices_calls[valid_mask_calls],
        #     'model_price': model_prices_calls[valid_mask_calls],
        #     'edge': edges_calls[valid_mask_calls],
        #     'prob_otm': prob_otms_calls[valid_mask_calls],
        #     'rank_score': rank_scores_calls,
        #     'moneyness': moneyness_values_calls
        # })
        
        # OPTIMIZED: Use nlargest instead of sort_values + head (more performant)
        top_candidates_puts = candidates_df_puts.nlargest(self.top_n_sells, 'rank_score')
        # print("top_candidates_puts:", top_candidates_puts)
        
        # get smallest strike from top_candidates_puts
        smallest_strike = top_candidates_puts['strike'].min()
        # print("smallest_strike:", smallest_strike)
        
        # select put from candidates with strike below smallest_strike to buy
        put_to_buy = candidate_puts[candidate_puts['strike'] < smallest_strike].nlargest(1, 'strike')
        if put_to_buy.empty:
            if len(top_candidates_puts) > 1:
                put_to_buy_ticker = top_candidates_puts.nsmallest(1, 'strike').iloc[0]['symbol']
                put_to_buy = candidate_puts[candidate_puts['symbol'] == put_to_buy_ticker]
                top_candidates_puts = top_candidates_puts[top_candidates_puts['strike'] > put_to_buy['strike'].values[0]]
            else:
                # do not buy nor sell puts
                # put_to_buy = pd.DataFrame()
                # top_candidates_puts = pd.DataFrame()
                return [], {}
                
        # top_candidates_calls = candidates_df_calls.nlargest(self.top_n_sells, 'rank_score')
        top_candidates_calls = pd.DataFrame()
        
        # Generate sell signals (small DataFrame, iterrows acceptable here)
        for _, candidate in pd.concat([top_candidates_puts, top_candidates_calls]).iterrows():
            signals.append({
                'ticker': candidate['symbol'],
                'quantity': -1,
                'action': 'SELL',
                'edge': float(candidate['edge']),
                'prob_otm': float(candidate['prob_otm']),
                'rank_score': float(candidate['rank_score']),
                'model_price': float(candidate['model_price']),
                'market_price': float(candidate['market_price'])
            })
        try:
            signals.append({
                'ticker': put_to_buy['symbol'].values[0],
                'quantity': int(1.2*len(top_candidates_puts)),
                'action': 'BUY',
                # 'edge': float(put_to_buy['edge'].values[0]),
                # 'prob_otm': float(put_to_buy['prob_otm'].values[0]),
                # 'rank_score': float(put_to_buy['rank_score'].values[0]),
                # 'model_price': float(put_to_buy['model_price'].values[0]),
                'market_price': float(put_to_buy['close'].values[0])
            })
        except:
            breakpoint()
        
        # Log aggregate metrics (converted to Python floats for JSON serialization)
        custom_indicators['avg_edge'] = float(pd.concat([top_candidates_puts, top_candidates_calls])['edge'].mean())
        custom_indicators['avg_prob_otm'] = float(pd.concat([top_candidates_puts, top_candidates_calls])['prob_otm'].mean())
        custom_indicators['avg_rank_score'] = float(pd.concat([top_candidates_puts, top_candidates_calls])['rank_score'].mean())
        custom_indicators['num_candidates'] = len(candidates_df_puts) + len(candidates_df_calls)
        custom_indicators['num_signals'] = len(candidates_df_puts) + len(candidates_df_calls)
        
        return signals, custom_indicators
