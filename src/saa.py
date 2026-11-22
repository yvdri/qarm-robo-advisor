"""Strategic asset allocation (SAA) by risk budgeting, with a target volatility.

Same method as ``notebooks/03_saa.ipynb`` (see it for the explanations and the checks):

1. Monthly returns of the 11 lines in the client's currency (USD, CHF or EUR), without
   currency hedging; a CHF or EUR client also holds its local 7-10Y government bonds.
2. Four asset classes (equity, government bonds, credit, alternatives); each class is a
   basket of lines with fixed weights (matrix A).
3. Ledoit-Wolf covariance of the lines (constant-correlation target, LN3), then
   Sigma_classes = A' Sigma_lines A.
4. For each profile, the risk budgets are the risk contributions of its target portfolio,
   and risk budgeting (LN5) gives the risky weights x_RB.
5. Cash is added to reach the target volatility of the profile.

All figures are annualised (mu x 12, Sigma x 12). No Streamlit import here.
The risk measures (volatility, risk contributions, max drawdown) are in ``risk.py``.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from pypfopt.risk_models import CovarianceShrinkage
from scipy.optimize import brentq, minimize

from src import risk

DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "clean" / "monthly_returns.csv"

CURRENCIES = ["USD", "CHF", "EUR"]
PROFILES = ["Conservative", "Balanced", "Dynamic"]
CLASSES = ["Equity", "Gov. Bonds", "Credit", "Alternatives"]

USD_LINES = ["US Large Cap Equity", "Europe Equity", "Japan Equity", "Emerging Markets Equity", "US Small Cap Equity",
             "US Treasuries 7-10Y",
             "US IG Corporate Bonds", "US High Yield Bonds",
             "Gold", "Commodities", "Global Real Estate"]
FX = {"CHF": "USD in CHF (FX return)", "EUR": "USD in EUR (FX return)"}          # change in the price of 1 USD
LOCAL_BONDS = {"CHF": "Swiss Gov Bonds 7-10Y", "EUR": "Euro Gov Bonds 7-10Y"}   # already in the client's currency
CASH = {"USD": "USD Cash (T-Bill)", "CHF": "CHF Cash (SARON)", "EUR": "EUR Cash (EURIBOR 3M)"}
LOCAL_SHARE = 0.5   # share of local government bonds in the Gov. Bonds class (CHF and EUR clients)

# Target portfolio of each profile, in % of the total (cash + 4 classes)
TARGETS = pd.DataFrame(
    [[20, 20, 30, 25, 5],
     [10, 40, 15, 25, 10],
     [5, 70, 5, 10, 10]],
    index=PROFILES, columns=["Cash"] + CLASSES) / 100
# Weights set by hand, outside the optimisation (too small for a stable risk contribution)
FIXED = {"Conservative": {}, "Balanced": {}, "Dynamic": {"Gov. Bonds": 0.05}}


def load_returns(path=DATA_FILE):
    """Clean monthly returns (one row per month, one column per series)."""
    data = pd.read_csv(path, index_col="date", parse_dates=True)
    data.index = data.index.to_period("M")
    return data


def client_returns(data, cur):
    """Monthly returns of the lines and of cash in the client's currency (no hedging).

    r^client_t = (1 + r^USD_t)(1 + fx_t) - 1, fx_t = change in the price of 1 USD in the client's currency.
    """
    R = data[USD_LINES]
    if cur != "USD":
        R = (1 + R).mul(1 + data[FX[cur]], axis=0) - 1
        R.insert(5, LOCAL_BONDS[cur], data[LOCAL_BONDS[cur]])
    return R, data[CASH[cur]]


def class_weights(lines, cur):
    """Matrix A: weight of each line inside its class (one column per class, each sums to 1)."""
    acwi = pd.Series({"US Large Cap Equity": 64, "Europe Equity": 15, "Japan Equity": 5, "Emerging Markets Equity": 10})
    equity = pd.concat([0.965 * acwi / acwi.sum(), pd.Series({"US Small Cap Equity": 0.035})])
    A = pd.DataFrame(0.0, index=lines, columns=CLASSES)
    A.loc[equity.index, "Equity"] = equity
    if cur == "USD":
        A.loc["US Treasuries 7-10Y", "Gov. Bonds"] = 1.0
    else:
        A.loc[[LOCAL_BONDS[cur], "US Treasuries 7-10Y"], "Gov. Bonds"] = [LOCAL_SHARE, 1 - LOCAL_SHARE]
    A.loc[["US IG Corporate Bonds", "US High Yield Bonds"], "Credit"] = [0.80, 0.20]
    A.loc[["Gold", "Commodities", "Global Real Estate"], "Alternatives"] = [0.70, 0.15, 0.15]
    return A


def ledoit_wolf(R):
    """Annualised Ledoit-Wolf covariance, constant-correlation target (LN3)."""
    cs = CovarianceShrinkage(R, returns_data=True, frequency=12)
    return cs.ledoit_wolf(shrinkage_target="constant_correlation")


def risk_budgeting(S, b):
    """Risk budgeting (LN5): y* = argmin 1/2 y'Sy - sum b_i ln y_i, then x = y* / sum(y*)."""
    S, b = np.asarray(S), np.asarray(b)
    res = minimize(lambda y: 0.5 * y @ S @ y - b @ np.log(y), np.ones(len(b)) / len(b),
                   jac=lambda y: S @ y - b / y, bounds=[(1e-10, None)] * len(b), tol=1e-14)
    return res.x / res.x.sum()


def build_saa(cur, data=None):
    """SAA of the three profiles for one currency.

    Returns a dict of tables (rows = profiles unless stated):
    - weights: cash + 4 classes, sums to 1;  line_weights: cash + each line;
    - target_vol: target volatility of each profile;  class_vol: volatility of each class;
    - risk_classes, risk_lines: relative risk contributions (cash has 0);
    - stats: historical performance of TODAY's portfolio (not a backtest);
    - history: monthly returns of today's portfolio (columns = profiles);
    - line_class: asset class of each line (Series, cash included);
    - for Black-Litterman: S_lines (covariance of the lines), mu_hat (historical mean of each line),
      rf (cash rate), A (weight of each line in each class) and returns (monthly returns of the lines).
    """
    data = load_returns() if data is None else data
    R, r_cash = client_returns(data, cur)
    A = class_weights(R.columns, cur)
    S_lines = ledoit_wolf(R)
    Sigma = A.T @ S_lines @ A

    W, target_vol = {}, {}
    for p in PROFILES:
        opt = [c for c in CLASSES if TARGETS.loc[p, c] > 0 and c not in FIXED[p]]   # optimised classes
        fixed = sum(FIXED[p].values())
        budgets = risk.risk_contributions(TARGETS.loc[p, opt], Sigma.loc[opt, opt])   # risk budgets of the target portfolio
        target_vol[p] = risk.portfolio_vol(TARGETS.loc[p, CLASSES], Sigma)            # target volatility
        x_rb = pd.Series(risk_budgeting(Sigma.loc[opt, opt], budgets), index=opt)

        def with_k(k):   # k x_RB on the optimised classes + weights set by hand
            w = pd.Series(0.0, index=CLASSES)
            w[opt] = k * x_rb
            for c, v in FIXED[p].items():
                w[c] = v
            return w

        if fixed == 0:
            k = min(1.0, target_vol[p] / risk.portfolio_vol(with_k(1), Sigma))
        else:
            k = brentq(lambda k: risk.portfolio_vol(with_k(k), Sigma) - target_vol[p], 0, 1 - fixed)
        W[p] = pd.concat([pd.Series({"Cash": 1 - fixed - k}), with_k(k)])
    W = pd.DataFrame(W).T

    line_w = W[CLASSES] @ A.T
    risk_classes = pd.DataFrame({p: risk.risk_contributions(W.loc[p, CLASSES], Sigma) for p in PROFILES}).T
    risk_lines = pd.DataFrame({p: risk.risk_contributions(line_w.loc[p], S_lines) for p in PROFILES}).T
    line_w.insert(0, "Cash", W["Cash"])
    risk_classes.insert(0, "Cash", 0.0)
    risk_lines.insert(0, "Cash", 0.0)

    history = pd.DataFrame({p: R @ line_w.loc[p, R.columns] + W.loc[p, "Cash"] * r_cash for p in PROFILES})
    stats = pd.DataFrame({
        "annualised return": 12 * history.mean(),
        "realised vol": history.std() * np.sqrt(12),
        "max drawdown": history.apply(risk.max_drawdown),
        "2008": (1 + history.loc["2008"]).prod() - 1,
        "March 2020": history.loc[pd.Period("2020-03", "M")],
        "2022": (1 + history.loc["2022"]).prod() - 1,
    })
    return {
        "weights": W, "line_weights": line_w, "target_vol": pd.Series(target_vol),
        "class_vol": pd.Series(np.sqrt(np.diag(Sigma)), index=CLASSES),
        "risk_classes": risk_classes, "risk_lines": risk_lines, "stats": stats, "history": history,
        "line_class": pd.concat([pd.Series({"Cash": "Cash"}), A.idxmax(axis=1)]),
        "S_lines": S_lines, "mu_hat": 12 * R.mean(), "rf": 12 * r_cash.mean(), "A": A, "returns": R,
    }
