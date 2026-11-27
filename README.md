# QARM II — ETF Robo-Advisor

An automated investment advisor (**Streamlit** web app): each client gets an ETF portfolio matched to their risk profile, horizon, reference currency and constraints. One engine serves very different clients, and the app reacts live when a constraint or a view changes.

> **Status: work in progress.** The data pipeline, the SAA (risk budgeting, three profiles, three currencies), the risk questionnaire, Black-Litterman (views of the client, final portfolio under a tracking-error budget), the Profile, Views and Portfolio pages and the Analyses page (VaR, ES, probability of loss, diversification, stress tests, backtest against a benchmark of the profile, currency effect) and the exclusions are done. Still to do: alert 2 with the client's limits, the ETF of each line, the demo clients: see [Progress](#progress). Several design choices are still open or to confirm (section [Design decisions](#design-decisions)). README last updated: 2026-11-27.

## Contents

- [Context](#context)
- [Principle](#principle)
- [Client journey](#client-journey)
- [How the pieces fit together](#how-the-pieces-fit-together)
- [Repository layout](#repository-layout)
- [Installation and launch](#installation-and-launch)
- [Daily work (git)](#daily-work-git)
- [Data](#data)
- [The SAA as built today](#the-saa-as-built-today)
- [Black-Litterman (TAA)](#black-litterman-taa)
- [Link with the course](#link-with-the-course)
- [Progress](#progress)
- [Design decisions](#design-decisions)
- [Known limits](#known-limits)
- [Team](#team)

## Context

Group project (6 people) for the course **Quantitative Asset and Risk Management II** (HEC Lausanne, MScF).

- **Deliverables**: this GitHub repository and the deployed Streamlit web app. No report.
- **Presentation** of 15 minutes: the professor plays the client and asks questions live.
- **Grading**: content (complexity of the client and of the data, fit of the strategy, link with the course), presentation (clarity, live answers), web app (design, interactivity, completeness, no bugs).

## Principle

Two layers, and one single source of risk: the covariance.

| Layer | Method | Role |
|---|---|---|
| **SAA** (strategic allocation) | Risk budgeting on the covariance, fully invested: fixed risk budgets per profile | No return forecast. It is the client's long-term allocation |
| **TAA** (tactical allocation) | Black-Litterman with the client's SAA as the prior, then mean-variance optimisation under constraints | Brings in the client's views |

Views can never move the portfolio too far from its SAA: the gap is bounded by a **tracking-error budget** specific to the profile.

```
Datastream / SNB / ECB → clean monthly returns → returns in the client's currency → Σ̂ (Ledoit-Wolf)
        → profile (fixed risk budgets)
        → SAA x0 by risk budgeting, fully invested                         ← built (src/saa.py)
        → prior μ̃ → views → posterior μ̄ → final portfolio x* (TE budget)   ← built (src/black_litterman.py, src/optimization.py)
        → risk analyses and backtest                                        ← built (src/risk.py, src/backtest.py)
```

Formulas and consistency tests: [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) (still in French).

## Client journey

**Inputs**:
- a 6-question risk questionnaire (3 on *capacity* to take risk, 3 on *willingness*), giving a recommended profile ;
- the risk profile (Conservative, Balanced, Dynamic) ;
- the reference currency (USD, CHF, EUR) ;
- optional **views** (Views page): up to 5, all of the form "A beats B" between two asset classes, two markets or two S&P 500 sectors, or "A beats the rest of the portfolio", each with its own strength and its own confidence. The portfolio stays fully invested and the lines that no view is about keep their weight: a view buys A and sells B, nothing else moves (if B reaches 0, A stops there). Black-Litterman runs on the lines held, the 11 sectors apart; the results are shown by market, with the detail of US Large Cap by sector when a sector view changes it ;
- optional **exclusions** (Profile page): S&P 500 sectors, Europe, Japan, emerging markets, US small caps, US high yield, gold, commodities, global real estate (`saa.EXCLUDABLE`). An excluded line gets 0 and the other lines of its class share its weight with the same rule (market caps, S&P 500 weights inside the US, IG alone without high yield, ERC on the alternatives left); the risk budgets of the classes do not change. At least one sector and one alternative must stay. Views cannot buy an excluded line, and the backtest uses the same exclusions.
- still to do: horizon-based bounds and limits per asset class.

The capital is not asked: it plays no role in the optimisation.

**Alerts**:
1. the chosen profile is riskier than the recommended one — **done** (Profile page) ;
2. the limits entered contradict the bounds of the profile — to do ;
3. the views raise the ex-ante volatility of the portfolio — **done** (Views and Portfolio pages): a message says by how much, from the volatility of the SAA to the one with views. Until 2026-11-27 it compared with a target volatility per profile; there is none any more (see decision n° 2).

**Outputs done** (Portfolio page): expected volatility, SAA weights by asset class and by line, risk contribution of each class and line (capital against risk), and the historical behaviour of *today's* portfolio since 2001 (annual return, maximum drawdown, 2008, March 2020 and 2022).
**Outputs done** (Views and Portfolio pages): the portfolio with the client's views next to the SAA: expected return of the portfolio (both valued with the views), tracking error against its budget, information ratio and volatility, each figure with a short help, then the expected return of each market before and after the views and the change of each weight.
**Outputs done** (Analyses page, every amount for 100 in the client's currency, as on the Portfolio page): range of outcomes by horizon and probability of loss, Gaussian VaR and ES (LN6); diversification ratio and concentration of the risk (on the lines held); stress tests on 2008, Covid and 2022, with the months needed to recover, against the benchmark of the profile; a rolling backtest of the SAA against the same benchmark (MSCI ACWI / local government bonds 7-10Y: 30/70 Conservative, 50/50 Balanced, 80/20 Dynamic), with costs of 10 bps; and, for a CHF or EUR client, the currency effect: the portfolio as built against the same portfolio with every USD line hedged.
**Outputs to do**: investment vehicle (ETF) of each line.

**Demo clients**, loadable in one click (to do):
1. conservative retiree, short horizon, in CHF ;
2. aggressive thirty-something, long horizon, who excludes energy and has a positive view on emerging markets ;
3. neutral client with contradictory constraints, to show the alerts.

Full detail: [`docs/PROJECT_BRIEF.md`](docs/PROJECT_BRIEF.md) (still in French).

## How the pieces fit together

Short answer: **notebooks are where the authors explore and check; `src/` holds the clean functions; `app_pages/` calls them and displays the result.** The full path of the data and of a client's choices:

```
data/raw/  ──scripts/build_clean_data.py──►  data/clean/*.csv
(as downloaded)   (run by hand, once)         (small, cleaned, monthly)
                                                      │ read by
                                                      ▼
notebooks/   ◄── explore, plot, check ──     src/*.py : pure functions, never `import streamlit`
(for the authors,                                     │ imported by
 not part of the app)                                 ▼
                                             app_pages/*.py : read inputs → call src → display (plotly)
                                                      ▲                         ▲
                                       app.py : navigation, theme      ui.py : style helpers, cached calls
```

- **`scripts/`** are one-off jobs run by hand: the two download scripts (the only code that goes online) and `build_clean_data.py` (raw → clean). The app does not run them.
- **`data/clean/`** is what the engine reads. Nothing in `src/` or `app_pages/` touches `data/raw/`.
- **`notebooks/`** are the lab: exploratory data analysis, checks, plots, and the step-by-step explanation of a method (`03_saa.ipynb`, `04_black_litterman.ipynb`, `05_analyses.ipynb`). They are for the authors and are not imported by the app.
- **`src/`** is the engine: pure functions with type hints and a short docstring saying what each one does. Each function has at least one invariant test in `tests/`. Moving a method from a notebook to `src/` is the step that makes it reusable, testable and callable from the site.
- **`app_pages/`** only does interface: read the client's inputs, call `src/`, show the result. No financial computation here.
- **`st.session_state`** carries the client's inputs from page to page: `answers`, `profile`, `currency` and `horizon` are written by the Profile page, `view_specs` (the views of the client) by the Views page, and the other pages read them. Everything else is recomputed from these inputs, with `st.cache_data` for the heavy parts (`ui.get_saa(currency)` and `ui.get_taa(currency, profile, views)`, shared by the pages, so the covariance and the optimisations run once per currency and per set of views).
- Streamlit **re-runs the script of the selected page from top to bottom** at each click. This is why results are recomputed (or cached) and not stored.

Workflow for a new piece of work: (1) try it in a notebook, (2) once it is right, write the function in `src/` and its test in `tests/`, (3) call it from the page. The first version of the SAA was written in `03_saa.ipynb` and then moved to `src/saa.py`; the notebook still contains its own copy of the code. Ideally the notebook should import `src` instead, so that there is a single version to maintain.

Both `import ui` and `from src import ...` assume the app is launched **from the repository root** (`streamlit run app.py`).

## Repository layout

```
qarm-robo-advisor/
├── app.py                  # Streamlit entry point: page setup, theme, top navigation (st.navigation)
├── ui.py                   # colours, style helpers (plotly charts) and cached calls to the engine, shared by the pages
├── .streamlit/config.toml  # dark theme of the app (violet accent, fonts Inter and Space Grotesk); the same colours are in ui.py
├── app_pages/              # one page per step (interface only)
│   ├── 0_Home.py           # home page: the four steps of the journey
│   ├── 1_Profile.py        # questionnaire (one question per screen), profile, currency, alert 1; leads to the Views page
│   ├── 2_Views.py          # two screens: the view builder (strength, confidence, what the SAA assumes), then the key figures of what the views change, alert 3
│   ├── 3_Portfolio.py      # three screens: overview (capital against risk), holdings line by line and by S&P 500 sector, history of the SAA
│   └── 4_Analyses.py       # five tabs: risk (range of outcomes, probability of loss, VaR, ES), diversification, stress tests, backtest, currency
├── src/                    # the engine, no Streamlit import
│   ├── saa.py              # SAA by risk budgeting, fully invested; also loads the clean returns, converts currency and applies Ledoit-Wolf (done)
│   ├── profile.py          # questionnaire → recommended profile, alert 1 (done)
│   ├── risk.py             # volatility, risk contributions, diversification ratio, concentration, Gaussian VaR/ES, probability of loss, stress tests, max drawdown, months to recover
│   ├── black_litterman.py  # prior, views (P, Q, omega from the confidence), posterior, final portfolio (done)
│   ├── optimization.py     # QP of the lab under constraints, with the tracking-error budget (done)
│   └── backtest.py         # rolling-window backtest: quarterly rebalancing, weight drift, turnover, costs, benchmark of each profile
├── data/
│   ├── raw/                # raw data, as downloaded: datastream.xlsx, sp500tr_datastream.xlsx, SARON (SNB), EURIBOR (ECB), S&P 500 sector weights (MacroMicro)
│   └── clean/              # monthly_returns.csv, monthly_prices.csv, series.csv, sp500_sector_weights.csv (written by build_clean_data.py)
├── scripts/                # run by hand, never by the app
│   ├── download_rates.py   # downloads SARON and EURIBOR → data/raw/
│   └── build_clean_data.py # data/raw/ → clean files in data/clean/
├── notebooks/              # exploration and checks (not part of the app)
│   ├── 01_eda_by_group.ipynb    # exploratory analysis by group of series (statistics, correlations, currency, normality)
│   ├── 03_saa.ipynb             # SAA by risk budgeting, step by step, for USD, CHF and EUR clients
│   ├── 04_black_litterman.ipynb # Black-Litterman: Example 4 of LN4, prior, views, confidence, optimisation, where our choices come from
│   └── 05_analyses.ipynb        # what the Analyses page shows: VaR/ES (Gaussian against historical), diversification, stress tests, backtest with costs
├── tests/                  # invariant tests of the engine and smoke tests of the pages (pytest)
├── docs/
│   ├── PROJECT_BRIEF.md    # product, inputs, universe, outputs, open decisions (French)
│   └── METHODOLOGY.md      # full pipeline, formulas, consistency tests (French)
├── pytest.ini
├── requirements.txt        # what the deployed site needs
├── requirements-dev.txt    # + what we need to work: pytest, openpyxl, jupyter…
└── README.md
```

Architecture rules:
- `src/` is a **pure engine** (numpy, pandas, scipy) with testable functions and short docstrings;
- `app_pages/` only does interface: read the inputs, call `src/`, display;
- data are downloaded **once** by the scripts in `scripts/` and committed: the app never connects to the internet;
- only the user's inputs go into `st.session_state`; everything else is recomputed (with `st.cache_data`);
- every quantitative function has at least one invariant test in `tests/`.

## Installation and launch

The versions in `requirements.txt` and `requirements-dev.txt` are **pinned**: they are the ones the tests and every page of the app were checked with, on Python 3.11 (2026-11-26). When a `git pull` changes `requirements.txt` or `requirements-dev.txt`, run the same `pip install -r` again.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

```bash
streamlit run app.py
```

To work on the project (tests, notebooks, data scripts; not needed to run the app), install the development tools instead. This file also installs `requirements.txt`:

```bash
pip install -r requirements-dev.txt
```

Tests (they need the development tools; all pass):

```bash
pytest
```

## Daily work (git)

All commands are run from the repository root (`qarm-robo-advisor/`).

**First time** (new group member):

```bash
git clone <repository-url>
cd qarm-robo-advisor
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt
```

**When I start working**: first get the others' work, then launch the app.

```bash
cd qarm-robo-advisor
source .venv/bin/activate
git pull
streamlit run app.py
```

**While working**: small, frequent commits (one idea = one commit).

```bash
git status
git add -A
git commit -m "saa: add exact risk budgeting"
```

**When I am done**: stop Streamlit with `Ctrl+C`, then, in this order:

```bash
pytest
git add -A
git commit -m "module: what changed"
git pull --rebase
git push
```

Rules:
- `git pull` before starting and before every `git push`;
- we split the work **by file** (`saa.py`, `1_Profile.py`…): two people do not edit the same file at the same time;
- on a conflict at `git pull`, we stop and ask for help, and we **never** run `git push --force`;
- the files in `data/` (including `data/raw/`) are committed (the deployed site needs them); `.venv/` never is (already in `.gitignore`), nor any password or key;
- an Excel file that is only re-saved shows up as modified in git even when its content is identical: check with `git status` before `git add -A` and do not commit it for nothing.

## Data

The data are in `data/` and **committed** (the deployed site needs them): the app reads these files and never goes online. The series come from **Datastream** (indices, FX, US T-bill), the **SNB** (SARON), the **ECB** (EURIBOR) and **MacroMicro** (monthly weights of the S&P 500 sectors).

### Raw files

| File | Content | Source | Period |
|---|---|---|---|
| `data/raw/datastream.xlsx` | 6 sheets: equity indices, bonds and real estate, commodities, gold, FX, US T-bill (detail below) | Datastream, manual export | depends on the series, up to 2026-11-17 |
| `data/raw/sp500tr_datastream.xlsx` | S&P 500 Total Return (`S&P 500 TR (1970) - TOT RETURN IND`), daily level in USD, dividends reinvested | Datastream, manual export | 1986-11-20 to 2026-11-20 |
| `data/raw/sp500_sector_weights_macromicro.xlsx` | Weights of the 11 GICS sectors in the S&P 500, month end, in % | [MacroMicro](https://en.macromicro.me/charts/121244/sp-500-gics-sectors-weightings-monthly), manual export | 2000-01 to 2026-10 |
| `data/raw/snb_money_market_monthly.csv` | monthly money-market rates: SARON, plus EURIBOR, SOFR, €STR, SONIA, TONA | SNB, cube `zimoma` | SARON from 1999-06 to 2026-10 |
| `data/raw/snb_saron_daily.csv` | daily SARON and the SNB policy rate | SNB, cube `snbgwdzid` | SARON from 2009-08 to 2026-11-13 |
| `data/raw/ecb_euribor_{1m,3m,6m,12m}_monthly.csv` | EURIBOR, monthly average of the daily fixings | ECB, dataflow `FM` | 1994-01 to 2026-10 |

`scripts/download_rates.py` downloads the SNB and ECB files and writes them **as they are**: nothing is cleaned in the script. Re-run it only to refresh the rates. The Datastream workbook cannot be downloaded by script. The ECB does not publish a daily EURIBOR.

### Content of `datastream.xlsx`

Daily levels of *total return* series (dividends and coupons reinvested), unless stated otherwise. The **Datastream tickers** are in the `DSGRID` formula of cell A1 of each sheet (the requested data type is `RI`, return index, on `Sheet1` and `Sheet2`).

| Sheet | Series (Datastream ticker) | Start |
|---|---|---|
| `Sheet1` | 10 S&P 500 sectors (`SP5EENE` energy, `SP5EMAT` materials, `SP5EIND` industrials, `SP5ECOD` consumer discretionary, `SP5ECST` consumer staples, `SP5EHCR` health care, `SP5EFIN` financials, `SP5EINT` information technology, `SP5ETEL` communication, `SP5EUTL` utilities), S&P 500 real estate (`SP5ER11`, from 2001-10), Russell 2000 (`FRUSS2L`), MSCI Europe (`MSEROP$`), Japan (`MSJPAN$`), emerging markets (`MSEMKF$`), Switzerland (`MSSWITL`), ACWI (`MSACWF$`) | 1989-09 |
| `Sheet2` | FTSE USBIG Corporate (`FTCRPII`), FTSE High Yield (`FTHYMKT`, 1989-01), Datastream government bonds at 1-3 years, 7-10 years and over 10 years for Switzerland (`ASWGVG1`, `ASWGVG4`, `ASWGVG5`), the euro zone (`AEMGVG1`, `AEMGVG4`, `AEMGVG5`, from 1999-01) and the United States (`AUSGVG1`, `AUSGVG4`, `AUSGVG5`), FTSE EPRA Nareit Developed (`FEGLOB$`, 1989-12) | 1980-01 |
| `Sheet4` | S&P GSCI Commodity (`GSCITOT`) | 1969-12 |
| `Sheet3` | Gold, Gold Bullion LBM in $ per ounce (`GOLDBLN`) | 1968-01 |
| `Sheet6` | FX (WMR): `SWISSF$` (Swiss francs for 1 USD) and `USEURSP` (USD for 1 euro) | 1993-12 |
| `Sheet7` | US 3-month T-bill (`USGBILL3`), monthly, in % | 1972-01 |

**Currency of the raw data** (read from the tickers, then checked in the data with the SNB shock of 2015-01-15 and the correlation of monthly returns with the exchange rate):

| Currency | Series |
|---|---|
| **USD** | S&P 500 Total Return, S&P 500 sectors, Russell 2000, MSCI Europe, Japan, emerging markets and ACWI, FTSE USBIG Corporate and High Yield, US government bonds, FTSE EPRA Nareit Developed, S&P GSCI, gold, US 3-month T-bill |
| **CHF** | MSCI Switzerland (`MSSWITL`, local-currency version), Swiss government bonds (`ASWGVG`), SARON (SNB) |
| **EUR** | euro-zone government bonds (`AEMGVG`), EURIBOR (ECB) |
| **FX** | `SWISSF$`: CHF for 1 USD; `USEURSP`: USD for 1 EUR (to be inverted to get the price of 1 USD in euros) |

Raw data stay in their original currency. Rates (SARON, EURIBOR, T-bill) are annual rates in %.

### S&P 500 Total Return (`sp500tr_datastream.xlsx`)

A separate Datastream export with one series (`Sheet1`: dates in the first column, the level in the second). Like `datastream.xlsx`, it has a value on every weekday: on US holidays it repeats the previous close. `build_clean_data.py` keeps the last level of each month, as for the other series.

Checks (2026-11-23): the October 2026 return (−0.87%) and the 10-year annualised return (15.44%) of the S&P factsheet of 2026-10-30 are recovered exactly. Its monthly returns differ by at most 0.0007 point from the Yahoo series used before (2001-11 to 2026-10). One known error in the daily data: the level is frozen on 2013-02-12 and 2013-02-13 and catches up on 2013-02-14; the monthly return is not affected.

### S&P 500 sector weights (`sp500_sector_weights_macromicro.xlsx`)

One sheet, `Poids mensuels`: three lines of source information, then a header row (`Mois`, the 11 sectors, `Total affiché`) and one row per month. The weights are in percentage points, at **month end** (October 2026 is the S&P factsheet of 2026-10-30), with the GICS classification of the time: Real Estate is 0 before 2016-09 (it was part of Financials), and Communication Services jumps from about 2% to 10% in 2018-09. The displayed totals are between 99.98 and 100.56 (rounding): divide by the row sum before use.

Check (2026-11-23): the weights at the end of month m − 1, drifted each day with the Datastream sector returns, replicate the daily S&P 500 TR of month m with a tracking error of 0.09% per year over 2001-12 to 2026-10. `build_clean_data.py` writes them to `data/clean/sp500_sector_weights.csv`; `src/saa.py` and `notebooks/03_saa.ipynb` use them.

### Clean files (`data/clean/`)

`python scripts/build_clean_data.py` turns the raw files into the three files the engine reads. It never modifies the raw data.

| File | Content |
|---|---|
| `monthly_returns.csv` | monthly returns `R_t = P_t / P_{t-1} − 1`, from 2001-11 to 2026-10, in the **original currency** of each series; plus the cash returns (USD T-bill, CHF SARON, EUR EURIBOR 3M) and the USD FX returns |
| `monthly_prices.csv` | month-end level of each series, original currency (rates in % p.a.) |
| `series.csv` | one row per series: name, ticker, index, asset class, currency |
| `sp500_sector_weights.csv` | weight of each of the 11 S&P 500 sectors at month end (MacroMicro), fractions summing to 1 (6 decimals: renormalise after reading), same column names as the sectors of `monthly_returns.csv`, 2000-01 to 2026-10 |

The common period (2001-11 to 2026-10) is limited by the S&P 500 real-estate sector (`SP5ER11`, from 2001-10).

Cleaning done by the script (each step fixes an issue found when exploring the raw data):
- `"NA"` (text) becomes a missing value; the `#ERROR` column and the duplicated EPRA column of `Sheet2` are ignored; cell A1 of each sheet shows "Retrieving..." because it is the `DSGRID` formula, not data;
- the first gold value (35.16 on 1968-01-03) was stored as a date by Excel: it is turned back into a number;
- levels ≤ 0 become missing values (High Yield, 1990);
- the last level of each month is kept (the series are daily); the month in progress (2026-11) is excluded and the last Datastream T-bill value, dated 2026-11-30, is therefore dropped;
- **cash return** of month *t* = annual rate at the end of month *t−1* ÷ 1200 (for EURIBOR: the monthly average of month *t−1*);
- **FX**: `USD in CHF` is the monthly change of `SWISSF$`; `USD in EUR` is the change of the inverted `USEURSP`.

The SNB monthly SARON is the value at the end of the month (checked on 2026-11-20 against the daily SARON); it differs from the monthly average of the daily SARON by 0.03 point on average (up to 0.5 point). The SARON is negative from 2015 to 2022 (minimum −0.79%): this is normal. Before 1999 (launch of EURIBOR), the ECB series is a reconstruction (euro zone of changing composition).

**Currency conversion** is done in `src/saa.py` (`client_returns`): `r_client = (1 + r_USD)(1 + fx) − 1`, with no hedging. A CHF or EUR client also holds its local 7-10Y government bonds, which are already in its currency.

The professor's StockTwits file (`../../Class /sentratio_and_price_st.csv`) is daily, runs from 2011 to March 2020 and is mostly about stocks (AAPL, TSLA…), with only SPY, QQQ, IWM, GLD, UVXY and JNUG as ETFs. It is not used for the universe, at best for the sentiment bonus (LN7).

## The SAA as built today

Implemented in `src/saa.py`, explained step by step in `notebooks/03_saa.ipynb`. All figures are annualised (μ × 12, Σ × 12).

1. **Lines.** 11 lines in the client's currency, without hedging except the US Treasuries: US large caps (S&P 500, held through its 11 sectors, see below), Europe, Japan, emerging markets, US small caps, US Treasuries 7-10Y, US IG corporate, US high yield, gold, commodities, global real estate. A CHF or EUR client also holds its local 7-10Y government bonds, and its US Treasuries are **hedged** into its currency: the safe part of the portfolio should not carry the risk of the dollar. Hedging for one month earns the gap between the two short rates (covered interest parity): `R_hedged = R_USD + r_client − r_USD`.
2. **Covariance.** Ledoit-Wolf shrinkage (constant-correlation target, LN3) of the lines held. It measures the risk of **today's** S&P 500 (Information Technology 37%).
3. **Four asset classes**, each a basket of lines (matrix A), then `Σ_classes = Aᵀ Σ_lines A`:
   - *Equity*: each line at its **float-adjusted market cap** (MSCI factsheets of 2026-10-30): US 64.1%, Europe 13.5%, Japan
     5.0%, emerging 11.1%, US small caps 6.3%. US and Japan = country weight × MSCI ACWI cap; US small caps = US weight ×
     MSCI ACWI IMI cap minus the US large and mid caps; countries without a line (Canada, Pacific ex Japan, Israel, about 5.5%
     of ACWI) are left out. The US large caps are split over the **11 S&P 500 sectors** with today's sector weights
     (`data/clean/sp500_sector_weights.csv`, last month end), so 21 lines are held for a USD client;
   - *Gov. Bonds*: US Treasuries 7-10Y (USD client) or 50% local 7-10Y bonds and 50% US Treasuries (CHF and EUR clients);
   - *Credit*: 80% IG and 20% high yield, close to the size of the two markets (source still to cite);
   - *Alternatives*: no market weights exist, so **equal risk contribution** (ERC, LN5) of gold, commodities and global real
     estate, computed on the covariance in the client's currency (USD: 39 / 27 / 34%).
4. **Risk budgets of each profile**, fixed (they define the profile, `BUDGETS` in `src/saa.py`):

   | Profile | Equity | Gov. Bonds | Credit | Alternatives | Volatility (USD / CHF / EUR) |
   |---|---|---|---|---|---|
   | Conservative | 45% | 20% | 25% | 10% | 6.6 / 5.4 / 5.9% |
   | Balanced | 70% | 5% | 15% | 10% | 8.4 / 6.9 / 7.5% |
   | Dynamic | 90% | 0% (not held) | 4% | 6% | 13.2 / 13.8 / 12.3% |

   As in LN5 (Example 14), the budgets were chosen once (so that a USD client gets about 6%, 8% and 12% of volatility) and
   stay fixed; the weights adapt to the risk measured, so they depend on the currency of the client. A class with a
   budget of 0 is not held (risk budgeting needs budgets above 0, LN6): the Dynamic profile has no government bonds. A small
   budget would not do: little volatile and almost uncorrelated with equities, they are so cheap in risk that a budget of 1%
   would buy 18% (USD) to 38% (CHF, hedged) of them, and the Dynamic profile would be barely riskier than the Balanced one.
5. **Risk budgeting** (LN5): `y* = argmin ½ yᵀΣy − Σ bᵢ ln yᵢ`, then `x_RB = y* / Σ y*`, on the classes that have a budget.
6. **Fully invested**, as in LN5 and LN6 (and LN4 for Black-Litterman): no cash line, the volatility is a result of the budgets, not a target. For a USD client, equity is 24 / 41 / 77% of the capital for 45 / 70 / 90% of the risk; the volatility rises with the profile in the three currencies.

`build_saa(currency)` returns the weights, the risk contributions, the volatility and the historical statistics of the three profiles. Everything it returns shows the 11 sectors as **one line "US Large Cap Equity"** (weights and risk contributions add up exactly, `S_lines = Gᵀ Σ G`), so the pages and Black-Litterman see the same 11 lines as before; `us_weights` gives the sector weights inside that line. The history is **today's weights applied to past returns** (2001-11 to 2026-10): it is not a backtest, these weights were not known at the time. Inside the US line, the history uses each month's sector weights, which replicate the S&P 500 TR (no hindsight there).

## Black-Litterman (TAA)

Implemented in `src/black_litterman.py` and `src/optimization.py`, explained step by step and checked in `notebooks/04_black_litterman.ipynb`. The code uses the **names and the tools of lab LN4** (`implied_phi`, `implied_mu`, `gamma_matrix`, `QP`, `minimize`, `LinearConstraint`…).

1. **Prior** (slides 4 to 7). The SAA `x0`, on the lines, is assumed optimal: `implied_phi = SR_x0 / σ(x0)` and `implied_mu = rf + SR_x0 · Σ x0 / σ(x0)`. `SR_x0` is the historical Sharpe ratio of the SAA (decision n° 4).
2. **Views** (slide 9). A view is a row of `P` and a number of `Q`, on the lines, the sectors or the 4 asset classes (a class is a basket of lines). Every view is **relative**, of one of three types: a sector against a sector (inside US Large Cap), an asset class against an asset class (or a market against a market), and a market or a class against the rest of the portfolio (`p = e_A − x0`, the "Portfolio" basket is the SAA). The weights inside a basket are fixed (US Large Cap: the S&P 500 sector weights; a class: the weights of the matrix `A`). Every basket adds up to 1, so every row of `P` adds up to 0 (checked in `make_view` and `build_views`): what a view buys is paid by what it sells. B must be held by the portfolio (no short selling): the Dynamic profile, which holds no government bonds, can say "Gov. Bonds beat Equity" (the view buys some) but not "Equity beats Gov. Bonds". There is no absolute view: with a fixed budget it would be paid along the minimum variance direction `Σ⁻¹1` and would move lines that the view is not about.
3. **Confidence** (ours, not in the course). Each view has its own confidence `c_k` in (0, 1]: `omega_k = (1 − c_k) / c_k · p_k Γ p_k'`, with `Γ = τ Σ` (slide 17). For one view, the return of the view moves the fraction `c` of the way from the prior to `Q`: 100% imposes the view, 0% ignores it. `omega` is proportional to `τ`, so `τ` cancels out of the posterior (any value gives the same result, `TAU = 0.05`).
4. **Size of a relative view** (ours). The SAA already assumes a gap between A and B, which can be large (equity against bonds). The client gives a *strength* over that gap, 1%, 2% or 4% per year: `Q = P · implied_mu + strength`. Without it, "equity beats bonds by 2%" would lower a gap already assumed at 4%.
5. **Posterior** (slide 15): `mu_bar = implied_mu + Γ Pᵀ (P Γ Pᵀ + omega)⁻¹ (Q − P implied_mu)`.
6. **Final portfolio** (`solve_QP`). The `QP` problem of the lab with `gam = 1 / implied_phi`, on the excess returns `mu_bar − rf`, with the weights adding up to 1 like the SAA (fully invested, `1ᵀx = 1` as in LN4), short selling prohibited, and a **tracking-error budget** `σ(x − x0) ≤ TE*` written as a `NonlinearConstraint` (ours: it replaces the calibration of `τ` of the lab, option A of decision n° 1). Budgets: 1% (Conservative), 2% (Balanced), 3% (Dynamic), an upper bound as in LN2 (slide 16). The notebook also redoes the calibration of the lab (option B). Without views we get `x* = x0`. With relative views and this budget, the optimum moves only the lines of the baskets (`x* − x0` is a combination of the rows of `P`, since `1ᵀ Pᵀ = 0`); the tracking-error budget only makes the bets smaller, it does not change their direction, except when a bound bites (no short selling): then other lines may move.

On the site, the client goes from the **Profile** page to the **Views** page, then to the **Portfolio** page and the **Analyses** page. The **Views** page has two screens. On the first, a builder (a class beats another class, a market another market, a sector another sector, or any of them against the whole portfolio) shows the gap that the SAA assumes between A and B (`p'·implied_mu`), the client chooses a strength (1%, 2% or 4% per year) and a confidence, and each view added shows three numbers: the gap assumed by the SAA, the gap that the view aims at, and the gap after Black-Litterman (`p'·mu_bar`, which takes all the views into account); its technical details also give the effect on the portfolio ("A ↑, B ↓, the rest does not move"; against the portfolio: "A ↑, everything else ↓ in proportion to your SAA"). The second screen gives the four figures of what the views change (expected return, tracking error with its budget, information ratio, volatility, each with a short help). The **Portfolio** page shows one portfolio, the SAA moved by the views (the SAA itself when there are no views), on three screens: the four figures and capital against risk by asset class; the holdings line by line with the change of each weight, and the detail of US Large Cap by S&P 500 sector; and how the SAA would have behaved since 2001. The views are kept in `st.session_state` (`view_specs`), and alert 3 says by how much they raise the volatility, when they do.

Checks (`tests/`): Example 4 of LN4 and the solution of the lab; without views `x* = x0`; one view moves its return by the fraction `c`; `c = 100%` imposes the view; `τ` cancels out; the constraints (`x ≥ 0`, weights adding up to 1, tracking error ≤ budget) hold for strong views in the three currencies; a view between two lines moves only these two, by equal and opposite amounts; a view against the portfolio is paid by all the other lines in proportion to the SAA; every row of `P` adds up to 0; the tracking-error budget shrinks a bet without changing its direction; the pages run without an exception.

## Link with the course

| Lecture | Topic | Where in the code |
|---|---|---|
| LN1 | Markowitz, efficient frontier | `optimization.py` |
| LN2 | CAPM, benchmark, tracking error, information ratio | `optimization.py` (tracking error budget, information ratio) |
| LN3 | Stability, Ledoit-Wolf shrinkage, turnover and costs | `saa.py` (`ledoit_wolf`), `backtest.py` |
| LN4 | Black-Litterman | `black_litterman.py`, `optimization.py` |
| LN5 | Risk budgeting with volatility, ERC | `saa.py` (`risk_budgeting`), `risk.py` (`risk_contributions`) |
| LN6 | General risk budgeting, VaR/ES, diversification | `saa.py`, `risk.py` |
| LN7 | NLP, StockTwits sentiment | possible bonus |

The course material (slides and labs) is in `../../Class /`, outside the repository. Careful: the folder name ends with a space.

## Progress

Planned development order:

- [x] 0. Repository skeleton: layout, docs, module signatures, placeholder pages, pending tests
- [x] 1. Data: raw files, clean monthly returns (`build_clean_data.py`), exploratory analysis (`01_eda_by_group.ipynb`). Loading, currency conversion and Ledoit-Wolf are in `saa.py` (the planned `src/data.py` was removed on 2026-11-22)
- [x] 2. SAA by risk budgeting, fully invested, for the three profiles and the three currencies (first version). Exclusions done (2026-11-27); still missing: the client's limits per class
- [x] 3. Black-Litterman: views of the client, confidence of each view, tracking-error budget (first version, constants to calibrate)
- [ ] 4. Alert 2 (the client's limits contradict the bounds of the profile). Alert 3 and the risk decomposition are done (Views and Portfolio pages)
- [x] 5. Stress tests, probability of loss, Gaussian VaR and ES, diversification (Analyses page). Questionnaire and alert 1 are done
- [x] 6. Backtest of the SAA against the benchmark of the profile, with turnover and costs of 10 bps (Analyses page)
- [ ] 7. Bonus: hedging, resampling after BL (LN3), sentiment views (LN7)

## Design decisions

Detailed source of truth: section "Décisions ouvertes" of [`docs/PROJECT_BRIEF.md`](docs/PROJECT_BRIEF.md). This table tracks their **status** and is updated at each decision.

### Open decisions

| N° | Topic | Status | Value chosen |
|---|---|---|---|
| 1 | TE budget and τ: TE as a constraint of the final optimisation (option A, recommended) or Ω independent of τ with τ calibrated (option B). With the current confidence formula, τ cancels out of the posterior | Answered (2026-11-27) | Option A: a confidence for each view and the TE budget as a constraint (`TE_MAX`: 1%, 2%, 3%). The notebook `04_black_litterman.ipynb` also redoes the calibration of τ of the lab (option B) |
| 2 | Calibration of the risk budgets per class, and how the profile sets the risk | Answered (2026-11-27) | Fixed risk budgets per profile, fully invested, no target volatility and no cash (LN5 Example 14, LN6): the volatility is a result of the budgets. Until 2026-11-27 cash was added to reach a target volatility; two levers set independently made a riskier profile hold more cash than a less risky one. No weight set by hand: the Dynamic profile has no budget for government bonds, so it holds none |
| 3 | Granularity of the equity universe: regions, or US sectors plus other regions (avoid mixing US, US sectors and small caps: Σ nearly singular). The data contain both: S&P 500 sectors, Russell 2000 and MSCI regions | In the code, to confirm | The SAA uses regions plus US small caps, and holds US Large Cap through its 11 S&P 500 sectors (shown as one line), so a view can compare two sectors. Client exclusions (e.g. energy) are done: an excluded sector leaves the US line, which becomes the S&P 500 without it |
| 4 | Sharpe of the prior: historical Sharpe of the SAA (proposed) or a fixed value as in Example 4 of LN4 | Answered (2026-11-27) | Historical Sharpe ratio of the SAA, between 0.5 and 0.7 for the nine cases (3 profiles × 3 currencies) |
| 5 | Expected return for the probability of loss and the VaR: posterior μ̄, historical μ̂ or other | Answered | Posterior μ̄ of Black-Litterman (the implied prior when there is no view), `μ_p = xᵀμ̄` (the portfolio is fully invested) (`docs/PROJECT_BRIEF.md`) |
| 6 | Final universe: which series to keep, and which ETF (SIX, Xetra) is the implementation vehicle of each | Partially answered | The estimation series are the Datastream indices, S&P 500 Total Return included (list in [Data](#data)); the SAA uses 11 lines. The ETF vehicles and their histories are still to choose |
| 7 | Short rate of the cash per currency | Answered (2026-11-27) | USD: 3-month T-bill; CHF: SARON; EUR: 3-month EURIBOR |
| 8 | Calibration of Q and of the momentum views | Answered (2026-11-27) | Strengths of a relative view: 1%, 2%, 4% per year over what the SAA assumes. The momentum view is removed: it was offered nowhere on the site and only used by the backtest |
| 9 | Language of the interface | Answered | English for the whole project (code, notebooks, app, README). The two files in `docs/` are still in French |
| 10 | Professor's StockTwits data: do they cover ETFs? (LN7 bonus only) | Partially answered | The CSV has only 6 ETFs among 19 tickers, see [Data](#data); still to ask the professor whether other data exist |

Structure questions raised when the skeleton was created:

| Topic | Status | Proposal |
|---|---|---|
| The Streamlit menu shows "app" for the home page (name of the entry file) | Answered | `app.py` uses `st.navigation` (top menu, "Home" page); pages are in `app_pages/` so that Streamlit no longer discovers them automatically |

### Decisions taken in discussion

| Date | Decision |
|---|---|
| 2026-11-17 | `src/profile.py` added. Planned as "profile and horizon → risk budgets, target volatility, bounds, TE*, alerts"; it now holds the questionnaire, the recommended profile and alert 1, and the budgets and target portfolios are in `saa.py` |
| 2026-11-17 | `scripts/download_data.py` added as the only place calling yfinance (replaced on 2026-11-18, see below) |
| 2026-11-17 | **Private** GitHub repository `qarm-robo-advisor`. Simple git workflow: work on `main`, `git pull` before starting and before pushing, small commits, one person per file at a time (see [Daily work](#daily-work-git)) |
| 2026-11-18 | Data source: **Datastream** (total return indices, FX, US T-bill) instead of yfinance. `yfinance` removed from `requirements.txt`, `openpyxl` added to read the workbook, `scripts/download_data.py` deleted |
| 2026-11-18 | `scripts/download_rates.py` added: SARON (SNB) and EURIBOR (ECB), written as they are in `data/raw/`. The Datastream workbook, first named `abc`, becomes `data/raw/datastream.xlsx` |
| 2026-11-18 | The Datastream workbook is kept **as it is**, with no re-export: MSCI Switzerland stays in CHF (local version `MSSWITL`) and there are no international bonds (WGBI) |
| 2026-11-19 | The **S&P 500 Total Return** comes from Yahoo Finance (`^SP500TR`) rather than from a Datastream re-export: `scripts/fetch_sp500tr.py` writes `data/sp500tr_yahoo.csv` once. `yfinance` comes back as a development dependency only (`requirements-dev.txt`, with jupyter, matplotlib and seaborn for the notebooks). The rule "the app never connects to the internet" is unchanged |
| 2026-11-19 | Exploratory analysis notebook added (now `notebooks/01_eda_by_group.ipynb`). Common period of the series: 2001-11 to 2026-10, limited by the S&P 500 real-estate sector (`SP5ER11`) |
| 2026-11-20 | `notebooks/02_sector_weights.ipynb` added: weights of the 11 sectors in the S&P 500 recovered by constrained regression (weights ≥ 0, sum 1) of the daily returns. `scripts/fetch_sp500tr.py` also writes `data/sp500tr_yahoo_daily.csv` |
| 2026-11-20 | `scripts/build_clean_data.py`, `data/clean/` and `notebooks/03_saa.ipynb` added (SAA by risk budgeting on 4 classes, first for a USD client) |
| 2026-11-21 | The whole project switches to **English** (code, notebooks, file names, app) |
| 2026-11-21 | `data/clean/monthly_returns.csv` also holds the cash in CHF (SARON) and EUR (EURIBOR 3M); the SAA runs for USD, CHF and EUR clients |
| 2026-11-21 | First version of the site: `src/saa.py` (SAA of `03_saa`), Profile and Portfolio pages connected, dark style (in `.streamlit/config.toml` and `ui.py`), top navigation; `pages/` becomes `app_pages/` |
| 2026-11-22 | README translated to English and brought up to date. Local tooling folders are git-ignored (see `.gitignore`): they are links into each person's virtualenv and are not shared |
| 2026-11-22 | Duplicates tidied up: `src/data.py` removed (it only held signatures of what `build_clean_data.py` and `saa.py` already do); volatility, risk contributions and max drawdown moved from `saa.py` to `risk.py`, which is now their only copy (imported by `saa.py`); the duplicate `max_drawdown` signature of `backtest.py` removed. The SAA results are unchanged (checked to the last digit) |
| 2026-11-22 | **Black-Litterman** added: `src/black_litterman.py`, `src/optimization.py`, `notebooks/04_black_litterman.ipynb`, Views page, portfolio with views on the Portfolio page, alert 3. Same names and tools as lab LN4 (scipy `minimize`); `cvxpy` removed from `requirements.txt` (not used). Notation fixed in `METHODOLOGY.md`: φ is the risk aversion and γ = 1/φ, as in the slides |
| 2026-11-22 | Black-Litterman choices, first drafts to confirm: confidence of each view with `omega_k = (1 − c_k)/c_k · p_k Γ p_k'`; a relative view is a strength over the gap assumed by the SAA; TE budgets 1% / 2% / 3% as a constraint; views on the lines or on the 4 classes, 5 at most; momentum view of 2% per year at 40% |
| 2026-11-22 | Views page: a new absolute view starts 2% above the return assumed for its market (it was a fixed 5%, a pessimistic view for the markets assumed higher); a message under each slider says whether the view is above or below what is assumed. The figures of the portfolio with views (expected return, tracking error, information ratio, volatility, cash) share one display, `ui.views_effect`, with a short help on each. The expected return of the SAA and of the portfolio with views are both valued with the posterior returns, so their difference is the active return |
| 2026-11-22 | The small finance calculations of the Views page (the return that the SAA assumes for a market or a gap, and the start value of a new view) moved to `src/black_litterman.py` (`assumed_return`, `start_size`), as the architecture rule asks: the pages contain no matrix calculation any more |
| 2026-11-22 | The two requirements files are kept. `requirements.txt` holds only what the deployed site imports (streamlit, plotly, numpy, pandas, scipy, PyPortfolioOpt); `requirements-dev.txt` starts with `-r requirements.txt` and adds what we use to work: pytest, openpyxl (reading the Datastream workbook), yfinance, jupyter, matplotlib, seaborn. `openpyxl` and `pytest` moved from the first file to the second: the site needs neither, and the host of the site installs `requirements.txt` |
| 2026-11-23 | The **S&P 500 Total Return** now comes from **Datastream** (`data/raw/sp500tr_datastream.xlsx`), like the sectors, instead of Yahoo: `scripts/fetch_sp500tr.py`, `data/sp500tr_yahoo.csv` and `data/sp500tr_yahoo_daily.csv` deleted, `yfinance` removed from `requirements-dev.txt`; monthly returns change by at most 0.0007 point. The **sector weights** come from MacroMicro (`data/raw/sp500_sector_weights_macromicro.xlsx`, month end, 2000-01 to 2026-10) instead of being recovered by regression: `notebooks/02_sector_weights.ipynb` deleted. The Yahoo / Datastream alignment check of `01_eda_by_group.ipynb` is removed |
| 2026-11-23 | `notebooks/03_saa.ipynb`: the line "US Large Cap Equity" is held through the **11 S&P 500 sectors**, shown as one line. Σ uses today's MacroMicro weights (2026-10), the history uses each month's weights (end of the previous month), which replicate the S&P 500 TR (tracking error 0.02% a year): no hindsight inside the US. Class weights unchanged; target volatilities USD 5.2 / 8.0 / 11.8% (5.1 / 7.7 / 11.4% with the S&P 500 line). Prepares sector views and sector exclusions. Same change in `src/saa.py` (the app); `src/black_litterman.py` is not changed: it still receives 11 lines |
| 2026-11-23 | SAA closer to the course (LN5, Example 14): **fixed risk budgets** per profile (45/20/25/10, 70/5/15/10, 90/–/4/6) and **target volatilities** 5 / 8 / 11%, instead of target portfolios whose risk contributions were used as budgets (the risk budgeting then gave back the target portfolio, a circular step). The weights now depend on the client's currency. Alternatives by ERC (39 / 27 / 34% in USD) instead of 70 / 15 / 15. `notebooks/03_saa.ipynb` rewritten in the style of the labs |
| 2026-11-23 | Equity weights from the **MSCI factsheets of 2026-10-30** (float-adjusted market caps of MSCI ACWI, ACWI IMI, Europe and Emerging Markets) instead of rounded ACWI weights: US 64.1 / Europe 13.5 / Japan 5.0 / EM 11.1 / US small caps 6.3% (small caps were 3.5%) |
| 2026-11-24 | Views simpler: every view is **"A beats B"**, between two asset classes or two lines (no absolute view, no line against its own class), and the **cash stays the one of the SAA** (`solve_QP`: the weights add up to the total of the SAA, the "cash neutral" constraint of LN3). A view buys A and sells B, nothing else moves. Before, an absolute view was paid along the minimum variance portfolio and bought hedges the client never asked for (a view on government bonds bought real estate). |
| 2026-11-24 | **Sector views**: Black-Litterman runs on the lines held (`S_held`, `A_held`, `held_weights` from `build_saa`), so a view can compare two S&P 500 sectors ("Information Technology beats Health Care"). US Large Cap is the basket of its sectors in today's S&P 500 weights; a sector cannot be compared with US Large Cap (it is inside it). `build_taa` shows the results by market (`weights`, `returns`, `risk`) and gives the detail in `sectors`; the Views and Portfolio pages show it when a sector view changes the split of US Large Cap. `solve_QP` keeps the lines that no view is about at their SAA weight. The Sharpe ratio of the SAA is still measured on the markets shown (the true S&P 500 history). |
| 2026-11-24 | Modelling decisions for the views and the cash, fixed (they are not reopened): (1) the cash comes from the SAA only (target volatility → share at risk `k` → cash `1 − k`) and Black-Litterman never touches it; (2) relative views only, of three types (sector against sector, class against class, market or class against the rest of the portfolio); (3) fixed weights inside the baskets, and a "Portfolio" basket equal to the SAA without its cash, rescaled to 1; (4) the gap of a view is measured against the SAA (`Q = p'·implied_mu + strength`); (5) a message under each view; (6) the tracking-error budget only shrinks the bets. **Third type of view**: `view_baskets(saa_result, profile)` adds the basket "Portfolio" (`x0 / x0.sum()`); "A beats Portfolio" is `p = e_A − x0 / x0.sum()` (also "Portfolio beats A"); it replaces the absolute view ("Gold goes up"), is paid by every other line in proportion to the SAA, and its row of `P` adds up to 0 like all the others (checked in `make_view` and `build_views`). **Message under each view** on the Views page (`bl.view_summary`): returns assumed by the SAA for A and B and their gap, target gap of the view, gap after Black-Litterman, effect. The sector weights are today's (last month end); the future backtest will use the weights at the date of each rebalancing, without look-ahead |
| 2026-11-24 | **Pages redone, one story from the profile to the portfolio.** The Profile page leads to the **Views** page, then to the Portfolio page (the home page shows the four steps). Views page: the **momentum view** and the **one-click views** are removed (the momentum code stays in `src/` with its tests, we may offer it again later); the **Cash** figure is removed (it is the one of the SAA); the charts and the table that repeated the weights are removed, the Portfolio page shows them. Portfolio page: SAA and views are no longer two sections, there is **one portfolio** (the SAA when there are no views) and one chart of the holdings where each bar is grey for the weight that stays, lime for the weight added and red for the weight removed, one on top of the other; the capital and risk by class are those of this portfolio; the history of the SAA, which does not include the views, moves to the bottom and says so. `ui.weights_chart` draws it (also used for the sectors) |
| 2026-11-24 | `notebooks/04_black_litterman.ipynb`: new section 7 **"Where our choices come from"**, short, on the five choices that are ours and not part of the standard model: `P` built from baskets, `Q = P·μ̃ + strength`, `Ω` deduced from the confidence (so τ cancels), a tracking-error limit instead of calibrating τ, fixed cash and relative views only. The references to the course that had come back in the text of the notebook (sections 2, 3 and 4) are removed: they stay in the README and in `docs/` |
| 2026-11-25 | **Analyses page and backtest** (`src/backtest.py`, the risk measures of `src/risk.py`, `app_pages/4_Analyses.py`): Gaussian VaR, ES and probability of loss with the posterior μ̄ (decision n° 5), diversification ratio and concentration, stress tests, and a rolling backtest (60 months, quarterly rebalancing) of the SAA, of the SAA with momentum views and of a 60/40 benchmark. New look of the app (violet theme), Views and Portfolio pages split into screens |
| 2026-11-26 | Fixes after an audit: the page tests follow the new screens (and every screen and tab of the app is now run by the tests); the final optimisation and the risk budgeting stop with an error instead of returning an unfinished result (`maxiter` raised to 1000; the risk budgeting checks that the contributions equal the budgets); package versions pinned; unused chart helpers of `ui.py` and their tests removed; one colour per class for the whole app; the Analyses page also asks for the currency; the scroll scripts, which Streamlit does not run, removed |
| 2026-11-26 | `notebooks/05_analyses.ipynb` added, in the style of the labs: the formulas of the Analyses page written by hand and checked against `src/risk.py` and `src/backtest.py`, the Gaussian VaR compared with the historical one, and the backtest with costs of 10 bps |
| 2026-11-26 | `src/` written in the style of the notebooks: `backtest.py` (570 → 120 lines) and the end of `risk.py` keep the formulas and drop the checks of inputs that only our own code supplies (with the tests of their error messages); the final optimisation receives its exact gradients (same weights to 10⁻⁶, backtests about 30% faster); a few calculations done twice in `black_litterman.py` are done once. Every result is unchanged (checked against the previous version on all currencies and profiles). |
| 2026-11-27 | **Target volatility of the Dynamic profile 11% → 12%.** With 11%, the Dynamic portfolio held more cash than the Balanced one (USD 11.8% against 4.8%): fully invested, its volatility is 12.6%, far above the target, while the Balanced one is at 8.4% for 8%. With 12% the cash falls with the profile in the three currencies (USD 24 / 5 / 4%, CHF 34 / 18 / 9%, EUR 31 / 11 / 0%). Dynamic EUR reaches 11.8% fully invested, so it holds no cash and stays below its target (no leverage). Dynamic USD: equity 64 → 70%, return of today's portfolio 8.4 → 9.0% a year, maximum drawdown −40 → −43%. Conservative and Balanced unchanged. New test: the cash falls with the profile. In the app the target is called a **maximum** (card "Maximum volatility" of the Portfolio page, help of the Volatility card, alert 3); when it is out of reach, the help of the card says so and gives the volatility reached |
| 2026-11-27 | Unused code removed (results unchanged, checked on every currency and profile): the `budgets` key of `build_saa` and the `implied_phi` key of `build_taa` (never read), the momentum option of `views_from_specs` (the site no longer offers it; the backtest calls `momentum_view` directly, as does notebook 05), and `profile.HORIZONS` (stored by the Profile page, never read: the Analyses page has its own horizon) |
| 2026-11-27 | **Questionnaire caps** (`profile.CAPS`): whatever the other answers, a horizon under 3 years caps the profile at Conservative and 3 to 7 years at Balanced; a largest acceptable loss of at most 15% caps it at Conservative and 15 to 25% at Balanced, in line with what each SAA lost in 2008 (Conservative 5 to 10%, Balanced 17 to 22%, Dynamic 30 to 35% depending on the currency, checked by a test). Before, 228 of the 1,296 sets of answers gave Balanced or Dynamic to a client who needs the money within 3 years; now none. The Profile page says which answer capped the profile |
| 2026-11-27 | **SAA fully invested, US Treasuries hedged for CHF and EUR clients.** (1) The cash and the target volatilities 5 / 8 / 12% are removed: the profile is set by its risk budgets only, as in LN5 (Example 14) and LN6, and Black-Litterman works with `1ᵀx = 1` as in LN4. With two levers (budgets and cash) set independently, a riskier profile could hold more cash than a less risky one (Dynamic USD this morning, Dynamic CHF once the Treasuries were hedged). The volatility is now a result: USD 6.6 / 8.4 / 13.2%, CHF 5.4 / 6.9 / 13.8%, EUR 5.9 / 7.5 / 12.3%, rising with the profile in every currency (test). (2) For a CHF or EUR client the US Treasuries are hedged: `R_hedged = R_USD + r_client − r_USD` (volatility 6.7% instead of 10%), shown as "(hedged)" on the pages. Effects: alert 3 now says by how much the views raise the volatility (a neutral message, no target to exceed); the Portfolio page shows the expected volatility; the questionnaire caps use the new 2008 losses (Conservative 6 to 10%, Balanced 15 to 19%, Dynamic 32 to 40%). In the backtest with costs, the SAA now has a Sharpe ratio above the 60/40 for 8 clients out of 9 (a little below for Dynamic CHF: 0.54 against 0.56). (3) The 5% of government bonds set by hand in the Dynamic profile are removed: no budget, no weight. Notebooks 03, 04 and 05 rewritten without cash |
| 2026-11-27 | **Exclusions** (Profile page, `build_saa(..., exclude=...)`): a client can exclude S&P 500 sectors, Europe, Japan, emerging markets, US small caps, US high yield, gold, commodities or global real estate. The excluded line gets 0, the other lines of its class share its weight with the same rule (market caps; S&P 500 weights inside the US, so the US line becomes the S&P 500 without the excluded sectors; IG alone; ERC on the alternatives left), and the risk budgets of the classes stay (test). The excluded lines are not offered in the views and the momentum view of the backtest does not rank them, so nothing can buy them back. At least one sector and one alternative must stay |
| 2026-11-27 | **Analyses page redone.** Every amount is for 100,000 in the client's currency. The 60/40 benchmark is replaced by one benchmark per profile (MSCI ACWI / local government bonds 7-10Y: 30/70, 50/50, 80/20), with about the risk of the profile; with costs of 10 bps the SAA has a better Sharpe ratio than its benchmark for the nine clients (from 0.60 against 0.58 for USD Conservative to 0.84 against 0.69 for EUR Balanced). The momentum view is removed from the backtest and from `src` (with its tests and section 5 of notebook 04): it was offered nowhere else. The stress tests give the months needed to recover (`risk.recovery_months`). New Currency tab for CHF and EUR clients: the portfolio as built against the same one with every USD line hedged (`client_returns(..., hedge_all=True)`). Fix: the concentration of the risk counts only the lines held (a line at 0 is no longer counted) |
| 2026-11-27 | **Site texts reviewed** (no change of the model): page labels numbered 1 to 4; "limit" for the tracking error everywhere; one message on the pages that need a profile (`ui.require_profile`); the three figures of a view named "SAA assumes / Your view / After Black-Litterman" as in their details; the Analyses page uses 100, like the Portfolio page, instead of 100,000; the Portfolio history says that the US Treasuries are hedged for a CHF or EUR client (it said "without currency hedging"); the help of the concentration index in plain words; no course references (LN) in the texts of the site |
| 2026-11-27 | **A view can only sell what the portfolio holds** (`bl.is_held`, used by `can_compare`). In the Dynamic profile, "Equity beats Gov. Bonds" could not sell bonds (none held, no short selling), so the optimisation moved the equity lines instead (Japan −3.2 points, Europe +2.4, tracking error 1.2%, expected return +0.56 point): a change the client never asked for, with an effect text that was wrong. B is now offered only if every line of it is held; A can be at 0 (the view buys it). A stored view that no longer applies (profile changed to Dynamic) is dropped |

### Decisions already fixed by the brief

- Product: **ETF-only** robo-advisor, SAA by risk budgeting then TAA by Black-Litterman, with the SAA as the prior.
- **Monthly** returns, annualisation μ × 12, Σ × 12, σ × √12.
- Cash: constant return, zero volatility, **outside Σ̂**. Since 2026-11-27 it is only the risk-free rate (Sharpe ratios, prior of Black-Litterman, hedging): the SAA and the final portfolio are fully invested.
- Two universes: estimation (Datastream series, converted into the client's currency) and implementation (ETF listed in the client's currency).
- Excluded ETFs are **removed** from the universe (a weight forced to 0 is incompatible with the logarithmic barrier), then the budgets are renormalised. Done at the level of the lines: an excluded line leaves its class, whose budget stays; risk budgeting runs on the classes, so the logarithmic barrier is not affected.
- Σ̂ by Ledoit-Wolf shrinkage with a constant-correlation target, and Σ (not Σ̄) is used for the re-optimisation.
- The brief said to develop in **CHF only** at the start; in practice the SAA already handles USD, CHF and EUR clients.
- Data downloaded in advance and committed in `data/` (Datastream, SNB, ECB and MacroMicro in `data/raw/`), no network call at runtime. Charts in **plotly**.

### Provisional choices (to confirm)

- Weights and expected returns as `pd.Series`, Σ as `pd.DataFrame`, indexed by asset name.
- Risk primitives (volatility, risk contributions, max drawdown) live in `risk.py` and are imported by `saa.py`, `black_litterman.py` and `backtest.py`.
- The questionnaire (questions, points, thresholds at 1/3 and 2/3, caps) was validated on 2026-11-27; everything is in `QUESTIONS` and `CAPS` in `src/profile.py`.
- Black-Litterman: the strengths (1%, 2%, 4%) and the tracking-error budgets (1%, 2%, 3%) were validated on 2026-11-27; both are constants at the top of `src/black_litterman.py`.

## Known limits

- The client's views cannot be backtested: the client did not hold them in the past. The backtest is the one of the SAA. To say explicitly in the presentation.
- Risk budgeting puts a lot of capital in low-volatility assets (see decision n° 2).
- The estimation uses total return **indices**, not the ETFs: management fees, replication gap and transaction costs are not in the historical returns. To say in the presentation.
- The history shown on the Portfolio page is today's weights on past returns: it is not a backtest.
- The backtest re-estimates Σ and the SAA on each 60-month window, but the risk budgets and the market caps of the equity lines are today's: the backtest is not completely free of hindsight. Transaction costs: 10 bps of the amount traded.
- The Portfolio page (calendar year 2008, each month's S&P 500 sector weights, SAA) and the stress tests of the Analyses page (October 2007 to February 2009, today's sector weights, portfolio with views) do not use the same definitions, so their figures differ a little.
- The common period starts in 2001-11 because of the S&P 500 real-estate sector.
- Black-Litterman is sensitive: a small change of an expected return can move the weights a lot, which is why the tracking-error budget is a hard constraint. The prior also depends on the historical Sharpe ratio of the SAA, hence on the sample 2001-2026.

## Team

To be completed (6 people).
