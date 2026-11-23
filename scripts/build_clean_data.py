"""Builds the project's clean data files from the raw files.

Run from the repository root:  python scripts/build_clean_data.py

Inputs (never modified):
- data/raw/datastream.xlsx               : total return indices, gold, GSCI, FX, US T-bill
- data/raw/sp500tr_datastream.xlsx       : S&P 500 Total Return (Datastream), daily
- data/raw/sp500_sector_weights_macromicro.xlsx : weights of the 11 S&P 500 sectors (MacroMicro), month end, in %
- data/raw/snb_money_market_monthly.csv  : SARON (SNB), end-of-month value, % p.a.
- data/raw/ecb_euribor_3m_monthly.csv    : 3-month EURIBOR (ECB), monthly average of daily fixings, % p.a.

Outputs (in data/clean/):
- monthly_prices.csv   : month-end level of each series, original currency (rates in % p.a.)
- monthly_returns.csv  : monthly returns R_t = P_t / P_{t-1} - 1, from 2001-11 to 2026-10,
                         original currency, plus the cash returns in USD (T-bill), CHF (SARON)
                         and EUR (EURIBOR 3M) and the USD FX returns
- series.csv           : one row per series: name, ticker, index, asset class, currency
- sp500_sector_weights.csv : weight of each S&P 500 sector at month end (fractions, each row sums to 1),
                         same column names as the sectors in monthly_returns.csv, from 2000-01 to 2026-10

Cleaning (each step fixes an issue found when exploring the raw data):
- "NA" (text) -> missing value; #ERROR column and duplicate EPRA column ignored;
- first gold value stored as a date by Excel -> turned back into a number;
- levels <= 0 -> missing value (High Yield, 1990);
- last level of each month; month in progress (2026-11) excluded.

Cash return of month t = annual rate at the end of month t-1 / 1200 (for EURIBOR: average of month t-1).
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "datastream.xlsx"
SP = ROOT / "data" / "raw" / "sp500tr_datastream.xlsx"
WEIGHTS = ROOT / "data" / "raw" / "sp500_sector_weights_macromicro.xlsx"
SNB = ROOT / "data" / "raw" / "snb_money_market_monthly.csv"
ECB = ROOT / "data" / "raw" / "ecb_euribor_3m_monthly.csv"
OUT = ROOT / "data" / "clean"

START, END = "2001-11", "2026-10"   # common period chosen in the EDA

SERIES = [   # start of the Datastream description, name, ticker, index, asset class, currency
    ("S&P500 ES ENERGY", "US Energy Sector", "SP5EENE", "S&P 500 Energy", "US Sectors", "USD"),
    ("S&P500 ES MATERIALS", "US Materials Sector", "SP5EMAT", "S&P 500 Materials", "US Sectors", "USD"),
    ("S&P500 ES INDUSTRIALS", "US Industrials Sector", "SP5EIND", "S&P 500 Industrials", "US Sectors", "USD"),
    ("S&P500 ES CONSUMER DISCRETIONARY", "US Consumer Discretionary Sector", "SP5ECOD", "S&P 500 Consumer Discretionary", "US Sectors", "USD"),
    ("S&P500 ES CONSUMER STAPLES", "US Consumer Staples Sector", "SP5ECST", "S&P 500 Consumer Staples", "US Sectors", "USD"),
    ("S&P500 ES HEALTH CARE", "US Health Care Sector", "SP5EHCR", "S&P 500 Health Care", "US Sectors", "USD"),
    ("S&P500 ES FINANCIALS", "US Financials Sector", "SP5EFIN", "S&P 500 Financials", "US Sectors", "USD"),
    ("S&P500 ES INFO TECHNOLOGY", "US Information Technology Sector", "SP5EINT", "S&P 500 Information Technology", "US Sectors", "USD"),
    ("S&P500 ES COMM. SVS", "US Communication Services Sector", "SP5ETEL", "S&P 500 Communication Services", "US Sectors", "USD"),
    ("S&P500 ES UTILITIES", "US Utilities Sector", "SP5EUTL", "S&P 500 Utilities", "US Sectors", "USD"),
    ("S&P500 ES REAL ESTATE", "US Real Estate Sector", "SP5ER11", "S&P 500 Real Estate", "US Sectors", "USD"),
    ("RUSSELL 2000", "US Small Cap Equity", "FRUSS2L", "Russell 2000", "Equity", "USD"),
    ("MSCI EUROPE", "Europe Equity", "MSEROP$", "MSCI Europe (USD)", "Equity", "USD"),
    ("MSCI JAPAN", "Japan Equity", "MSJPAN$", "MSCI Japan (USD)", "Equity", "USD"),
    ("MSCI EM U$", "Emerging Markets Equity", "MSEMKF$", "MSCI Emerging Markets (USD)", "Equity", "USD"),
    ("MSCI SWITZERLAND", "Swiss Equity", "MSSWITL", "MSCI Switzerland (CHF)", "Equity", "CHF"),
    ("MSCI AC WORLD", "World Equity (ACWI)", "MSACWF$", "MSCI ACWI (USD)", "Equity", "USD"),
    ("FTSE USBIG Corporate", "US IG Corporate Bonds", "FTCRPII", "FTSE USBIG Corporate", "Credit", "USD"),
    ("FTSE High Yield", "US High Yield Bonds", "FTHYMKT", "FTSE US High-Yield Market", "Credit", "USD"),
    ("SW TOTAL 1-3", "Swiss Gov Bonds 1-3Y", "ASWGVG1", "Datastream Switzerland Govt 1-3Y", "Government Bonds", "CHF"),
    ("SW TOTAL 7-10", "Swiss Gov Bonds 7-10Y", "ASWGVG4", "Datastream Switzerland Govt 7-10Y", "Government Bonds", "CHF"),
    ("SW TOTAL OVER 10", "Swiss Gov Bonds 10Y+", "ASWGVG5", "Datastream Switzerland Govt 10Y+", "Government Bonds", "CHF"),
    ("EMU TOTAL 1-3", "Euro Gov Bonds 1-3Y", "AEMGVG1", "Datastream EMU Govt 1-3Y", "Government Bonds", "EUR"),
    ("EMU TOTAL 7-10", "Euro Gov Bonds 7-10Y", "AEMGVG4", "Datastream EMU Govt 7-10Y", "Government Bonds", "EUR"),
    ("EMU TOTAL OVER 10", "Euro Gov Bonds 10Y+", "AEMGVG5", "Datastream EMU Govt 10Y+", "Government Bonds", "EUR"),
    ("US TOTAL 1-3", "US Treasuries 1-3Y", "AUSGVG1", "Datastream US Govt 1-3Y", "Government Bonds", "USD"),
    ("US TOTAL 7-10", "US Treasuries 7-10Y", "AUSGVG4", "Datastream US Govt 7-10Y", "Government Bonds", "USD"),
    ("US TOTAL OVER 10", "US Treasuries 10Y+", "AUSGVG5", "Datastream US Govt 10Y+", "Government Bonds", "USD"),
    ("FTSE EPRA Nareit", "Global Real Estate", "FEGLOB$", "FTSE EPRA Nareit Developed (USD)", "Alternatives", "USD"),
    ("Gold Bullion", "Gold", "GOLDBLN", "Gold Bullion LBM (USD/oz)", "Alternatives", "USD"),
    ("S&P GSCI Commodity", "Commodities", "GSCITOT", "S&P GSCI Total Return", "Alternatives", "USD"),
    ("SWISS FRANC TO US", "CHF per USD", "SWISSF$", "Swiss franc per US dollar", "FX", "-"),
    ("US $ TO EURO", "USD per EUR", "USEURSP", "US dollar per euro", "FX", "-"),
    ("US TREASURY BILL RATE", "US T-Bill 3M Rate (%)", "USGBILL3", "US Treasury bill 3 months", "Rates", "USD"),
]


def to_number(v):
    """Datastream cell -> number. "NA" -> NaN; a number that Excel read as a date
    (gold, 1968) becomes its Excel serial number again, which is the original value."""
    if isinstance(v, pd.Timestamp) or hasattr(v, "year"):
        return (pd.Timestamp(v) - pd.Timestamp("1899-12-30")) / pd.Timedelta(days=1)
    return pd.to_numeric(v, errors="coerce")


def read_sheet(name, path=RAW):
    df = pd.read_excel(path, sheet_name=name, header=0, index_col=0)
    df.index = pd.to_datetime(df.index, errors="coerce")
    df = df[df.index.notna()]
    return df.apply(lambda col: col.map(to_number))


def month_end(index):
    """Monthly labels "2001-11" -> month-end timestamps, to match the Datastream index."""
    return pd.PeriodIndex(index, freq="M").to_timestamp(how="end").normalize()


# 1. Read every sheet and keep one column per known series
sheets = pd.ExcelFile(RAW).sheet_names
cols = {}
for sh in sheets:
    df = read_sheet(sh)
    for desc in df.columns:
        for start, name, *_ in SERIES:
            if str(desc).startswith(start) and name not in cols:   # first occurrence: duplicate EPRA ignored
                cols[name] = df[desc]
missing = [s[1] for s in SERIES if s[1] not in cols]
assert not missing, f"Series not found: {missing}"

daily = pd.DataFrame(cols).sort_index()
RATES_FX = ["CHF per USD", "USD per EUR", "US T-Bill 3M Rate (%)"]   # a rate can be 0 (T-bill, 2015)
levels = [c for c in daily.columns if c not in RATES_FX]
daily[levels] = daily[levels].mask(daily[levels] <= 0)          # impossible levels -> NaN

# 2. Month end, month in progress excluded
prices = daily.resample("ME").last().loc[:END]

# 3. S&P 500 TR (Datastream, separate workbook with one series), same month-end rule
sp = read_sheet("Sheet1", SP).iloc[:, 0]
prices.insert(0, "US Large Cap Equity", sp.resample("ME").last().reindex(prices.index))

# 4. CHF and EUR short rates (SNB and ECB files, as downloaded by scripts/download_rates.py)
snb = pd.read_csv(SNB, sep=";", skiprows=3)
saron = snb[snb["D0"] == "SARON"].set_index("Date")["Value"].astype(float)
saron.index = month_end(saron.index)
ecb = pd.read_csv(ECB, usecols=["TIME_PERIOD", "OBS_VALUE"]).set_index("TIME_PERIOD")["OBS_VALUE"].astype(float)
ecb.index = month_end(ecb.index)
prices["SARON Rate (%)"] = saron.reindex(prices.index)
prices["EURIBOR 3M Rate (%)"] = ecb.reindex(prices.index)
RATES_FX += ["SARON Rate (%)", "EURIBOR 3M Rate (%)"]

# 5. Monthly returns over the common period
indices = [c for c in prices.columns if c not in RATES_FX]
ret = prices[indices].pct_change(fill_method=None)
ret["USD Cash (T-Bill)"] = prices["US T-Bill 3M Rate (%)"].shift(1) / 1200   # previous month's rate
ret["CHF Cash (SARON)"] = prices["SARON Rate (%)"].shift(1) / 1200
ret["EUR Cash (EURIBOR 3M)"] = prices["EURIBOR 3M Rate (%)"].shift(1) / 1200
ret["USD in CHF (FX return)"] = prices["CHF per USD"].pct_change(fill_method=None)        # change in the CHF price of 1 USD
ret["USD in EUR (FX return)"] = (1 / prices["USD per EUR"]).pct_change(fill_method=None)  # same in EUR (inverted series)
ret = ret.loc[START:END]
assert not ret.isna().any().any(), ret.columns[ret.isna().any()].tolist()

# 6. S&P 500 sector weights (MacroMicro): 3 lines of source information, then the header row
MACROMICRO = {"Energy": "US Energy Sector", "Materials": "US Materials Sector", "Industrials": "US Industrials Sector",
              "Consumer Discretionary": "US Consumer Discretionary Sector", "Consumer Staples": "US Consumer Staples Sector",
              "Healthcare": "US Health Care Sector", "Financials": "US Financials Sector",
              "Information Technology": "US Information Technology Sector",
              "Communication Services": "US Communication Services Sector", "Utilities": "US Utilities Sector",
              "Real Estate": "US Real Estate Sector"}
weights = pd.read_excel(WEIGHTS, header=3, index_col=0)[list(MACROMICRO)].rename(columns=MACROMICRO)
weights.index = month_end(weights.index)
weights = weights.loc[:END].div(weights.sum(axis=1), axis=0)   # displayed totals 99.98 to 100.56 (rounding) -> sum 1
assert not weights.isna().any().any() and (weights >= 0).all().all()

# 7. Write
OUT.mkdir(parents=True, exist_ok=True)
meta = pd.DataFrame(
    [("US Large Cap Equity", "S&P 500 TR (1970) (Datastream)", "S&P 500 Total Return", "Equity", "USD")]
    + [s[1:] for s in SERIES]
    + [("SARON Rate (%)", "SARON (SNB)", "Swiss Average Rate Overnight", "Rates", "CHF"),
       ("EURIBOR 3M Rate (%)", "EURIBOR3MD_ (ECB)", "3-month EURIBOR, monthly average", "Rates", "EUR")],
    columns=["name", "ticker", "index", "asset_class", "currency"],
)
prices.index.name = ret.index.name = "date"
prices.to_csv(OUT / "monthly_prices.csv", float_format="%.6f")
ret.to_csv(OUT / "monthly_returns.csv", float_format="%.8f")
meta.to_csv(OUT / "series.csv", index=False)
weights.index.name = "date"
weights.to_csv(OUT / "sp500_sector_weights.csv", float_format="%.6f")
print(f"monthly_prices.csv : {prices.shape[0]} months x {prices.shape[1]} series ({prices.index[0]:%Y-%m} → {prices.index[-1]:%Y-%m})")
print(f"monthly_returns.csv : {ret.shape[0]} months x {ret.shape[1]} columns ({START} → {END}), no missing value")
print(f"sp500_sector_weights.csv : {weights.shape[0]} months x {weights.shape[1]} sectors ({weights.index[0]:%Y-%m} → {weights.index[-1]:%Y-%m})")
