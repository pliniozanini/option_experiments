"""
Configuration Template

Centralized configuration for strategy parameters.
Copy this file and modify for different experiments.
"""

# =============================================================================
# DATA CONFIGURATION
# =============================================================================

# Underlying asset
SPOT_SYMBOL = "BOVA11"

# Date ranges
IS_START_DATE = "2018-01-01"  # In-Sample start
IS_END_DATE = "2021-12-31"    # In-Sample end
OOS_START_DATE = "2022-01-01"  # Out-of-Sample start
OOS_END_DATE = "2023-12-31"    # Out-of-Sample end

# Risk-free rate (annual)
RISK_FREE_RATE = 0.10  # 10% p.a.

# =============================================================================
# STRATEGY PARAMETERS - BASELINE CONFIGURATION
# =============================================================================

BASELINE_STRATEGY_CONFIG = {
    # Core parameters
    'spot_symbol': SPOT_SYMBOL,
    'premium_threshold': 0.10,      # Min premium over model price (10%)
    'target_dte': 30,                # Target days to expiration
    'exit_dte': 0,                   # Exit at this DTE (0 = hold to expiration)
    'lookback_days': 252,            # Historical window (252 = 1 year)
    'num_simulations': 10000,        # Monte Carlo paths
    'top_n_sells': 3,                # Number of puts to sell
    'risk_free_rate': RISK_FREE_RATE,
    
    # Advanced parameters (usually keep default)
    'dte_tolerance': 5,              # DTE matching tolerance
}

# =============================================================================
# SENSITIVITY ANALYSIS GRIDS
# =============================================================================

# Single parameter sensitivity
LOOKBACK_DAYS_GRID = [63, 126, 252, 504]
PREMIUM_THRESHOLD_GRID = [0.05, 0.10, 0.15, 0.20]
TARGET_DTE_GRID = [20, 30, 45]
EXIT_DTE_GRID = [0, 5, 10]
TOP_N_SELLS_GRID = [1, 3, 5, 10]

# 2D grid search (for heatmaps)
GRID_SEARCH_2D = {
    'lookback_days': [126, 252, 504],
    'premium_threshold': [0.05, 0.10, 0.15]
}

# Full parameter sweep (WARNING: Very time-consuming!)
FULL_PARAMETER_GRID = {
    'lookback_days': LOOKBACK_DAYS_GRID,
    'premium_threshold': PREMIUM_THRESHOLD_GRID,
    'target_dte': TARGET_DTE_GRID,
    'top_n_sells': TOP_N_SELLS_GRID
}

# =============================================================================
# BENCHMARK CONFIGURATIONS
# =============================================================================

RANDOM_PUT_CONFIG = {
    'spot_symbol': SPOT_SYMBOL,
    'target_dte': 30,
    'exit_dte': 0,
    'num_puts': 3,
    'dte_tolerance': 5,
    'random_seed': 42
}

HIGH_IV_PUT_CONFIG = {
    'spot_symbol': SPOT_SYMBOL,
    'target_dte': 30,
    'exit_dte': 0,
    'num_puts': 3,
    'dte_tolerance': 5
}

ATM_PUT_CONFIG = {
    'spot_symbol': SPOT_SYMBOL,
    'target_dte': 30,
    'exit_dte': 0,
    'num_puts': 3,
    'dte_tolerance': 5,
    'moneyness_tolerance': 0.05
}

# =============================================================================
# OUTPUT CONFIGURATION
# =============================================================================

# Output directories
OUTPUT_DIR_SINGLE = "results/single_backtest"
OUTPUT_DIR_IS_ANALYSIS = "results/is_analysis"
OUTPUT_DIR_OOS_VALIDATION = "results/oos_validation"
OUTPUT_DIR_BENCHMARKS = "results/benchmark_comparison"

# Plot settings
SHOW_PLOTS = True
SAVE_PLOTS = True
PLOT_DPI = 300

# Report settings
SAVE_RESULTS = True
GENERATE_REPORTS = True

# =============================================================================
# PERFORMANCE TUNING
# =============================================================================

# Reduce for faster testing, increase for production
NUM_SIMULATIONS_FAST = 5000
NUM_SIMULATIONS_PRODUCTION = 10000

# Date range for quick testing
QUICK_TEST_START = "2020-01-01"
QUICK_TEST_END = "2021-12-31"

# =============================================================================
# METRICS CONFIGURATION
# =============================================================================

# Metrics to track in comparison tables
COMPARISON_METRICS = [
    'sharpe_ratio',
    'final_pnl',
    'max_drawdown',
    'max_drawdown_pct',
    'win_rate',
    'total_trades',
    'avg_pnl',
    'profit_factor'
]

# Custom indicators to plot
CUSTOM_INDICATORS = [
    'avg_edge',
    'avg_prob_otm',
    'num_candidates',
    'num_signals'
]

# =============================================================================
# VALIDATION THRESHOLDS
# =============================================================================

# OOS validation warning thresholds
SHARPE_DROP_WARNING = 0.5        # Warn if Sharpe drops by this much
DRAWDOWN_INCREASE_WARNING = 0.10  # Warn if DD increases by this much (10%)
MIN_TRADES_WARNING = 10           # Warn if fewer trades than this

# Statistical significance
MIN_TRADES_IS = 20                # Minimum trades in IS for significance
MIN_TRADES_OOS = 10               # Minimum trades in OOS for significance

# =============================================================================
# EXAMPLE CONFIGURATIONS FOR DIFFERENT SCENARIOS
# =============================================================================

# Conservative configuration (higher selectivity)
CONSERVATIVE_CONFIG = {
    'spot_symbol': SPOT_SYMBOL,
    'premium_threshold': 0.20,      # Higher threshold
    'target_dte': 45,                # Longer DTE
    'exit_dte': 5,                   # Exit early
    'lookback_days': 504,            # Longer history
    'num_simulations': 10000,
    'top_n_sells': 1,                # Fewer positions
    'risk_free_rate': RISK_FREE_RATE,
}

# Aggressive configuration (more trades)
AGGRESSIVE_CONFIG = {
    'spot_symbol': SPOT_SYMBOL,
    'premium_threshold': 0.05,      # Lower threshold
    'target_dte': 20,                # Shorter DTE
    'exit_dte': 0,                   # Hold to expiration
    'lookback_days': 126,            # Shorter history
    'num_simulations': 10000,
    'top_n_sells': 10,               # More positions
    'risk_free_rate': RISK_FREE_RATE,
}

# Balanced configuration (middle ground)
BALANCED_CONFIG = {
    'spot_symbol': SPOT_SYMBOL,
    'premium_threshold': 0.10,
    'target_dte': 30,
    'exit_dte': 0,
    'lookback_days': 252,
    'num_simulations': 10000,
    'top_n_sells': 3,
    'risk_free_rate': RISK_FREE_RATE,
}

# =============================================================================
# USAGE EXAMPLES
# =============================================================================

"""
# Example 1: Use baseline configuration
from config_template import BASELINE_STRATEGY_CONFIG
strategy = EmpiricalPricingStrategy(**BASELINE_STRATEGY_CONFIG)

# Example 2: Override specific parameters
config = BASELINE_STRATEGY_CONFIG.copy()
config['premium_threshold'] = 0.15
config['top_n_sells'] = 5
strategy = EmpiricalPricingStrategy(**config)

# Example 3: Use pre-defined scenario
from config_template import CONSERVATIVE_CONFIG
strategy = EmpiricalPricingStrategy(**CONSERVATIVE_CONFIG)

# Example 4: Quick testing
config = BASELINE_STRATEGY_CONFIG.copy()
config['num_simulations'] = NUM_SIMULATIONS_FAST
# Use QUICK_TEST_START and QUICK_TEST_END for date range
"""

# =============================================================================
# NOTES
# =============================================================================

"""
PARAMETER SELECTION GUIDELINES:

premium_threshold:
- Lower (0.05): More trades, lower edge per trade
- Higher (0.20): Fewer trades, higher edge per trade
- Recommended: 0.10 - 0.15

target_dte:
- Shorter (20): Faster theta decay, less time for adverse moves
- Longer (45): More premium, more time risk
- Recommended: 30

lookback_days:
- Shorter (63): More responsive to recent conditions
- Longer (504): More stable, less reactive
- Recommended: 252 (1 year)

top_n_sells:
- Fewer (1): Concentrated, higher variance
- More (10): Diversified, lower variance
- Recommended: 3-5

exit_dte:
- 0: Hold to expiration, capture full premium
- 5-10: Exit early, reduce tail risk
- Recommended: 0 (test both)

num_simulations:
- 5000: Faster, less precise
- 10000: Slower, more precise
- 20000: Very slow, marginal improvement
- Recommended: 10000
"""
