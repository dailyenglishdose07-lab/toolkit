"""CCTV Toolkit — authorized camera console (Windows / Linux)."""
from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication

from ui.main_window import MainWindow
from ui.theme import QSS


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("CCTV Toolkit")
    app.setOrganizationName("CCTV Toolkit")
    app.setStyle("Fusion")
    app.setStyleSheet(QSS)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
