"""Streamlit web interface for browsing, searching and following results.

Run from the repository root with ``python -m streamlit run app/streamlit.py``.

The page has three views of the module chosen in the sidebar:

- browse: every chapter, or one chosen chapter, as result cards;
- results: the cards for a phrase search or for typed numbers;
- detail: one result, with what it depends on and what depends on it.

One search box drives the first two. It takes a phrase, numbers such as
``12.6 12.4``, or a whole command-line query such as ``50001 -m compact``,
which also switches module. The state is mirrored in the URL, so any view
can be bookmarked or shared.
"""

import re
import sys
from pathlib import Path
from typing import Dict

import streamlit as st


# Streamlit puts this file's folder (app/) on the import path, but not
# necessarily the repository root. Add the root so maths_modules can be found
# however the app is started.
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from maths_modules import (  # noqa: E402  (needs the path set up above)
    Chapter,
    ModuleCatalog,
    QueryError,
    Result,
    discover_modules,
    find_module,
    lookup,
    markdown_text,
    parse_query,
    search_catalog,
)
from maths_modules.search import DEFAULT_LIMIT  # noqa: E402


# Typed numbers: chapters ("12") and results ("12.10", "1.8.6", "2.7b").
NUMBER = re.compile(r"[0-9]+(?:\.[0-9A-Za-z]+)*")
# The first word of a command-line query names a module: a five-digit code
# or a folder name such as MATH50003_Lin_Alg.
MODULE_CODE = re.compile(r"[0-9]{5}")
# The command line shows the same number of matches.
SEARCH_LIMIT = DEFAULT_LIMIT
ALL_CHAPTERS = "all"

# Badge colours, so the kind of each result can be told apart at a glance.
KIND_COLOURS = {
    "Theorem": "blue",
    "Proposition": "green",
    "Lemma": "gray",
    "Corollary": "violet",
    "Definition": "orange",
    "Formula": "orange",
}


# ---------------------------------------------------------------------------
# State
#
# st.session_state holds the view:
#   module   - the catalog's folder name (the sidebar selectbox's key)
#   query    - the search box text (the search box's key)
#   selected - the number of the result shown in detail, or None
#   notice   - an error message from the last query, or None
# Callbacks below change it; the page is then drawn from it.
# ---------------------------------------------------------------------------


def module_code(catalog: ModuleCatalog) -> str:
    """Return the five-digit code in a folder name such as MATH50003_Lin_Alg."""
    match = re.search(r"[0-9]{5}", catalog.slug)
    return match.group(0) if match else catalog.slug


def split_name(catalog: ModuleCatalog):
    """Split "MATH 50003 - Linear Algebra" into its code and title parts."""
    code, separator, title = catalog.name.partition(" - ")
    return (code, title) if separator else ("", catalog.name)


def initialise_state(catalogs: Dict[str, ModuleCatalog]) -> None:
    """On a session's first run, take the view from the URL if it has one."""
    if "module" in st.session_state:
        return
    params = st.query_params
    slug = next(iter(catalogs))
    if params.get("module"):
        try:
            slug = find_module(params["module"]).slug
        except QueryError:
            pass
    st.session_state.module = slug
    st.session_state.query = params.get("q", "")
    selected = params.get("result")
    st.session_state.selected = (
        selected if selected in catalogs[slug].results_by_number else None
    )
    st.session_state.notice = None


def save_state_to_url(catalog: ModuleCatalog) -> None:
    """Mirror the current view in the URL, so it can be bookmarked."""
    params = {"module": module_code(catalog)}
    if st.session_state.query.strip():
        params["q"] = st.session_state.query.strip()
    if st.session_state.selected:
        params["result"] = st.session_state.selected
    if dict(st.query_params) != params:
        st.query_params.from_dict(params)


def open_result(number: str) -> None:
    st.session_state.selected = number


def close_result() -> None:
    st.session_state.selected = None


def change_module() -> None:
    """A new module starts from its overview."""
    st.session_state.query = ""
    st.session_state.selected = None
    st.session_state.notice = None


def is_module_name(word: str, catalogs: Dict[str, ModuleCatalog]) -> bool:
    return bool(MODULE_CODE.fullmatch(word)) or word.lower() in {
        slug.lower() for slug in catalogs
    }


def change_query() -> None:
    """Run when the search box changes.

    A command-line query such as ``50001 1.59`` or ``50003 -m spectral``
    switches to its module, and the box keeps only the numbers or phrase.
    """
    st.session_state.selected = None
    st.session_state.notice = None
    text = st.session_state.query.strip()
    words = text.split()
    if not words or not is_module_name(words[0], {c.slug: c for c in discover_modules()}):
        return
    try:
        query = parse_query(text)
        catalog = find_module(query.module)
    except QueryError as error:
        st.session_state.notice = str(error)
        return
    st.session_state.module = catalog.slug
    st.session_state.query = (
        query.phrase if query.phrase is not None else " ".join(query.numbers)
    )


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------


def short_label(result: Result) -> str:
    """Return "Theorem 2.142 · Heine-Borel Theorem", or just the label."""
    if result.name:
        return "{} · {}".format(result.label, result.name)
    return result.label


def result_links(results, key: str, label: str = "") -> None:
    """Draw a row of buttons that open each of ``results``, after a label."""
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        if label:
            st.caption(label, width="content")
        for result in results:
            st.button(
                result.label,
                key="{}-{}".format(key, result.number),
                help=markdown_text(result.name) if result.name else None,
                on_click=open_result,
                args=(result.number,),
                type="secondary",
            )


def result_card(result: Result, catalog: ModuleCatalog, key: str) -> None:
    """Draw one result as a card: kind and name, statement, prerequisites."""
    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.badge(result.label, color=KIND_COLOURS.get(result.kind, "gray"))
            if result.name:
                st.markdown("**{}**".format(markdown_text(result.name)))
            st.space("stretch")
            st.button(
                "Details",
                key="{}-open-{}".format(key, result.number),
                icon=":material/arrow_forward:",
                icon_position="right",
                type="tertiary",
                on_click=open_result,
                args=(result.number,),
            )
        st.markdown(markdown_text(result.description))
        if result.prerequisites:
            result_links(
                [catalog.results_by_number[n] for n in result.prerequisites],
                "{}-uses-{}".format(key, result.number),
                label="Uses",
            )


def chapter_section(chapter: Chapter, catalog: ModuleCatalog, key: str) -> None:
    st.subheader("Chapter {} · {}".format(chapter.number, markdown_text(chapter.title)))
    for result in chapter.results:
        result_card(result, catalog, key)


def set_chapter(key: str, number: int) -> None:
    st.session_state[key] = number


def browse_view(catalog: ModuleCatalog) -> None:
    """Show one chapter, chosen in the chapter box, or every chapter.

    One chapter is the default because every click reruns the page, and
    redrawing a whole module (hundreds of formulas and buttons) makes each
    click noticeably slow.
    """
    titles = {
        chapter.number: "Chapter {} · {}".format(chapter.number, chapter.title)
        for chapter in catalog.chapters
    }
    titles[ALL_CHAPTERS] = "All chapters"
    # One key per module, so each module remembers its own chapter.
    key = "chapter-{}".format(catalog.slug)
    choice = st.selectbox("Chapter", list(titles), format_func=titles.get, key=key)
    if choice == ALL_CHAPTERS:
        for chapter in catalog.chapters:
            chapter_section(chapter, catalog, "browse")
        return

    chapter = catalog.get_chapter(choice)
    chapter_section(chapter, catalog, "browse")
    position = catalog.chapters.index(chapter)
    with st.container(horizontal=True, vertical_alignment="center"):
        if position > 0:
            previous = catalog.chapters[position - 1]
            st.button(
                "Chapter {}".format(previous.number),
                icon=":material/chevron_left:",
                help=previous.title,
                on_click=set_chapter,
                args=(key, previous.number),
            )
        st.space("stretch")
        if position + 1 < len(catalog.chapters):
            following = catalog.chapters[position + 1]
            st.button(
                "Chapter {} · {}".format(following.number, following.title),
                icon=":material/chevron_right:",
                icon_position="right",
                on_click=set_chapter,
                args=(key, following.number),
            )


def lookup_view(catalog: ModuleCatalog, numbers) -> None:
    """Show typed chapters and results in the order they were typed."""
    try:
        items = lookup(catalog, numbers)
    except QueryError as error:
        st.warning(str(error), icon=":material/search_off:")
        return
    for position, item in enumerate(items):
        key = "lookup{}".format(position)
        if isinstance(item, Chapter):
            chapter_section(item, catalog, key)
        else:
            result_card(item, catalog, key)


def search_view(catalog: ModuleCatalog, phrase: str) -> None:
    """Show the best matches for a phrase, best first."""
    phrase = phrase.strip()
    if len(phrase) >= 2 and phrase[0] == phrase[-1] and phrase[0] in "\"'":
        phrase = phrase[1:-1]
    try:
        matches = search_catalog(catalog, phrase, SEARCH_LIMIT)
    except QueryError as error:
        st.warning(str(error))
        return
    if not matches:
        st.info(
            "Nothing in this module matches that. Try other words, or a "
            "theorem's name.",
            icon=":material/search_off:",
        )
        return
    st.caption(
        "{} best match{}, most relevant first".format(
            len(matches), "" if len(matches) == 1 else "es"
        )
    )
    for _, result in matches:
        result_card(result, catalog, "search")


def related_list(title: str, results, empty: str, key: str) -> None:
    """Draw a titled list of linked results with their statements."""
    st.markdown("**{}**".format(title))
    if not results:
        st.caption(empty)
    for result in results:
        with st.container(border=True, gap="xsmall"):
            st.button(
                markdown_text(short_label(result)),
                key="{}-{}".format(key, result.number),
                icon=":material/arrow_forward:",
                icon_position="right",
                on_click=open_result,
                args=(result.number,),
                type="tertiary",
            )
            st.caption(markdown_text(result.description))


def detail_view(catalog: ModuleCatalog, number: str) -> None:
    """Show one result with its neighbours in the dependency graph."""
    result = catalog.get_result(number)
    chapter = catalog.chapters_by_result_number[number]
    position = catalog.results.index(result)
    previous = catalog.results[position - 1] if position > 0 else None
    following = catalog.results[position + 1] if position + 1 < len(catalog.results) else None

    with st.container(horizontal=True, vertical_alignment="center"):
        st.button(
            "Back",
            icon=":material/arrow_back:",
            type="tertiary",
            on_click=close_result,
        )
        st.space("stretch")
        if previous is not None:
            st.button(
                previous.label,
                icon=":material/chevron_left:",
                help="Previous result",
                on_click=open_result,
                args=(previous.number,),
            )
        if following is not None:
            st.button(
                following.label,
                icon=":material/chevron_right:",
                icon_position="right",
                help="Next result",
                on_click=open_result,
                args=(following.number,),
            )

    st.caption("Chapter {} · {}".format(chapter.number, markdown_text(chapter.title)))
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.badge(result.label, color=KIND_COLOURS.get(result.kind, "gray"))
        if result.name:
            st.markdown("### {}".format(markdown_text(result.name)))
    with st.container(border=True):
        st.markdown(markdown_text(result.description))

    uses = [catalog.results_by_number[n] for n in result.prerequisites]
    used_by = catalog.dependents[number]
    left, right = st.columns(2, gap="large")
    with left:
        related_list(
            "Depends on", uses, "No numbered results.", "detail-uses"
        )
    with right:
        related_list(
            "Used by", used_by, "Nothing in this module cites it.", "detail-used-by"
        )

    chain = catalog.all_prerequisites(number)
    if len(chain) > len(uses):
        with st.expander(
            "Everything it depends on, directly or not ({} results)".format(len(chain))
        ):
            result_links(chain, "detail-chain")


def sidebar(catalogs: Dict[str, ModuleCatalog]) -> ModuleCatalog:
    """Draw the module picker and help, and return the chosen catalog."""
    with st.sidebar:
        st.markdown("## :material/functions: Theorem finder")
        slug = st.selectbox(
            "Module",
            list(catalogs),
            format_func=lambda slug: catalogs[slug].name,
            key="module",
            on_change=change_module,
        )
        catalog = catalogs[slug]
        for code, name in catalog.aliases:
            st.caption("Also covers MATH {} · {}".format(code, name))
        with st.container(horizontal=True):
            st.metric("Chapters", len(catalog.chapters), border=True)
            st.metric("Results", len(catalog.results), border=True)
        with st.expander("How to search", icon=":material/help:"):
            st.markdown(
                "- Type words to search names and statements, e.g. "
                "`spectral theorem`.\n"
                "- Type numbers to jump to results or chapters, e.g. "
                "`12.6 12.4` or `12`.\n"
                "- Command-line queries also work and switch module, e.g. "
                "`50001 1.59` or `50003 -m cyclic`.\n"
                "- Select **Details** on a card to see what a result "
                "depends on and what uses it."
            )
    return catalog


def main() -> None:
    st.set_page_config(
        page_title="Theorem finder",
        page_icon=":material/functions:",
        layout="centered",
    )
    catalogs = {catalog.slug: catalog for catalog in discover_modules()}
    if not catalogs:
        st.error("No module catalogs found.")
        return
    initialise_state(catalogs)
    catalog = sidebar(catalogs)

    code, title = split_name(catalog)
    if code:
        st.caption(code)
    st.title(title)

    st.text_input(
        "Search",
        key="query",
        on_change=change_query,
        placeholder="Search, e.g. spectral theorem, or type numbers like 12.6 12.4",
        icon=":material/search:",
        label_visibility="collapsed",
    )
    if st.session_state.notice:
        st.error(st.session_state.notice)

    selected = st.session_state.selected
    query = st.session_state.query.strip()
    if selected and selected in catalog.results_by_number:
        detail_view(catalog, selected)
    elif not query:
        browse_view(catalog)
    elif all(NUMBER.fullmatch(word) for word in query.split()):
        lookup_view(catalog, query.split())
    else:
        search_view(catalog, query)

    save_state_to_url(catalog)


main()
