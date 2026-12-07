"""Streamlit web interface: one text box that takes the same queries as the CLI.

Run from the repository root with ``python -m streamlit run app/streamlit.py``.
"""

import sys
from pathlib import Path

import streamlit as st


# Streamlit puts this file's folder (app/) on the import path, but not
# necessarily the repository root. Add the root so maths_modules can be found
# however the app is started.
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from maths_modules import QueryError, parse_query, run_query


st.set_page_config(page_title="Result lookup")
st.title("Result lookup")

# Inside a form, the script only reruns when the form is submitted, not on
# every change to the text box.
with st.form("query_form"):
    query = st.text_input(
        "Query",
        placeholder='50003 12.6 12.4 or 50003 -m "cyclic decomposition"',
    )
    submitted = st.form_submit_button("Search")

if submitted:
    try:
        # Markdown output escapes catalog text and bolds names and titles.
        output = run_query(parse_query(query), markdown=True, show_similarity=False)
    # Show mistakes such as an unknown number as an error box. Any other
    # exception is a bug, and Streamlit displays its traceback.
    except QueryError as error:
        st.error(str(error))
    else:
        st.markdown(output)
