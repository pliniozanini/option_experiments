"""
Empirical Pricing Strategy - MODULAR & FLEXIBLE VERSION

This strategy trades options identified as mispriced by a custom
empirical pricing model. It coordinates logic from:
- EmpiricalPricer: For all option pricing.
- trade_builder: For constructing final trade signals (naked/spread).

It is highly configurable and can be set to:
- Trade 'PUT', 'CALL', or 'BOTH'
- 'SELL' overpriced options or 'BUY' underpriced options
- Trade 'naked', as a 'credit_spread', or as a 'debit_spread'
"""

from typing import Dict, List, Tuple, Optional, Literal
import pandas as pd
import numpy as np
from opstrat_backtester.core.strategy import Strategy

# Import new modular components
from .empirical_pricer import EmpiricalPricer, SimulationMethod
from .trade_builder import build_trade_signals

# Type definitions for clarity
OptionType = Literal['PUT', 'CALL', 'BOTH']
TradeAction = Literal['SELL', 'BUY']
TradeStructure = Literal['naked', 'credit_spread', 'debit_spread']


class EmpiricalPricingStrategy(Strategy):
    """
    Strategy that trades options identified as mispriced by an empirical model.
    
    Coordinates the EmpiricalPricer and trade_builder modules.
    """
    
    def __init__(
        self,
        # Core Trade Parameters
        spot_symbol: str = "BOVA11",
        option_type: OptionType = "PUT",
        trade_action: TradeAction = "SELL",
        trade_structure: TradeStructure = "credit_spread",
        top_n_sells: int = 3,
        
        # Entry/Exit Filter Parameters
        exit_dte: int = 0,
        min_dte: int = 10,
        max_dte: int = 60,
        min_fvolume: int = 100000,
        
        # Model & Pricing Parameters
        premium_threshold: float = 0.10,
        lookback_days: int = 252,
        num_simulations: int = 15000,
        risk_free_rate: float = 0.10,
        
        # Advanced Pricing Model Config
        simulation_method: SimulationMethod = 'daily_compounding',
        vol_only: bool = True,
        use_kde: bool = False,
        kde_bandwidth: float = 0.5,
        kde_points: int = 500
    ):
        super().__init__()
        # Store all parameters
        self.spot_symbol = spot_symbol
        self.option_type = option_type
        self.trade_action = trade_action
        self.trade_structure = trade_structure
        self.top_n_sells = top_n_sells
        
        self.exit_dte = exit_dte
        self.min_dte = min_dte
        self.max_dte = max_dte
        self.min_fvolume = min_fvolume
        
        self.premium_threshold = premium_threshold
        self.lookback_days = lookback_days
        self.num_simulations = num_simulations
        self.risk_free_rate = risk_free_rate
        
        self.simulation_method = simulation_method
        self.vol_only = vol_only
        self.use_kde = use_kde
        self.kde_bandwidth = kde_bandwidth
        self.kde_points = kde_points
        
        self._validate_params()
        
        # Instantiate the modular pricer
        self.pricer = EmpiricalPricer(risk_free_rate=self.risk_free_rate)
        
    def _validate_params(self):
        """Validates parameter combinations."""
        if self.trade_structure == 'credit_spread' and self.trade_action != 'SELL':
            raise ValueError("trade_structure 'credit_spread' requires trade_action 'SELL'")
        if self.trade_structure == 'debit_spread' and self.trade_action != 'BUY':
            raise ValueError("trade_structure 'debit_spread' requires trade_action 'BUY'")
    
    def _price_candidates(
        self, 
        candidates: pd.DataFrame, 
        spot_price: float, 
        historical_returns: np.ndarray,
        option_type: Literal['PUT', 'CALL']
    ) -> pd.DataFrame:
        """
        Wrapper method that calls the modular EmpiricalPricer.
        """
        if candidates.empty:
            return pd.DataFrame(columns=list(candidates.columns) + ['model_price', 'prob_otm'])
            
        strikes = candidates['strike'].values
        dtes = candidates['days_to_maturity'].values
                
        # Call the pricer class
        model_prices, prob_otms = self.pricer.calculate_empirical_prices(
            spot_price=spot_price,
            strikes=strikes,
            dtes=dtes,
            historical_returns=historical_returns,
            option_type=option_type,
            # Pass through config
            num_simulations=self.num_simulations,
            simulation_method=self.simulation_method,
            vol_only=self.vol_only,
            use_kde=self.use_kde,
            kde_bandwidth=self.kde_bandwidth,
            kde_points=self.kde_points
        )
        
        candidates['model_price'] = model_prices
        candidates['prob_otm'] = prob_otms
        return candidates
    
    def _filter_candidates(self, daily_options_data: pd.DataFrame, current_spot: float) -> pd.DataFrame:
        """
        Filters daily options data based on strategy parameters.
        Now supports self.option_type = 'BOTH'.
        """
        if daily_options_data.empty:
            return pd.DataFrame()
            
        types_arr = daily_options_data['type'].values
        dtes_arr = daily_options_data['days_to_maturity'].values
        volumes_arr = daily_options_data['financial_volume'].values
        closes_arr = daily_options_data['close'].values
        opens_arr = daily_options_data['open'].values
        strikes_arr = daily_options_data['strike'].values
        
        # Common filter mask
        common_mask = (
            (dtes_arr >= self.min_dte) &
            (dtes_arr <= self.max_dte) &
            (volumes_arr >= self.min_fvolume) &
            (closes_arr > 0) &
            (closes_arr != opens_arr)
        )
        
        # Dynamic OTM and Type mask
        if self.option_type == 'PUT':
            type_specific_mask = (
                (types_arr == 'PUT') & (strikes_arr < current_spot)
            )
        elif self.option_type == 'CALL':
            type_specific_mask = (
                (types_arr == 'CALL') & (strikes_arr > current_spot)
            )
        elif self.option_type == 'BOTH':
            put_mask = (types_arr == 'PUT') & (strikes_arr < current_spot)
            call_mask = (types_arr == 'CALL') & (strikes_arr > current_spot)
            type_specific_mask = put_mask | call_mask
        else:
             raise ValueError(f"Invalid option_type: {self.option_type}")
        
        candidate_mask = common_mask & type_specific_mask
        
        return daily_options_data[candidate_mask].copy()
        
    def _calculate_trade_metrics(self, priced_candidates: pd.DataFrame, current_spot: float) -> pd.DataFrame:
        """Calculates edge, threshold, and rank score based on trade_action."""
        
        market_prices = priced_candidates['close'].values
        model_prices = priced_candidates['model_price'].values
        strikes = priced_candidates['strike'].values
        prob_otms = priced_candidates['prob_otm'].values
        
        # Dynamic edge calculation based on trade_action
        if self.trade_action == 'SELL':
            # Sell overpriced: Edge = Market - Model
            edges = market_prices - model_prices
            premium_threshold_prices = model_prices * (1 + self.premium_threshold)
            threshold_mask = (market_prices > premium_threshold_prices)
        
        else: # BUY
            # Buy underpriced: Edge = Model - Market
            edges = model_prices - market_prices
            premium_threshold_prices = model_prices * (1 - self.premium_threshold)
            threshold_mask = (market_prices < premium_threshold_prices)
        
        # Calculate Rank Score (vectorized)
        rank_scores = np.where(
            strikes > 0,
            (
                prob_otms * edges * market_prices / strikes
                if self.trade_action == 'SELL'
                else (1-prob_otms) * edges * market_prices / strikes
            ),
            0
        )
        
        priced_candidates['edge'] = edges
        priced_candidates['rank_score'] = rank_scores
        priced_candidates['threshold_mask'] = threshold_mask
        
        if 'moneyness' not in priced_candidates.columns:
             priced_candidates['moneyness'] = strikes / current_spot
             
        return priced_candidates

    def _select_top_trades(self, scored_candidates: pd.DataFrame) -> pd.DataFrame:
        """Applies final filters and selects top N trades."""
        
        valid_mask = (
            (scored_candidates['edge'] > 0) &
            (scored_candidates['threshold_mask']) &
            (scored_candidates['model_price'] > 0) &
            (~np.isnan(scored_candidates['model_price'])) &
            (~np.isnan(scored_candidates['prob_otm']))
        )
        
        valid_trades = scored_candidates[valid_mask]
        
        # Selects top N regardless of type (Puts and Calls compete)
        return valid_trades.nlargest(self.top_n_sells, 'rank_score')
      
    def _handle_exits(self, daily_options_data: pd.DataFrame, portfolio) -> List[Dict]:
        """Generates signals to exit positions nearing expiration."""
        signals = []
        current_positions = portfolio.get_positions()
        
        if not current_positions or daily_options_data.empty:
            return signals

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
        return signals

    def _get_historical_returns(self, stock_history: pd.DataFrame, date: pd.Timestamp) -> Optional[np.ndarray]:
        """Calculates historical returns using optimized NumPy."""
        if stock_history.empty or len(stock_history) < 2:
            print(f"Warning [{date.date()}]: Not enough stock history ({len(stock_history)}).")
            return None

        if len(stock_history) < self.lookback_days + 1:
            lookback_prices = stock_history['close'].values
        else:
            lookback_prices = stock_history['close'].iloc[-(self.lookback_days + 1):].values

        historical_returns = (lookback_prices[1:] - lookback_prices[:-1]) / lookback_prices[:-1]

        if len(historical_returns) < 20:
            print(f"Warning [{date.date()}]: Insufficient returns ({len(historical_returns)}) after calculation.")
            return None
            
        return historical_returns

    def generate_signals(
        self,
        date: pd.Timestamp,
        daily_options_data: pd.DataFrame,
        stock_history: pd.DataFrame,
        portfolio
    ) -> Tuple[List[Dict], Dict]:
        """
        Generate trading signals by coordinating modular sub-methods.
        """
        custom_indicators = {}
        
        # --- Step 1: Handle Exits ---
        exit_signals = self._handle_exits(daily_options_data, portfolio)
        
        # --- Step 2: Get Historical Data ---
        current_spot = float(stock_history['close'].iloc[-1])
        historical_returns = self._get_historical_returns(stock_history, date)
        if historical_returns is None:
            return exit_signals, custom_indicators

        # --- Step 3: Filter Candidates ---
        # This method now supports option_type='BOTH'
        candidates = self._filter_candidates(daily_options_data, current_spot)
        if candidates.empty:
            return exit_signals, custom_indicators

        # --- Step 4: Price Candidates ---
        # This block handles 'BOTH' by pricing Puts and Calls separately
        try:
            if self.option_type == 'BOTH':
                put_candidates = candidates[candidates['type'] == 'PUT']
                call_candidates = candidates[candidates['type'] == 'CALL']
                
                priced_puts = self._price_candidates(put_candidates, current_spot, historical_returns, 'PUT')
                priced_calls = self._price_candidates(call_candidates, current_spot, historical_returns, 'CALL')
                
                priced_candidates = pd.concat([priced_puts, priced_calls])
            else:
                priced_candidates = self._price_candidates(candidates, current_spot, historical_returns, self.option_type)
        
        except Exception as e:
            print(f"Error during pricing: {e}")
            return exit_signals, custom_indicators
            
        # --- Step 5: Calculate Metrics & Rank ---
        scored_candidates = self._calculate_trade_metrics(priced_candidates, current_spot)
        
        # --- Step 6: Select Top Trades ---
        top_trades = self._select_top_trades(scored_candidates)
        if top_trades.empty:
            return exit_signals, custom_indicators
            
        # --- Step 7: Generate Final Signals (using trade_builder) ---
        entry_signals, traded_legs = build_trade_signals(
            top_trades, 
            candidates, # Pass all candidates for hedge finding
            self.trade_action,
            self.trade_structure
        )
        
        # --- Step 8: Log Metrics ---
        if not traded_legs.empty:
            custom_indicators['avg_edge'] = float(traded_legs['edge'].mean())
            custom_indicators['avg_prob_otm'] = float(traded_legs['prob_otm'].mean())
            custom_indicators['avg_rank_score'] = float(traded_legs['rank_score'].mean())
        else:
            custom_indicators['avg_edge'] = 0.0
            custom_indicators['avg_prob_otm'] = 0.0
            custom_indicators['avg_rank_score'] = 0.0
            
        custom_indicators['num_candidates'] = len(candidates)
        custom_indicators['num_signals'] = len(entry_signals)

        return exit_signals + entry_signals, custom_indicators
