"""Spelling variants, abbreviations and alternative names for search.

Two kinds of equivalence, applied at different points:

- Spellings are folded in every token, in the catalogs and in queries
  alike, so "diagonalisable" and "diagonalizable" become the same term. The
  rules are crude on purpose ("otherwise" becomes "otherwize"), which does
  no harm because both sides of every comparison are folded the same way.
- Abbreviations and alternative names only expand queries: a query word
  "clt" also searches for "central limit theorem". The original word is
  kept, so an abbreviation a catalog does use (such as MGF) still matches.
"""

import re
from typing import Dict, Tuple

# British -ise, -isation, -yse spellings and -our and -tre endings.
_SPELLING_RULES = (
    (re.compile(r"is(e|ed|es|ing|ation|able|er)$"), r"iz\1"),
    (re.compile(r"yse$"), "yze"),
    (re.compile(r"our"), "or"),
    (re.compile(r"tre$"), "ter"),
)

# Misspellings people commonly type, mapped to the catalogs' spelling. Keys
# are single words, as search splits text at hyphens and spaces.
MISSPELLINGS = {
    "schwartz": "schwarz",
    "weierstrauss": "weierstrass",
    "cauchey": "cauchy",
    "jordon": "jordan",
}

# Query words and what they stand for. Keys are single search terms (after
# lowercasing and plural folding, so "mgfs" finds "mgf"). "|" separates the
# meanings of an abbreviation with several. A result must contain every word
# of one meaning (or the abbreviation itself) to match it.
ABBREVIATIONS: Dict[str, str] = {
    # Kinds of result
    "thm": "theorem",
    "prop": "proposition",
    "defn": "definition",
    "def": "definition",
    "lem": "lemma",
    "cor": "corollary",
    # Analysis
    "ivt": "intermediate value theorem",
    "evt": "extreme value theorem",
    "mvt": "mean value theorem",
    "ift": "inverse function theorem | implicit function theorem",
    "bw": "bolzano weierstrass",
    "hb": "heine borel",
    "ftc": "fundamental theorem calculus",
    # Linear algebra
    "fta": "fundamental theorem algebra",
    "jcf": "jordan canonical form",
    "jnf": "jordan canonical form",
    "rcf": "rational canonical form",
    "gcd": "greatest common divisor",
    "lcm": "least common multiple",
    "ch": "cayley hamilton",
    # Calculus and differential equations
    "ode": "ordinary differential equation",
    "pde": "partial differential equation",
    "ivp": "initial value problem",
    "el": "euler lagrange",
    # Probability and statistics
    "clt": "central limit theorem",
    "lln": "law large numbers",
    "wlln": "weak law large numbers",
    "slln": "strong law large numbers",
    "mgf": "moment generating function",
    "pgf": "probability generating function",
    "pdf": "probability density function",
    "pmf": "probability mass function",
    "cdf": "cumulative distribution function",
    "iid": "independent identically distributed",
    "mle": "maximum likelihood estimator",
}

# Alternative names for several-word terms: whenever the words on the left
# appear together in a query, the words on the right are searched as well.
ALTERNATIVE_PHRASES: Dict[Tuple[str, ...], str] = {
    ("normal", "form"): "canonical form",
    ("schur", "decomposition"): "triangularisation",
    ("gram", "schmidt", "orthogonalisation"): "gram schmidt process",
}


def fold_spelling(token: str) -> str:
    """Return the one spelling used for a token in the search index."""
    token = MISSPELLINGS.get(token, token)
    for pattern, replacement in _SPELLING_RULES:
        token = pattern.sub(replacement, token)
    return token
