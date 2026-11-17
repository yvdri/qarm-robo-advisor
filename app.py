"""Home page of the QARM II robo-advisor (Streamlit entry point).

Interface only: no financial computation here (see the README, "Règles d'architecture"). UI language is
provisional until open decision n.9 is settled.
"""

import streamlit as st

st.set_page_config(page_title="QARM II Robo-Advisor", layout="wide")

st.title("QARM II — Robo-Advisor ETF")
st.write(
    "Un portefeuille d'ETF sur mesure pour chaque client : adapté à son profil, "
    "son horizon, sa monnaie et ses contraintes."
)

st.subheader("Comment ça marche")
st.markdown(
    """
1. **Profil** : questionnaire, profil de risque, horizon, monnaie, limites et exclusions.
2. **Views** : vos convictions de marché (optionnel), avec un curseur de confiance.
3. **Portefeuille** : allocation recommandée, alertes, décomposition du risque.
4. **Analyses** : stress tests, probabilité de perte, backtest.
"""
)

st.info("Squelette : l'application est en cours de construction, aucune logique n'est branchée.")
