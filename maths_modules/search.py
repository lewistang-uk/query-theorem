"""Rank catalog results against a natural-language phrase using TF-IDF.

The index is built in memory from the catalog itself, so every module is
searchable and the index can never drift out of sync with its catalog.

How ranking works, in brief:

1. Each result becomes a "document": the words of its kind, name,
   description and chapter title, with stopwords removed and plurals folded
   to the singular.
2. Each word gets an IDF (inverse document frequency) weight: words found in
   few results weigh more than words found in many.
3. Each document becomes a vector of word weights, (1 + log count) * IDF,
   scaled to length 1.
4. The search phrase is turned into a vector the same way, and each result's
   score is the cosine similarity between the two vectors: 0 when they share
   no words, approaching 1 as they use the same rare words.
5. Words that only say what kind of result something is ("theorem",
   "lemma") weigh little in a query, and a result must match at least one
   other query word to be shown; for an abbreviation, that means the
   abbreviation itself or every word it stands for. So "spectral theorem" finds only results
   about spectra, with the theorems among them first, rather than every
   theorem in the module.
6. Among the results shown, those of a kind the query names ("theorem")
   come first.
7. A result whose kind and name contain every word of the query (as typed,
   before abbreviations are expanded) comes before all the others, the
   closest name first, so typing a result's name finds it first.
"""

import math
import re
from collections import Counter
from functools import lru_cache
from typing import Dict, Iterable, List, Optional, Tuple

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
KIND_WEIGHT = 1

# Words that name a kind of result rather than a topic. In a query with
# other words, they only break ties between results matching those words:
# their weight is scaled by GENERIC_QUERY_WEIGHT, and a result matching
# nothing but them is left out. A query made only of them ("lemma") is
# ranked normally.
GENERIC_WORDS = """
    theorem lemma proposition corollary definition remark example result
    law rule principle formula statement fact
"""
GENERIC_QUERY_WEIGHT = 0.5

# Added to the score of a result of a kind the query names ("theorem"), so
# among the results about the topic, those of that kind come first. Most
# topic matches score between 0.2 and 0.7, so this usually lifts them all.
KIND_MATCH_BONUS = 0.5

# Added to the score of a result whose name contains every query word. Cosine
# similarity is at most 1, so these results always come first.
NAME_MATCH_BONUS = 1.0
# Further added in proportion to how much of the name the query words make
# up, so among those results the closest name comes first: "metric space"
# finds "Metric space" before "Open set in a metric space".
NAME_CLOSENESS_BONUS = 1.0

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
    "formulae": "formula",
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
def generic_terms() -> frozenset:
    """Return ``GENERIC_WORDS`` tokenized, as they appear among query terms."""
    return frozenset(tokenize(GENERIC_WORDS))


@lru_cache(maxsize=None)
def _query_synonyms() -> Tuple[
    Dict[str, List[List[str]]], List[Tuple[Tuple[str, ...], List[str]]]
]:
    """Return the synonym tables with every word tokenized like a query.

    Tokenizing them once means a key such as "orthogonalisation" is matched
    in its folded form, exactly as it appears among a query's terms. Each
    abbreviation maps to its meanings, each a list of terms.
    """
    abbreviations = {
        _normalize(short): [tokenize(part) for part in meaning.split("|")]
        for short, meaning in ABBREVIATIONS.items()
    }
    phrases = [
        (tuple(tokenize(" ".join(words))), tokenize(alternative))
        for words, alternative in ALTERNATIVE_PHRASES.items()
    ]
    return abbreviations, phrases


def _contains_phrase(terms: List[str], words: Tuple[str, ...]) -> bool:
    """Whether ``words`` appear together, in order, among ``terms``."""
    length = len(words)
    return any(
        tuple(terms[start : start + length]) == words
        for start in range(len(terms) - length + 1)
    )


def expand_query(terms: List[str]) -> List[str]:
    """Add what a query's abbreviations and alternative names stand for.

    ``terms`` is a tokenized query. The original terms are kept and the
    expansions appended, so "clt" becomes "clt central limit theorem".
    """
    abbreviations, phrases = _query_synonyms()
    expanded = list(terms)
    for term in terms:
        for meaning in abbreviations.get(term, []):
            expanded.extend(meaning)
    for words, alternative in phrases:
        if _contains_phrase(terms, words):
            expanded.extend(alternative)
    return expanded


def _required_words(typed: List[str]) -> List[List[frozenset]]:
    """Return the topics a query asks for, which a result must match one of.

    Each topic is a list of alternatives, and a result matches the topic if
    it contains every word of one alternative. A typed word is a topic on
    its own. An abbreviation is matched by itself or by every word of one of
    its meanings, so "mgf" is not matched by "function" alone. Generic words
    are no topic, and are left out of meanings: "clt" needs "central" and
    "limit", not "theorem".
    """
    generic = generic_terms()
    abbreviations, phrases = _query_synonyms()
    topics = []
    for term in typed:
        if term in generic:
            continue
        if term not in abbreviations:
            topics.append([frozenset([term])])
            continue
        meanings = [
            frozenset(word for word in meaning if word not in generic)
            for meaning in abbreviations[term]
        ]
        # An abbreviation for generic words alone ("thm") is generic too.
        if all(meanings):
            topics.append([frozenset([term])] + meanings)
    # An alternative name for words typed together ("triangularisation" for
    # "schur decomposition") is a topic too, matched by all of its words.
    for words, alternative in phrases:
        if _contains_phrase(typed, words):
            topics.append([frozenset(word for word in alternative if word not in generic)])
    return topics


def _kinds_asked(typed: List[str]) -> frozenset:
    """Return the generic words a query names: typed, or as a shorthand.

    The words in an abbreviation of a name ("ivt" for "intermediate value
    theorem") are not counted, as they name one result, not a kind.
    """
    generic = generic_terms()
    abbreviations, _ = _query_synonyms()
    kinds = set()
    for term in typed:
        if term in generic:
            kinds.add(term)
        meanings = abbreviations.get(term, [])
        if meanings and all(word in generic for meaning in meanings for word in meaning):
            kinds.update(word for meaning in meanings for word in meaning)
    return frozenset(kinds)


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
    terms: Counter,
    idf_weights: Dict[str, float],
    scale: Optional[Dict[str, float]] = None,
) -> Dict[str, float]:
    """Return an L2-normalized TF-IDF vector with sublinear term frequency.

    The vector is a dict from term to weight. A term missing from ``idf_weights`` appears in no result, so it can
    never contribute to a match and is dropped. ``scale`` multiplies the
    weights of the terms it names. Returns an empty dict when no known terms
    remain.
    """
    scale = scale or {}
    # 1 + log(count) is "sublinear" term frequency: a word used five times
    # counts for more than one used once, but not five times as much.
    vector = {
        term: (1 + math.log(count)) * idf_weights[term] * scale.get(term, 1.0)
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
        # A result's kind counts as part of its name here, so "jordan
        # theorem" also finds a Theorem named just "Jordan canonical form".
        self._name_terms = [
            frozenset(tokenize(result.kind + " " + result.name)) for result in self._results
        ]
        self._kind_terms = [frozenset(tokenize(result.kind)) for result in self._results]
        self._only_name_terms = [frozenset(tokenize(result.name)) for result in self._results]
        documents = [
            _weighted_terms(
                (
                    (result.kind, KIND_WEIGHT),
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
        typed = tokenize(phrase)
        terms = Counter(expand_query(typed))
        generic = generic_terms()
        topics = _required_words(typed)
        kinds_asked = _kinds_asked(typed)
        # Generic words only weigh less when there is something else to match.
        scale = {term: GENERIC_QUERY_WEIGHT for term in terms if term in generic} if topics else {}
        query = _unit_vector(terms, self._idf_weights, scale)
        # Nothing to match on: the phrase was all stopwords or unknown words.
        if not query:
            return []
        scored = []
        for result, vector, name_terms, kind_terms, only_name_terms in zip(
            self._results,
            self._vectors,
            self._name_terms,
            self._kind_terms,
            self._only_name_terms,
        ):
            # A result must match one of the topics asked for: matching only
            # "theorem", or "function" from "moment generating function",
            # says nothing about the topic. In a module where no result has
            # the topic's words, nothing matches.
            if topics and not any(
                all(word in vector for word in alternative)
                for alternatives in topics
                for alternative in alternatives
            ):
                continue
            # Cosine similarity: only terms in both vectors contribute, so
            # sum over the (short) query rather than the whole result vector.
            similarity = sum(
                weight * vector.get(term, 0.0) for term, weight in query.items()
            )
            # Results sharing no terms with the query are not shown at all.
            if similarity > 0 and typed and name_terms.issuperset(typed):
                closeness = (
                    len(only_name_terms.intersection(typed)) / len(only_name_terms)
                    if only_name_terms
                    else 0.0
                )
                similarity += NAME_MATCH_BONUS + NAME_CLOSENESS_BONUS * closeness
            if similarity > 0 and kind_terms & kinds_asked:
                similarity += KIND_MATCH_BONUS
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
