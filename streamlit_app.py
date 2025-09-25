import streamlit as st
import folium
from streamlit_folium import st_folium

# Load your HTML maps
st.title("Te Tai Tonga Election Results Map")

st.markdown("### Candidate Vote Map")
with open("ttt_candidate_map.html", "r", encoding="utf-8") as f:
    candidate_map_html = f.read()
st.components.v1.html(candidate_map_html, height=600)

st.markdown("### Party Vote Map")
with open("ttt_party_map.html", "r", encoding="utf-8") as f:
    party_map_html = f.read()
st.components.v1.html(party_map_html, height=600)
