"""
Trade Builder Module

Contains reusable functions for constructing trade signals 
(e.g., naked, credit/debit spreads) from a list of 
top trade candidates.
"""

import pandas as pd
from typing import List, Dict, Tuple, Literal

OptionType = Literal['PUT', 'CALL', 'BOTH']
TradeStructure = Literal['naked', 'credit_spread', 'debit_spread']
TradeAction = Literal['SELL', 'BUY']


def _find_hedge_leg(
    trades_to_hedge: pd.DataFrame, 
    all_candidates: pd.DataFrame, 
    option_type: Literal['PUT', 'CALL']
) -> pd.DataFrame:      
    """
    Finds the closest OTM hedge leg for a spread.
    - For PUTS, finds strike *below* min(sold strikes).
    - For CALLS, finds strike *above* max(sold strikes).
    """
    if option_type == 'PUT':
        # Find closest strike *below* the minimum strike traded
        benchmark_strike = trades_to_hedge['strike'].min()
        hedge_pool = all_candidates[
            (all_candidates['type'] == 'PUT') &
            (all_candidates['strike'] < benchmark_strike)
        ]
        hedge_leg = hedge_pool.nlargest(1, 'strike') # Closest one below
    
    else: # CALL
        # Find closest strike *above* the maximum strike traded
        benchmark_strike = trades_to_hedge['strike'].max()
        hedge_pool = all_candidates[
            (all_candidates['type'] == 'CALL') &
            (all_candidates['strike'] > benchmark_strike)
        ]
        hedge_leg = hedge_pool.nsmallest(1, 'strike') # Closest one above
        
    return hedge_leg


def build_trade_signals(
    top_trades: pd.DataFrame,
    all_candidates: pd.DataFrame,
    trade_action: TradeAction,
    trade_structure: TradeStructure
) -> Tuple[List[Dict], pd.DataFrame]:
    """
    Generates final signal list based on trade_structure.
    
    Handles 'BOTH' by grouping trades by type (Put/Call)
    and building spreads for each type independently.
    
    Returns:
        (signals, traded_legs) - List of signals and DataFrame of legs
                                 that were successfully included in trades.
    """

    signals = []
    # This DF will track only the legs that are part of a *successful*
    # trade (i.e., if a hedge is found)
    successfully_traded_legs = []

    # Group by type to handle Puts and Calls separately
    # This naturally handles the 'BOTH' use case.
    grouped = top_trades.groupby('type')
    
    for option_type_str, group in grouped:
        if group.empty:
            continue
            
        option_type: Literal['PUT', 'CALL'] = option_type_str
        group_signals = []
        
        # --- 1. Determine Primary Leg Action ---
        if trade_action == 'SELL':
            primary_quantity = -1
        else: # BUY
            primary_quantity = 1

        # --- 2. Add Primary Leg(s) for this group ---
        for _, trade in group.iterrows():
            # Prefer 'market_price' if present, otherwise fall back to 'close'
            market_price_value = trade.get('market_price', trade.get('close'))
            group_signals.append({
                'ticker': trade['symbol'],
                'quantity': primary_quantity,
                'action': trade_action,
                'edge': float(trade['edge']),
                'prob_otm': float(trade['prob_otm']),
                'rank_score': float(trade['rank_score']),
                'model_price': float(trade['model_price']),
                'market_price': float(market_price_value)
            })
            
        # --- 3. Handle Trade Structure ---
        
        # 'naked' is simple: we're done
        if trade_structure == 'naked':
            signals.extend(group_signals)
            successfully_traded_legs.append(group)
            continue
            
        # --- 4. Handle Spreads ---
        
        # Validate structure vs. action
        if (trade_structure == 'credit_spread' and trade_action != 'SELL') or \
           (trade_structure == 'debit_spread' and trade_action != 'BUY'):
            print(f"Warning: Invalid combo {trade_structure} with {trade_action}. "
                  f"Trading {option_type} group as 'naked'.")
            signals.extend(group_signals)
            successfully_traded_legs.append(group)
            continue

        # Find the hedge leg
        hedge_action = 'BUY' if trade_structure == 'credit_spread' else 'SELL'
        hedge_quantity_multiplier = 1.2 # From original code
        
        hedge_leg = _find_hedge_leg(group, all_candidates, option_type)
        
        if hedge_leg.empty:
            # ABORT: If we require a spread but can't find a hedge,
            # do not place any trades for this group.
            print(f"Warning: Could not find hedge leg for {option_type} "
                  f"{trade_structure}. Aborting entry for this group.")
            # Do not add group_signals to signals
            # Do not add group to successfully_traded_legs
        
        else:
            # Hedge found, add primary legs and hedge leg
            signals.extend(group_signals)
            successfully_traded_legs.append(group)
            
            signals.append({
                'ticker': hedge_leg['symbol'].values[0],
                'quantity': int(hedge_quantity_multiplier * len(group)),
                'action': hedge_action,
                'market_price': float(hedge_leg['close'].values[0])
            })

    final_traded_legs = pd.DataFrame()
    if successfully_traded_legs:
        final_traded_legs = pd.concat(successfully_traded_legs)

    return signals, final_traded_legs
