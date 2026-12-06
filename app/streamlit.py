import re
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
    if not parts:
        st.error(
            "Enter a module number, optionally followed by chapter or result numbers."
        )
    else:
        try:
            result = query_module(parts[0], *parts[1:])
        except (FileNotFoundError, KeyError, ValueError) as error:
            st.error(str(error))
        else:
            # Separate result entries with a blank line.
            result = re.sub(r"\n(?=  [A-Za-z]+ \d)", "\n\n", result)
            # Bold each chapter title.
            result = re.sub(
                r"(?m)^(Chapter \d+: )(.+)$",
                r"\1**\2**",
                result,
            )
            # Bold each named result.
            result = re.sub(
                r"(?m)^(  )?([A-Za-z]+ \d+(?:\.\d+)? \()([^)]+)(\):)",
                r"\1\2**\3**\4",
                result,
            )
            # Preserve single line breaks when rendering Markdown.
            result = re.sub(r"(?<!\n)\n(?!\n)", "  \n", result)
            st.markdown(result)
