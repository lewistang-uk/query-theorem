"""Exceptions for problems a user can fix: bad input, unknown numbers, bad data.

Callers that show errors to users (the command line, the web app) catch
``QueryError`` alone, so programming errors still surface as tracebacks.
"""


class QueryError(Exception):
    """Base class for errors caused by a query or a catalog, not by a bug."""


class CatalogError(QueryError, ValueError):
    """A module catalog is malformed or internally inconsistent."""


class InvalidQueryError(QueryError, ValueError):
    """A query is malformed, for example an empty search phrase."""


class NotFoundError(QueryError, LookupError):
    """A module, chapter or result does not exist.

    This deliberately does not subclass KeyError, whose string form wraps the
    message in quotes.
    """
