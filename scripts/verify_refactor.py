import argparse
import json
from pathlib import Path

import pandas as pd


def load_refactored_metrics(refactored_dir: Path) -> pd.DataFrame:
    metrics_csv = refactored_dir / "metrics.csv"
    if not metrics_csv.exists():
        raise FileNotFoundError(
            f"Refactored metrics not found: {metrics_csv}"
        )
    df = pd.read_csv(metrics_csv)
    if set(df.columns) != {"metric", "value"}:
        raise ValueError(
            "metrics.csv must have columns: metric,value"
        )
    return df.sort_values("metric").reset_index(drop=True)


def load_original_metrics(original_json: Path) -> pd.DataFrame:
    if not original_json.exists():
        raise FileNotFoundError(
            f"Original metrics JSON not found: {original_json}"
        )
    with open(original_json, "r", encoding="utf-8") as f:
        metrics_dict = json.load(f)
    df = pd.DataFrame([
        {"metric": k, "value": metrics_dict[k]}
        for k in sorted(metrics_dict.keys())
    ])
    return df.reset_index(drop=True)


def find_latest_original_metrics(default_dir: Path) -> Path | None:
    if not default_dir.exists():
        return None
    candidates = sorted(default_dir.glob("*_metrics_*.json"))
    return candidates[-1] if candidates else None


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify refactor equivalence")
    parser.add_argument(
        "--original-json",
        type=str,
        default=None,
        help=(
            "Path to original metrics JSON (from run_backtest_pricer.py "
            "save_results). If omitted, tries "
            "results/single_backtest/*_metrics_*.json"
        ),
    )
    parser.add_argument(
        "--refactored-dir",
        type=str,
        default="results/empirical_put_selling",
        help="Directory containing refactored metrics.csv",
    )
    args = parser.parse_args()

    ref_dir = Path(args.refactored_dir)
    ref_df = load_refactored_metrics(ref_dir)

    if args.original_json is None:
        default_dir = Path("results/single_backtest")
        latest = find_latest_original_metrics(default_dir)
        if latest is None:
            raise FileNotFoundError(
                "Could not find original metrics. Provide --original-json "
                "explicitly."
            )
        orig_path = latest
    else:
        orig_path = Path(args.original_json)

    orig_df = load_original_metrics(orig_path)

    # Align value types for strict comparison
    # Convert both to strings for exact textual equality or use numeric where
    # possible
    # Here we use pandas exact comparison on both columns.
    ref_df_cast = ref_df.copy().set_index('metric')
    orig_df_cast = orig_df.copy().set_index('metric')

    # Try to coerce numeric values
    ref_df_cast["value"] = pd.to_numeric(
        ref_df_cast["value"], errors="ignore"
    )
    orig_df_cast["value"] = pd.to_numeric(
        orig_df_cast["value"], errors="ignore"
    )
    diff = ref_df_cast - orig_df_cast
    assert diff.abs().max().max() < 1e-3

    pd.testing.assert_frame_equal(
        ref_df_cast, orig_df_cast,
    )
    print("SUCCESS: Refactoring was successful. The results are identical.")


if __name__ == "__main__":
    main()
