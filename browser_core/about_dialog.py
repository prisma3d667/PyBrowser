"""Окно 'О программе' и отдельный микроридер лицензии GNU GPL v3.0 (LICENSE)."""

from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase, QTextDocument
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from .constants import (
    APP_NAME,
    APP_VERSION,
    REG_USER_ROOT,
    get_app_dir,
    get_data_dirs,
)
from .theme import build_dialog_stylesheet, make_svg_icon, set_title_bar_dark, set_title_bar_light


def find_license_file() -> str:
    """Ищет файл LICENSE в корневой папке браузера и запасных путях."""
    candidates = [
        os.path.join(get_app_dir(), "LICENSE"),
        os.path.join(get_app_dir(), "LICENSE.txt"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "LICENSE"),
        os.path.join(os.getcwd(), "LICENSE"),
    ]
    for path in candidates:
        norm = os.path.abspath(path)
        if os.path.isfile(norm):
            return norm
    return os.path.abspath(candidates[0])


class LicenseMicroReader(QDialog):
    """Отдельный микроридер для просмотра файла LICENSE (GNU GPL v3.0) с поиском и масштабом шрифта."""

    def __init__(self, license_path: str | None = None, dark: bool = True, parent=None) -> None:
        super().__init__(parent)
        self._dark = dark
        self._font_size = 10
        self.license_path = os.path.abspath(license_path) if license_path else find_license_file()

        self.setWindowTitle(f"{APP_NAME} - LICENSE (GNU GPL v3.0)")
        self.resize(760, 560)
        self.setMinimumSize(520, 360)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        # Строка пути и кнопки масштаба шрифта через plus.svg / minus.svg
        top_bar = QHBoxLayout()
        top_bar.setSpacing(6)

        self.lbl_path = QLabel("GNU General Public License v3.0")
        self.lbl_path.setStyleSheet("font-weight: 600;")
        top_bar.addWidget(self.lbl_path, 1)

        self.btn_zoom_out = QPushButton()
        self.btn_zoom_out.setFixedSize(32, 30)
        self.btn_zoom_out.setToolTip("Уменьшить шрифт")
        self.btn_zoom_out.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_zoom_out.clicked.connect(lambda: self._change_font_size(-1))
        top_bar.addWidget(self.btn_zoom_out)

        self.btn_zoom_in = QPushButton()
        self.btn_zoom_in.setFixedSize(32, 30)
        self.btn_zoom_in.setToolTip("Увеличить шрифт")
        self.btn_zoom_in.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_zoom_in.clicked.connect(lambda: self._change_font_size(1))
        top_bar.addWidget(self.btn_zoom_in)

        root.addLayout(top_bar)

        # Панель поиска по тексту лицензии
        search_bar = QHBoxLayout()
        search_bar.setSpacing(6)

        self.edit_search = QLineEdit()
        self.edit_search.setPlaceholderText("Поиск по тексту лицензии...")
        self.edit_search.returnPressed.connect(self._find_next)
        search_bar.addWidget(self.edit_search, 1)

        self.btn_prev = QPushButton("Назад")
        self.btn_prev.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_prev.clicked.connect(self._find_prev)
        search_bar.addWidget(self.btn_prev)

        self.btn_next = QPushButton("Найти")
        self.btn_next.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_next.clicked.connect(self._find_next)
        search_bar.addWidget(self.btn_next)

        root.addLayout(search_bar)

        # Текстовое поле ридера
        self.viewer = QPlainTextEdit()
        self.viewer.setReadOnly(True)
        self.viewer.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        mono.setPointSize(self._font_size)
        self.viewer.setFont(mono)
        root.addWidget(self.viewer, 1)

        # Нижняя строка состояния и закрытие
        bottom_bar = QHBoxLayout()
        self.lbl_meta = QLabel("")
        bottom_bar.addWidget(self.lbl_meta, 1)

        self.btn_close = QPushButton("Закрыть")
        self.btn_close.setObjectName("primaryBtn")
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close.clicked.connect(self.accept)
        bottom_bar.addWidget(self.btn_close)

        root.addLayout(bottom_bar)

        self._apply_theme(dark)
        self._load_license(self.license_path)

    @staticmethod
    def _scrollbar_qss(dark: bool) -> str:
        if dark:
            return """
                QScrollBar:vertical {
                    background-color: #202020;
                    width: 14px;
                    margin: 2px;
                    border: 1px solid #383838;
                    border-radius: 6px;
                }
                QScrollBar::handle:vertical {
                    background-color: #5a5a5a;
                    min-height: 32px;
                    border-radius: 5px;
                    margin: 1px;
                }
                QScrollBar::handle:vertical:hover {
                    background-color: #767676;
                }
                QScrollBar::handle:vertical:pressed {
                    background-color: #007acc;
                }
                QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
                QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                    background: transparent;
                    border: none;
                    width: 0px;
                    height: 0px;
                }

                QScrollBar:horizontal {
                    background-color: #202020;
                    height: 14px;
                    margin: 2px;
                    border: 1px solid #383838;
                    border-radius: 6px;
                }
                QScrollBar::handle:horizontal {
                    background-color: #5a5a5a;
                    min-width: 36px;
                    border-radius: 5px;
                    margin: 1px;
                }
                QScrollBar::handle:horizontal:hover {
                    background-color: #767676;
                }
                QScrollBar::handle:horizontal:pressed {
                    background-color: #007acc;
                }
                QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
                QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
                    background: transparent;
                    border: none;
                    width: 0px;
                    height: 0px;
                }
            """
        return """
            QScrollBar:vertical {
                background-color: #efefef;
                width: 14px;
                margin: 2px;
                border: 1px solid #d0d0d0;
                border-radius: 6px;
            }
            QScrollBar::handle:vertical {
                background-color: #b4b4b4;
                min-height: 32px;
                border-radius: 5px;
                margin: 1px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #969696;
            }
            QScrollBar::handle:vertical:pressed {
                background-color: #007acc;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: transparent;
                border: none;
                width: 0px;
                height: 0px;
            }

            QScrollBar:horizontal {
                background-color: #efefef;
                height: 14px;
                margin: 2px;
                border: 1px solid #d0d0d0;
                border-radius: 6px;
            }
            QScrollBar::handle:horizontal {
                background-color: #b4b4b4;
                min-width: 36px;
                border-radius: 5px;
                margin: 1px;
            }
            QScrollBar::handle:horizontal:hover {
                background-color: #969696;
            }
            QScrollBar::handle:horizontal:pressed {
                background-color: #007acc;
            }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
            QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
                background: transparent;
                border: none;
                width: 0px;
                height: 0px;
            }
        """

    def _apply_theme(self, dark: bool) -> None:
        self._dark = bool(dark)
        self.setStyleSheet(build_dialog_stylesheet(self._dark))
        sb_qss = self._scrollbar_qss(self._dark)
        if self._dark:
            viewer_qss = (
                "QPlainTextEdit { background-color: #2b2b2b; color: #f0f0f0; "
                "border: 1px solid #454545; border-radius: 4px; padding: 6px; }"
                + sb_qss
            )
        else:
            viewer_qss = (
                "QPlainTextEdit { background-color: #ffffff; color: #1e1e1e; "
                "border: 1px solid #c4c4c4; border-radius: 4px; padding: 6px; }"
                + sb_qss
            )
        self.viewer.setStyleSheet(viewer_qss)
        icon_col = "#f0f0f0" if dark else "#222222"
        dis_col = "#686868" if dark else "#a8a8a8"
        self.btn_zoom_out.setIcon(make_svg_icon("minus", icon_col, dis_col, size=14))
        self.btn_zoom_in.setIcon(make_svg_icon("plus", icon_col, dis_col, size=14))
        if dark:
            set_title_bar_dark(self)
        else:
            set_title_bar_light(self)

    def _change_font_size(self, delta: int) -> None:
        self._font_size = max(8, min(20, self._font_size + delta))
        font = self.viewer.font()
        font.setPointSize(self._font_size)
        self.viewer.setFont(font)

    def _load_license(self, path: str) -> None:
        self.license_path = os.path.abspath(path)
        self.lbl_path.setText("GNU General Public License v3.0")
        if not os.path.isfile(self.license_path):
            self.viewer.setPlainText(
                f"Файл LICENSE не найден по пути:\n{self.license_path}\n\n"
                "Положите файл LICENSE (GNU General Public License v3.0) в корневую папку браузера."
            )
            self.lbl_meta.setText("Файл не найден")
            return

        try:
            with open(self.license_path, "r", encoding="utf-8", errors="replace") as fh:
                content = fh.read()
        except OSError as exc:
            self.viewer.setPlainText(f"Не удалось прочитать файл лицензии:\n{exc}")
            self.lbl_meta.setText("Ошибка чтения")
            return

        self.viewer.setPlainText(content)
        lines_count = content.count("\n") + (1 if content else 0)
        size_kb = os.path.getsize(self.license_path) / 1024.0
        self.lbl_meta.setText(f"GNU GPL v3.0  |  Строк: {lines_count}  |  {size_kb:.1f} KB")

    def _find_next(self) -> None:
        query = self.edit_search.text()
        if not query:
            return
        found = self.viewer.find(query)
        if not found:
            cursor = self.viewer.textCursor()
            cursor.movePosition(cursor.MoveOperation.Start)
            self.viewer.setTextCursor(cursor)
            if not self.viewer.find(query):
                QMessageBox.information(self, "Поиск", "Совпадений не найдено.")

    def _find_prev(self) -> None:
        query = self.edit_search.text()
        if not query:
            return
        found = self.viewer.find(query, QTextDocument.FindFlag.FindBackward)
        if not found:
            cursor = self.viewer.textCursor()
            cursor.movePosition(cursor.MoveOperation.End)
            self.viewer.setTextCursor(cursor)
            if not self.viewer.find(query, QTextDocument.FindFlag.FindBackward):
                QMessageBox.information(self, "Поиск", "Совпадений не найдено.")


class AboutDialog(QDialog):
    """Небольшая справка о браузере и кнопка запуска микроридера LICENSE."""

    def __init__(self, browser_window) -> None:
        super().__init__(browser_window)
        self.browser = browser_window
        self.setWindowTitle(f"About - {APP_NAME}")
        self.setMinimumWidth(460)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        lbl_title = QLabel(f"{APP_NAME} v{APP_VERSION}")
        title_font = QFont(lbl_title.font())
        title_font.setPointSize(14)
        title_font.setBold(True)
        lbl_title.setFont(title_font)
        root.addWidget(lbl_title)

        lbl_desc = QLabel(
            "Веб-браузер экосистемы RPyOS на базе Qt WebEngine с хранением настроек "
            "в реестре Windows (HKCU), локализацией и настраиваемыми горячими клавишами."
        )
        lbl_desc.setWordWrap(True)
        root.addWidget(lbl_desc)

        card = QFrame()
        card.setObjectName("infoCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(10, 8, 10, 8)
        card_layout.setSpacing(4)

        for line in (
            f"Приложение: {APP_NAME} v{APP_VERSION} (экосистема RPyOS)",
            "Движок: Qt WebEngine (PySide6)",
            "Лицензия: GNU General Public License v3.0 (GPL-3.0)",
            f"Ветка реестра: HKCU\\{REG_USER_ROOT}",
        ):
            lbl = QLabel(line)
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            lbl.setWordWrap(True)
            card_layout.addWidget(lbl)

        root.addWidget(card)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.btn_license = QPushButton("Открыть LICENSE (GPL 3.0)")
        self.btn_license.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_license.clicked.connect(self._open_license_reader)
        btn_row.addWidget(self.btn_license)

        btn_row.addStretch()

        self.btn_close = QPushButton("Закрыть")
        self.btn_close.setObjectName("primaryBtn")
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close.clicked.connect(self.accept)
        btn_row.addWidget(self.btn_close)

        root.addLayout(btn_row)

        dark = bool(getattr(self.browser, "is_dark_mode", False))
        self.setStyleSheet(build_dialog_stylesheet(dark))
        if dark:
            set_title_bar_dark(self)
        else:
            set_title_bar_light(self)

    def _open_license_reader(self) -> None:
        dark = bool(getattr(self.browser, "is_dark_mode", False))
        reader = LicenseMicroReader(find_license_file(), dark=dark, parent=self)
        reader.exec()
