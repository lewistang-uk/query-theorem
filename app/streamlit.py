"""Streamlit web interface for browsing, searching and revising results.

Run from the repository root with ``python -m streamlit run app/streamlit.py``.

The home page searches every module and shows each module as a card, by
year. On a module's page, the sidebar lists the modules by year, under a
link back to the home page.

A module's page has two modes. Explore has three views:

- browse: one chapter (or all of them) as result cards;
- results: the cards for a phrase search, in this module or in every
  module, or for typed numbers;
- detail: one result, with what it depends on and what depends on it.

One search box drives the first two. It takes a phrase, numbers such as
``12.6 12.4``, or a whole command-line query such as ``MATH50001 -m compact``,
which also switches module.

Flashcards shows one result at a time with its statement hidden, and keeps
the ones the reader missed for another round. A round covers a chapter, the
whole module, or the reader's own selection: Explore puts a select button on
every card and a "Select all" button on every list (a chapter, a search, typed
numbers), and a bar offers to study what is selected.

Long lists (all chapters, and search matches) load in batches: more cards
are drawn when the reader scrolls near the end of the list, so a long list
costs no more to draw than the part that has been read.

The state is mirrored in the URL, so any view can be bookmarked or shared.
"""

import random
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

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
from maths_modules.catalog import CATALOGS_ROOT  # noqa: E402


# Typed numbers: chapters ("12", "G2") and results ("12.10", "1.8.6", "2.7b",
# "G2.1", "P2b"). A leading letter names a part of a module's notes, or a kind
# in notes that count each kind separately (see README.md).
NUMBER = re.compile(r"[A-Za-z]?[0-9]+[a-z]?(?:\.[0-9A-Za-z]+)*")
# The first word of a command-line query names a module: a code such as
# MATH50003 (or just 50003), or a folder name such as MATH50003_Lin_Alg.
MODULE_CODE = re.compile(r"(?:[A-Za-z]+)?[0-9]{5}")
# How many cards a long list draws at first, and how many more each time the
# reader scrolls to its end.
BATCH_SIZE = 15
# Matches shown per module when searching every module.
MATCHES_PER_MODULE = 3
ALL_CHAPTERS = "all"
# The flashcards' chapter box value for the reader's own selection.
SELECTION = "selection"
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
#   module     - the catalog's folder name, or None for the home page
#   mode       - EXPLORE or FLASHCARDS (the mode switch's key)
#   query      - the search box text (the search box's key)
#   everywhere - whether a phrase searches every module (a toggle's key)
#   selected   - the number of the result shown in detail, or None
#   back_home  - whether Back from that result returns to the home page
#   notice     - an error message from the last query, or None
#   going_back, restoring - whether this run follows the Back button (see
#                place_scroll)
#   shown      - how many cards each long list draws, by list (see
#                load_more_on_scroll)
#   kinds-<module>, chapter-<module>, cards-* - per-module widget choices
#   deck       - the flashcard round in progress (see Deck)
#   picked     - the results chosen for flashcards: a list of result
#                numbers for each module, by folder name
# Callbacks below change it; the page is then drawn from it.
# ---------------------------------------------------------------------------


def catalog_files() -> Tuple[Tuple[str, float], ...]:
    """Each catalog file with its modification time: cheap to read, and it
    changes whenever a catalog is added, removed or edited."""
    return tuple(
        (str(path), path.stat().st_mtime) for path in sorted(CATALOGS_ROOT.glob("*/catalog.json"))
    )


@st.cache_resource(show_spinner=False, max_entries=1)
def load_catalogs(files: Tuple[Tuple[str, float], ...]) -> Dict[str, ModuleCatalog]:
    """Every catalog, by folder name, loaded once until a file changes.

    Every click reruns the page, and loading and checking every catalog on
    each run made clicks slow. ``files`` is only the cache key.
    """
    return {catalog.slug: catalog for catalog in discover_modules()}


def all_catalogs() -> Dict[str, ModuleCatalog]:
    return load_catalogs(catalog_files())


def url_module(catalog: ModuleCatalog) -> str:
    """Name a catalog in the URL: by its code, unless the code is shared.

    A module split across catalogs (such as Linear Algebra and Groups) has
    one code for several catalogs, so a link uses the folder name instead.
    The rule is find_module's, applied to the catalogs already loaded.
    """
    owners = [
        other
        for other in all_catalogs().values()
        if other.code == catalog.code
        or any(code == catalog.code for code, _ in other.alias_codes)
    ]
    return catalog.code if owners == [catalog] else catalog.slug


def year_of(catalog: ModuleCatalog) -> str:
    """Name the year a module is taught in, from its number's first digit.

    Imperial's module numbers start with 4 in the first year, 5 in the
    second, and so on.
    """
    number = catalog.code[len(catalog.department):]
    if number.isdigit() and number[0] in "4567":
        return "Year {}".format(int(number[0]) - 3)
    return "Other"


def modules_by_year(catalogs: Dict[str, ModuleCatalog]) -> Dict[str, List[ModuleCatalog]]:
    """Group the catalogs by year, years in order and modules by code."""
    years: Dict[str, List[ModuleCatalog]] = {}
    for catalog in sorted(catalogs.values(), key=lambda c: (year_of(c), c.slug)):
        years.setdefault(year_of(catalog), []).append(catalog)
    return years


def initialise_state(catalogs: Dict[str, ModuleCatalog]) -> None:
    """On a session's first run, take the view from the URL if it has one."""
    if "module" in st.session_state:
        return
    params = st.query_params
    slug = None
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
        selected if slug and selected in catalogs[slug].results_by_number else None
    )
    st.session_state.notice = None
    st.session_state.shown = {}
    st.session_state.picked = {}
    # Flashcards are shuffled unless the reader turns it off.
    st.session_state["cards-shuffle"] = True


# Widget values Streamlit must keep while their widget is not drawn.
PERSISTENT_KEYS = ("query", "everywhere", "mode")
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


def save_state_to_url(catalog: Optional[ModuleCatalog]) -> None:
    """Mirror the current view in the URL, so it can be bookmarked."""
    params = {}
    if catalog is None:
        if st.session_state.query.strip():
            params["q"] = st.session_state.query.strip()
    elif st.session_state.mode == FLASHCARDS:
        params["module"] = url_module(catalog)
        params["mode"] = FLASHCARDS
    else:
        params["module"] = url_module(catalog)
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
        # Back returns to the home page's search if the result was found there.
        st.session_state.back_home = st.session_state.module is None
        st.session_state.module = slug
    st.session_state.selected = number


def close_result() -> None:
    st.session_state.selected = None
    if st.session_state.pop("back_home", False):
        st.session_state.module = None
    # The list shown next scrolls back to where the reader opened the result.
    st.session_state.going_back = True


def search_only(slug: str) -> None:
    """Narrow an every-module search to one module."""
    st.session_state.module = slug
    st.session_state.everywhere = False
    st.session_state.selected = None


def go_to(slug: Optional[str]) -> None:
    """Open a module's page, or the home page when ``slug`` is None."""
    if slug != st.session_state.module:
        st.session_state.module = slug
        change_module()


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

    A command-line query such as ``MATH50001 1.59`` or ``50003 -m spectral``
    switches to its module, and the box keeps only the numbers or phrase.
    """
    st.session_state.selected = None
    st.session_state.notice = None
    text = st.session_state.query.strip()
    words = text.split()
    if not words or not is_module_name(words[0], all_catalogs()):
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


def link_buttons(results: Sequence[Result], catalog: ModuleCatalog, key: str) -> None:
    """Draw a button that opens each of ``results``, in the current row."""
    for result in results:
        st.button(
            result.label,
            key="{}-{}".format(key, result.number),
            help=markdown_text(result.name) if result.name else None,
            on_click=open_result,
            args=(result.number, catalog.slug),
        )


def result_links(results: Sequence[Result], catalog: ModuleCatalog, key: str) -> None:
    """Draw a row of buttons that open each of ``results``."""
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        link_buttons(results, catalog, key)


def result_card(result: Result, catalog: ModuleCatalog, key: str) -> None:
    """Draw one result as a card: kind and name, statement, then a footer.

    The footer holds the prerequisites and the buttons, so a long name has
    the header's whole width and the buttons never wrap under it.
    """
    # Keys include the module, as an every-module search mixes modules.
    key = "{}-{}-{}".format(key, catalog.slug, result.number)
    with st.container(border=True, gap="small", key="card-" + key):
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            badge(result)
            if result.name:
                st.markdown("**{}**".format(markdown_text(result.name)))
        st.markdown(markdown_text(result.description))
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            if result.prerequisites:
                st.caption("Uses", width="content")
                link_buttons(
                    [catalog.results_by_number[n] for n in result.prerequisites],
                    catalog,
                    key + "-uses",
                )
            st.space("stretch")
            pick_button(result, catalog, key + "-pick")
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
# Loading long lists on scroll
#
# A list draws its first BATCH_SIZE cards and then a marker. When the marker
# comes within a screen of the visible area, the marker's script tells
# Python, which raises the list's count and reruns. A "Show more" button
# under the marker does the same, for when the script cannot run.
# ---------------------------------------------------------------------------

SCROLL_MARKER_JS = """
export default function (component) {
  const { parentElement, setTriggerValue } = component;
  const marker = document.createElement("div");
  marker.style.height = "1px";
  parentElement.appendChild(marker);

  // Streamlit scrolls its main area, not the window, so watch that area
  // (with a screen's margin, to load before the reader reaches the end).
  let area = marker.parentElement;
  while (area && !/(auto|scroll)/.test(getComputedStyle(area).overflowY)) {
    area = area.parentElement;
  }
  const observer = new IntersectionObserver(
    (entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        observer.disconnect();
        setTriggerValue("reached", true);
      }
    },
    { root: area, rootMargin: "0px 0px 100% 0px" },
  );
  observer.observe(marker);
  return () => {
    observer.disconnect();
    marker.remove();
  };
}
"""

scroll_marker = st.components.v2.component(
    "query_theorem.scroll_marker", js=SCROLL_MARKER_JS, isolate_styles=False
)


# Streamlit keeps the scroll position when the page is redrawn, which is
# wrong when the view changes. Each view draws a marker keyed by the view,
# so the marker is mounted again (and its script runs) only when the view
# changes: another chapter, search or result, not a changed filter.
#
# On mount, the marker scrolls to the top, or, on going back to a list, to
# where the reader was. It records that position in the browser's
# sessionStorage at every click or key press in the view, so it holds the
# position at the moment a result was opened.
SCROLL_POSITION_JS = """
export default function (component) {
  const { parentElement, data } = component;
  let area = parentElement;
  while (area && !/(auto|scroll)/.test(getComputedStyle(area).overflowY)) {
    area = area.parentElement;
  }
  area = area || document.scrollingElement;
  const key = "query-theorem-scroll:" + data.view;
  const save = () => {
    try {
      sessionStorage.setItem(key, String(area.scrollTop));
    } catch (error) {}
  };
  document.addEventListener("pointerdown", save, true);
  document.addEventListener("keydown", save, true);
  const listen = () => {
    document.removeEventListener("pointerdown", save, true);
    document.removeEventListener("keydown", save, true);
  };

  // Scroll once per mount, not again when Streamlit reruns the script for
  // the same marker.
  if (parentElement.queryTheoremView === data.view) return listen;
  parentElement.queryTheoremView = data.view;

  let target = 0;
  if (data.restore) {
    try {
      target = Number(sessionStorage.getItem(key)) || 0;
    } catch (error) {}
  }
  // The cards above the position may still be drawing, so keep trying for
  // a moment, unless the reader starts scrolling.
  let frame;
  const started = performance.now();
  const stop = () => cancelAnimationFrame(frame);
  const step = () => {
    area.scrollTop = target;
    if (Math.abs(area.scrollTop - target) > 1 && performance.now() - started < 2000) {
      frame = requestAnimationFrame(step);
    }
  };
  area.addEventListener("wheel", stop, { once: true, passive: true });
  area.addEventListener("touchmove", stop, { once: true, passive: true });
  step();
  return () => {
    stop();
    listen();
  };
}
"""

scroll_position = st.components.v2.component(
    "query_theorem.scroll_position", js=SCROLL_POSITION_JS, isolate_styles=False
)


def place_scroll(view: str) -> None:
    """Start ``view`` at the top, or where it was left when going back.

    ``view`` names what is shown (say, a chapter or a search), and a new
    name is a new view. Only lists restore their position; the flag that
    asks for it is set by going back from a result.
    """
    scroll_position(
        key="scroll-{}".format(view),
        data={"view": view, "restore": st.session_state.get("restoring", False)},
    )


def shown_count(list_key: str) -> int:
    """How many cards the list drawn under this key shows."""
    return st.session_state.shown.get(list_key, BATCH_SIZE)


def show_more(list_key: str, shown: int) -> None:
    """Show another batch after the first ``shown`` cards.

    Taking the count that was drawn, rather than adding to the current one,
    means the marker and the button firing for the same batch load it once.
    """
    current = st.session_state.shown.get(list_key, BATCH_SIZE)
    st.session_state.shown[list_key] = max(current, shown + BATCH_SIZE)


def load_more_on_scroll(list_key: str, shown: int, total: int) -> None:
    """Under a list showing ``shown`` of ``total`` cards, load more on scroll.

    ``list_key`` names the list, including whatever chose its contents (the
    module, the phrase, the kinds), so a different list starts again from
    one batch.
    """
    if shown >= total:
        return
    # A new key for each batch mounts a fresh marker, watching again.
    scroll_marker(
        key="marker-{}-{}".format(list_key, shown),
        on_reached_change=lambda: show_more(list_key, shown),
    )
    st.button(
        "Show more ({} of {} shown)".format(shown, total),
        key="more-{}-{}".format(list_key, shown),
        icon=":material/expand_more:",
        type="tertiary",
        on_click=show_more,
        args=(list_key, shown),
    )


# ---------------------------------------------------------------------------
# Explore views
# ---------------------------------------------------------------------------


def chapter_heading(chapter: Chapter, catalog: ModuleCatalog, results, key: str) -> None:
    """The chapter's title, with a button selecting its (shown) results."""
    with st.container(horizontal=True, vertical_alignment="center"):
        st.subheader(
            "Chapter {} · {}".format(chapter.number, markdown_text(chapter.title)),
            width="stretch",
        )
        select_all_button(results, catalog, "{}-{}".format(key, chapter.number))


def chapter_section(
    chapter: Chapter, catalog: ModuleCatalog, key: str, kinds: Sequence[str] = ()
) -> None:
    results = keep_kinds(chapter.results, kinds)
    chapter_heading(chapter, catalog, results, key)
    if not results:
        st.caption("Nothing of the chosen kinds in this chapter.")
    for result in results:
        result_card(result, catalog, key)


def set_state(key: str, value) -> None:
    st.session_state[key] = value


# ---------------------------------------------------------------------------
# Choosing results for flashcards
# ---------------------------------------------------------------------------


def picked(catalog: ModuleCatalog) -> List[str]:
    """The numbers of the results chosen for flashcards, in catalog order."""
    chosen = set(st.session_state.picked.get(catalog.slug, ()))
    return [result.number for result in catalog.results if result.number in chosen]


def toggle_pick(slug: str, number: str) -> None:
    chosen = st.session_state.picked.setdefault(slug, [])
    if number in chosen:
        chosen.remove(number)
    else:
        chosen.append(number)


def pick_all(slug: str, numbers: Sequence[str], keep: bool) -> None:
    """Add ``numbers`` to the module's selection, or remove them."""
    chosen = st.session_state.picked.setdefault(slug, [])
    if keep:
        chosen.extend(number for number in numbers if number not in chosen)
    else:
        st.session_state.picked[slug] = [n for n in chosen if n not in set(numbers)]


def study_selection(slug: str) -> None:
    """Switch to flashcards on the module's selection."""
    st.session_state.mode = FLASHCARDS
    st.session_state["cards-chapter-{}".format(slug)] = SELECTION


# The select box on each card is drawn in the browser, so it ticks the moment
# it is clicked; a Streamlit button would only change after the page had run
# again (a round trip and a redraw of every card on the page). The page still
# runs again afterwards, to update the count of selected results.
PICK_BOX_JS = """
export default function (component) {
  const { parentElement, data, setTriggerValue } = component;
  let box = parentElement.querySelector("button");
  if (!box) {
    box = document.createElement("button");
    box.type = "button";
    box.className = "query-theorem-pick";
    box.addEventListener("click", () => {
      box.dataset.chosen = box.dataset.chosen === "1" ? "0" : "1";
      draw();
      setTriggerValue("toggled", true);
    });
    parentElement.appendChild(box);
  }
  const draw = () => {
    const chosen = box.dataset.chosen === "1";
    box.textContent = chosen ? "check_box" : "check_box_outline_blank";
    box.title = chosen ? "Remove from your flashcards" : "Add to your flashcards";
    box.setAttribute("aria-pressed", String(chosen));
  };
  box.dataset.chosen = data.chosen ? "1" : "0";
  draw();
}
"""

pick_box = st.components.v2.component(
    "query_theorem.pick_box", js=PICK_BOX_JS, isolate_styles=False
)


def pick_button(result: Result, catalog: ModuleCatalog, key: str) -> None:
    """A checkbox that adds the result to the flashcards or takes it out."""
    pick_box(
        key=key,
        data={"chosen": result.number in st.session_state.picked.get(catalog.slug, ())},
        on_toggled_change=lambda: toggle_pick(catalog.slug, result.number),
        width="content",
    )


def select_all_button(results: Sequence[Result], catalog: ModuleCatalog, key: str) -> None:
    """Select every result of a list (all of it, not only the cards drawn),
    or deselect them if they are all selected already."""
    numbers = [result.number for result in results]
    if not numbers:
        return
    chosen = set(st.session_state.picked.get(catalog.slug, ()))
    everything = all(number in chosen for number in numbers)
    st.button(
        "Deselect all {}".format(len(numbers)) if everything
        else "Select all {}".format(len(numbers)),
        key="select-all-{}".format(key),
        icon=":material/deselect:" if everything else ":material/select_all:",
        help="Choose these for flashcards",
        type="tertiary",
        on_click=pick_all,
        args=(catalog.slug, numbers, not everything),
    )


def selection_bar(catalog: ModuleCatalog) -> None:
    """While results are selected, offer to study them or clear them."""
    numbers = picked(catalog)
    if not numbers:
        return
    with st.container(
        border=True, horizontal=True, vertical_alignment="center", key="selection-bar"
    ):
        st.markdown(
            ":material/check_box: **{} selected** for flashcards".format(len(numbers)),
            width="stretch",
        )
        st.button(
            "Clear",
            icon=":material/close:",
            type="tertiary",
            on_click=pick_all,
            args=(catalog.slug, numbers, False),
        )
        st.button(
            "Study as flashcards",
            icon=":material/style:",
            type="primary",
            on_click=study_selection,
            args=(catalog.slug,),
        )


def chapter_choices(catalog: ModuleCatalog) -> Dict[object, str]:
    """Chapter box options: each chapter, then all of them."""
    titles: Dict[object, str] = {
        chapter.number: "Chapter {} · {}".format(chapter.number, chapter.title)
        for chapter in catalog.chapters
    }
    titles[ALL_CHAPTERS] = "All chapters"
    return titles


def all_chapters_view(catalog: ModuleCatalog, kinds: Sequence[str]) -> None:
    """Show every chapter, loading more of them as the reader scrolls."""
    sections = [(chapter, keep_kinds(chapter.results, kinds)) for chapter in catalog.chapters]
    total = sum(len(results) for _, results in sections)
    place_scroll("all-chapters-{}".format(catalog.slug))
    with st.container(horizontal=True, vertical_alignment="center"):
        st.caption("{} results in {} chapters".format(total, len(sections)), width="stretch")
        select_all_button([r for _, results in sections for r in results], catalog, "all")
    list_key = "browse-{}-{}".format(catalog.slug, ",".join(kinds))
    shown = shown_count(list_key)
    remaining = shown
    for chapter, results in sections:
        if remaining <= 0:
            break
        chapter_heading(chapter, catalog, results, "all")
        if not results:
            st.caption("Nothing of the chosen kinds in this chapter.")
        for result in results[:remaining]:
            result_card(result, catalog, "browse")
        remaining -= len(results)
    load_more_on_scroll(list_key, shown, total)


def browse_view(catalog: ModuleCatalog, kinds: Sequence[str]) -> None:
    """Show one chapter, chosen in the chapter box, or every chapter.

    One chapter is the default because every click reruns the page, and
    redrawing a whole module (hundreds of formulas and buttons) makes each
    click noticeably slow. All chapters are loaded a batch at a time.
    """
    titles = chapter_choices(catalog)
    # One key per module, so each module remembers its own chapter.
    key = "chapter-{}".format(catalog.slug)
    choice = st.selectbox("Chapter", list(titles), format_func=titles.get, key=key)
    if choice == ALL_CHAPTERS:
        all_chapters_view(catalog, kinds)
        return

    chapter = catalog.get_chapter(choice)
    place_scroll("chapter-{}-{}".format(catalog.slug, chapter.number))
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
    place_scroll("lookup-{}-{}".format(catalog.slug, " ".join(numbers)))
    try:
        items = lookup(catalog, numbers)
    except QueryError as error:
        st.warning(str(error), icon=":material/search_off:")
        return
    if len(items) > 1:
        everything = [
            result
            for item in items
            for result in (item.results if isinstance(item, Chapter) else [item])
        ]
        with st.container(horizontal=True, horizontal_alignment="right"):
            select_all_button(everything, catalog, "lookup")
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
    """Show the matches for a phrase in one module, best first.

    Every match is ranked, and they are drawn a batch at a time as the
    reader scrolls.
    """
    try:
        matches = search_catalog(catalog, strip_quotes(phrase), len(catalog.results))
    except QueryError as error:
        st.warning(str(error))
        return
    results = keep_kinds([result for _, result in matches], kinds)
    if not results:
        no_matches()
        return
    with st.container(horizontal=True, vertical_alignment="center"):
        st.caption(
            "{} match{}, most relevant first".format(
                len(results), "" if len(results) == 1 else "es"
            ),
            width="stretch",
        )
        select_all_button(results, catalog, "search")
    place_scroll("search-{}-{}".format(catalog.slug, phrase))
    list_key = "search-{}-{}-{}".format(catalog.slug, phrase, ",".join(kinds))
    shown = shown_count(list_key)
    for result in results[:shown]:
        result_card(result, catalog, "search")
    load_more_on_scroll(list_key, shown, len(results))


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
    place_scroll("everywhere-{}".format(phrase))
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
    place_scroll("result-{}-{}".format(catalog.slug, number))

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
    selection_bar(catalog)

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
    """Revise results one at a time, statement hidden until asked for.

    The cards come from a chapter, the whole module, or the reader's
    selection, which is offered first whenever there is one.
    """
    selection = picked(catalog)
    titles = chapter_choices(catalog)
    key = "cards-chapter-{}".format(catalog.slug)
    if selection:
        titles = {SELECTION: "Your selection ({})".format(len(selection)), **titles}
    elif st.session_state.get(key) == SELECTION:
        # The selection was cleared since it was chosen.
        st.session_state[key] = catalog.chapters[0].number
    with st.container(horizontal=True, vertical_alignment="bottom"):
        chapter = st.selectbox(
            "Cards from", list(titles), format_func=titles.get, key=key, width=320
        )
        named_only = st.toggle(
            "Named results only",
            key="cards-named-{}".format(catalog.slug),
            help="Unnamed results can only be prompted by their number.",
        )
        shuffle = st.toggle("Shuffle", key="cards-shuffle")
    kinds = kind_filter(catalog)

    if chapter == SELECTION:
        results = [catalog.get_result(number) for number in selection]
    elif chapter == ALL_CHAPTERS:
        results = list(catalog.results)
    else:
        results = list(catalog.get_chapter(chapter).results)
    results = keep_kinds(results, kinds)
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

    # A changed selection starts a new deck, like any other setting.
    chosen = tuple(selection) if chapter == SELECTION else ()
    settings = (catalog.slug, chapter, chosen, tuple(kinds), named_only, shuffle)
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


HELP = (
    "- Type words to search names and statements, e.g. `spectral theorem`. "
    "On a module's page, turn on **All modules** to search every module.\n"
    "- Type numbers to jump to results or chapters, e.g. `12.6 12.4` or `12`.\n"
    "- Command-line queries also work and switch module, e.g. "
    "`MATH50001 1.59` or `MATH50003 -m cyclic` (the number alone, `50001`, "
    "works too).\n"
    "- **Details** shows what a result depends on and what uses it. The copy "
    "icon gives its LaTeX.\n"
    "- To make your own flashcards, tick the box on a card or use **Select "
    "all** on a chapter or search, then **Study as flashcards**.\n"
    "- Keys: **←** and **→** step through chapters or results, **Esc** goes "
    "back. In flashcards, **Space** shows the statement and **Y** or **N** "
    "answers."
)


def sidebar(catalogs: Dict[str, ModuleCatalog]) -> None:
    """List the modules by year, under a link to the home page."""
    current = st.session_state.module
    with st.sidebar:
        st.markdown("## :material/functions: Theorem finder")
        nav_button(":material/home: Home", "home", None, current is None)
        for year, modules in modules_by_year(catalogs).items():
            with st.container(gap="xsmall"):
                st.caption(year.upper())
                for catalog in modules:
                    nav_button(
                        ":gray[{}] {}".format(catalog.code, catalog.title),
                        catalog.slug,
                        catalog.slug,
                        catalog.slug == current,
                        help=catalog.name,
                    )
        st.space("small")
        with st.expander("How to use", icon=":material/help:"):
            st.markdown(HELP)


def nav_button(
    label: str, key: str, slug: Optional[str], current: bool, help: Optional[str] = None
) -> None:
    """A sidebar link to a module's page (or home), marked when it is open."""
    st.button(
        label,
        key="nav-{}".format(key),
        help=help,
        on_click=go_to,
        args=(slug,),
        type="secondary" if current else "tertiary",
        width="stretch",
    )


def module_header(catalog: ModuleCatalog) -> None:
    """The module's code, title and size, and the mode switch."""
    facts = [catalog.code]
    facts.append("{} chapters · {} results".format(len(catalog.chapters), len(catalog.results)))
    facts.extend("also {} ({})".format(code, name) for code, name in catalog.alias_codes)
    st.caption(" · ".join(facts))
    with st.container(horizontal=True, vertical_alignment="center"):
        st.title(catalog.title, width="stretch")
        st.segmented_control(
            "Mode",
            [EXPLORE, FLASHCARDS],
            format_func={
                EXPLORE: ":material/search: Explore",
                FLASHCARDS: ":material/style: Flashcards",
            }.get,
            key="mode",
            required=True,
            label_visibility="collapsed",
            width="content",
        )


def home_view(catalogs: Dict[str, ModuleCatalog]) -> None:
    """Search every module, and show each module as a card, by year."""
    st.title("Theorem finder")
    st.text_input(
        "Search",
        key="query",
        on_change=change_query,
        placeholder="Search every module, e.g. spectral theorem, or MATH50001 2.142",
        icon=":material/search:",
        label_visibility="collapsed",
    )
    if st.session_state.notice:
        st.error(st.session_state.notice)
    query = st.session_state.query.strip()
    with st.expander("How to use", icon=":material/help:"):
        st.markdown(HELP)
    if query and all(NUMBER.fullmatch(word) for word in query.split()):
        st.info(
            "Numbers belong to a module: open one below, or type its code "
            "first, e.g. `MATH50001 {}`.".format(query),
            icon=":material/tag:",
        )
    elif query:
        search_everywhere_view(catalogs, query)
        return
    for year, modules in modules_by_year(catalogs).items():
        st.subheader(year)
        for row in range(0, len(modules), 3):
            columns = st.columns(3)
            for column, catalog in zip(columns, modules[row : row + 3]):
                with column:
                    module_card(catalog)


def module_card(catalog: ModuleCatalog) -> None:
    with st.container(border=True, height="stretch"):
        st.caption(catalog.code)
        st.markdown("**{}**".format(markdown_text(catalog.title)))
        st.space("stretch")
        st.caption(
            "{} chapters · {} results".format(len(catalog.chapters), len(catalog.results))
        )
        st.button(
            "Open",
            key="open-{}".format(catalog.slug),
            icon=":material/arrow_forward:",
            icon_position="right",
            on_click=go_to,
            args=(catalog.slug,),
            width="stretch",
        )


# Spacing for statements full of inline maths. KaTeX draws formulas at 1.21
# times the text size, which with Streamlit's line height makes sub- and
# superscripts crowd the lines above and below; slightly smaller formulas and
# taller lines give them room. Lists of cards also get a wider column.
STYLE = """
<style>
[class*='st-key-scroll-'] { display: none; }
.query-theorem-pick {
  font-family: 'Material Symbols Rounded'; font-size: 1.25rem; line-height: 1;
  border: none; background: none; color: inherit; cursor: pointer;
  padding: 0.25rem; border-radius: 0.25rem;
}
.query-theorem-pick:hover { color: var(--st-primary-color, #ff4b4b); }
[data-testid='stMainBlockContainer'] { max-width: 58rem; padding-top: 4.5rem; }
[data-testid='stMarkdownContainer'] p,
[data-testid='stMarkdownContainer'] li { line-height: 1.75; }
[data-testid='stMarkdownContainer'] .katex { font-size: 1.08em; }
[data-testid='stCaptionContainer'] .katex { font-size: 1.04em; }
[class*='st-key-nav-'] button,
[class*='st-key-detail-'] button { justify-content: flex-start; text-align: left; }
[class*='st-key-nav-'] button > div,
[class*='st-key-detail-'] button > div { justify-content: flex-start; }
[class*='st-key-nav-'] button p,
[class*='st-key-detail-'] button p { text-align: left; }
[class*='st-key-nav-'] button { min-height: 2.1rem; padding: 0.2rem 0.75rem; }
</style>
"""


def main() -> None:
    st.set_page_config(
        page_title="Theorem finder",
        page_icon=":material/functions:",
        layout="centered",
    )
    # The scroll markers draw nothing, but their containers would still add
    # a gap to the layout. (A style-only st.html adds no element.)
    st.html(STYLE)
    catalogs = all_catalogs()
    if not catalogs:
        st.error("No module catalogs found.")
        return
    initialise_state(catalogs)
    keep_widget_state()
    # Set by the Back button's callback, so only for the run it starts.
    st.session_state.restoring = st.session_state.pop("going_back", False)
    slug = st.session_state.module
    if slug is None:
        # The home page lists the modules itself, so it has no sidebar.
        home_view(catalogs)
        save_state_to_url(None)
        return
    sidebar(catalogs)
    catalog = catalogs[slug]
    module_header(catalog)
    if st.session_state.mode == FLASHCARDS:
        flashcards_view(catalog)
    else:
        explore(catalogs, catalog)
    save_state_to_url(catalog)


main()
