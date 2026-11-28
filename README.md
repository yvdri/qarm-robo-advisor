# QARM II — ETF Robo-Advisor

A Streamlit web app that builds a portfolio for each client from their risk profile, their reference currency, the lines they exclude and their own market views. Group project for **Quantitative Asset and Risk Management II** (HEC Lausanne, MScF).

**App:** [robo-advisor-quant.streamlit.app](https://robo-advisor-quant.streamlit.app)

## The app, page by page

1. **Profile.** Six questions: three on the *capacity* to take risk (horizon, share of savings, income), three on the *willingness* (reaction to a 20% fall, largest acceptable loss, goal). Each part gives a profile and the recommended one is the more prudent of the two; a short horizon or a small acceptable loss caps it. The client then chooses a profile (with a warning if it is riskier than the recommended one), a currency (USD, CHF, EUR) and the lines to exclude, if any.
2. **Views.** Up to 5 views "A beats B": two asset classes, two markets, two S&P 500 sectors, or one of them against the rest of the portfolio, each with a strength (1%, 2% or 4% a year) and a confidence. A second screen shows what the views change: expected return, volatility, tracking error, information ratio.
3. **Portfolio.** The final portfolio (the SAA when there are no views): capital against risk by asset class, the holdings line by line and by sector with the change against the SAA, and the history of today's portfolio since 2001.
4. **Analyses.** Range of outcomes and probability of loss over the client's horizon, Gaussian VaR and ES, diversification, stress tests, a backtest against a benchmark of the profile, and the currency effect. Amounts are for 100 in the client's currency.

## Method

| Step | Method | Code | Notebook |
|---|---|---|---|
| Covariance | Ledoit-Wolf shrinkage, constant-correlation target (LN3) | `src/saa.py` | [02_saa](notebooks/02_saa.ipynb) |
| SAA | Risk budgeting on 4 asset classes, fixed budgets per profile (LN5, LN6) | `src/saa.py` | [02_saa](notebooks/02_saa.ipynb) |
| Views | Black-Litterman with the SAA as the prior (LN4) | `src/black_litterman.py` | [03_black_litterman](notebooks/03_black_litterman.ipynb) |
| Final portfolio | Mean-variance QP under a tracking-error limit (LN2, LN4) | `src/optimization.py` | [03_black_litterman](notebooks/03_black_litterman.ipynb) |
| Risk | Risk contributions, diversification ratio, concentration, Gaussian VaR / ES (LN5, LN6) | `src/risk.py` | [04_analyses](notebooks/04_analyses.ipynb) |
| Backtest | Rolling window, quarterly rebalancing, turnover and costs (LN3) | `src/backtest.py` | [04_analyses](notebooks/04_analyses.ipynb) |

Each notebook redoes the computation step by step and checks that `src/` gives the same numbers. [01_eda_by_group](notebooks/01_eda_by_group.ipynb) is the exploratory analysis of the data.

**SAA.** Four asset classes, each a fixed basket of lines (matrix A, `Σ_classes = Aᵀ Σ̂ A`). The risk budgets of each profile were chosen once, so that a USD client gets about 6%, 8% and 12% of volatility, then kept fixed (LN5, Example 14):

| Profile | Equity | Gov. Bonds | Credit | Alternatives | Volatility USD / CHF / EUR |
|---|---|---|---|---|---|
| Conservative | 45% | 20% | 25% | 10% | 6.6 / 5.4 / 5.9% |
| Balanced | 70% | 5% | 15% | 10% | 8.4 / 6.9 / 7.5% |
| Dynamic | 90% | 0% | 4% | 6% | 13.2 / 13.8 / 12.3% |

**Black-Litterman.** Prior `μ̃ = r + SR · Σx0 / σ(x0)`, posterior `μ̄ = μ̃ + Γ Pᵀ (P Γ Pᵀ + Ω)⁻¹ (Q − P μ̃)` with `Γ = τΣ`, then the QP with the risk aversion of the SAA. It works on the lines held: the 11 S&P 500 sectors apart, 21 lines for a USD client and 22 for CHF or EUR.

## Modelling choices

- **Fully invested SAA, no cash and no target volatility.** The profile is set by its risk budgets only; the volatility follows from them. A class with a budget of 0 is not held (risk budgeting needs budgets above 0): the Dynamic profile has no government bonds.
- **Fixed weights inside the baskets.** Equity: float-adjusted market caps (MSCI factsheets of 2026-10-30), with the US part split over the 11 sectors by their S&P 500 weights. Gov. Bonds: US Treasuries 7-10Y, or 50% local bonds and 50% US Treasuries for CHF and EUR. Credit: 80% IG, 20% high yield. Alternatives: equal risk contribution of gold, commodities and global real estate.
- **Ledoit-Wolf covariance** on the lines, then aggregated by class.
- **Hedging of the US Treasuries only** for CHF and EUR clients, by covered interest parity: `R_hedged = R_USD + r_client − r_USD`. The other USD lines are not hedged: the dollar tends to rise in equity crises, which cushions a CHF or EUR client.
- **Historical Sharpe ratio of the SAA** for the prior, which sets the risk aversion `SR / σ(x0)`.
- **Relative views only.** A row of `P` is basket A minus basket B and adds up to 0: what a view buys is paid by what it sells. B must be held (no short selling).
- **The portfolio moves only along the views**, `x = x0 + Pᵀk`: the lines of A go up in the proportions of their basket, the lines of B go down, nothing else moves, and when B reaches 0 the view stops there.
- **The gap of a view is measured against the SAA.** `Q = P μ̃ + strength`: the strength is on top of the gap the SAA already assumes.
- **Ω from the confidence.** `ω_k = (1 − c_k) / c_k · p_k Γ p_kᵀ` gives the view the weight `c_k` in the mix with the prior, and `τ` cancels out.
- **The tracking-error limit makes the bets smaller.** `σ(x − x0) ≤ 1% / 2% / 3%` (Conservative / Balanced / Dynamic) is an upper bound, not a target: without views the portfolio is the SAA, and a view that empties B stops below the limit.
- **Exclusions.** An excluded line gets 0 and the other lines of its class share its weight with the same rule; the budgets of the classes do not change, and no view can buy it.
- **Benchmark of each profile** for the stress tests and the backtest: MSCI ACWI and local government bonds 7-10Y, 30/70, 50/50 and 80/20, with about the same volatility as the SAA.

## Data

Monthly returns from **2001-11 to 2026-10** (the start is set by the S&P 500 real-estate sector). The app only reads `data/clean/`.

| File | Content | Source |
|---|---|---|
| `data/raw/datastream.xlsx` | Total return indices: 11 S&P 500 sectors, Russell 2000, MSCI Europe / Japan / EM / Switzerland / ACWI, FTSE US corporate IG and high yield, government bonds 7-10Y (US, Switzerland, euro zone), FTSE EPRA Nareit Developed, S&P GSCI, gold; FX; US 3-month T-bill | Datastream |
| `data/raw/sp500tr_datastream.xlsx` | S&P 500 Total Return | Datastream |
| `data/raw/sp500_sector_weights_macromicro.xlsx` | Weights of the 11 sectors in the S&P 500, month end | MacroMicro |
| `data/raw/snb_money_market_monthly.csv`, `ecb_euribor_3m_monthly.csv` | SARON, 3-month EURIBOR | SNB, ECB (`scripts/download_rates.py`) |
| `data/clean/` | Monthly returns, list of the series, sector weights | `scripts/build_clean_data.py` |

The three workbooks are **not in the repository**: to rebuild `data/clean/`, put them in `data/raw/` and run `python scripts/build_clean_data.py`. A USD series is converted into the client's currency with `(1 + r_USD)(1 + fx) − 1`. The risk-free rate is the T-bill (USD), SARON (CHF) or 3-month EURIBOR (EUR).

## Limits

- The estimation uses total return **indices**, not ETFs: no management fees or replication gap.
- The client's views cannot be backtested: the backtest is the one of the SAA.
- The backtest re-estimates Σ and the SAA on each 60-month window, but the risk budgets and the equity market caps are today's.
- The history of the Portfolio page and the stress tests apply today's weights to past returns: they are not backtests.
- The Gaussian VaR underestimates the bad months (returns skewed to the left, fat tails).
- Risk budgeting puts a lot of capital in low-volatility assets: for a USD client, equity is 24 / 41 / 77% of the capital for 45 / 70 / 90% of the risk.
- The prior depends on the historical Sharpe ratio of the SAA.

## Installation

From the repository root, with Python 3.11:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

For the notebooks, the data scripts and the tests: `pip install -r requirements-dev.txt` (jupyter, matplotlib, openpyxl, pytest), then `pytest`.

## Repository

```
qarm-robo-advisor/
├── app.py                  # entry point: page setup, theme, navigation
├── ui.py                   # colours, chart style, cached calls to the engine
├── app_pages/              # interface only: 0_Home, 1_Profile, 2_Views, 3_Portfolio, 4_Analyses
├── src/                    # the engine, no Streamlit import
│   ├── profile.py          # questionnaire → recommended profile
│   ├── saa.py              # data, currency, Ledoit-Wolf, risk budgeting
│   ├── black_litterman.py  # prior, views, posterior
│   ├── optimization.py     # QP under the tracking-error limit
│   ├── risk.py             # risk contributions, diversification, VaR / ES, stress tests
│   └── backtest.py         # rolling backtest, benchmark of each profile
├── data/                   # raw/ (SNB and ECB rates; workbooks kept locally), clean/ (read by the app)
├── scripts/                # download_rates.py, build_clean_data.py
├── notebooks/              # 01 data, 02 SAA, 03 Black-Litterman, 04 analyses
└── tests/                  # tests of the engine and of the pages (pytest)
```

## Team

- Clémence Choukroun
- Alex Couturas
- Alexis Gavillet
- Aymen Laraoui
- Marc Müller
- Rijad Talovic
