from __future__ import annotations

import importlib
from typing import Any, Dict

import pandas as pd
from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv(usecwd=True))  # Force search from current working directory

from opstrat_backtester.core.engine import Backtester as CoreBacktester
from opstrat_backtester.data_loader import OplabDataSource



def run(config: Dict[str, Any]) -> Dict[str, pd.DataFrame]:
    """Run the backtest using the configured strategy.

    Dynamically loads the strategy class and executes the core backtest loop.
    Returns daily summary and trades DataFrames.
    """

    strategy_module = importlib.import_module(
        config["strategy"]["module"]
    )  # type: ignore[arg-type]
    StrategyClass = getattr(
        strategy_module, config["strategy"]["class"]
    )  # type: ignore[arg-type]

    params = config["strategy"]["parameters"]
    strategy = StrategyClass(**params)  # type: ignore[misc]

    start_date = config["backtest"]["start_date"]
    end_date = config["backtest"]["end_date"]
    spot_symbol = params.get("spot_symbol")
    initial_cash = config["backtest"].get("initial_cash", 0)

    # data_source = OplabDataSource()
    data_source = OplabDataSource()
    engine = CoreBacktester(
        strategy=strategy,
        start_date=start_date,
        end_date=end_date,
        spot_symbol=spot_symbol,
        initial_cash=initial_cash,
    )
    engine.set_data_source(data_source)

    daily_summary, trades_df = engine.run()

    return {
        "daily_summary": daily_summary,
        "trades": trades_df,
    }
