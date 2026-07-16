"""PyInstaller entry point.

Uses an *absolute* import so the frozen app has a real package context (pointing PyInstaller
directly at ``lflegacy/__main__.py`` runs it as top-level ``__main__`` with no parent package,
so its ``from .ui.app`` relative import fails at launch). ``python -m lflegacy`` still goes
through ``lflegacy/__main__.py``.
"""
from lflegacy.ui.app import main

if __name__ == "__main__":
    main()
