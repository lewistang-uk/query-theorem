# Mathematics module result catalogs

This repository stores numbered theorem-like results separately from the
Python code that loads, validates, lists, and queries them. The shared code is
in `maths_modules/`; each module has its own folder and `catalog.json`.

## Use a catalog

From the repository root, list available modules:

```powershell
python -m maths_modules
```

Query a result using its five-digit module number and result number:

```powershell
python query_statement.py 50001 1.59
python query_statement.py 50003 12.10
```

Query multiple results from the same module by listing their numbers after the
module number. Results are returned in the order requested, including when the
numbers come from different chapters:

```powershell
python query_statement.py 50003 12.15 12.4
```

Query a whole chapter by using its number without a dot:

```powershell
python query_statement.py 50003 12
```

Search any module by a natural-language phrase with `-m`. Results are ranked
by TF-IDF similarity over each result's name, description and chapter title,
and the top 10 are shown (change this with `-n`). Do not combine this option
with statement or chapter numbers:

```powershell
python query_statement.py 50003 -m "cyclic decomposition"
python query_statement.py 50001 -m "continuous maps" -n 3
```

List a module's results or look up one result:

```powershell
python -m maths_modules MATH50001_Analysis_II
python -m maths_modules MATH50001_Analysis_II 1.59
python -m maths_modules MATH50003_Lin_Alg
python -m maths_modules MATH50003_Lin_Alg 12.10
python -m maths_modules MATH50003_Lin_Alg 12
```

The module-specific commands remain available:

```powershell
python MATH50001_Analysis_II\theorem_tree.py
python MATH50001_Analysis_II\theorem_tree.py 1.59
python MATH50003_Lin_Alg\theorem_tree.py
python MATH50003_Lin_Alg\theorem_tree.py 12.10
python MATH50003_Lin_Alg\theorem_tree.py 12
```

## Streamlit interface

Install the requirements and start the app from the repository root:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app/streamlit.py
```

Enter a module number alone to list its results, or add one or more chapter or
result numbers separated by spaces. Multiple results are returned in the order
requested, even if they are from different chapters. For example, enter
`50003 12.15 12.4` to retrieve those two results in that order. To search by
phrase, enter `50003 -m "cyclic decomposition"`; the web interface shows the
ranked results without similarity scores.

## Add a mathematics module

Create a folder named for the module (the folder name is its command-line ID),
then add a `catalog.json` file. Copy the structure of
`MATH50003_Lin_Alg\catalog.json` and replace its module name, chapters, and
results. Keep chapters and results in the order they should be printed.

The catalog format is versioned and uses these fields:

- Top level: `schema_version` (currently `1`), `name`, and `chapters`.
- Chapter: integer `number`, `title`, and a `results` array.
- Result: string `number`, `kind`, `name`, and `description`, plus an optional
  `prerequisites` array of result-number strings.

Prerequisites must refer to results in the same catalog. They represent direct
numbered-result dependencies; include definitions or other unnumbered
background only in the description if useful. The loader rejects duplicate
result numbers and unresolved prerequisite references.

For example, after creating `MATH60001_Real_Analysis\catalog.json`, use:

```powershell
python -m maths_modules MATH60001_Real_Analysis 3.2
```

Python callers can use `load_module("MATH50003_Lin_Alg")` and then call
`catalog.get_result("12.10")` or `print_all_results(catalog)`.

The search index is built in memory from `catalog.json`, so new or edited
catalogs are searchable without any extra step. Python callers can use
`maths_modules.search.search_catalog(catalog, "phrase")` to get ranked
`(similarity, result)` pairs.
