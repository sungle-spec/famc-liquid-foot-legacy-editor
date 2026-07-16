"""PyInstaller entry point.

Uses an *absolute* import so the frozen app has a real package context (pointing PyInstaller
directly at ``lflegacy/__main__.py`` runs it as top-level ``__main__`` with no parent package,
so its ``from .ui.app`` relative import fails at launch). ``python -m lflegacy`` still goes
through ``lflegacy/__main__.py``.

``--selftest`` builds the main window head-less and exits 0/1 without showing anything real --
the only meaningful smoke test a CI runner can do against a *frozen* binary (no Python
interpreter or source tree to run pytest against on that machine).
"""
import sys


def selftest() -> int:
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    try:
        from PySide6.QtWidgets import QApplication

        from lflegacy.ui.app import MainWindow
        from lflegacy.ui.theme import build_stylesheet

        app = QApplication.instance() or QApplication([])
        app.setStyleSheet(build_stylesheet())
        win = MainWindow()
        win.show()
        app.processEvents()
        win.close()
    except Exception:
        import traceback

        traceback.print_exc()
        return 1
    print("selftest OK")
    return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    from lflegacy.ui.app import main

    main()
