"""One-off download of the ETF prices and FX rates used by the app.

Role
----
Fetch monthly prices with yfinance and store them as CSV in ``data/``. This is the ONLY
place where yfinance is called: the app reads the CSV files and never goes online, so a
network failure cannot break the presentation (see the README, "Règles d'architecture").

Usage (from the repository root)::

    python scripts/download_data.py

Open decisions (docs/PROJECT_BRIEF.md): n.3 equity granularity and n.6 final ETF list (with
the SIX and Xetra histories to check on yfinance) define the tickers to download; n.7 the
short rate per currency (CHF: SARON from the SNB data portal) is not on yfinance.
Whether to store adjusted prices (distributions reinvested) is to confirm with n.6.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def download_prices(tickers: Sequence[str], start: str, end: str | None = None) -> pd.DataFrame:
    """Monthly prices (dates as index, one column per ticker) from yfinance."""
    raise NotImplementedError


def download_fx(pairs: Sequence[str], start: str, end: str | None = None) -> pd.DataFrame:
    """Monthly FX rates from yfinance (e.g. USD/CHF). Check the direction of each pair:
    the conversion in ``src/data.py`` needs the price of 1 USD expressed in the client currency.
    """
    raise NotImplementedError


def save_csv(df: pd.DataFrame, name: str) -> Path:
    """Write ``df`` to ``data/<name>.csv`` and return the path."""
    raise NotImplementedError


def main() -> None:
    """Download the whole universe and write the CSV files into ``data/``."""
    raise NotImplementedError


if __name__ == "__main__":
    main()
