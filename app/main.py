# app/main.py

"""
Point d'entrée pour l'application streamlit
python -m streamlit run app/main.py

$env:ENVIRONMENT="PROD"; python -m streamlit run app/main.py -> Force la PROD
$env:ENVIRONMENT="DEMO"; python -m streamlit run app/main.py -> Force la DEMO
"""

import streamlit as st

from core import config

pages = [
    st.Page("pages/1_📊_KPIs.py", title="KPIs", icon="📊"),
    st.Page("pages/2_📈_Dashboards.py", title="Dashboards", icon="📈"),
    st.Page("pages/3_🚀_Projection.py", title="Projections", icon="🚀"),
    st.Page("pages/4_✍️_Saisie.py", title="Saisie", icon="✍️"),
]

pg = st.navigation(pages)

# Bandeau d'environnement : visible sur toutes les pages, jamais en PROD
if config.ENVIRONMENT == "DEMO":
    st.sidebar.error("**MODE DÉMO**", icon="🚨")

pg.run()