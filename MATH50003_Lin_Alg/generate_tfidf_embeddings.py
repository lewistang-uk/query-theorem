"""Generate TF-IDF vectors for the MATH 50003 linear algebra statements."""

import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parent.parent
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from maths_modules.catalog import load_catalog


MODULE_DIRECTORY = Path(__file__).resolve().parent
TOKEN_PATTERN = re.compile(r"(?u)\b\w\w+\b")


def build_embeddings(results):
    """Build normalized sparse TF-IDF vectors for result descriptions."""
    tokenized_descriptions = [
        TOKEN_PATTERN.findall(result.description.lower()) for result in results
    ]
    vocabulary = sorted(
        {token for tokens in tokenized_descriptions for token in tokens}
    )
    vocabulary_indices = {
        token: index for index, token in enumerate(vocabulary)
    }
    document_frequencies = Counter(
        token
        for tokens in tokenized_descriptions
        for token in set(tokens)
    )
    document_count = len(results)
    idf_weights = [
        math.log((1 + document_count) / (1 + document_frequencies[token])) + 1
        for token in vocabulary
    ]

    statements = []
    for result, tokens in zip(results, tokenized_descriptions):
        term_frequencies = Counter(tokens)
        weighted_terms = [
            (
                vocabulary_indices[token],
                term_frequencies[token] * idf_weights[vocabulary_indices[token]],
            )
            for token in term_frequencies
        ]
        norm = math.sqrt(sum(weight * weight for _, weight in weighted_terms))
        vector = (
            [[index, weight / norm] for index, weight in sorted(weighted_terms)]
            if norm
            else []
        )
        statements.append({"number": result.number, "vector": vector})

    return {
        "schema_version": 1,
        "method": "tf-idf",
        "source_field": "description",
        "token_pattern": TOKEN_PATTERN.pattern,
        "term_frequency": "raw",
        "inverse_document_frequency": "smooth",
        "normalization": "l2",
        "document_count": document_count,
        "vocabulary": vocabulary,
        "idf_weights": idf_weights,
        "statements": statements,
    }


def main():
    catalog = load_catalog(MODULE_DIRECTORY / "catalog.json")
    embeddings = build_embeddings(catalog.results)
    output_path = MODULE_DIRECTORY / "tfidf_embeddings.json"
    output_path.write_text(
        json.dumps(embeddings, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
