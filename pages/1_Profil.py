"""Page 1 - client profile. Interface only: read inputs, call ``src/``, display."""

import streamlit as st

st.set_page_config(page_title="Profil", layout="wide")

st.title("1 · Profil du client")
st.write("Cette page contiendra :")
st.markdown(
    """
- le **questionnaire** (capacité et tolérance au risque) et le profil recommandé ;
- le **profil de risque** déclaré (conservateur, neutre, agressif) et l'**horizon** ;
- la **monnaie de référence** (CHF, EUR, USD) ;
- les **limites par classe d'actifs** et les **critères rédhibitoires** (géographies, secteurs, taille) ;
- les **clients types** chargeables en un clic pour la démo.
"""
)
st.info("Squelette : aucune logique pour l'instant.")
