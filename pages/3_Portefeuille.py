"""Page 3 - portfolio. Interface only: read inputs, call ``src/``, display."""

import streamlit as st

st.set_page_config(page_title="Portefeuille", layout="wide")

st.title("3 · Portefeuille recommandé")
st.write("Cette page contiendra :")
st.markdown(
    """
- l'**allocation** par ETF et par classe, avec le véhicule d'investissement et l'écart
  entre l'allocation stratégique (SAA) et le portefeuille final ;
- les **alertes** (profil plus agressif que le questionnaire, limites contradictoires,
  volatilité au-dessus de la cible) ;
- la **décomposition du risque** : poids contre contributions au risque, budget visé
  contre obtenu, diversification ratio.
"""
)
st.info("Squelette : aucune logique pour l'instant.")
