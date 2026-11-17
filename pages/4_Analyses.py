"""Page 4 - analyses. Interface only: read inputs, call ``src/``, display."""

import streamlit as st

st.set_page_config(page_title="Analyses", layout="wide")

st.title("4 · Analyses")
st.write("Cette page contiendra :")
st.markdown(
    """
- les **stress tests** (crise financière de 2008, Covid de mars 2020, 2022) ;
- la **probabilité de perte** sur l'horizon, avec VaR et ES gaussiennes ;
- le **backtest** (fenêtre glissante de 60 mois, rebalancement trimestriel, turnover et coûts)
  de la SAA seule, de la SAA + Black-Litterman momentum et d'un benchmark simple.
"""
)
st.info("Squelette : aucune logique pour l'instant.")
