"""Page 2 - market views. Interface only: read inputs, call ``src/``, display."""

import streamlit as st

st.set_page_config(page_title="Views", layout="wide")

st.title("2 · Views de marché")
st.write("Cette page contiendra :")
st.markdown(
    """
- la saisie de **views absolues ou relatives**, avec un **curseur de confiance** de 0 à 100 % ;
- à défaut, des **views momentum** générées automatiquement ;
- l'effet des views sur les rendements attendus (prior contre posterior).
"""
)
st.info("Squelette : aucune logique pour l'instant.")
