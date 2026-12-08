"""Render catalogs, lookups and search results as plain text or Markdown.

Every public function takes ``markdown``. Plain text is what the command line
prints, with any LaTeX left as source. Markdown is for the web app: it bolds
chapter titles and result names, passes inline math (``$...$``) through for
KaTeX to render, and escapes all other catalog text, so a description such as
``T*`` is shown literally instead of starting italics.
"""

import re
from dataclasses import dataclass
from typing import Callable, Iterable, List, Sequence, Tuple, Union

from .catalog import Chapter, ModuleCatalog, Result
from .latex import split_math

# Something a lookup can return: a whole chapter ("12") or one result ("12.10").
Item = Union[Chapter, Result]

# Characters that can start emphasis, code, links, HTML, tables,
# strikethrough or (in Streamlit) math inside running text. Only text outside
# $...$ is escaped. Loaded catalogs never have a stray $ there, but escaping
# it keeps hand-built results from opening math by accident.
_MARKDOWN_SPECIAL = re.compile(r"([\\`*_\[\]<>#|~$])")


def markdown_text(text: str) -> str:
    """Escape Markdown outside math, and leave ``$...$`` math untouched.

    Use it for any catalog text passed to a Markdown renderer, such as a
    result's name or description in the web app.

    Inside math, characters such as ``_`` and ``|`` are LaTeX, not Markdown,
    and escaping them would break the formula.
    """
    return "".join(
        segment if is_math else _MARKDOWN_SPECIAL.sub(r"\\\1", segment)
        for is_math, segment in split_math(text)
    )


@dataclass(frozen=True)
class _Style:
    """The differences between plain-text and Markdown output.

    The rendering functions below are written once and take a style, so the
    two formats cannot drift apart in structure.
    """

    # Applied to all catalog text, so it cannot be read as formatting.
    escape: Callable[[str], str]
    # Emphasis for chapter titles and the name of the result being shown.
    strong: Callable[[str], str]
    # Ends a line inside one entry (between a result and its prerequisites).
    line_break: str
    # Put before each result listed under a chapter heading.
    chapter_indent: str
    # Goes between a chapter heading and its results, and between results.
    chapter_separator: str


_TEXT = _Style(
    escape=lambda text: text,
    strong=lambda text: text,
    line_break="\n",
    chapter_indent="  ",
    chapter_separator="\n",
)
_MARKDOWN = _Style(
    escape=markdown_text,
    strong=lambda text: "**{}**".format(markdown_text(text)),
    # Markdown joins single newlines into one paragraph; two trailing spaces
    # force a line break instead.
    line_break="  \n",
    # Leading spaces do nothing in Markdown, and four would start a code block.
    chapter_indent="",
    # A blank line makes each result its own paragraph.
    chapter_separator="\n\n",
)


def _style(markdown: bool) -> _Style:
    """Pick the style for the public functions' ``markdown`` flag."""
    return _MARKDOWN if markdown else _TEXT


def _reference(result: Result, style: _Style, strong_name: bool = False) -> str:
    """Return e.g. ``Theorem 12.6 (Cyclic Decomposition Theorem)``.

    ``strong_name`` emphasises the name. It is used for the result being
    shown, not for the results listed as its prerequisites.
    """
    label = style.escape(result.label)
    if not result.name:
        return label
    name = style.strong(result.name) if strong_name else style.escape(result.name)
    return "{} ({})".format(label, name)


# _result and _chapter do the rendering; the public format_* functions below
# only choose a style and call them.


def _result(result: Result, catalog: ModuleCatalog, style: _Style) -> str:
    """Render ``Kind N (Name): description`` and a prerequisites line."""
    if result.prerequisites:
        prerequisites = ", ".join(
            _reference(catalog.results_by_number[number], style)
            for number in result.prerequisites
        )
    else:
        prerequisites = "None among the numbered results"
    # The two spaces before "Prerequisites" indent it under the result in
    # plain text; Markdown ignores them.
    return "{}: {}{}  Prerequisites: {}".format(
        _reference(result, style, strong_name=True),
        style.escape(result.description),
        style.line_break,
        prerequisites,
    )


def _chapter(chapter: Chapter, catalog: ModuleCatalog, style: _Style) -> str:
    """Render a chapter heading followed by each of its results."""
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
        # Chapters and results can be mixed freely, as in "50003 12 9.2".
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
    """Return ranked search matches under a heading naming the phrase.

    ``matches`` is what ``search_catalog`` returns. ``show_similarity`` adds
    each match's score; the web app hides it because the raw numbers mean
    little to a reader.
    """
    style = _style(markdown)
    # repr() quotes the phrase, choosing double quotes if it contains an
    # apostrophe (as in "Sylvester's law").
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
    """Return a plain-text list of module folder names and titles.

    Each catalog's aliases are listed under it, so the list shows every
    module code that finds something.

    The command line prints this when it is run without a module.
    """
    if not catalogs:
        return "No module catalogs found."
    lines: List[str] = ["Available modules:"]
    for catalog in catalogs:
        lines.append("  {}: {}".format(catalog.slug, catalog.name))
        lines.extend(
            "    also MATH {} - {}".format(code, name) for code, name in catalog.aliases
        )
    return "\n".join(lines)


def format_latex(result: Result) -> str:
    """Return a result as a LaTeX theorem environment, ready to paste.

    The environment is named after the kind (``theorem``, ``lemma`` and so
    on, as amsthm documents usually define them) and takes the result's name
    as its optional title. Descriptions already write math as ``$...$``, so
    they go in unchanged.
    """
    environment = result.kind.lower()
    title = "[{}]".format(result.name) if result.name else ""
    return "% {}\n\\begin{{{env}}}{title}\n{body}\n\\end{{{env}}}".format(
        result.label, env=environment, title=title, body=result.description
    )
