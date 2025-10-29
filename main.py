import argparse
import os
from typing import Any, Dict

import yaml

from validator.analysis import run as run_analysis
from validator.backtester import run as run_backtest


def main() -> None:
    """Entry point for the modular options backtesting framework."""
    parser = argparse.ArgumentParser(
        description="Modular Options Backtesting Framework",
    )
    parser.add_argument(
        "--config",
        "-c",
        required=True,
        help="Path to the configuration YAML file.",
    )
    args = parser.parse_args()

    with open(args.config, "r", encoding="utf-8") as f:
        config: Dict[str, Any] = yaml.safe_load(f)

    os.makedirs(config["analysis"]["results_path"], exist_ok=True)

    print(f"--- Running backtest for strategy: {config['strategy']['name']} ---")

    backtest_results = run_backtest(config)

    run_analysis(config, backtest_results)

    results_path = config["analysis"]["results_path"]
    print(
        f"--- Process finished. Results saved to: {results_path} ---",
    )


if __name__ == "__main__":
    main()
