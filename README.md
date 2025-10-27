# Empirical Options Pricing Strategy - Backtest Framework

## Project Overview

This project implements and rigorously tests an options trading strategy that sells put options identified as "overpriced" by a custom pricing model based on the empirical distribution of historical underlying returns.

### Strategy Concept

1. Calculate theoretical value of put options using Monte Carlo simulation based on historical daily returns
2. Calculate probability of put expiring Out-of-the-Money (OTM)
3. Identify options where market price significantly exceeds model price (positive edge)
4. Rank overpriced puts based on `prob_OTM * edge`
5. Sell top N ranked puts with target Days-To-Expiration (DTE)
6. Hold positions until expiration

### Key Challenge

Avoid data mining (overfitting) through systematic parameter testing and validation on unseen data.

## Project Structure

```
option_experiments/
├── strategies/
│   ├── empirical_put_selling.py    # Main strategy implementation
│   └── benchmarks.py                # Benchmark strategies for comparison
├── scripts/
│   ├── run_backtest.py             # Single backtest runner
│   ├── sensitivity_analysis.py     # In-sample parameter testing
│   ├── oos_validation.py           # Out-of-sample validation
│   └── compare_benchmarks.py       # Benchmark comparison
├── utils/
│   ├── metrics.py                  # Performance metrics calculation
│   ├── reporting.py                # Results reporting utilities
│   └── visualization.py            # Plotting utilities
├── results/                         # Output directory for results
├── requirements.txt
├── .env                            # Environment variables (API tokens)
└── README.md
```

## Setup Instructions

### 1. Environment Setup

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure API Access

Set your Oplab API token in the `.env` file:

```
OPLAB_ACCESS_TOKEN=your_actual_token_here
```

Optional: Configure cache directory (defaults to `~/.opstrat_cache`):

```
OPSTRAT_CACHE_DIR=/path/to/cache
```

## Usage

### Phase 1: Baseline Backtest

Run a single backtest with baseline parameters:

```bash
python scripts/run_backtest.py
```

### Phase 2: In-Sample Sensitivity Analysis

Test parameter variations on in-sample data (2018-2021):

```bash
python scripts/sensitivity_analysis.py
```

This will generate results in `results/is_analysis/` including:
- Performance metrics for each parameter combination
- Summary CSV with all results
- Visualization plots

### Phase 3: Out-of-Sample Validation

Validate the selected strategy on unseen data (2022-2023):

```bash
python scripts/oos_validation.py
```

### Phase 4: Benchmark Comparison

Compare against simple benchmark strategies:

```bash
python scripts/compare_benchmarks.py
```

## Strategy Parameters

- **lookback_days**: Historical window for return distribution (63, 126, 252, 504)
- **premium_threshold**: Minimum premium over model price (0.05, 0.10, 0.15, 0.20)
- **target_dte**: Target days to expiration (20, 30, 45)
- **exit_dte**: Exit before expiration at this DTE (0, 5, 10)
- **top_n_sells**: Number of puts to sell per day (1, 3, 5, 10)
- **num_simulations**: Monte Carlo paths (10000 default)

## Data Splits

- **In-Sample (IS)**: 2018-01-01 to 2021-12-31
- **Out-of-Sample (OOS)**: 2022-01-01 to 2023-12-31

## Key Metrics

- **Sharpe Ratio**: Risk-adjusted return
- **Maximum Drawdown**: Largest peak-to-trough decline
- **Win Rate**: Percentage of profitable trades
- **Total P&L**: Cumulative profit/loss
- **Number of Trades**: Total trades executed
- **Average Edge**: Mean difference between market and model price
- **Average prob_OTM**: Mean probability of expiring OTM

## Methodology

1. **IS Testing**: Systematically test parameter variations on in-sample data
2. **Parameter Selection**: Choose configuration based on robustness, not just highest P&L
3. **OOS Validation**: Test selected configuration ONCE on out-of-sample data
4. **Benchmark Comparison**: Compare against simple strategies
5. **Critical Analysis**: Document findings, weaknesses, and conditions for success

## Important Notes

- **No peeking**: Never adjust parameters based on OOS results
- **Document everything**: Log all experiments and reasoning
- **Be critical**: Look for reasons the strategy might fail
- **Statistical rigor**: Use proper validation methodology

## License

This is an educational project for strategy development and testing.
