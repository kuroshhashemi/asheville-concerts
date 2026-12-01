"""Retired Streamlit entry point. Preserve links from previously sent digests."""
from urllib.parse import urlencode

import streamlit as st

st.set_page_config(page_title="Asheville Soundcheck has moved")
destination = "https://asheville-soundcheck-preview.vercel.app/"
token = st.query_params.get("unsubscribe")
st.title("Asheville Soundcheck has moved")
if token:
    st.link_button("Continue to unsubscribe", destination + "?" + urlencode({"unsubscribe": token}))
    st.link_button("Open Asheville Soundcheck", destination)
else:
    st.link_button("Open Asheville Soundcheck", destination, type="primary")
