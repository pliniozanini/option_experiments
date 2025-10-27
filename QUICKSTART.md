# Quick Start Guide

Get started with the empirical options pricing strategy in 5 minutes.

## Prerequisites

- Python 3.8+
- Oplab API token with historical data access
- Windows/Linux/macOS

## Setup (5 minutes)

### 1. Install Dependencies

```bash
# Create and activate virtual environment
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/macOS
source venv/bin/activate

# Install packages
pip install -r requirements.txt
```

### 2. Configure API Token

Your `.env` file should already exist. Verify it contains:

```
OPLAB_ACCESS_TOKEN=your_actual_token_here
```

### 3. Test Installation

```python
python -c "from opstrat_backtester.data_loader import OplabDataSource; print('✓ Setup successful!')"
```

## Running Your First Backtest (2 minutes)

### Baseline Test

```bash
python scripts/run_backtest.py
```

This runs a backtest with baseline parameters on the In-Sample period (2018-2021).

**Expected output:**
- Console output with progress
- Performance metrics report
- P&L chart, drawdown chart, trade distribution
- Results saved to `results/single_backtest/`

**What to look for:**
- ✓ Trades are being generated
- ✓ Strategy completes without errors
- ✓ Metrics are calculated
- ⚠️ Don't worry about performance yet - this is just a baseline

## Next Steps

### Option A: Follow Complete Workflow (Recommended)

Read `WORKFLOW_GUIDE.md` for the full scientific methodology:

1. **Phase 1**: Baseline testing ✓ (you just did this!)
2. **Phase 2**: In-Sample sensitivity analysis
3. **Phase 3**: Parameter selection
4. **Phase 4**: Out-of-Sample validation
5. **Phase 5**: Benchmark comparison
6. **Phase 6**: Final report

### Option B: Quick Exploration

Modify parameters in `scripts/run_backtest.py`:

```python
BASELINE_CONFIG = {
    'premium_threshold': 0.15,    # Try 0.05, 0.10, 0.15, 0.20
    'target_dte': 45,              # Try 20, 30, 45
    'lookback_days': 126,          # Try 63, 126, 252, 504
    'top_n_sells': 5,              # Try 1, 3, 5, 10
}
```

Then run again:
```bash
python scripts/run_backtest.py
```

## Understanding the Strategy

### What It Does

1. **Prices puts** using Monte Carlo simulation with historical returns
2. **Calculates** probability of expiring Out-of-the-Money
3. **Identifies** puts where market price > model price (overpriced)
4. **Ranks** by `prob_OTM × edge`
5. **Sells** top N ranked puts
6. **Holds** to expiration

### Key Parameters

| Parameter | Description | Typical Range |
|-----------|-------------|---------------|
| `premium_threshold` | Min premium over model price | 0.05 - 0.20 |
| `target_dte` | Target days to expiration | 20 - 45 |
| `lookback_days` | Historical data window | 63 - 504 |
| `top_n_sells` | Number of puts to sell | 1 - 10 |
| `exit_dte` | Exit before expiration | 0 - 10 |

## Common Issues

### No trades generated

**Cause**: Parameters too restrictive or no data

**Fix**:
- Lower `premium_threshold` (try 0.05)
- Increase `dte_tolerance` in strategy
- Check date range has options data

### Very slow execution

**Cause**: Monte Carlo simulations are computationally expensive

**Fix**:
- Reduce `num_simulations` from 10000 to 5000
- Test on shorter date range first
- Use faster machine or reduce date range

### API errors

**Cause**: Token issues or rate limits

**Fix**:
- Verify `OPLAB_ACCESS_TOKEN` in `.env`
- Check API credits/limits
- Wait and retry if rate limited

### Import errors

**Cause**: Dependencies not installed

**Fix**:
```bash
pip install -r requirements.txt --upgrade
```

## File Structure

```
option_experiments/
├── strategies/              # Strategy implementations
│   ├── empirical_put_selling.py    # Main strategy
│   └── benchmarks.py               # Benchmark strategies
├── scripts/                 # Executable scripts
│   ├── run_backtest.py            # Single backtest
│   ├── sensitivity_analysis.py    # Parameter testing
│   ├── oos_validation.py          # OOS validation
│   └── compare_benchmarks.py      # Benchmark comparison
├── utils/                   # Utility modules
│   ├── metrics.py                 # Performance metrics
│   ├── visualization.py           # Plotting functions
│   └── reporting.py               # Results reporting
├── results/                 # Output directory (created automatically)
├── requirements.txt         # Dependencies
├── README.md               # Project overview
├── WORKFLOW_GUIDE.md       # Complete methodology guide
└── QUICKSTART.md           # This file
```

## Example Session

```bash
# 1. Activate environment
venv\Scripts\activate

# 2. Run baseline backtest
python scripts/run_backtest.py

# 3. Review results
# - Check console output
# - View generated plots
# - Examine results/single_backtest/

# 4. Modify parameters and test again
# - Edit BASELINE_CONFIG in run_backtest.py
# - Run again

# 5. When ready, start systematic analysis
python scripts/sensitivity_analysis.py
```

## Tips

### For Quick Testing
- Use shorter date ranges (e.g., 2020-2021)
- Reduce `num_simulations` to 5000
- Test one parameter at a time

### For Rigorous Analysis
- Follow `WORKFLOW_GUIDE.md` exactly
- Use full date ranges (2018-2023)
- Keep `num_simulations` at 10000
- Document everything

### For Understanding Results
- Focus on Sharpe ratio (risk-adjusted returns)
- Check number of trades (need >20 for significance)
- Look at drawdown (risk measure)
- Compare against benchmarks

## Getting Help

### Documentation
- `README.md` - Project overview
- `WORKFLOW_GUIDE.md` - Complete methodology
- `QUICKSTART.md` - This file

### Code Documentation
- All functions have docstrings
- Strategy classes are well-commented
- Check inline comments for logic

### Common Questions

**Q: What's a good Sharpe ratio?**
A: >0.5 is decent, >1.0 is good, >1.5 is excellent (but be skeptical!)

**Q: How many trades do I need?**
A: Aim for >20 in IS period, >10 in OOS for statistical significance

**Q: Can I test on different underlyings?**
A: Yes! Change `SPOT_SYMBOL` to any available symbol (e.g., 'PETR4')

**Q: Should I use the best IS parameters?**
A: No! Choose stable, robust parameters, not just highest returns

**Q: What if OOS results are poor?**
A: That's valuable information! It means the strategy isn't robust. Document honestly.

## Next Steps

1. ✓ Complete baseline backtest
2. → Read `WORKFLOW_GUIDE.md` sections 1-2
3. → Run sensitivity analysis
4. → Select parameters based on robustness
5. → Validate on OOS data
6. → Compare against benchmarks
7. → Write honest assessment

## Remember

> "The goal is not to find a profitable strategy at all costs, but to rigorously test whether this specific approach has genuine edge."

Good luck! 🚀
