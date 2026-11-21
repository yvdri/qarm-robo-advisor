"""One-off download of the S&P 500 Total Return index (``^SP500TR``) from Yahoo Finance.

Role
----
The Datastream workbook has the S&P 500 sectors but not the broad index. The group chose
(2026-11-19) to take the S&P 500 Total Return from Yahoo Finance instead of re-exporting
from Datastream. This script downloads it once and writes ``data/sp500tr_yahoo.csv`` (monthly) and
``data/sp500tr_yahoo_daily.csv`` (daily closes, used by ``notebooks/02_sector_weights.ipynb``). Like
``scripts/download_rates.py``, it is run by hand, outside the app: the app and the notebooks
only read the CSV and never go online (see the README, "Règles d'architecture").

Unlike the files of ``data/raw/``, the output is lightly processed, which is why it sits in
``data/`` and not in ``data/raw/``:
- Yahoo labels each monthly bar with the FIRST day of the month while its close is the last
  close of the month: dates are moved to the calendar month end;
- the month in progress is dropped (``--end`` defaults to the last complete month);
- each monthly close is checked against the last daily close of the same month.

Output: two columns, ``date`` and ``sp500tr`` (index level, USD, dividends reinvested), from
1988-01. Monthly file: one row per month, dated at the month end. Daily file: one row per US
trading day, up to the last day of the same ``--end`` month.

Usage (from the repository root; needs ``yfinance``, see ``requirements-dev.txt``)::

    python scripts/fetch_sp500tr.py              # up to the last complete month
    python scripts/fetch_sp500tr.py --end 2026-10
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import yfinance as yf

OUT_PATH = Path(__file__).resolve().parents[1] / "data" / "sp500tr_yahoo.csv"
DAILY_OUT_PATH = OUT_PATH.with_name("sp500tr_yahoo_daily.csv")
TICKER = "^SP500TR"
START = "1988-01-01"


def download_close(interval: str) -> pd.Series:
    """Closing levels of ``TICKER`` at the given Yahoo interval ("1mo" or "1d")."""
    df = yf.download(TICKER, start=START, interval=interval, auto_adjust=False, progress=False)
    if df is None or df.empty:
        raise RuntimeError(f"Yahoo returned no data for {TICKER} ({interval})")
    close = df["Close"]
    if isinstance(close, pd.DataFrame):  # recent yfinance versions return (field, ticker) columns
        close = close[TICKER]
    return close.dropna().astype(float)


def month_end_series(monthly: pd.Series, daily: pd.Series, end: pd.Period) -> pd.Series:
    """Monthly levels dated at the month end, up to ``end``, checked against the daily closes."""
    monthly = monthly.copy()
    monthly.index = monthly.index.to_period("M")
    if monthly.index.duplicated().any():
        raise ValueError("several Yahoo bars in the same month")
    monthly = monthly.loc[:end]
    if monthly.index[-1] != end:
        raise ValueError(f"no Yahoo bar for {end}; last one is {monthly.index[-1]}")
    if (monthly <= 0).any():
        raise ValueError("non-positive index level")
    daily_last = daily.groupby(daily.index.to_period("M")).last().reindex(monthly.index)
    gap = (monthly / daily_last - 1).abs()
    if gap.isna().any() or gap.max() > 1e-6:
        raise ValueError(f"monthly close differs from the last daily close (max gap {gap.max():.2e})")
    monthly.index = monthly.index.to_timestamp(how="end").normalize()
    monthly.index.name = "date"
    return monthly.rename("sp500tr")


def daily_series(daily: pd.Series, end: pd.Period) -> pd.Series:
    """Daily closes up to the last day of ``end``, checked for duplicates and non-positive levels."""
    daily = daily.loc[: end.to_timestamp(how="end")].copy()
    if daily.index.duplicated().any() or not daily.index.is_monotonic_increasing:
        raise ValueError("duplicated or unsorted daily dates")
    if (daily <= 0).any():
        raise ValueError("non-positive index level")
    daily.index = daily.index.normalize()
    daily.index.name = "date"
    return daily.rename("sp500tr")


def save_csv(series: pd.Series, path: Path = OUT_PATH) -> Path:
    """Write the series via a temporary file, so a failure never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    series.to_csv(tmp, float_format="%.2f", date_format="%Y-%m-%d")
    tmp.replace(path)
    return path


def main() -> None:
    last_complete = pd.Period(pd.Timestamp.today(), "M") - 1
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--end", default=str(last_complete), help="last month kept, YYYY-MM (default: last complete month)")
    end = pd.Period(parser.parse_args().end, "M")
    if end > last_complete:
        raise SystemExit(f"--end {end} is not a complete month yet (last complete month: {last_complete})")

    daily = download_close("1d")
    series = month_end_series(download_close("1mo"), daily, end)
    path = save_csv(series)
    print(f"{path.relative_to(OUT_PATH.parents[1])}: {len(series)} months, "
          f"{series.index[0]:%Y-%m} -> {series.index[-1]:%Y-%m}")
    days = daily_series(daily, end)
    path = save_csv(days, DAILY_OUT_PATH)
    print(f"{path.relative_to(OUT_PATH.parents[1])}: {len(days)} days, "
          f"{days.index[0]:%Y-%m-%d} -> {days.index[-1]:%Y-%m-%d}")


if __name__ == "__main__":
    main()
