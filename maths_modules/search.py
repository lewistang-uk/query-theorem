"""Rank catalog results against a natural-language phrase using TF-IDF.

The index is built in memory from the catalog itself, so every module is
searchable and the index can never drift out of sync with its catalog.
"""

import math
import re
from collections import Counter
from functools import lru_cache
from typing import Dict, Iterable, List, Tuple

from .catalog import ModuleCatalog, Result
from .errors import InvalidQueryError


TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
DEFAULT_LIMIT = 10

# How many times each field counts towards a result's term frequencies. A
# result's name is the strongest signal of what it is about; the chapter title
# gives topical context without dominating.
NAME_WEIGHT = 3
DESCRIPTION_WEIGHT = 1
CHAPTER_TITLE_WEIGHT = 1

STOPWORDS = frozenset(
    """
    a about all an and any are as at be by can do does each every for from has
    have how if in into is it its me of on or show some such than that the
    their then there these this those to under what when where which while who
    why with
    """.split()
)

IRREGULAR_FORMS = {
    "bases": "basis",
    "indices": "index",
    "matrices": "matrix",
    "vertices": "vertex",
}


def _normalize(token: str) -> str:
    """Map simple plural forms onto their singular so they match."""
    if token in IRREGULAR_FORMS:
        return IRREGULAR_FORMS[token]
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 3 and token.endswith("s") and not token.endswith(
        ("ss", "us", "is")
    ):
        return token[:-1]
    return token


def tokenize(text: str) -> List[str]:
    """Split text into normalized search terms, dropping stopwords."""
    return [
        _normalize(token)
        for token in TOKEN_PATTERN.findall(text.lower())
        if len(token) > 1 and token not in STOPWORDS
    ]


def _weighted_terms(fields: Iterable[Tuple[str, int]]) -> Counter:
    terms = Counter()  # type: Counter
    for text, weight in fields:
        for token in tokenize(text):
            terms[token] += weight
    return terms


def _unit_vector(
    terms: Counter, idf_weights: Dict[str, float]
) -> Dict[str, float]:
    """Return an L2-normalized TF-IDF vector with sublinear term frequency."""
    vector = {
        term: (1 + math.log(count)) * idf_weights[term]
        for term, count in terms.items()
        if term in idf_weights
    }
    norm = math.sqrt(sum(weight * weight for weight in vector.values()))
    if not norm:
        return {}
    return {term: weight / norm for term, weight in vector.items()}


class SearchIndex:
    """TF-IDF index over the results of one module catalog."""

    def __init__(self, catalog: ModuleCatalog) -> None:
        self._results = catalog.results
        documents = [
            _weighted_terms(
                (
                    (result.name, NAME_WEIGHT),
                    (result.description, DESCRIPTION_WEIGHT),
                    (chapter.title, CHAPTER_TITLE_WEIGHT),
                )
            )
            for chapter in catalog.chapters
            for result in chapter.results
        ]
        document_frequencies = Counter(
            term for document in documents for term in document
        )
        document_count = len(documents)
        self._idf_weights = {
            term: math.log((1 + document_count) / (1 + frequency)) + 1
            for term, frequency in document_frequencies.items()
        }
        self._vectors = [
            _unit_vector(document, self._idf_weights) for document in documents
        ]

    def search(
        self, phrase: str, limit: int = DEFAULT_LIMIT
    ) -> List[Tuple[float, Result]]:
        """Return up to ``limit`` (similarity, result) pairs, best first."""
        query = _unit_vector(Counter(tokenize(phrase)), self._idf_weights)
        if not query:
            return []
        scored = []
        for result, vector in zip(self._results, self._vectors):
            similarity = sum(
                weight * vector.get(term, 0.0) for term, weight in query.items()
            )
            if similarity > 0:
                scored.append((similarity, result))
        # Stable sort keeps catalog order among equal scores.
        scored.sort(key=lambda item: item[0], reverse=True)
        return scored[:limit]


@lru_cache(maxsize=None)
def build_index(catalog: ModuleCatalog) -> SearchIndex:
    """Return a cached search index for a catalog."""
    return SearchIndex(catalog)


def search_catalog(
    catalog: ModuleCatalog, phrase: str, limit: int = DEFAULT_LIMIT
) -> List[Tuple[float, Result]]:
    """Rank a catalog's results by TF-IDF similarity to a phrase."""
    if not phrase.strip():
        raise InvalidQueryError("A natural-language search phrase cannot be empty.")
    if limit < 1:
        raise InvalidQueryError("The result limit must be at least 1.")
    return build_index(catalog).search(phrase, limit)
