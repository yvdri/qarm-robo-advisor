"""Downloads the short rates that Datastream does not have: SARON (SNB) and EURIBOR (ECB), into data/raw/.

The files are written as they are; scripts/build_clean_data.py cleans them. The only code of the project that goes online.
Run once from the repository root: python scripts/download_rates.py
"""

from __future__ import annotations

import urllib.request
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"

SNB_URL = "https://data.snb.ch/api/cube/{cube}/data/csv/en"
ECB_URL = "https://data-api.ecb.europa.eu/service/data/FM/M.U2.EUR.RT.MM.EURIBOR{tenor}D_.HSTA?format=csvdata"

# file name -> (url, text the response must start with once the optional BOM is removed)
DOWNLOADS: dict[str, tuple[str, str]] = {
    "snb_money_market_monthly.csv": (SNB_URL.format(cube="zimoma"), '"CubeId";"zimoma"'),
    "snb_saron_daily.csv": (SNB_URL.format(cube="snbgwdzid"), '"CubeId";"snbgwdzid"'),
    "ecb_euribor_1m_monthly.csv": (ECB_URL.format(tenor="1M"), "KEY,FREQ"),
    "ecb_euribor_3m_monthly.csv": (ECB_URL.format(tenor="3M"), "KEY,FREQ"),
    "ecb_euribor_6m_monthly.csv": (ECB_URL.format(tenor="6M"), "KEY,FREQ"),
    "ecb_euribor_12m_monthly.csv": (ECB_URL.format(tenor="1Y"), "KEY,FREQ"),
}


def fetch(url: str, expected_start: str) -> bytes:
    """Return the raw body of ``url``; raise if it does not look like the expected CSV."""
    with urllib.request.urlopen(url, timeout=60) as response:
        body = response.read()
    if not body.lstrip(b"\xef\xbb\xbf").startswith(expected_start.encode()):
        raise ValueError(f"Unexpected response from {url}: {body[:80]!r}")
    return body


def save_raw(body: bytes, name: str) -> Path:
    """Write ``body`` to ``data/raw/<name>`` (via a temporary file, so a failure never leaves half a file)."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = RAW_DIR / name
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(body)
    tmp.replace(path)
    return path


def main() -> None:
    """Download every file listed in ``DOWNLOADS`` into ``data/raw/``."""
    for name, (url, expected_start) in DOWNLOADS.items():
        path = save_raw(fetch(url, expected_start), name)
        print(f"{path.relative_to(RAW_DIR.parents[1])}  ({path.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
