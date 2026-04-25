#!/usr/bin/env python3
"""
DataScrape - Web Scraper Desktop Application
Main entry point for the PySide6 GUI application.
"""

import logging
from pathlib import Path
import sys

try:
    from PySide6.QtWidgets import QApplication
except ModuleNotFoundError as exc:
    if exc.name == "PySide6":
        project_root = Path(__file__).resolve().parent
        venv_python = project_root / ".venv" / "Scripts" / "python.exe"
        message_lines = [
            "PySide6 is not installed in the Python interpreter used to run this app.",
            f"Current interpreter: {sys.executable}",
        ]

        if venv_python.exists():
            message_lines.extend(
                [
                    "",
                    "This project already has a virtual environment with PySide6 installed.",
                    "Run the app with:",
                    f'  "{venv_python}" "{project_root / "main.py"}"',
                    "",
                    "Or install dependencies into your current interpreter with:",
                    f'  "{sys.executable}" -m pip install -r "{project_root / "requirements.txt"}"',
                ]
            )

        raise SystemExit("\n".join(message_lines))
    raise

from views.main_window import MainWindow


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def main():
    configure_logging()
    app = QApplication(sys.argv)
    app.setApplicationName("DataScrape")
    app.setApplicationVersion("2.0")
    app.setOrganizationName("DataScrape")
    window = MainWindow()
    window.show()

    return app.exec()

if __name__ == "__main__":
    sys.exit(main())
