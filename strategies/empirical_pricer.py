"""
Empirical Option Pricer Module

Contains a reusable class for pricing options using an empirical 
Monte Carlo simulation model.
"""

import numpy as np
from scipy.stats import gaussian_kde
from typing import Tuple, Literal, Dict
from .montecarlo import MonteCarloSimulation

OptionType = Literal['PUT', 'CALL']
SimulationMethod = Literal['daily_compounding', 'period_sampling']

class EmpiricalPricer:
    """
    Encapsulates the vectorized empirical pricing logic.
    
    Manages its own discount factor cache.
    """
    
    def __init__(self, risk_free_rate: float):
        self.risk_free_rate = risk_free_rate
        # Cache discount factors
        self._discount_cache: Dict[int, float] = {}

    def calculate_empirical_prices(
        self,
        spot_price: float,
        strikes: np.ndarray,
        dtes: np.ndarray,
        historical_returns: np.ndarray,
        option_type: OptionType,
        num_simulations: int,
        simulation_method: SimulationMethod,
        vol_only: bool,
        use_kde: bool,
        kde_bandwidth: float,
        kde_points: int
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        VECTORIZED version of calculate_empirical_option_price.
        Processes all strikes/dtes at once using NumPy broadcasting.
        """
        n_options = len(strikes)
        model_prices = np.zeros(n_options)
        prob_otms = np.zeros(n_options)
        
        if n_options == 0:
            return model_prices, prob_otms
            
        # --- Use de-trended returns if vol_only is True ---
        if vol_only:
            pricing_returns = historical_returns - np.mean(historical_returns)
        else:
            pricing_returns = historical_returns

        try:
            mcs = MonteCarloSimulation(pricing_returns)
        except Exception as e:
            print(f"Error initializing MonteCarloSimulation: {e}")
            return model_prices, prob_otms

        unique_dtes = np.unique(dtes)
        
        for dte in unique_dtes:
            dte = int(dte)
            if dte <= 0:
                continue
                
            dte_mask = dtes == dte
            dte_strikes = strikes[dte_mask]
            
            try:
                # --- Select simulation method based on param ---
                if simulation_method == 'daily_compounding':
                    simulated_period_returns = mcs.run_simulation_daily_compounding(
                        num_simulations, dte
                    )
                else: # 'period_sampling'
                    simulated_period_returns = mcs.run_simulation_period_returns(
                        num_simulations, dte
                    )
                
                final_prices_sim = spot_price * (1 + simulated_period_returns)
                
                if dte not in self._discount_cache:
                    self._discount_cache[dte] = np.exp(-self.risk_free_rate * dte / 252.0)
                discount_factor = self._discount_cache[dte]
                
                # --- Branch logic for KDE vs. Raw Average ---
                if use_kde:
                    kde = gaussian_kde(final_prices_sim, bw_method=kde_bandwidth)
                    prices_range = np.linspace(final_prices_sim.min(), final_prices_sim.max(), kde_points)
                    probs = kde(prices_range)
                    probs /= probs.sum()

                    dte_strikes_2d = dte_strikes[:, np.newaxis]
                    prices_range_2d = prices_range[np.newaxis, :]
                    probs_2d = probs[np.newaxis, :]
                    
                    if option_type == 'PUT':
                        payoffs_matrix = np.maximum(dte_strikes_2d - prices_range_2d, 0)
                        otm_mask = prices_range_2d > dte_strikes_2d
                    else:  # CALL
                        payoffs_matrix = np.maximum(prices_range_2d - dte_strikes_2d, 0)
                        otm_mask = prices_range_2d < dte_strikes_2d
                    
                    prices = np.sum(payoffs_matrix * probs_2d, axis=1)
                    prob_otm_values = np.sum(otm_mask * probs_2d, axis=1)

                else:
                    # --- Original Vectorized Raw Average ---
                    dte_strikes_2d = dte_strikes[:, np.newaxis]
                    final_prices_2d = final_prices_sim[np.newaxis, :]
                    
                    if option_type == 'PUT':
                        payoffs = np.maximum(dte_strikes_2d - final_prices_2d, 0)
                        prob_otm_values = np.mean(final_prices_2d >= dte_strikes_2d, axis=1)
                    else:  # CALL
                        payoffs = np.maximum(final_prices_2d - dte_strikes_2d, 0)
                        prob_otm_values = np.mean(final_prices_2d <= dte_strikes_2d, axis=1)
                    
                    prices = np.mean(payoffs, axis=1)

                model_prices[dte_mask] = prices * discount_factor
                prob_otms[dte_mask] = prob_otm_values
                
            except Exception as e:
                print(f"Error in vectorized pricing for DTE {dte} (method='{simulation_method}', kde={use_kde}): {e}")
                continue
        
        return model_prices, prob_otms
