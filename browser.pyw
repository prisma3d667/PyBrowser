"""RPyOS Browser v1.0 - точка входа (.pyw без консольного окна)."""

from __future__ import annotations

import os
import sys


def _get_app_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def _setup_logging() -> None:
    app_dir = _get_app_dir()
    try:
        os.makedirs(app_dir, exist_ok=True)
        log_path = os.path.join(app_dir, "latest.log")
        log_file = open(log_path, "a", encoding="utf-8", buffering=1)
    except OSError:
        log_file = open(os.devnull, "w", encoding="utf-8")

    sys.stdout = log_file
    sys.stderr = log_file
    try:
        fd = log_file.fileno()
        if fd >= 0:
            os.dup2(fd, 1)
            os.dup2(fd, 2)
    except Exception:
        pass


_setup_logging()

from PySide6.QtWidgets import QApplication  # noqa: E402
from browser_core.constants import APP_NAME, APP_VERSION, USER_AGENT  # noqa: E402
from browser_core.window import BrowserWindow  # noqa: E402


def main() -> int:
    cli_urls = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
    sys.argv.append("--user-agent=" + USER_AGENT)

    app = QApplication(sys.argv)
    app.setOrganizationName("RPyOS")
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)

    entry_path = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)
    window = BrowserWindow(entry_script_path=entry_path, initial_urls=cli_urls)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
