"""Look up a numbered result using its five-digit module code."""

import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import List, Optional

from maths_modules.catalog import ModuleCatalog, REPOSITORY_ROOT, discover_modules
from maths_modules.formatting import format_all_results, format_lookup


def _find_module(module_number: str) -> ModuleCatalog:
    if re.fullmatch(r"[0-9]{5}", module_number) is None:
        raise ValueError("Module number must be exactly five digits.")

    module_prefix = "MATH{}".format(module_number)
    matches = [
        module
        for module in discover_modules(REPOSITORY_ROOT)
        if module.slug == module_prefix or module.slug.startswith(module_prefix + "_")
    ]
    if not matches:
        raise FileNotFoundError(
            "No module catalog found for module number {}.".format(module_number)
        )
    if len(matches) > 1:
        module_slugs = ", ".join(module.slug for module in matches)
        raise ValueError(
            "Module number {} matches multiple catalogs: {}.".format(
                module_number, module_slugs
            )
        )
    return matches[0]


def query_module(
    module_number: str,
    statement_number: Optional[str] = None,
    *additional_statement_numbers: str
) -> str:
    """Return formatted results for a module, chapter, or selected results."""
    catalog = _find_module(module_number)
    if statement_number is None:
        if additional_statement_numbers:
            raise ValueError(
                "A statement number is required before additional numbers."
            )
        return format_all_results(catalog)
    statement_numbers = (statement_number,) + additional_statement_numbers
    return "\n\n".join(
        format_lookup(number, catalog) for number in statement_numbers
    )


def query_statement(
    module_number: str, statement_number: str, *additional_statement_numbers: str
) -> str:
    """Return formatted information for one or more results or chapters."""
    return query_module(
        module_number, statement_number, *additional_statement_numbers
    )


def search_by_phrase(
    module_number: str, phrase: str, show_similarity: bool = True
) -> str:
    """Return catalog results ranked by TF-IDF similarity to a phrase."""
    catalog = _find_module(module_number)
    if not phrase.strip():
        raise ValueError("A natural-language search phrase cannot be empty.")

    embeddings_path = REPOSITORY_ROOT / catalog.slug / "tfidf_embeddings.json"
    if not embeddings_path.is_file():
        raise FileNotFoundError(
            "Natural-language search is not available for module {}.".format(
                module_number
            )
        )
    embeddings = json.loads(embeddings_path.read_text(encoding="utf-8"))
    if embeddings.get("schema_version") != 1 or embeddings.get("method") != "tf-idf":
        raise ValueError(
            "Unsupported TF-IDF embeddings format in {}.".format(embeddings_path)
        )

    vocabulary = embeddings["vocabulary"]
    idf_weights = embeddings["idf_weights"]
    if len(vocabulary) != len(idf_weights):
        raise ValueError(
            "TF-IDF vocabulary and IDF weights do not align in {}.".format(
                embeddings_path
            )
        )
    vocabulary_indices = {
        term: index for index, term in enumerate(vocabulary)
    }

    statement_vectors = embeddings["statements"]
    result_numbers = [result.number for result in catalog.results]
    if [statement["number"] for statement in statement_vectors] != result_numbers:
        raise ValueError(
            "TF-IDF embeddings do not match the catalog; regenerate {}.".format(
                embeddings_path
            )
        )

    token_pattern = re.compile(embeddings["token_pattern"])
    term_frequencies = Counter(token_pattern.findall(phrase.lower()))
    query_weights = {
        vocabulary_indices[term]: count * idf_weights[vocabulary_indices[term]]
        for term, count in term_frequencies.items()
        if term in vocabulary_indices
    }
    query_norm = math.sqrt(sum(weight * weight for weight in query_weights.values()))
    if not query_norm:
        return "No results found for phrase: {!r}.".format(phrase)
    query_weights = {
        index: weight / query_norm for index, weight in query_weights.items()
    }

    scored_results = []
    for statement in statement_vectors:
        similarity = sum(
            query_weights.get(index, 0.0) * weight
            for index, weight in statement["vector"]
        )
        if similarity > 0:
            scored_results.append((similarity, statement["number"]))
    scored_results.sort(key=lambda item: item[0], reverse=True)

    if not scored_results:
        return "No results found for phrase: {!r}.".format(phrase)
    return "Results for phrase {!r}:\n\n{}".format(
        phrase,
        "\n\n".join(
            (
                "Similarity: {:.3f}\n".format(similarity)
                if show_similarity
                else ""
            )
            + format_lookup(number, catalog)
            for similarity, number in scored_results
        ),
    )


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description="Look up numbered results or search by natural-language phrase."
    )
    parser.add_argument(
        "module_number",
        help="five-digit module number, for example 50001",
    )
    parser.add_argument(
        "statement_numbers",
        nargs="*",
        help="one or more result numbers (1.59) or chapter numbers (12)",
    )
    parser.add_argument(
        "-m",
        "--match",
        metavar="PHRASE",
        help="find relevant results using a natural-language phrase",
    )
    args = parser.parse_args(argv)

    if args.match is not None and args.statement_numbers:
        parser.error(
            "Natural-language phrase search cannot be combined with statement "
            "or chapter numbers."
        )

    try:
        if args.match is not None:
            result = search_by_phrase(args.module_number, args.match)
        else:
            result = query_module(args.module_number, *args.statement_numbers)
        print(result)
    except (FileNotFoundError, KeyError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
