"""Inline LaTeX in catalog text.

Catalog names and descriptions may contain inline math between single dollar
signs, as in ``$\\nabla\\cdot\\mathbf{A}$``. Every ``$`` is a delimiter, so a
catalog cannot contain a literal dollar sign; ``check_math`` rejects text whose
dollar signs do not pair up.

The web app renders math with KaTeX; the command line prints the LaTeX
source. Search ignores LaTeX commands, so words such as ``mathbf`` and
``frac`` never become search terms.
"""

import re
from typing import List, Tuple

# One inline math segment: a dollar sign, at least one other character, and
# the next dollar sign.
MATH_SEGMENT = re.compile(r"\$[^$]+\$")
# A LaTeX command such as \nabla or \frac. Its arguments ({...}) are kept, so
# \operatorname{curl} still contributes the word "curl" to search.
LATEX_COMMAND = re.compile(r"\\[A-Za-z]+")


def split_math(text: str) -> List[Tuple[bool, str]]:
    """Split text into (is_math, segment) pairs, in order.

    Math segments keep their dollar signs. Empty text segments are left out.
    """
    parts: List[Tuple[bool, str]] = []
    position = 0
    for match in MATH_SEGMENT.finditer(text):
        if match.start() > position:
            parts.append((False, text[position:match.start()]))
        parts.append((True, match.group()))
        position = match.end()
    if position < len(text):
        parts.append((False, text[position:]))
    return parts


def check_math(text: str) -> None:
    """Raise ``ValueError`` unless every ``$`` in text opens or closes math.

    This catches a missing closing dollar sign, which would otherwise make
    the rest of the description render as math.
    """
    leftover = MATH_SEGMENT.sub("", text)
    if "$" in leftover:
        raise ValueError("has an unmatched '$' (math must be written as $...$)")


def strip_latex_commands(text: str) -> str:
    """Remove LaTeX command names, keeping everything else."""
    return LATEX_COMMAND.sub(" ", text)
