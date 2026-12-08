"""Export results as an Anki deck, in Anki's plain-text import format.

The file is tab-separated, with header lines that tell Anki (2.1.54 or
newer) how to read it, so importing needs no settings: File > Import, pick
the file, Import. Each result becomes one Basic note:

- front: the kind, number and name, with the module and chapter below;
- back: the statement, and the results it uses.

Every note has a fixed ID made from the module and result number, so
importing again after a catalog changes updates the existing notes
(keeping their review history) instead of adding duplicates.

Anki renders math written as ``\\(...\\)``, so the catalogs' ``$...$`` is
converted. Fields are HTML, so all text is escaped first; MathJax reads the
escaped text back as the original characters.
"""

import html
from typing import Iterable, List, Optional

from .catalog import ModuleCatalog, Result
from .latex import split_math


def _field(text: str) -> str:
    """Escape catalog text for an HTML field and convert its math for Anki."""
    parts = []
    for is_math, segment in split_math(text):
        escaped = html.escape(segment, quote=False)
        parts.append("\\(" + escaped[1:-1] + "\\)" if is_math else escaped)
    # Tabs separate fields and newlines separate notes.
    return "".join(parts).replace("\t", " ").replace("\n", "<br>")


def _tag(text: str) -> str:
    """Anki tags cannot contain spaces."""
    return "".join(text.split())


def note_id(catalog: ModuleCatalog, result: Result) -> str:
    """Return the fixed Anki ID of a result's note."""
    return "query-theorem:{}:{}".format(catalog.slug, result.number)


def anki_note(catalog: ModuleCatalog, result: Result) -> str:
    """Return one tab-separated line: ID, front, back and tags."""
    chapter = catalog.chapters_by_result_number[result.number]
    front = "<b>{}</b>".format(_field(result.label))
    if result.name:
        front += " · {}".format(_field(result.name))
    front += "<br><small>{} · Chapter {}: {}</small>".format(
        _field(catalog.name), chapter.number, _field(chapter.title)
    )

    back = _field(result.description)
    if result.prerequisites:
        uses = ", ".join(
            _field(catalog.results_by_number[number].label)
            for number in result.prerequisites
        )
        back += "<br><br><small>Uses: {}</small>".format(uses)

    module = _tag(catalog.slug)
    tags = " ".join(
        [
            module,
            "{}::chapter-{}".format(module, chapter.number),
            _tag(result.kind.lower()),
        ]
    )
    return "\t".join([note_id(catalog, result), front, back, tags])


def anki_deck(
    catalog: ModuleCatalog,
    results: Optional[Iterable[Result]] = None,
    deck: Optional[str] = None,
) -> str:
    """Return an Anki import file for ``results`` (by default, all of them).

    ``deck`` names the Anki deck the notes go into; it defaults to the
    module's name.
    """
    if results is None:
        results = catalog.results
    lines: List[str] = [
        "#separator:tab",
        "#html:true",
        "#notetype:Basic",
        "#deck:{}".format(deck or catalog.name),
        "#guid column:1",
        "#tags column:4",
        "#columns:ID\tFront\tBack\tTags",
    ]
    lines.extend(anki_note(catalog, result) for result in results)
    return "\n".join(lines) + "\n"
