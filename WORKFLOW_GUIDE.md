# Empirical Options Strategy - Complete Workflow Guide

This guide provides step-by-step instructions for implementing and testing the empirical put selling strategy with proper scientific rigor.

## Table of Contents

1. [Initial Setup](#initial-setup)
2. [Phase 1: Baseline Testing](#phase-1-baseline-testing)
3. [Phase 2: In-Sample Sensitivity Analysis](#phase-2-in-sample-sensitivity-analysis)
4. [Phase 3: Parameter Selection](#phase-3-parameter-selection)
5. [Phase 4: Out-of-Sample Validation](#phase-4-out-of-sample-validation)
6. [Phase 5: Benchmark Comparison](#phase-5-benchmark-comparison)
7. [Phase 6: Final Report](#phase-6-final-report)

---

## Initial Setup

### 1. Install Dependencies

```bash
# Activate your virtual environment
# Windows:
venv\Scripts\activate

# Install all required packages
pip install -r requirements.txt
```

### 2. Configure API Access

Ensure your `.env` file contains your Oplab API token:

```
OPLAB_ACCESS_TOKEN=your_actual_token_here
```

### 3. Verify Installation

Test that the library is working:

```python
from opstrat_backtester.data_loader import OplabDataSource
data_source = OplabDataSource()
print("Setup successful!")
```

---

## Phase 1: Baseline Testing

**Objective**: Run initial backtest with educated guess parameters to verify the system works and get baseline performance.

### Run Baseline Backtest

```bash
python scripts/run_backtest.py
```

This will:
- Run backtest on In-Sample period (2018-2021)
- Use baseline parameters defined in the script
- Generate performance metrics and plots
- Save results to `results/single_backtest/`

### Review Baseline Results

Check the following:
- **Does the strategy execute trades?** If no trades, parameters may be too restrictive
- **What is the Sharpe ratio?** Baseline for comparison
- **How many trades?** Need sufficient sample size (aim for >20)
- **Are there obvious issues?** Errors, data problems, logic bugs

### Document Baseline

Create a note documenting:
- Baseline parameters used
- Key metrics (Sharpe, P&L, trades, win rate)
- Initial observations
- Hypotheses about what might improve performance

---

## Phase 2: In-Sample Sensitivity Analysis

**Objective**: Systematically test parameter variations to understand strategy behavior and identify robust configurations.

### Important Principles

- **Only use In-Sample data** (2018-2021)
- Test one parameter at a time initially
- Look for stability, not just highest returns
- Document all experiments

### 2.1 Single Parameter Sensitivity

Test each parameter individually while keeping others at baseline:

```bash
python scripts/sensitivity_analysis.py
```

By default, this tests:
- `lookback_days`: [63, 126, 252, 504]
- `premium_threshold`: [0.05, 0.10, 0.15, 0.20]
- `target_dte`: [20, 30, 45]
- `top_n_sells`: [1, 3, 5, 10]

### 2.2 Review Sensitivity Results

For each parameter, analyze:

1. **Performance Stability**
   - Does Sharpe ratio vary wildly or show consistent patterns?
   - Are there clear optimal regions or is performance flat?

2. **Trade Count**
   - Do some values result in too few trades?
   - Is there a trade-off between selectivity and sample size?

3. **Alignment with Hypothesis**
   - Do results make intuitive sense?
   - Example: Longer lookback → more stable pricing?

4. **Robustness**
   - Small parameter changes → small performance changes = good
   - Large sensitivity → potential overfitting risk

### 2.3 Document Findings

Create a summary document:

```
Parameter: lookback_days
Values tested: [63, 126, 252, 504]

Findings:
- 63 days: Sharpe 0.45, very volatile, 45 trades
- 126 days: Sharpe 0.62, more stable, 38 trades
- 252 days: Sharpe 0.58, stable, 35 trades
- 504 days: Sharpe 0.52, very stable, 28 trades

Conclusion: 126-252 days show best risk-adjusted returns
Recommendation: Use 252 for balance of stability and recency
```

### 2.4 Optional: 2D Grid Search

If you want to test parameter interactions:

Edit `scripts/sensitivity_analysis.py` and set `analysis_type = "grid"`:

```python
PARAMETER_GRID = {
    'lookback_days': [126, 252, 504],
    'premium_threshold': [0.05, 0.10, 0.15]
}
```

This generates heatmaps showing how parameter combinations interact.

---

## Phase 3: Parameter Selection

**Objective**: Choose final configuration based on IS analysis, NOT just highest returns.

### Selection Criteria

Choose parameters that:

1. **Show consistent performance** across similar values
2. **Generate sufficient trades** (>20 in IS period)
3. **Have reasonable Sharpe ratio** (>0.5 ideally)
4. **Align with strategy logic** (make intuitive sense)
5. **Are not extreme outliers** (avoid edge cases)

### Example Selection Process

```
Based on IS sensitivity analysis:

lookback_days: 252
- Reason: Balanced between recency and stability
- Sharpe stable across 126-252 range
- 1 year of data is standard practice

premium_threshold: 0.10
- Reason: 10% premium provides meaningful edge
- Too low (5%) → many false positives
- Too high (20%) → too few trades

target_dte: 30
- Reason: ~1 month provides good theta decay
- 20 days too short, 45 days less liquid

top_n_sells: 3
- Reason: Diversification without over-trading
- 1 is too concentrated, 10 is too many

exit_dte: 0
- Reason: Hold to expiration for full premium capture
- Early exit showed no improvement in IS testing
```

### Document Your Selection

**CRITICAL**: Write down WHY you selected each parameter before proceeding to OOS testing.

This documentation proves you didn't cherry-pick based on OOS results.

---

## Phase 4: Out-of-Sample Validation

**Objective**: Test selected configuration on unseen data (2022-2023) to validate robustness.

### Critical Rules

⚠️ **DO NOT**:
- Run OOS multiple times with different parameters
- Adjust parameters based on OOS results
- Cherry-pick favorable OOS periods

✓ **DO**:
- Run OOS exactly ONCE with final IS-selected configuration
- Document results honestly, even if poor
- Compare IS vs OOS performance critically

### 4.1 Update Configuration

Edit `scripts/oos_validation.py` with your selected parameters:

```python
FINAL_CONFIG = {
    'spot_symbol': 'BOVA11',
    'premium_threshold': 0.10,    # Your selected value
    'target_dte': 30,              # Your selected value
    'exit_dte': 0,                 # Your selected value
    'lookback_days': 252,          # Your selected value
    'num_simulations': 10000,
    'top_n_sells': 3,              # Your selected value
    'risk_free_rate': 0.10
}
```

### 4.2 Run OOS Validation

```bash
python scripts/oos_validation.py
```

The script will:
- Prompt for confirmation (this is your one chance!)
- Run backtest on OOS period (2022-2023)
- Run IS period for comparison
- Generate IS vs OOS comparison report
- Provide critical assessment

### 4.3 Interpret Results

#### Scenario A: Strong OOS Performance
- Sharpe ratio similar to IS (within ±0.3)
- Positive risk-adjusted returns
- Reasonable trade count

**Conclusion**: Strategy shows robustness ✓

#### Scenario B: Moderate Degradation
- Sharpe drops by 0.3-0.5
- Still positive but weaker
- Similar trade patterns

**Conclusion**: Some overfitting, but strategy may still have merit ⚠️

#### Scenario C: Poor OOS Performance
- Sharpe drops >0.5 or goes negative
- Large drawdown increase
- Strategy logic breaks down

**Conclusion**: Likely overfitting, strategy not robust ❌

### 4.4 Document Assessment

Write honest assessment:

```
OOS Validation Results:

IS Performance:
- Sharpe: 0.58
- Max DD: 15%
- Trades: 35

OOS Performance:
- Sharpe: 0.42
- Max DD: 22%
- Trades: 28

Assessment:
- Sharpe degradation of 0.16 (moderate)
- Drawdown increased by 7% (concerning)
- Trade count consistent
- Strategy shows some robustness but performance is weaker
- Market conditions in 2022-2023 may have been less favorable
- Conclusion: Marginal evidence of edge, requires further investigation
```

---

## Phase 5: Benchmark Comparison

**Objective**: Verify that empirical pricing provides genuine edge over simple alternatives.

### 5.1 Run Benchmark Comparison

```bash
python scripts/compare_benchmarks.py
```

This compares your strategy against:
1. **Random Put Selling**: Random selection baseline
2. **High IV Put Selling**: Sell highest implied volatility
3. **ATM Put Selling**: Sell at-the-money puts

### 5.2 Analyze Results

Key questions:

1. **Does empirical strategy outperform on Sharpe ratio?**
   - If yes by >0.2: Strong evidence of edge
   - If yes by <0.2: Marginal improvement
   - If no: Complexity not justified

2. **Is the outperformance consistent?**
   - Check across multiple metrics (P&L, drawdown, win rate)
   - One-dimensional outperformance may be luck

3. **Is the complexity worth it?**
   - Empirical pricing requires significant computation
   - If simple high-IV strategy performs similarly, use that instead

### 5.3 Document Findings

```
Benchmark Comparison (OOS Period):

Strategy                  Sharpe    P&L      Max DD    Trades
Empirical Pricing         0.42      1250     22%       28
Random Put Selling        0.15      450      35%       30
High IV Put Selling       0.38      1100     25%       29
ATM Put Selling          0.25      700      30%       27

Analysis:
- Empirical strategy outperforms all benchmarks on Sharpe
- Margin over High IV is small (0.04)
- Significantly better than random (0.27 difference)
- Conclusion: Strategy shows genuine but modest edge
```

---

## Phase 6: Final Report

**Objective**: Document complete analysis with honest conclusions.

### Report Structure

#### 1. Executive Summary
- Strategy concept
- Key findings
- Recommendation (deploy / don't deploy / investigate further)

#### 2. Methodology
- Data splits (IS/OOS)
- Parameter testing approach
- Validation framework

#### 3. Strategy Description
- Empirical pricing model
- Signal generation logic
- Risk management rules

#### 4. In-Sample Analysis
- Parameter sensitivity findings
- Selected configuration and rationale
- IS performance metrics

#### 5. Out-of-Sample Validation
- OOS performance metrics
- IS vs OOS comparison
- Assessment of robustness

#### 6. Benchmark Comparison
- Comparison against simple strategies
- Analysis of edge
- Complexity vs. benefit trade-off

#### 7. Critical Assessment
- Strengths of the strategy
- Weaknesses and limitations
- Market conditions that favor/hurt performance
- Potential improvements

#### 8. Conclusion
- Honest assessment of viability
- Recommendation with caveats
- Suggested next steps

### Example Conclusion

```
CONCLUSION

The empirical put selling strategy demonstrates modest positive edge
in both in-sample and out-of-sample testing, outperforming simple
benchmark strategies on a risk-adjusted basis.

However, several concerns limit confidence:

1. OOS Sharpe ratio degraded by 28% vs IS period
2. Maximum drawdown increased significantly in OOS
3. Edge over high-IV benchmark is marginal (0.04 Sharpe)
4. Strategy requires significant computational resources

RECOMMENDATION: Do not deploy in current form.

The strategy shows promise but requires:
- Testing on additional OOS periods (2024+)
- Investigation of market regime dependency
- Simplification to reduce computational cost
- Enhanced risk management (stop-loss, position sizing)

The empirical pricing approach has theoretical merit, but practical
implementation faces challenges. Further research warranted before
considering live deployment.
```

---

## Tips for Success

### Statistical Rigor
- Never adjust parameters based on OOS results
- Document all experiments, including failures
- Be skeptical of high IS performance
- Look for stability over peak returns

### Practical Considerations
- Computational cost of Monte Carlo pricing
- Transaction costs not modeled in backtest
- Slippage in actual execution
- Market impact for larger position sizes

### Red Flags
- Strategy works only with specific parameters
- Large IS/OOS performance gap
- Very few trades (statistical significance)
- Performance concentrated in specific periods

### Next Steps After This Analysis
1. Test on additional OOS periods (walk-forward)
2. Implement transaction costs
3. Test on different underlyings
4. Consider ensemble approaches
5. Investigate market regime filters

---

## File Organization

After completing all phases, your results directory should look like:

```
results/
├── single_backtest/           # Baseline results
├── is_analysis/               # Sensitivity analysis
│   ├── lookback_days/
│   ├── premium_threshold/
│   ├── target_dte/
│   └── top_n_sells/
├── oos_validation/            # OOS validation
│   ├── is/                    # IS comparison run
│   ├── oos/                   # OOS results
│   └── is_vs_oos_comparison_*.txt
└── benchmark_comparison/      # Benchmark results
    ├── empirical_pricing/
    ├── random_put_selling/
    ├── high_iv_put_selling/
    └── atm_put_selling/
```

---

## Troubleshooting

### No trades generated
- Check if options data is available for the period
- Relax `premium_threshold` or `dte_tolerance`
- Verify `target_dte` matches available options

### Very slow execution
- Reduce `num_simulations` (try 5000)
- Reduce date range for testing
- Test on shorter IS period first

### API errors
- Verify `OPLAB_ACCESS_TOKEN` is set correctly
- Check API rate limits
- Ensure sufficient API credits

### Memory issues
- Process data in smaller date chunks
- Reduce `num_simulations`
- Close other applications

---

## Questions to Answer

Throughout this process, continuously ask:

1. **Does the strategy make economic sense?**
2. **Are results statistically significant?**
3. **Is performance robust to parameter changes?**
4. **Does it outperform simple alternatives?**
5. **Would this work in live trading?**
6. **What could go wrong?**
7. **Am I fooling myself with data mining?**

---

## Final Checklist

Before concluding the analysis:

- [ ] Baseline backtest completed and documented
- [ ] IS sensitivity analysis for all key parameters
- [ ] Parameter selection rationale documented
- [ ] OOS validation run exactly once
- [ ] IS vs OOS comparison analyzed
- [ ] Benchmark comparison completed
- [ ] Critical assessment written
- [ ] Final report drafted
- [ ] All results saved and organized
- [ ] Honest conclusion reached

---

**Remember**: The goal is not to find a profitable strategy at all costs, but to rigorously test whether this specific approach has genuine edge. Negative results are valuable scientific findings.

Good luck with your analysis! 📊
