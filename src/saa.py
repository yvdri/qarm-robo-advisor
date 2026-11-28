"""SAA by risk budgeting: same steps as notebooks/02_saa.ipynb (see it for the explanations).

Fixed risk budgets on 4 asset classes per profile (LN5, LN6), fully invested: the volatility of each profile follows from
its budgets, it is not a target. The 11 S&P 500 sectors are held, but every result shows them as one line
"US Large Cap Equity". All figures are annualised.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from pypfopt.risk_models import CovarianceShrinkage
from scipy.optimize import minimize

from src import risk

DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "clean" / "monthly_returns.csv"
WEIGHTS_FILE = DATA_FILE.with_name("sp500_sector_weights.csv")

CURRENCIES = ["USD", "CHF", "EUR"]
PROFILES = ["Conservative", "Balanced", "Dynamic"]
CLASSES = ["Equity", "Gov. Bonds", "Credit", "Alternatives"]

US_LINE = "US Large Cap Equity"
SECTORS = ["US Energy Sector", "US Materials Sector", "US Industrials Sector", "US Consumer Discretionary Sector",
           "US Consumer Staples Sector", "US Health Care Sector", "US Financials Sector", "US Information Technology Sector",
           "US Communication Services Sector", "US Utilities Sector", "US Real Estate Sector"]
ALTERNATIVES = ["Gold", "Commodities", "Global Real Estate"]
USD_LINES = SECTORS + ["Europe Equity", "Japan Equity", "Emerging Markets Equity", "US Small Cap Equity",
                       "US Treasuries 7-10Y", "US IG Corporate Bonds", "US High Yield Bonds"] + ALTERNATIVES
# Lines a client can exclude: the weight of an excluded line goes to the other lines of its class, the budgets stay
EXCLUDABLE = SECTORS + ["Europe Equity", "Japan Equity", "Emerging Markets Equity", "US Small Cap Equity",
                        "US High Yield Bonds"] + ALTERNATIVES

FX = {"CHF": "USD in CHF (FX return)", "EUR": "USD in EUR (FX return)"}
LOCAL_BONDS = {"CHF": "Swiss Gov Bonds 7-10Y", "EUR": "Euro Gov Bonds 7-10Y"}
CASH = {"USD": "USD Cash (T-Bill)", "CHF": "CHF Cash (SARON)", "EUR": "EUR Cash (EURIBOR 3M)"}
HEDGED_LINE = "US Treasuries 7-10Y"          # hedged into the client's currency for a CHF or EUR client

# Float-adjusted market caps (USD millions), MSCI factsheets of 30 Oct 2026
ACWI_CAP, ACWI_IMI_CAP = 100_900_111.81, 112_785_959.87
EQUITY_CAPS = pd.Series({US_LINE: 0.6463 * ACWI_CAP, "Europe Equity": 13_716_143.25, "Japan Equity": 0.0508 * ACWI_CAP,
                         "Emerging Markets Equity": 11_288_377.65,
                         "US Small Cap Equity": 0.6351 * ACWI_IMI_CAP - 0.6463 * ACWI_CAP})

# Risk budgets of each profile (share of the risk of each class). A class with a budget of 0 is not held: risk budgeting
# needs budgets above 0 (LN6). As in LN5 (Example 14), the
# budgets were chosen once, so that a USD client gets about 6%, 8% and 12% of volatility, then kept fixed
BUDGETS = pd.DataFrame([[0.45, 0.20, 0.25, 0.10],
                        [0.70, 0.05, 0.15, 0.10],
                        [0.90, 0.00, 0.04, 0.06]], index=PROFILES, columns=CLASSES)


def load_returns(path=DATA_FILE):
    data = pd.read_csv(path, index_col="date", parse_dates=True)
    data.index = data.index.to_period("M")
    return data


def load_sector_weights(path=WEIGHTS_FILE):
    w = pd.read_csv(path, index_col="date", parse_dates=True)[SECTORS]
    w.index = w.index.to_period("M")
    return w.div(w.sum(axis=1), axis=0)   # the file is rounded to 6 decimals


# Returns of the lines and of cash in the client's currency. The lines are converted without hedging, except the US
# Treasuries: the safe part of the portfolio should not carry the risk of the dollar, so they are hedged into the
# client's currency. Hedging for one month earns the gap between the two short rates (covered interest parity):
# hedged return = return in USD + client's cash rate - US cash rate. hedge_all=True hedges every line in USD the same
# way (the Analyses page compares the portfolio with this fully hedged version)
def client_returns(data, cur, hedge_all=False):
    R = data[USD_LINES]
    if cur != "USD":
        R = (1 + R).mul(1 + data[FX[cur]], axis=0) - 1
        hedged = USD_LINES if hedge_all else [HEDGED_LINE]
        R[hedged] = data[hedged].add(data[CASH[cur]] - data[CASH["USD"]], axis=0)
        R.insert(R.columns.get_loc("US Treasuries 7-10Y"), LOCAL_BONDS[cur], data[LOCAL_BONDS[cur]])
    return R, data[CASH[cur]]


# Annualised Ledoit-Wolf covariance, constant correlation target (LN3)
def ledoit_wolf(R):
    cs = CovarianceShrinkage(R, returns_data=True, frequency=12)
    return cs.ledoit_wolf(shrinkage_target="constant_correlation")


# Risk budgeting (LN5): min 1/2 y'Σy - b'ln(y), then rescale the weights so that they sum to 1
def QP(y, sigma, b):
    return 0.5 * y.T @ sigma @ y - b @ np.log(y)


def risk_budgeting(sigma, b):
    sigma, b = np.asarray(sigma), np.asarray(b)
    res = minimize(QP, np.ones(len(b)) / len(b), args=(sigma, b), bounds=[(1e-10, None)] * len(b), tol=1e-14)
    x = res.x / res.x.sum()
    rc = x * (sigma @ x) / (x @ sigma @ x)                     # check the result itself: the solver can stop at machine precision
    if np.abs(rc - b / b.sum()).max() > 1e-4:                  # and still say "abnormal"
        raise RuntimeError(f"Risk budgeting did not reach the budgets: {res.message}")
    return x


# The exclusions must leave at least one sector and one alternative (the budget of a class needs a line to go to)
def check_exclusions(exclude):
    if not set(exclude) <= set(EXCLUDABLE):
        raise ValueError(f"These lines cannot be excluded: {sorted(set(exclude) - set(EXCLUDABLE))}")
    if set(SECTORS) <= set(exclude):
        raise ValueError("Keep at least one S&P 500 sector.")
    if set(ALTERNATIVES) <= set(exclude):
        raise ValueError("Keep at least one of gold, commodities and global real estate.")


# Matrix A: weight of each line inside its class. An excluded line gets 0 and the others of its class share its weight
# with the same rule: market caps for equity, the S&P 500 weights inside the US (us_weights already without the
# excluded sectors), IG alone if high yield is excluded, ERC on the alternatives left
def class_weights(lines, cur, us_weights, cov_lines, exclude=()):
    equity = EQUITY_CAPS.drop([m for m in exclude if m in EQUITY_CAPS.index])
    equity = equity / equity.sum()
    A = pd.DataFrame(0.0, index=lines, columns=CLASSES)
    A.loc[SECTORS, "Equity"] = equity[US_LINE] * us_weights[SECTORS].values
    A.loc[equity.index.drop(US_LINE), "Equity"] = equity.drop(US_LINE)
    if cur == "USD":
        A.loc["US Treasuries 7-10Y", "Gov. Bonds"] = 1.0
    else:
        A.loc[[LOCAL_BONDS[cur], "US Treasuries 7-10Y"], "Gov. Bonds"] = 0.5
    A.loc[["US IG Corporate Bonds", "US High Yield Bonds"], "Credit"] = [1.0, 0.0] if "US High Yield Bonds" in exclude else [0.80, 0.20]
    alts = [a for a in ALTERNATIVES if a not in exclude]
    A.loc[alts, "Alternatives"] = risk_budgeting(cov_lines.loc[alts, alts], np.ones(len(alts)) / len(alts))
    return A


# Show the 11 sectors as one line (columns = lines)
def by_line(df):
    out = df.drop(columns=SECTORS)
    out.insert(0, US_LINE, df[SECTORS].sum(axis=1))
    return out


# Monthly returns of the lines shown, the US line with the sector weights of the time (end of the previous month)
def history_returns(R, sector_weights):
    w = sector_weights.shift(1).reindex(R.index)
    return by_line(R).assign(**{US_LINE: (R[SECTORS] * w).sum(axis=1)})


# Monthly returns of a portfolio x of lines held, the 11 sectors at the S&P 500 weights of the time (end of the previous
# month), as history_returns does for the SAA. A sector view keeps its tilt: each sector is scaled by its weight in x
# over its S&P 500 weight of today, and the sectors keep their total weight in x
def portfolio_history(x, R, sector_weights):
    today = sector_weights.iloc[-1][SECTORS]
    tilt = (x[SECTORS] / today.where(today > 0)).fillna(0.0)
    w = sector_weights.shift(1).reindex(R.index)[SECTORS] * tilt
    w = w.div(w.sum(axis=1), axis=0) * x[SECTORS].sum()
    others = x.drop(SECTORS)
    return (R[SECTORS] * w).sum(axis=1) + R[others.index] @ others


def build_saa(cur, data=None, sector_weights=None, include_crisis_stats=True, exclude=()):
    exclude = tuple(exclude)
    check_exclusions(exclude)
    data = load_returns() if data is None else data
    sector_weights = load_sector_weights() if sector_weights is None else sector_weights
    excluded_sectors = [s for s in SECTORS if s in exclude]
    if excluded_sectors:                    # the US line becomes the S&P 500 without these sectors
        sector_weights = sector_weights.assign(**{s: 0.0 for s in excluded_sectors})
        sector_weights = sector_weights.div(sector_weights.sum(axis=1), axis=0)
    us_weights = sector_weights.iloc[-1]   # today's S&P 500 sector weights

    # Lines held (11 sectors), covariance of the lines and of the classes
    R_held, r_cash = client_returns(data, cur)
    cov_held = ledoit_wolf(R_held)
    A_held = class_weights(R_held.columns, cur, us_weights, cov_held, exclude)
    cov_matrix = A_held.T @ cov_held @ A_held

    # Lines shown (one US line): G gives the weight of each line held in each line shown
    d = pd.Series(1.0, index=R_held.columns)
    d[SECTORS] = us_weights[SECTORS]
    G = by_line(pd.DataFrame(np.diag(d), index=R_held.columns, columns=R_held.columns))
    S_lines = G.T @ cov_held @ G
    A = by_line(A_held.T).T
    R = history_returns(R_held, sector_weights)

    # Risk budgeting on the classes of each profile that have a budget
    W = {}
    for p in PROFILES:
        held = [c for c in CLASSES if BUDGETS.loc[p, c] > 0]
        W[p] = pd.Series(risk_budgeting(cov_matrix.loc[held, held], BUDGETS.loc[p, held]), index=held).reindex(CLASSES, fill_value=0.0)
    W = pd.DataFrame(W).T

    # Weights and risk contributions of the classes and of the lines
    line_w = W @ A.T
    risk_classes = pd.DataFrame({p: risk.risk_contributions(W.loc[p], cov_matrix) for p in PROFILES}).T
    risk_lines = pd.DataFrame({p: risk.risk_contributions(line_w.loc[p], S_lines) for p in PROFILES}).T

    # History of today's portfolio (not a backtest)
    history = pd.DataFrame({p: R @ line_w.loc[p, R.columns] for p in PROFILES})
    stats_data = {
        "annualised return": 12 * history.mean(),
        "realised vol": history.std() * np.sqrt(12),
        "max drawdown": history.apply(risk.max_drawdown),
    }
    if include_crisis_stats:
        stats_data.update({label: (1 + history.loc[start:end]).prod() - 1 for label, (start, end) in risk.CRISES.items()})
    stats = pd.DataFrame(stats_data)

    return {
        "weights": W, "line_weights": line_w, "vol": pd.Series({p: risk.portfolio_vol(W.loc[p], cov_matrix) for p in PROFILES}),
        "class_vol": pd.Series(np.sqrt(np.diag(cov_matrix)), index=CLASSES),
        "risk_classes": risk_classes, "risk_lines": risk_lines, "stats": stats, "history": history,
        "line_class": A.idxmax(axis=1),
        "S_lines": S_lines, "mu_hat": 12 * R.mean(), "rf": 12 * r_cash.mean(), "A": A, "returns": R,
        "us_weights": us_weights, "exclude": exclude,
        # The same at the level of the lines held (the 11 sectors apart), for the views (Black-Litterman)
        "S_held": cov_held, "A_held": A_held, "held_weights": W @ A_held.T,
    }
