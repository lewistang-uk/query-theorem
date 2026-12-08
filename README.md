# Mathematics module result catalogs

This repository stores numbered theorem-like results separately from the
Python code that loads, validates, looks up and searches them. The shared code
is in `maths_modules/`; each module has its own folder and `catalog.json` in
`catalogs/`.

Requires Python 3.9 or newer. The command line has no dependencies.

## Command line

Run from the repository root. `python query_statement.py` and
`python -m maths_modules` are the same command.

List the available modules:

```powershell
python -m maths_modules
```

Name a module by its full code, such as `MATH50001` (or another code listed
in its `aliases`, such as `MATH50012` for the linear algebra catalog), by the
five-digit number alone (`50001`), or by its folder name, then give result numbers (`12.10`) or chapter numbers (`12`). Results
are printed in the order requested, even across chapters. With no numbers, the
whole module is printed.

```powershell
python query_statement.py MATH50001 1.59
python query_statement.py 50003 12.15 12.4
python query_statement.py 50003 12
python query_statement.py 50003
python -m maths_modules MATH50003_Lin_Alg 12.10
```

Search a module by a natural-language phrase with `-m`. Results are ranked by
TF-IDF similarity over each result's name, description and chapter title, and
the top 10 are shown (change this with `-n`). A phrase search cannot be
combined with result or chapter numbers.

```powershell
python query_statement.py 50003 -m "cyclic decomposition"
python query_statement.py 50001 -m "continuous maps" -n 3
```

Search treats British and American spellings alike (`diagonalisable`
finds `diagonalizable`), corrects a few common misspellings (`schwartz`),
and understands common abbreviations and alternative names, such as `ivt`,
`clt`, `mgf`, `jnf` and "Jordan normal form". The lists are in
`maths_modules/synonyms.py`; add to them as needed.

### Anki export

`--anki FILE` writes a module, or the chapters and results given, as an
Anki import file, one note per result (statement on the back). Import it in
Anki 2.1.54 or newer with File > Import; the file tells Anki how to read it.
Importing an updated file again updates the existing notes, keeping their
review history, instead of adding duplicates. Use `-` to print the file.

```powershell
python query_statement.py 50003 --anki linear-algebra.txt
python query_statement.py 50003 11 12 --anki canonical-forms.txt
```

The web app's flashcard mode has the same export for the current round.

## Streamlit interface

Install the requirements and start the app from the repository root:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app/streamlit.py
```

The home page searches every module and shows each one as a card, by year.
On a module's page the sidebar lists the modules by year, under a link back
home, and the page has two modes: **Explore** or **Flashcards**.

In Explore, an empty search box shows one chapter of results at a time,
with LaTeX rendered; choose another chapter from the list, step to the next
one, or pick "All chapters" (slower, as it draws the whole module). Type in
the search box to narrow it down:

- words search names and statements (`spectral theorem`); turn on
  **All modules** to search every module, grouped by module;
- numbers jump to results or chapters, in the order typed (`12.6 12.4`, `12`);
- a command-line query switches module too (`50001 1.59`,
  `50003 -m cyclic decomposition`).

The buttons above the results show only some kinds (Theorems, Lemmas and
so on). Each result card links to the results it uses, and its copy icon
gives the result as a LaTeX theorem environment. **Details** opens a result
with what it depends on, what depends on it, and everything it depends on
indirectly. Search results are shown without similarity scores.

Flashcards show one result at a time with its statement hidden. Reveal it,
say whether you knew it, and at the end of the round go through the ones you
missed again. A round can cover one chapter or all of them, some kinds only,
or only named results, or your own selection: in Explore, the checkbox on a
card adds it, and **Select all** adds a whole chapter, search or list of typed
numbers. **Study as flashcards** then starts a round on what you selected.

Keyboard shortcuts: **←** and **→** step through chapters, or through
results on a details page, and **Esc** goes back. In flashcards, **Space**
shows the statement and **Y** or **N** answers.

The address bar keeps the module, mode, search and open result
(`?module=50001&result=2.142`), so any view can be bookmarked or shared.

The app has a light and a dark theme and follows the system setting. To
choose one, open the menu at the top right (⋮) and pick Light, Dark or
System. Both themes are set in `.streamlit/config.toml`.

## Python

```python
from maths_modules import Query, find_module, run_query, search_catalog

catalog = find_module("50003")            # or find_module("MATH50003_Lin_Alg")
catalog.get_result("12.10")               # a Result
catalog.get_chapter(12)                   # a Chapter
search_catalog(catalog, "jordan form")    # [(similarity, Result), ...]

print(run_query(Query("50003", ("12.6", "12.4"))))
print(run_query(Query("50003", phrase="spectral theorem"), markdown=True))
```

Errors a user can cause (an unknown number, a malformed catalog, an empty
phrase) are subclasses of `maths_modules.QueryError`.

## Code layout

- `maths_modules/catalog.py`: data classes, loading and validation, finding
  modules.
- `maths_modules/query.py`: the `Query` type, parsing a one-line query, and
  running it.
- `maths_modules/search.py`: the in-memory TF-IDF search index.
- `maths_modules/synonyms.py`: spellings, abbreviations and alternative names for search.
- `maths_modules/anki.py`: Anki deck export.
- `maths_modules/formatting.py`: plain-text and Markdown output.
- `maths_modules/latex.py`: finding and checking `$...$` math in catalog text.
- `maths_modules/cli.py`: the command line.
- `catalogs/`: one folder per module, each holding its `catalog.json`.
- `app/streamlit.py`: the web interface; `.streamlit/config.toml` is its theme.

## Tests

Run the tests from the repository root:

```powershell
python -m unittest discover -s tests
```

The web app's tests drive it headlessly with Streamlit's `AppTest`, and are
skipped when Streamlit is not installed. GitHub Actions runs the tests twice
on every push and pull request: once with nothing installed, as the command
line needs no dependencies, and once with `requirements.txt` installed, where
the app's tests must run.

## Add a mathematics module

Create a folder in `catalogs/` named `MATH<five-digit number>_<short name>` (the folder name
is also accepted as the module on the command line), then add a
`catalog.json` file. Copy the structure of `catalogs/MATH50003_Lin_Alg/catalog.json`
and replace its module name, chapters and results. Keep chapters and results
in the order they should be printed.

The catalog format is versioned and uses these fields:

- Top level: `schema_version` (currently `1`), `name`, and `chapters`, plus
  an optional `aliases` object (see below).
- Chapter: integer `number` (or a part number, see below), `title`, and a
  `results` array.
- Result: string `number`, `kind`, `name`, and `description`, plus an optional
  `prerequisites` array of result-number strings.

Result names and descriptions may contain inline LaTeX between single dollar
signs, for example `$\\nabla\\cdot\\mathbf{A} = 0$` (backslashes are doubled
inside JSON strings). The web interface renders it with KaTeX; the command
line prints the LaTeX source. Every `$` opens or closes math, so a catalog
cannot contain a literal dollar sign, and the loader rejects one left
unmatched. Keep words outside the math where you can ("the divergence
theorem states $...$"): search only sees text, and ignores LaTeX commands
such as `\frac`.

When another module shares a catalog's content, list its code under
`aliases`, mapping each five-digit number to that module's name; it is read
in the catalog's own department, so `50012` in a MATH catalog means
MATH50012. The code then finds the catalog too, and `python -m maths_modules` lists it under the
catalog. For example, MATH50003 Linear Algebra and Numerical Analysis contains
MATH50012 Linear Algebra for JMC:

```json
"aliases": {"50012": "Linear Algebra for JMC"}
```

A code that finds more than one catalog is rejected as ambiguous. That is
deliberate for a module split across catalogs: once Numerical Analysis has
its own catalog with `"aliases": {"50003": ...}`, the code `50003` will
ask the user to choose between `50012` and `50016`.

When a module's notes come in parts that each start their own numbering
(MATH40003 Linear Algebra and Groups has Term 1 notes, Term 2 linear algebra
notes and Groups notes), the parts share one catalog and every part after the
first puts a capital letter before its numbers: chapter `"G2"` and result
`"G2.1"` are chapter 2 and result 2.1 of the Groups notes. Numbers still match
their notes, and a letter may be typed in either case (`g2.1`).

Notes that count each kind separately (Definition 1, Lemma 1, Proposition 1)
put the kind's letter before the number in the same way: `"D1"`, `"L1"` and
`"P1"`. Typed alone, `L1` means chapter L1 if the catalog has one, and
otherwise the result L1.

Prerequisites must refer to results in the same catalog. They represent direct
numbered-result dependencies; include definitions or other unnumbered
background only in the description if useful. The loader rejects duplicate
chapter or result numbers and unresolved prerequisite references.

New and edited catalogs are searchable immediately: the search index is built
from `catalog.json` when it is first needed.
