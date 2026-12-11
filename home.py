"""Opening page of the multipage app: one short entry for each dashboard."""
import streamlit as st

st.set_page_config(page_title="Data dashboards: energy, oil and military drones", layout="wide")

st.title("Data dashboards: energy, oil and military drones")
st.markdown(
    "Three interactive dashboards built for UTS 36104 Data Visualisation and Narratives, Assignment 2 Part C, "
    "between September and October 2026. Each dashboard asks one analytical question and lets the reader filter "
    "the data, read the charts and download the filtered records."
)

DASHBOARDS = [
    ("dashboards/wdi_energy_digital/app.py", "Energy transition and digital growth",
     "Did economies that cut the coal share of electricity while using more power grow their digital capacity "
     "faster, and which change came first?",
     "National energy-system planners who decide how to supply electricity for digital and data-centre growth",
     "World Bank, World Development Indicators, 2015-2024"),
    ("dashboards/us_oil_inventories/app.py", "United States oil inventories",
     "How did United States crude oil, fuel and Strategic Petroleum Reserve stocks move around COVID-19, the "
     "Russia-Ukraine war and the 2026 US-Iran conflict, against the 2019-2025 range?",
     "Fuel procurement and supply-risk managers at large United States fuel buyers who decide whether to buy "
     "forward, hold stocks or rely on suppliers",
     "U.S. Energy Information Administration, weekly stocks and spot prices, 2019-2026"),
    ("dashboards/drone_supply_battlefield/app.py", "Military drones: supply and losses",
     "Which countries supplied the military drones of the world in 2010-2025, and which platforms delivered to "
     "Russia and Ukraine appear among the documented losses?",
     "Arms-control and defence-trade policy analysts who advise a non-aligned importing country on supplier "
     "dependence",
     "SIPRI Arms Transfers Database and Oryx loss records"),
]

for column, (page, title, question, audience, data) in zip(st.columns(3), DASHBOARDS):
    with column.container(border=True):
        st.subheader(title)
        st.markdown(f"**Question:** {question}")
        st.markdown(f"**Audience:** {audience}")
        st.markdown(f"**Data:** {data}")
        st.page_link(page, label=f"Open {title}", icon=":material/arrow_forward:")

st.caption("Settings chosen on a dashboard are kept when the reader moves to another dashboard and comes back.")
