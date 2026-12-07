import sys
from pathlib import Path

import streamlit as st


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from maths_modules import QueryError, parse_query, run_query


st.set_page_config(page_title="Result lookup")
st.title("Result lookup")

with st.form("query_form"):
    query = st.text_input(
        "Query",
        placeholder='50003 12.6 12.4 or 50003 -m "cyclic decomposition"',
    )
    submitted = st.form_submit_button("Search")

if submitted:
    try:
        output = run_query(parse_query(query), markdown=True, show_similarity=False)
    except QueryError as error:
        st.error(str(error))
    else:
        st.markdown(output)
