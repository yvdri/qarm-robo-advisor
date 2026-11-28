# QARM II — ETF Robo-Advisor

A Streamlit web app that builds a portfolio for each client from their risk profile, their reference currency, the lines they exclude and their own market views. Group project for **Quantitative Asset and Risk Management II** (HEC Lausanne, MScF).

## Contents

- [Method](#method)
- [Client journey](#client-journey)
- [Data](#data)
- [SAA: risk budgeting](#saa-risk-budgeting)
- [TAA: Black-Litterman](#taa-black-litterman)
- [Analyses and backtest](#analyses-and-backtest)
- [Link with the course](#link-with-the-course)
- [Repository layout](#repository-layout)
- [Installation and launch](#installation-and-launch)
- [Known limits](#known-limits)

## Method

Two layers, one source of risk: the covariance.

| Layer | Method | Role |
|---|---|---|
| **SAA** (strategic) | Risk budgeting on 4 asset classes, fixed budgets per profile, fully invested (LN5, LN6) | The long-term allocation of the client, without return forecasts |
| **TAA** (tactical) | Black-Litterman with the SAA as the prior, then the QP of the lab under a tracking-error limit (LN4, LN2) | Brings in the client's views without moving too far from the SAA |

```
Datastream / SNB / ECB / MacroMicro → monthly returns → returns in the client's currency → Σ̂ (Ledoit-Wolf)
    → SAA x0 by risk budgeting                                   src/saa.py
    → prior μ̃ → views → posterior μ̄ → final portfolio x*         src/black_litterman.py, src/optimization.py
    → VaR / ES, diversification, stress tests, backtest          src/risk.py, src/backtest.py
```

Each step is worked by hand and checked against `src/` in a notebook: `03_saa`, `04_black_litterman`, `05_analyses`.

## Client journey

1. **Profile.** Six questions, three on the *capacity* to take risk (horizon, share of savings, income) and three on the *willingness* (reaction to a 20% fall, largest acceptable loss, goal). Each part gives a profile, and the recommended one is the more prudent of the two. A short horizon or a small acceptable loss caps the profile whatever the other answers (`profile.CAPS`). The client then picks a profile (with an alert if it is riskier than the recommended one), a currency (USD, CHF, EUR) and, optionally, lines to exclude (`saa.EXCLUDABLE`).
2. **Views.** Up to 5 views "A beats B": two asset classes, two markets, two S&P 500 sectors, or one of them against the rest of the portfolio. Each has a strength (1%, 2% or 4% a year more than the SAA assumes) and a confidence. The page shows the gap assumed by the SAA, the gap aimed at and the gap after Black-Litterman, then what the views change.
3. **Portfolio.** The final portfolio (the SAA when there are no views): expected return, tracking error, information ratio and volatility; capital against risk by asset class; the holdings line by line and by sector; the history of today's portfolio since 2001.
4. **Analyses.** Five tabs: risk (range of outcomes, probability of loss, VaR, ES), diversification, stress tests, backtest, currency. Every amount is for 100 in the client's currency.

The client's inputs are kept in `st.session_state` (`answers`, `profile`, `currency`, `exclusions`, `view_specs`); everything else is recomputed, with `st.cache_data` for the SAA and the final portfolio (`ui.get_saa`, `ui.get_taa`).

## Data

All data are in `data/` and committed: the app never goes online.

| Raw file (`data/raw/`) | Content | Source |
|---|---|---|
| `datastream.xlsx` | Daily total return indices: 11 S&P 500 sectors, Russell 2000, MSCI Europe / Japan / EM / Switzerland / ACWI, FTSE US corporate IG and high yield, government bonds 7-10Y (US, Switzerland, euro zone), FTSE EPRA Nareit Developed, S&P GSCI, gold; FX (`SWISSF$`, `USEURSP`); US 3-month T-bill | Datastream |
| `sp500tr_datastream.xlsx` | S&P 500 Total Return, daily, in USD | Datastream |
| `sp500_sector_weights_macromicro.xlsx` | Weights of the 11 sectors in the S&P 500, month end | MacroMicro |
| `snb_*.csv`, `ecb_euribor_*.csv` | SARON and EURIBOR | SNB, ECB (`scripts/download_rates.py`) |

`scripts/build_clean_data.py` writes `data/clean/`: monthly returns in the original currency of each series (`monthly_returns.csv`), month-end levels, one row per series (`series.csv`), and the sector weights. The common period is **2001-11 to 2026-10**, limited by the S&P 500 real-estate sector. The cash return of month *t* is the annual rate at the end of month *t−1* divided by 1200.

**Currency.** A USD line is converted without hedging, `r_client = (1 + r_USD)(1 + fx) − 1`, except the US Treasuries of a CHF or EUR client, which are hedged by covered interest parity: `R_hedged = R_USD + r_client − r_USD`. The risk-free rate is the T-bill (USD), SARON (CHF) or 3-month EURIBOR (EUR).

Checks: the S&P 500 TR gives the October 2026 return and the 10-year annualised return of the S&P factsheet exactly; the MacroMicro weights, drifted with the sector returns, replicate the S&P 500 TR with a tracking error of 0.09% a year.

## SAA: risk budgeting

`src/saa.py`, step by step in `notebooks/03_saa.ipynb`. All figures are annualised (μ × 12, Σ × 12).

1. **Lines.** US large caps (held through the 11 S&P 500 sectors and shown as one line), Europe, Japan, emerging markets, US small caps, US Treasuries 7-10Y, US IG corporate, US high yield, gold, commodities, global real estate; plus the local 7-10Y government bonds for a CHF or EUR client.
2. **Covariance.** Ledoit-Wolf shrinkage towards the constant-correlation matrix (LN3).
3. **Asset classes** (matrix A, `Σ_classes = Aᵀ Σ̂ A`):
   - *Equity*: float-adjusted market caps (MSCI factsheets of 2026-10-30): US 64.1%, Europe 13.5%, Japan 5.0%, EM 11.1%, US small caps 6.3%; the US part split with today's S&P 500 sector weights;
   - *Gov. Bonds*: US Treasuries (USD client), or 50% local bonds and 50% hedged US Treasuries (CHF, EUR);
   - *Credit*: 80% IG, 20% high yield;
   - *Alternatives*: equal risk contribution of gold, commodities and global real estate (LN5).
4. **Risk budgets**, fixed per profile, chosen once so that a USD client gets about 6%, 8% and 12% of volatility (LN5, Example 14):

   | Profile | Equity | Gov. Bonds | Credit | Alternatives | Volatility USD / CHF / EUR |
   |---|---|---|---|---|---|
   | Conservative | 45% | 20% | 25% | 10% | 6.6 / 5.4 / 5.9% |
   | Balanced | 70% | 5% | 15% | 10% | 8.4 / 6.9 / 7.5% |
   | Dynamic | 90% | 0% | 4% | 6% | 13.2 / 13.8 / 12.3% |

   Risk budgeting needs budgets above 0 (LN6), so a class with a budget of 0 is not held: the Dynamic profile has no government bonds. Even a 1% budget would buy 18% (USD) to 38% (CHF) of them.
5. **Risk budgeting** (LN5): `y* = argmin ½ yᵀΣy − Σ bᵢ ln yᵢ`, then `x = y* / Σ y*`. The portfolio is fully invested (no cash line): the volatility follows from the budgets.
6. **Exclusions.** An excluded line gets 0 and the other lines of its class share its weight with the same rule; the budgets of the classes do not change.

## TAA: Black-Litterman

`src/black_litterman.py` and `src/optimization.py`, step by step in `notebooks/04_black_litterman.ipynb`, with the names and tools of lab LN4 (`implied_phi`, `implied_mu`, `gamma_matrix`, `QP`, `minimize`).

1. **Prior.** The SAA is assumed optimal: `implied_mu = rf + SR_x0 · Σ x0 / σ(x0)`, with `SR_x0` the historical Sharpe ratio of the SAA.
2. **Views.** A row of `P` is basket A minus basket B (a class is its lines, US Large Cap its 11 sectors), so it adds up to 0. B must be held by the portfolio (no short selling).
3. **Q.** `Q = P · implied_mu + strength`: the strength is on top of the gap the SAA already assumes.
4. **Confidence.** `omega_k = (1 − c_k) / c_k · p_k Γ p_kᵀ`, with `Γ = τ Σ`: the view gets the weight `c_k` in the mix with the prior, and `τ` cancels out.
5. **Posterior.** `mu_bar = implied_mu + Γ Pᵀ (P Γ Pᵀ + omega)⁻¹ (Q − P implied_mu)`.
6. **Final portfolio.** The QP of the lab with `gam = 1 / implied_phi`, weights adding up to 1, no short selling, the lines that no view is about kept at their SAA weight, and `σ(x − x0) ≤ 1% / 2% / 3%` (Conservative / Balanced / Dynamic) as an upper bound (LN2, slide 16). Without views, `x* = x0`.

## Analyses and backtest

`src/risk.py` and `src/backtest.py`, step by step in `notebooks/05_analyses.ipynb`.

- **Gaussian VaR, ES and probability of loss** (LN6) with `μ_p = xᵀμ̄` and `σ_p = √(xᵀΣx)`, over the client's horizon; the notebook compares them with the historical figures.
- **Diversification** (LN5, LN6): risk contributions, diversification ratio, concentration index of the risk.
- **Stress tests**: the final portfolio in 2007-2009, February-March 2020 and 2022, with the months needed to recover.
- **Backtest** (LN3): the SAA rebuilt every quarter on the 60 previous months only, weights drifting between two dates, costs of 10 bps on the turnover. Benchmark of each profile: MSCI ACWI and local government bonds 7-10Y, 30/70, 50/50 and 80/20, with about the same volatility as the SAA.
- **Currency** (CHF and EUR clients): the portfolio against the same portfolio with every USD line hedged.

## Link with the course

| Lecture | Topic | In the project |
|---|---|---|
| LN2 | Tracking error, information ratio, σ-problem with a benchmark | `optimization.py`, `backtest.py` |
| LN3 | Ledoit-Wolf shrinkage, turnover and costs | `saa.ledoit_wolf`, `backtest.py` |
| LN4 | Black-Litterman | `black_litterman.py`, `optimization.py` |
| LN5 | Risk contributions, risk budgeting, ERC | `saa.risk_budgeting`, `risk.py` |
| LN6 | General risk budgeting, Gaussian VaR / ES, diversification | `saa.py`, `risk.py` |

## Repository layout

```
qarm-robo-advisor/
├── app.py                  # entry point: page setup, theme, navigation
├── ui.py                   # colours, chart style, cached calls to the engine
├── app_pages/              # interface only: 0_Home, 1_Profile, 2_Views, 3_Portfolio, 4_Analyses
├── src/                    # the engine, no Streamlit import
│   ├── profile.py          # questionnaire → recommended profile
│   ├── saa.py              # data loading, currency, Ledoit-Wolf, risk budgeting
│   ├── black_litterman.py  # prior, views, posterior
│   ├── optimization.py     # QP under the tracking-error limit
│   ├── risk.py             # risk contributions, diversification, VaR / ES, stress tests
│   └── backtest.py         # rolling backtest and benchmark of each profile
├── data/raw/, data/clean/  # raw files as downloaded, clean monthly files
├── scripts/                # download_rates.py, build_clean_data.py (run by hand)
├── notebooks/              # 01 data analysis, 03 SAA, 04 Black-Litterman, 05 analyses
└── tests/                  # tests of the engine and of the pages (pytest)
```

## Installation and launch

From the repository root, with Python 3.11:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Tests and notebooks need the development tools: `pip install -r requirements-dev.txt`, then `pytest`.

## Known limits

- The estimation uses total return **indices**, not ETFs: no management fees or replication gap.
- The client's views cannot be backtested: the backtest is the one of the SAA.
- The backtest re-estimates Σ and the SAA on each window, but the risk budgets and the equity market caps are today's: some hindsight remains.
- The history on the Portfolio page and the stress tests apply today's weights to past returns: they are not backtests.
- The Gaussian VaR underestimates the bad months (monthly returns skewed to the left, fat tails): it is a lower bound.
- Risk budgeting puts a lot of capital in low-volatility assets (for a USD client, equity is 24 / 41 / 77% of the capital for 45 / 70 / 90% of the risk).
- Black-Litterman is sensitive to the prior, which depends on the historical Sharpe ratio of the SAA.
