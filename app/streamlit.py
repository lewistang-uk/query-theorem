"""Streamlit web interface for browsing, searching and revising results.

Run from the repository root with ``python -m streamlit run app/streamlit.py``.

The sidebar picks a module and one of two modes.

Explore has three views:

- browse: one chapter (or all of them) as result cards;
- results: the cards for a phrase search, in this module or in every
  module, or for typed numbers;
- detail: one result, with what it depends on and what depends on it.

One search box drives the first two. It takes a phrase, numbers such as
``12.6 12.4``, or a whole command-line query such as ``50001 -m compact``,
which also switches module.

Flashcards shows one result at a time with its statement hidden, and keeps
the ones the reader missed for another round.

The state is mirrored in the URL, so any view can be bookmarked or shared.
"""

import random
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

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
    anki_deck,
    discover_modules,
    find_module,
    format_latex,
    lookup,
    markdown_text,
    parse_query,
    search_catalog,
    search_modules,
)
from maths_modules.search import DEFAULT_LIMIT  # noqa: E402


# Typed numbers: chapters ("12") and results ("12.10", "1.8.6", "2.7b").
NUMBER = re.compile(r"[0-9]+(?:\.[0-9A-Za-z]+)*")
# The first word of a command-line query names a module: a five-digit code
# or a folder name such as MATH50003_Lin_Alg.
MODULE_CODE = re.compile(r"[0-9]{5}")
# The command line shows the same number of matches.
SEARCH_LIMIT = DEFAULT_LIMIT
# Matches shown per module when searching every module.
MATCHES_PER_MODULE = 3
ALL_CHAPTERS = "all"
EXPLORE = "explore"
FLASHCARDS = "cards"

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
#   module     - the catalog's folder name (the sidebar selectbox's key)
#   mode       - EXPLORE or FLASHCARDS (the sidebar mode switch's key)
#   query      - the search box text (the search box's key)
#   everywhere - whether a phrase searches every module (a toggle's key)
#   selected   - the number of the result shown in detail, or None
#   notice     - an error message from the last query, or None
#   kinds-<module>, chapter-<module>, cards-* - per-module widget choices
#   deck       - the flashcard round in progress (see Deck)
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
    st.session_state.mode = FLASHCARDS if params.get("mode") == FLASHCARDS else EXPLORE
    st.session_state.query = params.get("q", "")
    st.session_state.everywhere = params.get("all") == "1"
    selected = params.get("result")
    st.session_state.selected = (
        selected if selected in catalogs[slug].results_by_number else None
    )
    st.session_state.notice = None
    # Flashcards are shuffled unless the reader turns it off.
    st.session_state["cards-shuffle"] = True


# Widget values Streamlit must keep while their widget is not drawn.
PERSISTENT_KEYS = ("query", "everywhere")
PERSISTENT_PREFIXES = ("chapter-", "kinds-", "cards-")


def keep_widget_state() -> None:
    """Stop Streamlit discarding the values of widgets that are not drawn.

    Streamlit forgets a widget's value on any run that does not draw the
    widget, so without this the chosen chapter would be lost on opening a
    result, and the search text on switching to flashcards. Assigning a
    value to itself makes it ordinary session state, which is kept.
    """
    for key in list(st.session_state.keys()):
        if key in PERSISTENT_KEYS or key.startswith(PERSISTENT_PREFIXES):
            st.session_state[key] = st.session_state[key]


def save_state_to_url(catalog: ModuleCatalog) -> None:
    """Mirror the current view in the URL, so it can be bookmarked."""
    params = {"module": module_code(catalog)}
    if st.session_state.mode == FLASHCARDS:
        params["mode"] = FLASHCARDS
    else:
        if st.session_state.query.strip():
            params["q"] = st.session_state.query.strip()
        if st.session_state.everywhere:
            params["all"] = "1"
        if st.session_state.selected:
            params["result"] = st.session_state.selected
    if dict(st.query_params) != params:
        st.query_params.from_dict(params)


def open_result(number: str, slug: Optional[str] = None) -> None:
    """Show a result in detail, switching module first if ``slug`` is given."""
    if slug is not None:
        st.session_state.module = slug
    st.session_state.selected = number


def close_result() -> None:
    st.session_state.selected = None


def search_only(slug: str) -> None:
    """Narrow an every-module search to one module."""
    st.session_state.module = slug
    st.session_state.everywhere = False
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
    st.session_state.everywhere = False
    st.session_state.query = (
        query.phrase if query.phrase is not None else " ".join(query.numbers)
    )


def strip_quotes(phrase: str) -> str:
    """Remove one pair of quotes typed out of command-line habit."""
    phrase = phrase.strip()
    if len(phrase) >= 2 and phrase[0] == phrase[-1] and phrase[0] in "\"'":
        return phrase[1:-1]
    return phrase


# ---------------------------------------------------------------------------
# Cards and links
# ---------------------------------------------------------------------------


def short_label(result: Result) -> str:
    """Return "Theorem 2.142 · Heine-Borel Theorem", or just the label."""
    if result.name:
        return "{} · {}".format(result.label, result.name)
    return result.label


def badge(result: Result) -> None:
    st.badge(result.label, color=KIND_COLOURS.get(result.kind, "gray"))


def copy_latex_button(result: Result, key: str) -> None:
    """A small popover holding the result as LaTeX, with a copy button."""
    with st.popover(
        "",
        icon=":material/content_copy:",
        help="Copy as LaTeX",
        type="tertiary",
        key=key,
    ):
        st.caption("Copy with the button at the top right of the box.")
        st.code(format_latex(result), language="latex", wrap_lines=True)


def result_links(
    results: Sequence[Result], catalog: ModuleCatalog, key: str, label: str = ""
) -> None:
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
                args=(result.number, catalog.slug),
            )


def result_card(result: Result, catalog: ModuleCatalog, key: str) -> None:
    """Draw one result as a card: kind and name, statement, prerequisites."""
    # Keys include the module, as an every-module search mixes modules.
    key = "{}-{}-{}".format(key, catalog.slug, result.number)
    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            badge(result)
            if result.name:
                st.markdown("**{}**".format(markdown_text(result.name)))
            st.space("stretch")
            copy_latex_button(result, key + "-latex")
            st.button(
                "Details",
                key=key + "-open",
                icon=":material/arrow_forward:",
                icon_position="right",
                type="tertiary",
                on_click=open_result,
                args=(result.number, catalog.slug),
            )
        st.markdown(markdown_text(result.description))
        if result.prerequisites:
            result_links(
                [catalog.results_by_number[n] for n in result.prerequisites],
                catalog,
                key + "-uses",
                label="Uses",
            )


def plural(kind: str) -> str:
    """Return "Theorems" for "Theorem" and "Corollaries" for "Corollary"."""
    return kind[:-1] + "ies" if kind.endswith("y") else kind + "s"


def kind_filter(catalog: ModuleCatalog) -> List[str]:
    """Draw the kind filter and return the kinds chosen (empty means all)."""
    kinds = list(dict.fromkeys(result.kind for result in catalog.results))
    if len(kinds) < 2:
        return []
    return st.pills(
        "Show",
        kinds,
        selection_mode="multi",
        format_func=plural,
        key="kinds-{}".format(catalog.slug),
        label_visibility="collapsed",
        help="Show only these kinds of result. Select none to show all.",
    )


def keep_kinds(results: Sequence[Result], kinds: Sequence[str]) -> List[Result]:
    return [result for result in results if not kinds or result.kind in kinds]


# ---------------------------------------------------------------------------
# Explore views
# ---------------------------------------------------------------------------


def chapter_section(
    chapter: Chapter, catalog: ModuleCatalog, key: str, kinds: Sequence[str] = ()
) -> None:
    st.subheader("Chapter {} · {}".format(chapter.number, markdown_text(chapter.title)))
    results = keep_kinds(chapter.results, kinds)
    if not results:
        st.caption("Nothing of the chosen kinds in this chapter.")
    for result in results:
        result_card(result, catalog, key)


def set_state(key: str, value) -> None:
    st.session_state[key] = value


def chapter_choices(catalog: ModuleCatalog) -> Dict[object, str]:
    """Chapter box options: each chapter, then all of them."""
    titles: Dict[object, str] = {
        chapter.number: "Chapter {} · {}".format(chapter.number, chapter.title)
        for chapter in catalog.chapters
    }
    titles[ALL_CHAPTERS] = "All chapters"
    return titles


def browse_view(catalog: ModuleCatalog, kinds: Sequence[str]) -> None:
    """Show one chapter, chosen in the chapter box, or every chapter.

    One chapter is the default because every click reruns the page, and
    redrawing a whole module (hundreds of formulas and buttons) makes each
    click noticeably slow.
    """
    titles = chapter_choices(catalog)
    # One key per module, so each module remembers its own chapter.
    key = "chapter-{}".format(catalog.slug)
    choice = st.selectbox("Chapter", list(titles), format_func=titles.get, key=key)
    if choice == ALL_CHAPTERS:
        for chapter in catalog.chapters:
            chapter_section(chapter, catalog, "browse", kinds)
        return

    chapter = catalog.get_chapter(choice)
    chapter_section(chapter, catalog, "browse", kinds)
    position = catalog.chapters.index(chapter)
    with st.container(horizontal=True, vertical_alignment="center"):
        if position > 0:
            previous = catalog.chapters[position - 1]
            st.button(
                "Chapter {}".format(previous.number),
                icon=":material/chevron_left:",
                help=previous.title,
                on_click=set_state,
                args=(key, previous.number),
                shortcut="Left",
            )
        st.space("stretch")
        if position + 1 < len(catalog.chapters):
            following = catalog.chapters[position + 1]
            st.button(
                "Chapter {} · {}".format(following.number, following.title),
                icon=":material/chevron_right:",
                icon_position="right",
                on_click=set_state,
                args=(key, following.number),
                shortcut="Right",
            )


def lookup_view(catalog: ModuleCatalog, numbers: Sequence[str]) -> None:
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


def no_matches() -> None:
    st.info(
        "Nothing matches that. Try other words, or a theorem's name.",
        icon=":material/search_off:",
    )


def search_view(catalog: ModuleCatalog, phrase: str, kinds: Sequence[str]) -> None:
    """Show the best matches for a phrase in one module, best first."""
    try:
        # Rank everything, then filter, so a kind filter still gives a full
        # page of matches.
        matches = search_catalog(catalog, strip_quotes(phrase), len(catalog.results))
    except QueryError as error:
        st.warning(str(error))
        return
    results = keep_kinds([result for _, result in matches], kinds)[:SEARCH_LIMIT]
    if not results:
        no_matches()
        return
    st.caption(
        "{} best match{}, most relevant first".format(
            len(results), "" if len(results) == 1 else "es"
        )
    )
    for result in results:
        result_card(result, catalog, "search")


def search_everywhere_view(catalogs: Dict[str, ModuleCatalog], phrase: str) -> None:
    """Show the best matches in every module, grouped by module."""
    try:
        groups = search_modules(catalogs.values(), strip_quotes(phrase), MATCHES_PER_MODULE)
    except QueryError as error:
        st.warning(str(error))
        return
    if not groups:
        no_matches()
        return
    st.caption(
        "Best matches in each module, the module with the strongest match first"
    )
    for catalog, matches in groups:
        with st.container(horizontal=True, vertical_alignment="center"):
            # A smaller heading than a chapter's, so long names fit beside
            # the button.
            st.markdown("#### {}".format(markdown_text(catalog.name)))
            st.space("stretch")
            st.button(
                "More in this module",
                key="only-{}".format(catalog.slug),
                icon=":material/filter_alt:",
                type="tertiary",
                on_click=search_only,
                args=(catalog.slug,),
            )
        for _, result in matches:
            result_card(result, catalog, "everywhere")


def related_list(
    title: str, results: Sequence[Result], catalog: ModuleCatalog, empty: str, key: str
) -> None:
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


def indirect_prerequisites(catalog: ModuleCatalog, result: Result) -> None:
    """Link everything the result depends on, if more than its direct uses."""
    chain = catalog.all_prerequisites(result.number)
    if len(chain) > len(result.prerequisites):
        with st.expander(
            "Everything it depends on, directly or not ({} results)".format(len(chain))
        ):
            result_links(chain, catalog, "chain")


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
            shortcut="Esc",
        )
        st.space("stretch")
        if previous is not None:
            st.button(
                previous.label,
                icon=":material/chevron_left:",
                help="Previous result",
                on_click=open_result,
                args=(previous.number,),
                shortcut="Left",
            )
        if following is not None:
            st.button(
                following.label,
                icon=":material/chevron_right:",
                icon_position="right",
                help="Next result",
                on_click=open_result,
                args=(following.number,),
                shortcut="Right",
            )

    st.caption("Chapter {} · {}".format(chapter.number, markdown_text(chapter.title)))
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        badge(result)
        if result.name:
            st.markdown("### {}".format(markdown_text(result.name)))
        st.space("stretch")
        copy_latex_button(result, "detail-latex")
    with st.container(border=True):
        st.markdown(markdown_text(result.description))

    uses = [catalog.results_by_number[n] for n in result.prerequisites]
    left, right = st.columns(2, gap="large")
    with left:
        related_list("Depends on", uses, catalog, "No numbered results.", "detail-uses")
    with right:
        related_list(
            "Used by",
            catalog.dependents[number],
            catalog,
            "Nothing in this module cites it.",
            "detail-used-by",
        )
    indirect_prerequisites(catalog, result)


def explore(catalogs: Dict[str, ModuleCatalog], catalog: ModuleCatalog) -> None:
    """The search box and whichever explore view the state asks for."""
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
    if selected and selected in catalog.results_by_number:
        detail_view(catalog, selected)
        return

    query = st.session_state.query.strip()
    is_lookup = bool(query) and all(NUMBER.fullmatch(word) for word in query.split())
    searches_everywhere = st.session_state.everywhere and query and not is_lookup
    kinds: List[str] = []
    with st.container(horizontal=True, vertical_alignment="center"):
        st.toggle(
            "All modules",
            key="everywhere",
            help="Search every module at once. Numbers are always looked up "
            "in the module chosen in the sidebar.",
        )
        if not searches_everywhere and not is_lookup:
            kinds = kind_filter(catalog)

    if not query:
        browse_view(catalog, kinds)
    elif is_lookup:
        lookup_view(catalog, query.split())
    elif searches_everywhere:
        search_everywhere_view(catalogs, query)
    else:
        search_view(catalog, query, kinds)


# ---------------------------------------------------------------------------
# Flashcards
#
# A deck is a dict in st.session_state.deck:
#   settings - what it was built from; other settings start a new deck
#   order    - result numbers still to show in this round
#   position - index into order of the current card
#   revealed - whether the current card's statement is showing
#   known, missed - result numbers answered so far this round
# ---------------------------------------------------------------------------


def new_deck(settings, numbers: List[str], shuffle: bool) -> dict:
    numbers = list(numbers)
    if shuffle:
        random.shuffle(numbers)
    return {
        "settings": settings,
        "order": numbers,
        "position": 0,
        "revealed": False,
        "known": [],
        "missed": [],
    }


def reveal() -> None:
    st.session_state.deck["revealed"] = True


def answer(knew: bool) -> None:
    deck = st.session_state.deck
    number = deck["order"][deck["position"]]
    (deck["known"] if knew else deck["missed"]).append(number)
    deck["position"] += 1
    deck["revealed"] = False


def restart_deck(numbers: List[str], shuffle: bool) -> None:
    st.session_state.deck = new_deck(
        st.session_state.deck["settings"], numbers, shuffle
    )


def flashcards_view(catalog: ModuleCatalog) -> None:
    """Revise results one at a time, statement hidden until asked for."""
    titles = chapter_choices(catalog)
    with st.container(horizontal=True, vertical_alignment="bottom"):
        chapter = st.selectbox(
            "Chapter",
            list(titles),
            format_func=titles.get,
            key="cards-chapter-{}".format(catalog.slug),
            width=320,
        )
        named_only = st.toggle(
            "Named results only",
            key="cards-named-{}".format(catalog.slug),
            help="Unnamed results can only be prompted by their number.",
        )
        shuffle = st.toggle("Shuffle", key="cards-shuffle")
    kinds = kind_filter(catalog)

    chapters = catalog.chapters if chapter == ALL_CHAPTERS else [catalog.get_chapter(chapter)]
    results = keep_kinds([r for c in chapters for r in c.results], kinds)
    if named_only:
        results = [result for result in results if result.name]
    if not results:
        st.info("No results match these settings.", icon=":material/filter_alt_off:")
        return

    st.download_button(
        "Export these {} to Anki".format(len(results)),
        anki_deck(catalog, results),
        file_name="{}-anki.txt".format(catalog.slug),
        mime="text/plain",
        icon=":material/download:",
        type="tertiary",
        on_click="ignore",
        help="Import the file in Anki with File > Import. Importing it again "
        "after the catalog changes updates the cards instead of duplicating them.",
    )

    settings = (catalog.slug, chapter, tuple(kinds), named_only, shuffle)
    deck = st.session_state.get("deck")
    if deck is None or deck["settings"] != settings:
        deck = st.session_state.deck = new_deck(
            settings, [result.number for result in results], shuffle
        )

    total = len(deck["order"])
    st.progress(
        deck["position"] / total,
        text="Card {} of {} · {} known · {} to review".format(
            min(deck["position"] + 1, total), total, len(deck["known"]), len(deck["missed"])
        ),
    )

    if deck["position"] >= total:
        flashcards_summary(deck, shuffle)
        return

    result = catalog.get_result(deck["order"][deck["position"]])
    chapter_of = catalog.chapters_by_result_number[result.number]
    with st.container(border=True):
        st.caption("Chapter {} · {}".format(chapter_of.number, markdown_text(chapter_of.title)))
        badge(result)
        if result.name:
            st.markdown("### {}".format(markdown_text(result.name)))
        if deck["revealed"]:
            st.markdown(markdown_text(result.description))
        else:
            st.markdown("*State this {}.*".format(result.kind.lower()))

    with st.container(horizontal=True, horizontal_alignment="center"):
        if not deck["revealed"]:
            st.button(
                "Show statement",
                icon=":material/visibility:",
                type="primary",
                on_click=reveal,
                shortcut="Space",
            )
        else:
            st.button(
                "Missed it",
                icon=":material/close:",
                on_click=answer,
                args=(False,),
                shortcut="N",
            )
            st.button(
                "Knew it",
                icon=":material/check:",
                type="primary",
                on_click=answer,
                args=(True,),
                shortcut="Y",
            )
    st.caption(
        "Keys: Space shows the statement, Y marks it known, N marks it missed.",
        text_alignment="center",
    )


def flashcards_summary(deck: dict, shuffle: bool) -> None:
    known, missed = deck["known"], deck["missed"]
    if missed:
        st.warning(
            "Round finished: {} known, {} to review.".format(len(known), len(missed)),
            icon=":material/school:",
        )
    else:
        st.success(
            "Round finished: all {} known.".format(len(known)), icon=":material/celebration:"
        )
    with st.container(horizontal=True, horizontal_alignment="center"):
        if missed:
            st.button(
                "Review the {} missed".format(len(missed)),
                icon=":material/replay:",
                type="primary",
                on_click=restart_deck,
                args=(list(missed), shuffle),
                shortcut="Enter",
            )
        st.button(
            "Start again",
            icon=":material/restart_alt:",
            on_click=restart_deck,
            args=(list(known) + list(missed), shuffle),
        )


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------


def sidebar(catalogs: Dict[str, ModuleCatalog]) -> ModuleCatalog:
    """Draw the module picker, mode switch and help; return the catalog."""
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
        st.segmented_control(
            "Mode",
            [EXPLORE, FLASHCARDS],
            format_func={
                EXPLORE: ":material/search: Explore",
                FLASHCARDS: ":material/style: Flashcards",
            }.get,
            key="mode",
            required=True,
            width="stretch",
        )
        with st.container(horizontal=True):
            st.metric("Chapters", len(catalog.chapters), border=True)
            st.metric("Results", len(catalog.results), border=True)
        with st.expander("How to use", icon=":material/help:"):
            st.markdown(
                "- Type words to search names and statements, e.g. "
                "`spectral theorem`. Turn on **All modules** to search "
                "every module.\n"
                "- Type numbers to jump to results or chapters, e.g. "
                "`12.6 12.4` or `12`.\n"
                "- Command-line queries also work and switch module, e.g. "
                "`50001 1.59` or `50003 -m cyclic`.\n"
                "- **Details** shows what a result depends on, what uses "
                "it. The copy icon gives its "
                "LaTeX.\n"
                "- Keys: **←** and **→** step through chapters or results, "
                "**Esc** goes back. In flashcards, **Space** shows the "
                "statement and **Y** or **N** answers."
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
    keep_widget_state()
    catalog = sidebar(catalogs)

    code, title = split_name(catalog)
    if code:
        st.caption(code)
    st.title(title)

    if st.session_state.mode == FLASHCARDS:
        flashcards_view(catalog)
    else:
        explore(catalogs, catalog)
    save_state_to_url(catalog)


main()
