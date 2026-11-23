"""Entry point — creates QApplication and shows MainWindow."""

from __future__ import annotations

import logging
import sys

from PySide6.QtWidgets import QApplication

from .config import get_config
from .windows.main_window import MainWindow


def _setup_logging() -> None:
    """Configure root logging to stdout."""
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
        ],
    )


def main() -> None:
    """Application entry point."""
    _setup_logging()
    get_config()  # validate .env early

    app = QApplication(sys.argv)
    app.setApplicationName("e621 Downloader")
    app.setOrganizationName("e621-downloader")
    app.setOrganizationDomain("e621-downloader.local")
    app.setStyle("Fusion")  # reliable cross-platform style

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
