import re
import shlex
import sys
from pathlib import Path

import streamlit as st


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from query_statement import query_module, search_by_phrase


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
        parts = shlex.split(query)
        if not parts:
            raise ValueError("Enter a module number and a query.")

        if len(parts) > 1 and parts[1] in ("-m", "--match"):
            if len(parts) < 3:
                raise ValueError(
                    'Use natural-language search as: 50003 -m "your phrase".'
                )
            result = search_by_phrase(
                parts[0], " ".join(parts[2:]), show_similarity=False
            )
        elif any(part in ("-m", "--match") for part in parts[1:]):
            raise ValueError(
                'Use natural-language search as: 50003 -m "your phrase".'
            )
        else:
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
