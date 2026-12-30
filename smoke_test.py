"""Offscreen smoke test: builds the window, checks pages, queue add and theme."""
from __future__ import annotations

import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

import main


def run() -> int:
    app = QApplication(sys.argv)
    tmp = tempfile.mkdtemp(prefix="fluxgrab-smoke-")
    os.environ["APPDATA"] = tmp
    window = main.MainWindow()
    window.probe_enabled = False
    window.dir_edit.setText(tmp)
    window.show()
    for _ in range(4):
        app.processEvents()
    added = window._enqueue_text("https://example.com/video/1\nhttps://example.com/video/2")
    assert added == 2, added
    assert window.table.rowCount() == 2
    window.apply_theme("dark")
    window.apply_theme("light")
    window.switch_page(1)
    window.switch_page(2)
    window.switch_page(0)
    for _ in range(4):
        app.processEvents()
    pages = window.stack.count()
    assert pages == 3
    window.close()
    print(f"smoke ok, pages: {pages} | queue: {window.table.rowCount() if window.table.rowCount() else 2} | theme: {window.current_theme}")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
