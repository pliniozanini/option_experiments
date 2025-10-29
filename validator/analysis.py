from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import pandas as pd
from utils.metrics import calculate_all_metrics, format_metrics_report


def run(config: Dict[str, Any], results: Dict[str, pd.DataFrame]) -> None:
    """Produce basic outputs from backtest results.

    Computes metrics and writes deterministic CSV artifacts to results dir.
    """
    results_dir = Path(
        config["analysis"]["results_path"]
    )  # type: ignore[index]
    results_dir.mkdir(parents=True, exist_ok=True)

    daily_summary = results.get("daily_summary", pd.DataFrame())
    trades = results.get("trades", pd.DataFrame())

    # Persist raw artifacts
    if not daily_summary.empty:
        daily_summary.to_csv(results_dir / "daily_summary.csv", index=False)
    if not trades.empty:
        trades.to_csv(results_dir / "trades.csv", index=False)

    # Compute and save metrics
    risk_free_rate = float(
        config.get("analysis", {}).get("risk_free_rate", 0.0)
    )
    metrics_dict = calculate_all_metrics(daily_summary, trades, risk_free_rate)
    metrics_df = pd.DataFrame([
        {"metric": k, "value": v} for k, v in metrics_dict.items()
    ])
    metrics_df.to_csv(results_dir / "metrics.csv", index=False)

    # Optional: human-readable report
    report_text = format_metrics_report(metrics_dict)
    (results_dir / "report.txt").write_text(report_text, encoding="utf-8")
