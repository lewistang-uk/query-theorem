"""Render catalogs, lookups and search results as plain text or Markdown.

Every public function takes ``markdown``. Plain text is what the command line
prints. Markdown is for the web app: it bolds chapter titles and result names
and escapes catalog text, so a description such as ``T*`` is shown literally
instead of starting italics.
"""

import re
from dataclasses import dataclass
from typing import Callable, Iterable, List, Sequence, Tuple, Union

from .catalog import Chapter, ModuleCatalog, Result

Item = Union[Chapter, Result]

# Characters that can start emphasis, code, links, HTML, tables,
# strikethrough or (in Streamlit) LaTeX inside running text.
_MARKDOWN_SPECIAL = re.compile(r"([\\`*_\[\]<>#|~$])")


def _escape_markdown(text: str) -> str:
    return _MARKDOWN_SPECIAL.sub(r"\\\1", text)


@dataclass(frozen=True)
class _Style:
    escape: Callable[[str], str]
    strong: Callable[[str], str]
    line_break: str
    chapter_indent: str
    chapter_separator: str


_TEXT = _Style(
    escape=lambda text: text,
    strong=lambda text: text,
    line_break="\n",
    chapter_indent="  ",
    chapter_separator="\n",
)
_MARKDOWN = _Style(
    escape=_escape_markdown,
    strong=lambda text: "**{}**".format(_escape_markdown(text)),
    line_break="  \n",
    chapter_indent="",
    chapter_separator="\n\n",
)


def _style(markdown: bool) -> _Style:
    return _MARKDOWN if markdown else _TEXT


def _reference(result: Result, style: _Style, strong_name: bool = False) -> str:
    """Return e.g. ``Theorem 12.6 (Cyclic Decomposition Theorem)``."""
    label = style.escape(result.label)
    if not result.name:
        return label
    name = style.strong(result.name) if strong_name else style.escape(result.name)
    return "{} ({})".format(label, name)


def _result(result: Result, catalog: ModuleCatalog, style: _Style) -> str:
    if result.prerequisites:
        prerequisites = ", ".join(
            _reference(catalog.results_by_number[number], style)
            for number in result.prerequisites
        )
    else:
        prerequisites = "None among the numbered results"
    return "{}: {}{}  Prerequisites: {}".format(
        _reference(result, style, strong_name=True),
        style.escape(result.description),
        style.line_break,
        prerequisites,
    )


def _chapter(chapter: Chapter, catalog: ModuleCatalog, style: _Style) -> str:
    heading = "Chapter {}: {}".format(chapter.number, style.strong(chapter.title))
    return style.chapter_separator.join(
        [heading]
        + [
            style.chapter_indent + _result(result, catalog, style)
            for result in chapter.results
        ]
    )


def format_result(
    result: Result, catalog: ModuleCatalog, markdown: bool = False
) -> str:
    """Return one result with its description and prerequisites."""
    return _result(result, catalog, _style(markdown))


def format_chapter(
    chapter: Chapter, catalog: ModuleCatalog, markdown: bool = False
) -> str:
    """Return a chapter heading followed by each of its results."""
    return _chapter(chapter, catalog, _style(markdown))


def format_items(
    items: Iterable[Item], catalog: ModuleCatalog, markdown: bool = False
) -> str:
    """Return chapters and results in the given order, separated by blank lines."""
    style = _style(markdown)
    return "\n\n".join(
        _chapter(item, catalog, style)
        if isinstance(item, Chapter)
        else _result(item, catalog, style)
        for item in items
    )


def format_catalog(catalog: ModuleCatalog, markdown: bool = False) -> str:
    """Return every chapter of a module in catalog order."""
    return format_items(catalog.chapters, catalog, markdown)


def format_search(
    phrase: str,
    matches: Sequence[Tuple[float, Result]],
    catalog: ModuleCatalog,
    show_similarity: bool = True,
    markdown: bool = False,
) -> str:
    """Return ranked search matches under a heading naming the phrase."""
    style = _style(markdown)
    quoted_phrase = style.escape(repr(phrase))
    if not matches:
        return "No results found for phrase: {}.".format(quoted_phrase)
    entries = [
        (
            "Similarity: {:.3f}{}".format(similarity, style.line_break)
            if show_similarity
            else ""
        )
        + _result(result, catalog, style)
        for similarity, result in matches
    ]
    return "\n\n".join(["Results for phrase {}:".format(quoted_phrase)] + entries)


def format_module_list(catalogs: Sequence[ModuleCatalog]) -> str:
    """Return a plain-text list of module folder names and titles."""
    if not catalogs:
        return "No module catalogs found."
    lines: List[str] = ["Available modules:"]
    lines.extend("  {}: {}".format(catalog.slug, catalog.name) for catalog in catalogs)
    return "\n".join(lines)
