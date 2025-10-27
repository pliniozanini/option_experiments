
from dotenv import load_dotenv, find_dotenv

load_dotenv(find_dotenv())
import pandas as pd
from pathlib import Path
import os
import argparse
from typing import Set, Tuple, List, Optional

# --- Configuration ---
DEFAULT_CACHE_DIR = Path.home() / ".opstrat_cache" / "opstrat_backtester_cache"
CACHE_DIR = Path(os.getenv("OPSTRAT_CACHE_DIR", DEFAULT_CACHE_DIR))
SYMBOL = "BOVA11" # Default symbol

# --- Functions ---
def load_options_month(cache_dir: Path, symbol: str, year: int, month: int) -> Optional[pd.DataFrame]:
    """Loads a specific options cache file, ensuring time column is UTC datetime."""
    file_path = cache_dir / f"options_{symbol}_{year}-{month:02d}.parquet"
    if file_path.exists():
        try:
            df = pd.read_parquet(file_path)
            if 'time' in df.columns:
                df['time'] = pd.to_datetime(df['time'], utc=True, errors='coerce')
                df = df.dropna(subset=['time']) # Crucial for clean date comparison
                return df
            else:
                print(f"  WARNING: 'time' column missing in {file_path.name}")
                return None
        except Exception as e:
            print(f"  ERROR loading {file_path.name}: {e}")
            return None
    else:
        # It's normal for some monthly files to not exist if there was no data
        # print(f"  Cache file not found (normal if no data for month): {file_path.name}")
        return None

def find_ticker_presence(cache_dir: Path, symbol: str, ticker_to_check: str, start_date_dt: pd.Timestamp, end_date_dt: pd.Timestamp) -> Tuple[Set[pd.Timestamp], Set[pd.Timestamp], Optional[pd.Timestamp]]:
    """
    Scans cache files in a date range to find dates where a ticker is present or absent.

    Returns:
        Tuple containing:
        - Set of dates where the ticker WAS found.
        - Set of ALL unique trading dates found in the relevant cache files within the range.
        - The expiration date (due_date) found for the ticker, if any.
    """
    dates_found: Set[pd.Timestamp] = set()
    all_trading_dates: Set[pd.Timestamp] = set()
    expiration_date: Optional[pd.Timestamp] = None

    print(f"\nScanning cache files for {symbol} from {start_date_dt.date()} to {end_date_dt.date()}...")

    # Iterate through the months in the date range
    date_range = pd.date_range(start_date_dt.normalize(), end_date_dt.normalize(), freq='MS')

    for month_start in date_range:
        year, month = month_start.year, month_start.month
        df_month = load_options_month(cache_dir, symbol, year, month)

        if df_month is not None and not df_month.empty:
            # Filter DataFrame to the exact date range requested
            df_month_filtered = df_month[
                (df_month['time'] >= start_date_dt) & (df_month['time'] <= end_date_dt)
            ].copy() # Use .copy() to avoid SettingWithCopyWarning if modifying later

            if not df_month_filtered.empty:
                # Store all unique dates found within this month's filtered data
                unique_dates_in_month = pd.to_datetime(df_month_filtered['time'].dt.date).unique()
                all_trading_dates.update(unique_dates_in_month)

                # Check for the specific ticker
                ticker_data = df_month_filtered[df_month_filtered['symbol'] == ticker_to_check]

                if not ticker_data.empty:
                    # Store dates where the ticker was found
                    dates_ticker_found_in_month = pd.to_datetime(ticker_data['time'].dt.date).unique()
                    dates_found.update(dates_ticker_found_in_month)

                    # Try to extract the expiration date (due_date) - assumes it's consistent
                    if expiration_date is None and 'due_date' in ticker_data.columns:
                        due_dates = pd.to_datetime(ticker_data['due_date'], utc=True, errors='coerce').dropna().unique()
                        if len(due_dates) > 0:
                            expiration_date = due_dates[0] # Take the first valid one found


    print(f"Scan complete. Found {len(all_trading_dates)} unique trading dates in cache for the period.")
    return dates_found, all_trading_dates, expiration_date

# --- Main Execution ---
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check presence/absence of an option ticker in cache files over a date range.")
    parser.add_argument("ticker", help="Option ticker symbol to check (e.g., BOVAN83)")
    parser.add_argument("start_date", help="Start date of the range to check (YYYY-MM-DD)")
    parser.add_argument("end_date", help="End date of the range to check (YYYY-MM-DD)")
    parser.add_argument("--symbol", default=SYMBOL, help=f"Underlying symbol (default: {SYMBOL})")
    parser.add_argument("--cache-dir", default=str(CACHE_DIR), help=f"Cache directory (default: environment variable or {CACHE_DIR})")

    args = parser.parse_args()

    ticker_to_check = args.ticker.upper()
    start_date_dt = pd.to_datetime(args.start_date, utc=True)
    end_date_dt = pd.to_datetime(args.end_date, utc=True)
    symbol_to_check = args.symbol.upper()
    cache_dir_to_use = Path(args.cache_dir)

    print(f"\n--- Ticker Presence Analysis ---")
    print(f"Ticker:          {ticker_to_check}")
    print(f"Underlying:      {symbol_to_check}")
    print(f"Date Range:      {start_date_dt.date()} to {end_date_dt.date()}")
    print(f"Cache Directory: {cache_dir_to_use}")

    dates_present, all_dates_in_cache, expiry = find_ticker_presence(
        cache_dir_to_use, symbol_to_check, ticker_to_check, start_date_dt, end_date_dt
    )

    if not all_dates_in_cache:
        print("\nNo trading dates found in cache files for the specified period.")
    else:
        # Determine the likely relevant date range for the ticker
        # (from first found date up to expiry or end_date)
        first_found = min(dates_present) if dates_present else start_date_dt
        last_expected_date = expiry if expiry and expiry <= end_date_dt else end_date_dt

        # Filter all_dates_in_cache to only include dates within the ticker's likely lifespan
        relevant_trading_dates = {d for d in all_dates_in_cache if first_found.date() <= d.date() <= last_expected_date.date()}

        dates_missing = relevant_trading_dates - dates_present

        print(f"\nAnalysis for Ticker '{ticker_to_check}':")
        if expiry:
            print(f" - Expiration Date (due_date): {expiry.date()}")
        else:
            print(" - Expiration Date (due_date): Not found in cache data.")

        print(f" - Found on {len(dates_present)} trading dates within the range.")
        if dates_present:
            print(f"   (First: {min(dates_present).date()}, Last: {max(dates_present).date()})")
        # Optional: List all present dates (can be long)
        # if dates_present:
        #     print("   Dates Present:", sorted([d.date() for d in dates_present]))


        print(f" - Missing on {len(dates_missing)} trading dates within its likely lifespan*.")
        if dates_missing:
             print(f"   Missing Dates:", sorted([d.date() for d in dates_missing]))
        print(f"*Likely lifespan considered from first appearance ({first_found.date()}) to expiration or end date ({last_expected_date.date()}).")