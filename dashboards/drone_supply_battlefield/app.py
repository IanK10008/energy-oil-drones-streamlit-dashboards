from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import streamlit as st

from drone_src.data import DATASETS, FIRST_YEAR, LAST_YEAR, load
from drone_src.views import (
    SOURCES,
    VIEW_TITLES,
    render_headline,
    render_losses,
    render_platform_match,
    render_supplier_market,
    render_war_flows,
)


QUESTION = (
    "Between 2010 and 2025, which countries supplied the world's military drones, how did the market's "
    "concentration and supplier mix change, and which of the platforms delivered to Russia and Ukraine in 2022-2025 "
    "are among the combat drones documented as lost by October 2026?"
)
AUDIENCE = (
    "Arms-control and defence-trade policy analysts advising a non-aligned importing country (for example in "
    "Southeast Asia)"
)
AUDIENCE_TASKS = [
    "Judging how dependent the drone market is on a few suppliers, and whether that is changing",
    "Knowing which suppliers have delivered drones to each side of an active war",
    "Seeing what open, photo-confirmed records show about delivered platforms in that war, and what they leave out",
]


@st.cache_data(show_spinner=False)
def load_data(name: str, path: str) -> pd.DataFrame:
    return load(name, Path(path))


def data_path(name: str) -> Path:
    sample, processed = DATASETS[name]
    sample_mode = os.getenv("DASHBOARD_SAMPLE_MODE", "0") == "1"
    if sample_mode or not processed.exists():
        return sample
    return processed


sipri = load_data("sipri_deliveries", str(data_path("sipri_deliveries")))
oryx = load_data("oryx_drone_losses", str(data_path("oryx_drone_losses")))
match = load_data("platform_match", str(data_path("platform_match")))

st.set_page_config(page_title="Military drones: from global supply to the battlefield", layout="wide")
st.title("From global supply to the battlefield: military drones, 2010-2025")
st.markdown(f"**Question:** {QUESTION}")
st.markdown(f"**Audience:** {AUDIENCE}, who need a sourced, neutral picture for:\n\n"
            + "\n".join(f"- {task}" for task in AUDIENCE_TASKS))
st.markdown(
    f"""
**Data coverage**

- **Supply:** {len(sipri):,} delivery records (one per deal and delivery year) of {sipri['supplier'].nunique()}
  suppliers to {sipri['recipient'].nunique()} recipients, delivery years {FIRST_YEAR} to {LAST_YEAR}, from the SIPRI
  Arms Transfers Database.
- **Losses:** {int(oryx['n_items'].sum())} combat drones that Oryx lists with photo or video evidence as lost by
  Russia ({int(oryx.loc[oryx['side'] == 'Russia', 'n_items'].sum())}) or Ukraine
  ({int(oryx.loc[oryx['side'] == 'Ukraine', 'n_items'].sum())}) from 24 February 2022 to the pages retrieved on
  8 October 2026.
- **Link between them:** {len(match)} platforms appear in both sources.
"""
)
st.info(
    """
### How to read this dashboard

- **Three separate counts:** SIPRI trend-indicator values (TIV) and SIPRI units describe deliveries. Oryx
  vehicles describe documented losses. Each view presents one count at a time.
- **Trend-indicator value (TIV):** SIPRI's index of the military capability transferred, which is a different measure from a price, a sales value or an amount of money.
- **Neutral description:** this page describes suppliers and recorded losses and leaves ratings, recommendations,
  warnings, responsibility for any loss and harm to people unassessed.
"""
)
with st.expander("What does this question mean?"):
    st.markdown(
        """
**Military drones:** in SIPRI's data, unmanned aircraft of at least 150 kg, plus loitering munitions and one-way
attack drones, which SIPRI records with missiles. The dashboard groups SIPRI's weapon descriptions into four types:
armed, reconnaissance (including "(armed) reconnaissance" and maritime patrol), loitering munition and one-way
attack.

**Supplier mix and concentration:** each supplier's share of the delivered TIV, the share of the three largest
suppliers, and the Herfindahl-Hirschman index (HHI), the sum of the squared shares in %, which runs from near 0 (many
equal suppliers) to 10,000 (one supplier).

**Combat drones documented as lost:** the Oryx category "Unmanned Combat Aerial Vehicles", which lists each lost
vehicle with a link to a photo or video. It excludes loitering munitions, one-way attack drones and small drones.

**Supply period, 2010 to 2025:** SIPRI's drone deliveries before 2010 are few (about 10% of the drone TIV of 2000-2025), come
mainly from one supplier, and include almost no armed drones crossing borders. Shares in those years would rest on
very few deals. 2025 is the latest delivery year in SIPRI's data.

**War period, 2022 to 2025:** the full-scale invasion of Ukraine began on 24 February 2022
([President of Russia, 2022](http://en.kremlin.ru/events/president/news/67843)), and Oryx's lists start on that day.
The dashboard describes supply and recorded equipment losses only.
"""
    )

with st.expander("Jump to a view"):
    st.markdown("\n".join(f"{i}. [{title}](#view-{i})" for i, title in enumerate(VIEW_TITLES, start=1))
                + "\n- [Data, methods and limitations](#data-methods)")

render_headline(sipri, oryx, match)

with st.container(key="supplier_market", border=True):
    render_supplier_market(sipri)

with st.container(key="war_flows", border=True):
    render_war_flows(sipri)

with st.container(key="documented_losses", border=True):
    render_losses(oryx, sipri)

with st.container(key="platform_match", border=True):
    render_platform_match(match)

uncertain = sipri.drop_duplicates("deal_row_id")["delivery_uncertain"]
counts = pd.DataFrame({
    "Dataset": ["SIPRI drone deliveries", "Oryx combat-drone losses", "Platform match"],
    "Records": [len(sipri), len(oryx), len(match)],
    "Missing values": [int(sipri.drop(columns="sipri_comment").isna().sum().sum()),
                       int(oryx.isna().sum().sum()), int(match.isna().sum().sum())],
})

st.subheader("Data, methods and limitations", anchor="data-methods")
st.caption("Select a heading below to open or close its section.")

with st.expander("**Sources**"):
    st.markdown(
        f"""
- **{SOURCES['sipri'][0]}**, {SOURCES['sipri'][1]},
  [sipri.org/databases/armstransfers](https://www.sipri.org/databases/armstransfers),
  DOI [10.55163/SAFC1241](https://doi.org/10.55163/SAFC1241). The analyst exported the trade register for delivery
  years 2000 to 2025 on 8 October 2026 (database updated on 9 March 2026) and kept the drone deals. © SIPRI.
  SIPRI's terms allow non-commercial use with attribution. Commercial use must be licensed by SIPRI.
- **{SOURCES['oryx_russia'][0]}** and **{SOURCES['oryx_ukraine'][0]}**, {SOURCES['oryx_russia'][1]},
  [oryxspioenkop.com](https://www.oryxspioenkop.com/2022/02/attack-on-europe-documenting-equipment.html),
  retrieved on 8 October 2026. The pages state no licence. The dashboard keeps only counts, status labels and the
  links to Oryx's evidence, and leaves the images out.
"""
    )
    st.table(counts)

with st.expander("**Methods**"):
    st.markdown(
        """
- **Deliveries by year:** SIPRI gives each deal's number delivered and its years of delivery. The acquisition
  notebook splits the number and the TIV equally across those years, so a single year's value is approximate.
- **Drone types:** SIPRI's weapon description is mapped to four types (see "What does this question mean?").
- **Shares and concentration:** supplier shares use delivered TIV. The HHI is the sum of the squared supplier shares
  in % over all suppliers in the selected years. Blocks of years: 2010-2014, 2015-2019 and 2020-2025 (six years, so
  compare shares and averages per year, and leave the totals aside).
- **Oryx losses:** the rows of the category "Unmanned Combat Aerial Vehicles" for Russia and Ukraine, one row per
  listed item or group of items, with Oryx's status (destroyed, damaged, captured).
- **Platform match:** a hand-made table in `drone_src/data.py` links a SIPRI deal to an Oryx system when the designation is
  the same or a SIPRI comment names the Oryx designation (Searcher-2 assembled in Russia as Forpost).
- **Validation:** the pipeline stops when a column is missing, a key repeats, a delivery year lies outside 2010-2025,
  units or TIV are zero or negative, a weapon description lacks a drone type, the Oryx item rows differ from the
  category totals printed by Oryx (Russia 25, Ukraine 29), or the platform match differs from a rebuild.
"""
    )

with st.expander("**Limitations**"):
    st.markdown(
        """
- **Different counts:** TIV, units and Oryx vehicles measure different things and stay separate.
- **TIV:** an index of military capability, which is a different measure from money. It values large armed drones far above small ones.
- **Coverage of SIPRI:** major arms only. Small commercial drones, domestic production and unidentified transfers are
  missing. Ukraine's large domestic drone production falls outside the data.
- **Coverage of Oryx:** combat drones only, with visual evidence only, so it forms a sample of visually confirmed records and excludes the drones
  used in the largest numbers (one-way attack drones and loitering munitions).
- **Uncertainty:** SIPRI marks most drone deals' delivery numbers as uncertain, and the split by year is an
  approximation.
- **Causation and performance:** a delivered platform that appears in a loss list is shown side by side. The
  data leave open how often a platform is lost, why, or by whom.
- **Scope of the dashboard:** the legality, purpose and use of any transfer stay unassessed.
- **Terms of use of the sources:** SIPRI allows non-commercial use with attribution. The Oryx pages carry no open
  licence such as Creative Commons, so standard copyright applies, and automated scraping, bulk extraction or
  commercial republication would normally need permission from the authors, Stijn Mitzer and Joost Oliemans. This
  dashboard is an academic coursework project that credits both sources and keeps only counts, status labels and
  links to Oryx's evidence. If a publisher asks for its data to be removed, the data will be deleted.
"""
    )

with st.expander("**Missing observations**"):
    st.markdown(
        f"""
All required values are present in the three datasets (table under Sources). The SIPRI comment column is empty without a SIPRI comment. SIPRI marks the delivery numbers of {int(uncertain.sum())} of the {len(uncertain)} drone deals with
deliveries in {FIRST_YEAR}-{LAST_YEAR} as uncertain (column `delivery_uncertain`). These records stay in the data with a flag. Oryx lists each item without a date, so the losses stay unplaced in time.
"""
    )
