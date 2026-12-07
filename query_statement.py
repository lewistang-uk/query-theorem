"""Run the catalog command line; same as ``python -m maths_modules``.

Kept at the repository root so the original ``python query_statement.py ...``
commands keep working. Running a script puts its own folder on the import
path, which is how ``maths_modules`` is found.
"""

from maths_modules.cli import main


if __name__ == "__main__":
    main()
