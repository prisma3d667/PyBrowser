"""Иконки из папки svg/, таблицы стилей QSS и интеграция с DWM (заголовок окна Windows)."""

import ctypes
import os
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer

from .constants import get_svg_dir


def make_svg_pixmap(name: str, color: str, size: int = 16) -> QPixmap:
    """Загружает SVG-файл из папки svg/ и тонирует его в нужный цвет."""
    svg_path = os.path.join(get_svg_dir(), f"{name}.svg")
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    if not os.path.isfile(svg_path):
        return pixmap

    renderer = QSvgRenderer(svg_path)
    if not renderer.isValid():
        return pixmap

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    painter.fillRect(pixmap.rect(), QColor(color))
    painter.end()
    return pixmap


def make_svg_icon(name: str, normal_color: str, disabled_color: str, size: int = 20) -> QIcon:
    icon = QIcon()
    for mode, color in (
        (QIcon.Mode.Normal, normal_color),
        (QIcon.Mode.Disabled, disabled_color),
    ):
        icon.addPixmap(make_svg_pixmap(name, color, size=size), mode)
    return icon


DARK_STYLE = """
    QMainWindow { background-color: #1e1e1e; }
    QToolBar { background-color: #2d2d2d; border: none; padding: 3px; spacing: 3px; }
    QToolBar QToolButton { background-color: transparent; color: #ffffff;
                           border-radius: 4px; padding: 4px; }
    QToolBar QToolButton:hover { background-color: #4c4c4c; }
    QToolBar QToolButton:pressed { background-color: #5a5a5a; }
    QLineEdit { background-color: #3c3c3c; color: #ffffff;
                border: 1px solid #555; border-radius: 4px; padding: 4px 6px; }
    QPushButton { background-color: #3c3c3c; color: #ffffff;
                  border: 1px solid #555; border-radius: 4px; padding: 4px 10px; }
    QPushButton:hover { background-color: #4c4c4c; }
    QTabWidget { background-color: #2d2d2d; }
    QTabWidget::pane { border-top: 1px solid #444; background-color: #1e1e1e; }
    QTabBar { background-color: #2d2d2d; }
    QTabBar::tab { background: #2d2d2d; color: #fff; padding: 6px 12px;
                   border: 1px solid #444; border-bottom: none; }
    QTabBar::tab:selected { background: #1e1e1e;
                            border-bottom: 2px solid #007acc; }
    QTabBar::tab:hover:!selected { background: #383838; }
    QStatusBar { background-color: #2d2d2d; color: #ccc; }
    QMenu { background-color: #252526; color: #f0f0f0;
            border: 1px solid #454545; border-radius: 6px; padding: 4px; }
    QMenu::item { padding: 6px 24px 6px 10px; border-radius: 4px; }
    QMenu::item:selected { background-color: #094771; color: #ffffff; }
    QMenu::item:disabled { color: #6e6e6e; }
    QMenu::separator { height: 1px; background: #3c3c3c; margin: 4px 8px; }
"""

LIGHT_STYLE = """
    QMainWindow { background-color: #ffffff; }
    QToolBar { background-color: #f0f0f0; border: none; padding: 3px; spacing: 3px; }
    QToolBar QToolButton { background-color: transparent; color: #000000;
                           border-radius: 4px; padding: 4px; }
    QToolBar QToolButton:hover { background-color: #dcdcdc; }
    QToolBar QToolButton:pressed { background-color: #cccccc; }
    QLineEdit { background-color: #ffffff; color: #000000;
                border: 1px solid #ccc; border-radius: 4px; padding: 4px 6px; }
    QPushButton { background-color: #f0f0f0; color: #000000;
                  border: 1px solid #ccc; border-radius: 4px; padding: 4px 10px; }
    QPushButton:hover { background-color: #e0e0e0; }
    QTabWidget { background-color: #f0f0f0; }
    QTabWidget::pane { border-top: 1px solid #ccc; background-color: #ffffff; }
    QTabBar { background-color: #f0f0f0; }
    QTabBar::tab { background: #f0f0f0; color: #000; padding: 6px 12px;
                   border: 1px solid #ccc; border-bottom: none; }
    QTabBar::tab:selected { background: #ffffff;
                            border-bottom: 2px solid #007acc; }
    QTabBar::tab:hover:!selected { background: #e4e4e4; }
    QStatusBar { background-color: #f0f0f0; color: #333; }
    QMenu { background-color: #ffffff; color: #1e1e1e;
            border: 1px solid #cccccc; border-radius: 6px; padding: 4px; }
    QMenu::item { padding: 6px 24px 6px 10px; border-radius: 4px; }
    QMenu::item:selected { background-color: #e5f1fb; color: #000000; }
    QMenu::item:disabled { color: #a0a0a0; }
    QMenu::separator { height: 1px; background: #e0e0e0; margin: 4px 8px; }
"""


def build_dialog_stylesheet(dark: bool) -> str:
    if dark:
        return """
            QDialog { background-color: #1e1e1e; color: #f0f0f0; font-family: 'Segoe UI', sans-serif; }
            QTabWidget::pane { border: 1px solid #3c3c3c; background-color: #252526; border-radius: 4px; }
            QTabBar::tab { background: #2d2d2d; color: #cccccc; padding: 7px 14px;
                           border: 1px solid #3c3c3c; border-bottom: none; }
            QTabBar::tab:selected { background: #252526; color: #ffffff; border-bottom: 2px solid #007acc; }
            QTabBar::tab:hover:!selected { background: #383838; }
            QGroupBox { border: 1px solid #3c3c3c; border-radius: 6px; margin-top: 12px;
                        padding: 12px 10px 10px 10px; font-weight: 600; color: #f0f0f0; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
            QLabel { color: #e0e0e0; background: transparent; }
            QLabel#warningLabel { color: #ff5555; font-weight: 600; background: transparent; }
            QLineEdit, QComboBox, QSpinBox {
                background-color: #333333; color: #ffffff;
                border: 1px solid #555555; border-radius: 4px; padding: 5px 8px;
            }
            QLineEdit:hover, QComboBox:hover, QSpinBox:hover { border-color: #6e6e6e; }
            QSpinBox { padding-right: 54px; }
            QSpinBox::up-button, QSpinBox::down-button {
                width: 0px; height: 0px; border: none; background: transparent; margin: 0px; padding: 0px;
            }
            QSpinBox::up-arrow, QSpinBox::down-arrow { image: none; width: 0px; height: 0px; }
            QComboBox { padding-right: 26px; }
            QComboBox::drop-down {
                subcontrol-origin: padding; subcontrol-position: top right;
                width: 24px; border: none; background: transparent;
            }
            QComboBox::down-arrow { image: none; width: 0px; height: 0px; }
            QComboBox QAbstractItemView {
                background-color: #2b2b2b; color: #f0f0f0;
                border: 1px solid #555555; border-radius: 4px;
                outline: none; padding: 2px;
            }
            QComboBox QAbstractItemView::item {
                background-color: transparent; color: #f0f0f0;
                padding: 6px 10px; border: none; border-radius: 3px;
            }
            QComboBox QAbstractItemView::item:selected { background-color: #242424; color: #ffffff; }
            QComboBox QAbstractItemView::item:hover { background-color: #3a3a3a; color: #ffffff; }
            QCheckBox { color: #e0e0e0; spacing: 8px; }
            QCheckBox:disabled, QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled { color: #777777; }
            QFrame#infoCard {
                background-color: #2b2b2b; color: #f0f0f0;
                border: 1px solid #454545; border-radius: 6px;
            }
            QListWidget, QTextEdit, QPlainTextEdit {
                background-color: #2b2b2b; color: #f0f0f0;
                border: 1px solid #454545; border-radius: 4px;
                outline: none; padding: 6px;
            }
            QListWidget::item {
                background-color: transparent; color: #f0f0f0;
                padding: 6px 10px; border: none; border-radius: 3px;
            }
            QListWidget::item:selected { background-color: #094771; color: #ffffff; }
            QListWidget::item:hover:!selected { background-color: #3a3a3a; color: #ffffff; }
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget > QWidget { background: transparent; }
            QScrollBar:vertical { background: #252526; width: 10px; margin: 2px; border-radius: 5px; }
            QScrollBar::handle:vertical { background: #4f4f4f; min-height: 24px; border-radius: 4px; }
            QScrollBar::handle:vertical:hover { background: #686868; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; border: none; height: 0px; }
            QPushButton { background-color: #3a3a3a; color: #f0f0f0;
                          border: 1px solid #525252; border-radius: 4px; padding: 6px 14px; }
            QPushButton:hover { background-color: #4a4a4a; }
            QPushButton:disabled { color: #777777; background-color: #2e2e2e; }
            QPushButton#primaryBtn { background-color: #007acc; border: 1px solid #007acc; color: #ffffff; font-weight: 600; }
            QPushButton#primaryBtn:hover { background-color: #1c8ad4; }
            QPushButton#dangerBtn { background-color: #8b2626; border: 1px solid #a63232; color: #ffffff; }
            QPushButton#dangerBtn:hover { background-color: #a83232; }
        """
    return """
        QDialog { background-color: #f7f7f7; color: #1e1e1e; font-family: 'Segoe UI', sans-serif; }
        QTabWidget::pane { border: 1px solid #d0d0d0; background-color: #ffffff; border-radius: 4px; }
        QTabBar::tab { background: #ececec; color: #333333; padding: 7px 14px;
                       border: 1px solid #d0d0d0; border-bottom: none; }
        QTabBar::tab:selected { background: #ffffff; color: #000000; border-bottom: 2px solid #007acc; }
        QTabBar::tab:hover:!selected { background: #e2e2e2; }
        QGroupBox { border: 1px solid #d4d4d4; border-radius: 6px; margin-top: 12px;
                    padding: 12px 10px 10px 10px; font-weight: 600; color: #1e1e1e; }
        QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
        QLabel { color: #222222; background: transparent; }
        QLabel#warningLabel { color: #d92626; font-weight: 600; background: transparent; }
        QLineEdit, QComboBox, QSpinBox {
            background-color: #ffffff; color: #1e1e1e;
            border: 1px solid #c4c4c4; border-radius: 4px; padding: 5px 8px;
        }
        QLineEdit:hover, QComboBox:hover, QSpinBox:hover { border-color: #a0a0a0; }
        QSpinBox { padding-right: 54px; }
        QSpinBox::up-button, QSpinBox::down-button {
            width: 0px; height: 0px; border: none; background: transparent; margin: 0px; padding: 0px;
        }
        QSpinBox::up-arrow, QSpinBox::down-arrow { image: none; width: 0px; height: 0px; }
        QComboBox { padding-right: 26px; }
        QComboBox::drop-down {
            subcontrol-origin: padding; subcontrol-position: top right;
            width: 24px; border: none; background: transparent;
        }
        QComboBox::down-arrow { image: none; width: 0px; height: 0px; }
        QComboBox QAbstractItemView {
            background-color: #ffffff; color: #1e1e1e;
            border: 1px solid #c4c4c4; border-radius: 4px; outline: none; padding: 2px;
        }
        QComboBox QAbstractItemView::item {
            background-color: transparent; color: #1e1e1e;
            padding: 6px 10px; border: none; border-radius: 3px;
        }
        QComboBox QAbstractItemView::item:selected { background-color: #e4e4e4; color: #000000; }
        QComboBox QAbstractItemView::item:hover { background-color: #efefef; color: #000000; }
        QCheckBox { color: #222222; spacing: 8px; }
        QCheckBox:disabled, QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled { color: #999999; }
        QFrame#infoCard {
            background-color: #ffffff; color: #1e1e1e;
            border: 1px solid #d0d0d0; border-radius: 6px;
        }
        QListWidget, QTextEdit, QPlainTextEdit {
            background-color: #ffffff; color: #1e1e1e;
            border: 1px solid #c4c4c4; border-radius: 4px;
            outline: none; padding: 6px;
        }
        QListWidget::item {
            background-color: transparent; color: #1e1e1e;
            padding: 6px 10px; border: none; border-radius: 3px;
        }
        QListWidget::item:selected { background-color: #007acc; color: #ffffff; }
        QListWidget::item:hover:!selected { background-color: #efefef; color: #000000; }
        QScrollArea { background: transparent; border: none; }
        QScrollArea > QWidget > QWidget { background: transparent; }
        QScrollBar:vertical { background: #f3f3f3; width: 10px; margin: 2px; border-radius: 5px; }
        QScrollBar::handle:vertical { background: #c5c5c5; min-height: 24px; border-radius: 4px; }
        QScrollBar::handle:vertical:hover { background: #a8a8a8; }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; border: none; height: 0px; }
        QPushButton { background-color: #efefef; color: #1e1e1e;
                      border: 1px solid #c4c4c4; border-radius: 4px; padding: 6px 14px; }
        QPushButton:hover { background-color: #e2e2e2; }
        QPushButton:disabled { color: #999999; background-color: #f5f5f5; }
        QPushButton#primaryBtn { background-color: #007acc; border: 1px solid #007acc; color: #ffffff; font-weight: 600; }
        QPushButton#primaryBtn:hover { background-color: #1c8ad4; }
        QPushButton#dangerBtn { background-color: #d93838; border: 1px solid #c02b2b; color: #ffffff; }
        QPushButton#dangerBtn:hover { background-color: #e04848; }
    """


ERROR_PAGE = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{title}</title>
<style>
  body {{ font-family: 'Segoe UI', sans-serif; background: #1e1e1e;
         color: #ddd; display: flex; align-items: center;
         justify-content: center; height: 100vh; margin: 0; }}
  .card {{ max-width: 640px; width: 90%; padding: 32px; border-radius: 12px;
           background: #262626; box-shadow: 0 8px 30px rgba(0,0,0,.4); }}
  h1 {{ font-size: 22px; margin: 0 0 10px; color: #fff; }}
  .url {{ line-height: 1.5; word-break: break-all; color: #aaa; margin: 0 0 16px; }}
  .err-box {{ background: #1b1b1b; border: 1px solid #383838; border-left: 3px solid #e05252;
              border-radius: 6px; padding: 12px 14px; margin-bottom: 18px; }}
  .err-reason {{ color: #ff8a8a; font-size: 14px; font-weight: 500; margin: 0 0 4px; }}
  .err-code {{ color: #888; font-family: Consolas, monospace; font-size: 12px; margin: 0; }}
  button {{ padding: 8px 18px; border: 0; border-radius: 6px;
            background: #007acc; color: #fff; font-size: 14px; cursor: pointer; }}
  button:hover {{ background: #1f8ad4; }}
</style></head>
<body><div class="card">
  <h1>{title}</h1>
  <p class="url">{url}</p>
  <div class="err-box">
    <p class="err-reason">{reason}</p>
    <p class="err-code">{code}</p>
  </div>
  <button id="retryBtn" data-retry-url="{retry_url}">{retry_label}</button>
</div>
<script>
  document.getElementById('retryBtn').addEventListener('click', function() {{
    var target = this.getAttribute('data-retry-url') || '';
    if (/^(https?|file|about):/i.test(target)) {{
      location.href = target;
    }} else {{
      location.reload();
    }}
  }});
</script>
</body></html>
"""

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_BORDER_COLOR = 34
DWMWA_CAPTION_COLOR = 35
DWMWA_COLOR_NONE = 0xFFFFFFFE
DWM_DARK_SURFACE_COLOR = 0x00202020

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020


def _set_dwm_attribute(hwnd: int, attribute: int, value: int) -> None:
    try:
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd,
            attribute,
            ctypes.byref(ctypes.c_int(value)),
            ctypes.sizeof(ctypes.c_int),
        )
    except Exception:
        pass


def _repaint_frame(hwnd: int) -> None:
    try:
        ctypes.windll.user32.SetWindowPos(
            hwnd,
            0,
            0,
            0,
            0,
            0,
            SWP_FRAMECHANGED | SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE,
        )
    except Exception:
        pass


def set_title_bar_dark(window) -> None:
    if sys.platform != "win32":
        return
    hwnd = int(window.winId())
    _set_dwm_attribute(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, 1)
    _set_dwm_attribute(hwnd, DWMWA_BORDER_COLOR, DWM_DARK_SURFACE_COLOR)
    _set_dwm_attribute(hwnd, DWMWA_CAPTION_COLOR, DWM_DARK_SURFACE_COLOR)
    _repaint_frame(hwnd)


def set_title_bar_light(window) -> None:
    if sys.platform != "win32":
        return
    hwnd = int(window.winId())
    _set_dwm_attribute(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, 0)
    _set_dwm_attribute(hwnd, DWMWA_BORDER_COLOR, DWMWA_COLOR_NONE)
    _set_dwm_attribute(hwnd, DWMWA_CAPTION_COLOR, DWMWA_COLOR_NONE)
    _repaint_frame(hwnd)


def apply_list_view_palette(view, dark: bool) -> None:
    palette = view.palette()
    if dark:
        palette.setColor(QPalette.ColorRole.Base, QColor("#2b2b2b"))
        palette.setColor(QPalette.ColorRole.Text, QColor("#f0f0f0"))
        palette.setColor(QPalette.ColorRole.Highlight, QColor("#242424"))
        palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    else:
        palette.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
        palette.setColor(QPalette.ColorRole.Text, QColor("#1e1e1e"))
        palette.setColor(QPalette.ColorRole.Highlight, QColor("#e4e4e4"))
        palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#000000"))
    view.setPalette(palette)
