"""Reusable catalogs, lookups and search for mathematics modules."""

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
from .formatting import format_catalog, format_items, format_result
from .query import Query, lookup, parse_query, run_query
from .search import search_catalog

__all__ = [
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
    "format_result",
    "load_catalog",
    "load_module",
    "lookup",
    "parse_query",
    "run_query",
    "search_catalog",
]
