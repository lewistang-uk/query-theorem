"""Rank catalog results against a natural-language phrase using TF-IDF.

The index is built in memory from the catalog itself, so every module is
searchable and the index can never drift out of sync with its catalog.

How ranking works, in brief:

1. Each result becomes a "document": the words of its name, description and
   chapter title, with stopwords removed and plurals folded to the singular.
2. Each word gets an IDF (inverse document frequency) weight: words found in
   few results weigh more than words found in many.
3. Each document becomes a vector of word weights, (1 + log count) * IDF,
   scaled to length 1.
4. The search phrase is turned into a vector the same way, and each result's
   score is the cosine similarity between the two vectors: 0 when they share
   no words, approaching 1 as they use the same rare words.
"""

import math
import re
from collections import Counter
from functools import lru_cache
from typing import Dict, Iterable, List, Tuple

from .catalog import ModuleCatalog, Result
from .errors import InvalidQueryError
from .latex import strip_latex_commands
from .synonyms import ABBREVIATIONS, ALTERNATIVE_PHRASES, fold_spelling


# A token is a run of letters or digits; everything else (spaces, hyphens,
# brackets) separates tokens. Text is lowercased before matching.
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
# How many results a search returns unless the caller asks otherwise.
DEFAULT_LIMIT = 10

# How many times each field counts towards a result's term frequencies. A
# result's name is the strongest signal of what it is about; the chapter title
# gives topical context without dominating.
NAME_WEIGHT = 3
DESCRIPTION_WEIGHT = 1
CHAPTER_TITLE_WEIGHT = 1

# Common words that say nothing about a result's topic. Without this list,
# words like "the" and "of" give almost every result a small positive score.
STOPWORDS = frozenset(
    """
    a about all an and any are as at be by can do does each every for from has
    have how if in into is it its me of on or show some such than that the
    their then there these this those to under what when where which while who
    why with
    """.split()
)

# Plurals the suffix rules in _normalize would get wrong ("matrices" would
# otherwise become "matrice").
IRREGULAR_FORMS = {
    "bases": "basis",
    "indices": "index",
    "matrices": "matrix",
    "vertices": "vertex",
}


def _normalize(token: str) -> str:
    """Fold plurals and spelling variants so that they match.

    This is deliberately crude; it only needs to map a word's forms to the
    same token, not to produce real English. For example, "series" becomes
    "sery", but so does every other "series". British and American
    spellings are folded together by ``synonyms.fold_spelling``.
    """
    return fold_spelling(_singular(token))


def _singular(token: str) -> str:
    """Map simple plural forms onto their singular."""
    if token in IRREGULAR_FORMS:
        return IRREGULAR_FORMS[token]
    # "properties" -> "property". The length check stops short words such as
    # "ties" from becoming "ty".
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    # "eigenvalues" -> "eigenvalue". Words ending in -ss, -us or -is are
    # usually singular ("class", "modulus", "basis"), so keep their "s".
    if len(token) > 3 and token.endswith("s") and not token.endswith(
        ("ss", "us", "is")
    ):
        return token[:-1]
    return token


def tokenize(text: str) -> List[str]:
    """Split text into normalized search terms, dropping stopwords.

    Single characters are dropped too: in these catalogs they are almost
    always variable names (T, V, W) that match unrelated results. LaTeX
    commands are removed first, so ``\\mathbf`` and ``\\frac`` are not terms.
    """
    return [
        _normalize(token)
        for token in TOKEN_PATTERN.findall(strip_latex_commands(text).lower())
        if len(token) > 1 and token not in STOPWORDS
    ]


@lru_cache(maxsize=None)
def _query_synonyms() -> Tuple[Dict[str, List[str]], List[Tuple[Tuple[str, ...], List[str]]]]:
    """Return the synonym tables with every word tokenized like a query.

    Tokenizing them once means a key such as "orthogonalisation" is matched
    in its folded form, exactly as it appears among a query's terms.
    """
    abbreviations = {
        _normalize(short): tokenize(meaning) for short, meaning in ABBREVIATIONS.items()
    }
    phrases = [
        (tuple(tokenize(" ".join(words))), tokenize(alternative))
        for words, alternative in ALTERNATIVE_PHRASES.items()
    ]
    return abbreviations, phrases


def expand_query(terms: List[str]) -> List[str]:
    """Add what a query's abbreviations and alternative names stand for.

    ``terms`` is a tokenized query. The original terms are kept and the
    expansions appended, so "clt" becomes "clt central limit theorem".
    """
    abbreviations, phrases = _query_synonyms()
    expanded = list(terms)
    for term in terms:
        expanded.extend(abbreviations.get(term, []))
    for words, alternative in phrases:
        length = len(words)
        if any(
            tuple(terms[start : start + length]) == words
            for start in range(len(terms) - length + 1)
        ):
            expanded.extend(alternative)
    return expanded


def _weighted_terms(fields: Iterable[Tuple[str, int]]) -> Counter:
    """Count the terms in several (text, weight) fields.

    Each occurrence of a term adds the weight of the field it appears in, so
    a word in a result's name (weight 3) counts three times as much as the
    same word in its description.
    """
    terms = Counter()  # type: Counter
    for text, weight in fields:
        for token in tokenize(text):
            terms[token] += weight
    return terms


def _unit_vector(
    terms: Counter, idf_weights: Dict[str, float]
) -> Dict[str, float]:
    """Return an L2-normalized TF-IDF vector with sublinear term frequency.

    The vector is a dict from term to weight. A term missing from ``idf_weights`` appears in no result, so it can
    never contribute to a match and is dropped. Returns an empty dict when no
    known terms remain.
    """
    # 1 + log(count) is "sublinear" term frequency: a word used five times
    # counts for more than one used once, but not five times as much.
    vector = {
        term: (1 + math.log(count)) * idf_weights[term]
        for term, count in terms.items()
        if term in idf_weights
    }
    # Scale to length 1 so long descriptions do not win just by containing
    # more words. With both vectors at length 1, their dot product is the
    # cosine similarity.
    norm = math.sqrt(sum(weight * weight for weight in vector.values()))
    if not norm:
        return {}
    return {term: weight / norm for term, weight in vector.items()}


class SearchIndex:
    """TF-IDF index over the results of one module catalog.

    Building the index does all the work that does not depend on the query:
    each result's vector and each term's IDF weight. A search then only has
    to score the query against the stored vectors.
    """

    def __init__(self, catalog: ModuleCatalog) -> None:
        # ``_results[i]`` and ``_vectors[i]`` describe the same result.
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
        # How many results contain each term at least once (iterating over a
        # Counter yields each of its keys once).
        document_frequencies = Counter(
            term for document in documents for term in document
        )
        document_count = len(documents)
        # Smoothed IDF, as in scikit-learn: the +1s keep the weight positive
        # and finite even for a term that appears in every result.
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
        query = _unit_vector(Counter(expand_query(tokenize(phrase))), self._idf_weights)
        # Nothing to match on: the phrase was all stopwords or unknown words.
        if not query:
            return []
        scored = []
        for result, vector in zip(self._results, self._vectors):
            # Cosine similarity: only terms in both vectors contribute, so
            # sum over the (short) query rather than the whole result vector.
            similarity = sum(
                weight * vector.get(term, 0.0) for term, weight in query.items()
            )
            # Results sharing no terms with the query are not shown at all.
            if similarity > 0:
                scored.append((similarity, result))
        # Stable sort keeps catalog order among equal scores.
        scored.sort(key=lambda item: item[0], reverse=True)
        return scored[:limit]


@lru_cache(maxsize=None)
def build_index(catalog: ModuleCatalog) -> SearchIndex:
    """Return a cached search index for a catalog.

    The cache key is the catalog itself. Catalogs compare by content, so a
    catalog loaded again from an unchanged file reuses the existing index,
    while an edited catalog gets a new one.
    """
    return SearchIndex(catalog)


def search_catalog(
    catalog: ModuleCatalog, phrase: str, limit: int = DEFAULT_LIMIT
) -> List[Tuple[float, Result]]:
    """Rank a catalog's results by TF-IDF similarity to a phrase.

    Returns up to ``limit`` (similarity, result) pairs, best match first.
    Raises ``InvalidQueryError`` for an empty phrase or a limit below 1.
    """
    if not phrase.strip():
        raise InvalidQueryError("A natural-language search phrase cannot be empty.")
    if limit < 1:
        raise InvalidQueryError("The result limit must be at least 1.")
    return build_index(catalog).search(phrase, limit)


def search_modules(
    catalogs: Iterable[ModuleCatalog], phrase: str, limit: int = DEFAULT_LIMIT
) -> List[Tuple[ModuleCatalog, List[Tuple[float, Result]]]]:
    """Search several catalogs, grouping the matches by catalog.

    Returns (catalog, matches) pairs for the catalogs with any match, each
    with up to ``limit`` matches as ``search_catalog`` returns them. The
    groups are ordered by their best similarity. Scores are only compared
    that loosely because each catalog has its own IDF weights, so the same
    score means slightly different things in different catalogs.
    """
    groups = [(catalog, search_catalog(catalog, phrase, limit)) for catalog in catalogs]
    groups = [(catalog, matches) for catalog, matches in groups if matches]
    # Stable sort keeps catalog order among equal best scores.
    groups.sort(key=lambda group: group[1][0][0], reverse=True)
    return groups
