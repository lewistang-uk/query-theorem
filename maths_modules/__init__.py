"""Reusable catalogs, lookups and search for mathematics modules.

The names below are the public API; import them from ``maths_modules``
directly. Submodules:

- ``catalog``: data classes, loading and validation, finding modules.
- ``query``: the ``Query`` type, parsing one-line queries, running them.
- ``search``: the in-memory TF-IDF search index.
- ``synonyms``: spelling variants and abbreviations for search.
- ``anki``: Anki deck export.
- ``formatting``: plain-text and Markdown output.
- ``errors``: the exceptions users can trigger.
- ``cli``: the command line.
"""

from .anki import anki_deck
from .catalog import (
    Chapter,
    ModuleCatalog,
    Result,
    discover_modules,
    find_module,
    load_catalog,
    load_module,
)
from .errors import CatalogError, InvalidQueryError, NotFoundError, QueryError
from .formatting import (
    format_catalog,
    format_items,
    format_latex,
    format_result,
    markdown_text,
)
from .query import Query, lookup, parse_query, run_query
from .search import search_catalog, search_modules

__all__ = [
    "anki_deck",
    "CatalogError",
    "Chapter",
    "InvalidQueryError",
    "ModuleCatalog",
    "NotFoundError",
    "Query",
    "QueryError",
    "Result",
    "discover_modules",
    "find_module",
    "format_catalog",
    "format_items",
    "format_latex",
    "format_result",
    "load_catalog",
    "load_module",
    "lookup",
    "markdown_text",
    "parse_query",
    "run_query",
    "search_catalog",
    "search_modules",
]
