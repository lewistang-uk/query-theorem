import sys
from pathlib import Path

import streamlit as st


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from query_statement import query_module


st.set_page_config(page_title="Mathematics result lookup")
st.title("Mathematics result lookup")

with st.form("query_form"):
    query = st.text_input("Query", placeholder="50003 12.6")
    submitted = st.form_submit_button("Search")

if submitted:
    parts = query.split()
    if len(parts) not in (1, 2):
        st.error(
            "Enter a module number, optionally followed by a chapter or result number."
        )
    else:
        try:
            result = query_module(parts[0], parts[1] if len(parts) == 2 else None)
        except (FileNotFoundError, KeyError, ValueError) as error:
            st.error(str(error))
        else:
            st.text(result)
