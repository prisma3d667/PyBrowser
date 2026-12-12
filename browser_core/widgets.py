"""Кастомные виджеты UI: ComboBox со стрелкой, SpinBox с иконками +/-, ZoomPopup, BrowserView и BrowserPage."""

from __future__ import annotations

import sys

from PySide6.QtCore import QEvent, QPoint, Qt, QTimer
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListView,
    QMenu,
    QPushButton,
    QSpinBox,
)
from PySide6.QtWebEngineCore import (
    QWebEngineCertificateError,
    QWebEngineContextMenuRequest,
    QWebEnginePage,
    QWebEngineSettings,
)
from PySide6.QtWebEngineWidgets import QWebEngineView

from .theme import apply_list_view_palette, make_svg_icon, make_svg_pixmap


class ArrowComboBox(QComboBox):
    def __init__(self, dark: bool = False, parent=None) -> None:
        super().__init__(parent)
        self._dark = dark
        self._arrow_pixmap = make_svg_pixmap(
            "chevron_down", "#e0e0e0" if dark else "#222222", size=14
        )

    def set_dark_mode(self, dark: bool) -> None:
        self._dark = dark
        self._arrow_pixmap = make_svg_pixmap(
            "chevron_down", "#e0e0e0" if dark else "#222222", size=14
        )
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        arrow_size = 14
        x = self.width() - 18 - (arrow_size // 2)
        y = (self.height() - arrow_size) // 2
        if not self.isEnabled():
            painter.setOpacity(0.45)
        painter.drawPixmap(x, y, self._arrow_pixmap)
        painter.end()


class _SpinActionButton(QPushButton):
    """Чистая кнопка (- или +) без встроенных стрелок QSpinBox."""

    def __init__(self, icon_name: str, dark: bool, parent=None) -> None:
        super().__init__(parent)
        self._icon_name = icon_name
        self._dark = dark
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedWidth(24)
        self.setSizePolicy(self.sizePolicy().horizontalPolicy(), self.sizePolicy().verticalPolicy())
        self.apply_theme(dark)

    def apply_theme(self, dark: bool) -> None:
        self._dark = dark
        icon_col = "#e0e0e0" if dark else "#222222"
        dis_col = "#686868" if dark else "#a8a8a8"
        self.setIcon(make_svg_icon(self._icon_name, icon_col, dis_col, size=14))
        sizes = self.icon().availableSizes()
        self.setIconSize(self.icon().actualSize(sizes[0]) if sizes else self.iconSize())
        if dark:
            self.setStyleSheet("""
                QPushButton {
                    background-color: #3f3f3f;
                    border: 1px solid #555555;
                    border-radius: 3px;
                    padding: 0px;
                    margin: 0px;
                }
                QPushButton:hover {
                    background-color: #4f4f4f;
                    border-color: #6e6e6e;
                }
                QPushButton:pressed {
                    background-color: #007acc;
                    border-color: #007acc;
                }
                QPushButton:disabled {
                    background-color: #323232;
                    border-color: #464646;
                }
            """)
        else:
            self.setStyleSheet("""
                QPushButton {
                    background-color: #f0f0f0;
                    border: 1px solid #c4c4c4;
                    border-radius: 3px;
                    padding: 0px;
                    margin: 0px;
                }
                QPushButton:hover {
                    background-color: #e2e2e2;
                    border-color: #a0a0a0;
                }
                QPushButton:pressed {
                    background-color: #cce4f7;
                    border-color: #007acc;
                }
                QPushButton:disabled {
                    background-color: #f6f6f6;
                    border-color: #dcdcdc;
                }
            """)


class IconSpinBox(QSpinBox):
    """QSpinBox с полноценными дочерними кнопками '-' и '+' внутри правого края."""

    def __init__(self, dark: bool = False, parent=None) -> None:
        super().__init__(parent)
        self._dark = dark
        self.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)

        self._btn_minus = _SpinActionButton("minus", dark, self)
        self._btn_plus = _SpinActionButton("plus", dark, self)
        self._btn_minus.clicked.connect(self.stepDown)
        self._btn_plus.clicked.connect(self.stepUp)
        self._sync_button_states()
        self.valueChanged.connect(lambda _v: self._sync_button_states())

    def _sync_button_states(self) -> None:
        enabled = self.isEnabled()
        self._btn_minus.setEnabled(enabled and self.value() > self.minimum())
        self._btn_plus.setEnabled(enabled and self.value() < self.maximum())

    def setRange(self, minimum: int, maximum: int) -> None:
        super().setRange(minimum, maximum)
        self._sync_button_states()

    def setMinimum(self, min_val: int) -> None:
        super().setMinimum(min_val)
        self._sync_button_states()

    def setMaximum(self, max_val: int) -> None:
        super().setMaximum(max_val)
        self._sync_button_states()

    def setEnabled(self, enabled: bool) -> None:
        super().setEnabled(enabled)
        self._sync_button_states()

    def set_dark_mode(self, dark: bool) -> None:
        self._dark = dark
        self._btn_minus.apply_theme(dark)
        self._btn_plus.apply_theme(dark)
        self._sync_button_states()

    def _layout_buttons(self) -> None:
        btn_w = 24
        gap = 3
        top = 2
        h = max(12, self.height() - top - 2)
        plus_x = self.width() - 2 - btn_w
        minus_x = plus_x - gap - btn_w
        self._btn_minus.setGeometry(minus_x, top, btn_w, h)
        self._btn_plus.setGeometry(plus_x, top, btn_w, h)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._layout_buttons()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._layout_buttons()


def make_combo(dark: bool = False) -> ArrowComboBox:
    combo = ArrowComboBox(dark=dark)
    view = QListView(combo)
    view.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    apply_list_view_palette(view, dark)
    combo.setView(view)
    return combo


class ZoomPopup(QFrame):
    """Всплывающая плашка масштаба страницы возле адресной строки."""

    def __init__(self, browser_window) -> None:
        super().__init__(browser_window)
        self.browser = browser_window
        self.setObjectName("zoomPopup")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 5, 8, 5)
        layout.setSpacing(6)

        self.icon_label = QLabel()
        self.icon_label.setFixedSize(16, 16)
        layout.addWidget(self.icon_label)

        self.percent_label = QLabel("100%")
        self.percent_label.setMinimumWidth(42)
        self.percent_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.percent_label)

        self.btn_minus = QPushButton()
        self.btn_minus.setFixedSize(24, 22)
        self.btn_minus.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_minus.clicked.connect(lambda: self.browser.step_zoom(-1))
        layout.addWidget(self.btn_minus)

        self.btn_plus = QPushButton()
        self.btn_plus.setFixedSize(24, 22)
        self.btn_plus.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_plus.clicked.connect(lambda: self.browser.step_zoom(1))
        layout.addWidget(self.btn_plus)

        self.btn_reset = QPushButton()
        self.btn_reset.setFixedHeight(22)
        self.btn_reset.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reset.clicked.connect(lambda: self.browser.set_zoom(1.0))
        layout.addWidget(self.btn_reset)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.setInterval(2200)
        self._hide_timer.timeout.connect(self._on_timer_timeout)

        self.refresh_texts()
        self.apply_theme(dark=False)
        self.hide()

    def refresh_texts(self) -> None:
        tr = self.browser.tr
        kb = self.browser.keybinds
        self.btn_minus.setToolTip(tr("zoom.minus_tooltip", shortcut=kb.get("zoom_out_alt")))
        self.btn_plus.setToolTip(tr("zoom.plus_tooltip", shortcut=kb.get("zoom_in_alt2")))
        self.btn_reset.setText(tr("zoom.reset"))
        self.btn_reset.setToolTip(tr("zoom.reset_tooltip", shortcut=kb.get("zoom_reset")))

    def apply_theme(self, dark: bool) -> None:
        icon_color = "#f0f0f0" if dark else "#222222"
        disabled_color = "#686868" if dark else "#a8a8a8"
        self.icon_label.setPixmap(make_svg_pixmap("zoom", icon_color, size=16))
        self.btn_minus.setIcon(make_svg_icon("minus", icon_color, disabled_color, size=12))
        self.btn_plus.setIcon(make_svg_icon("plus", icon_color, disabled_color, size=12))

        if dark:
            self.setStyleSheet("""
                QFrame#zoomPopup { background-color: #2b2b2b; border: 1px solid #4a4a4a; border-radius: 7px; }
                QLabel { color: #f0f0f0; font-family: 'Segoe UI', sans-serif; font-size: 13px; font-weight: 600; background: transparent; border: none; }
                QPushButton { background-color: #3a3a3a; color: #f0f0f0; border: 1px solid #525252; border-radius: 4px; padding: 0px 6px; font-size: 12px; }
                QPushButton:hover { background-color: #4a4a4a; }
                QPushButton:pressed { background-color: #007acc; }
            """)
        else:
            self.setStyleSheet("""
                QFrame#zoomPopup { background-color: #ffffff; border: 1px solid #c6c6c6; border-radius: 7px; }
                QLabel { color: #1e1e1e; font-family: 'Segoe UI', sans-serif; font-size: 13px; font-weight: 600; background: transparent; border: none; }
                QPushButton { background-color: #f2f2f2; color: #1e1e1e; border: 1px solid #cccccc; border-radius: 4px; padding: 0px 6px; font-size: 12px; }
                QPushButton:hover { background-color: #e2e2e2; }
                QPushButton:pressed { background-color: #cce4f7; }
            """)

    def show_zoom(self, factor: float) -> None:
        percent = int(round(factor * 100))
        self.percent_label.setText(f"{percent}%")
        self.btn_reset.setEnabled(percent != 100)
        self.adjustSize()
        self.reposition()
        self.show()
        self.raise_()
        self._hide_timer.start()

    def reposition(self) -> None:
        toolbar = self.browser.toolbar
        url_bar = self.browser.url_bar
        if toolbar.isVisible() and url_bar.isVisible():
            bottom_right = url_bar.mapTo(self.browser, QPoint(url_bar.width(), url_bar.height()))
            x = bottom_right.x() - self.width()
            y = bottom_right.y() + 6
        else:
            x = self.browser.width() - self.width() - 18
            y = 14
        x = max(8, min(x, self.browser.width() - self.width() - 8))
        y = max(8, min(y, self.browser.height() - self.height() - 8))
        self.move(x, y)

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        if self.isVisible():
            self._hide_timer.start(1000)

    def _on_timer_timeout(self) -> None:
        if self.underMouse():
            self._hide_timer.start(800)
        else:
            self.hide()


class BrowserView(QWebEngineView):
    """Виджет веб-страницы с кастомным контекстным меню и перехватом Ctrl+Колесо."""

    def __init__(self, window_ref, parent=None) -> None:
        super().__init__(parent)
        self.window_ref = window_ref
        self._filtered_children: set[int] = set()
        self._install_wheel_filter()

    def _install_wheel_filter(self) -> None:
        self.installEventFilter(self)
        for child in self.children():
            self._attach_filter(child)

    def _attach_filter(self, obj) -> None:
        if obj is not None and id(obj) not in self._filtered_children and hasattr(obj, "installEventFilter"):
            obj.installEventFilter(self)
            self._filtered_children.add(id(obj))

    def childEvent(self, event) -> None:
        super().childEvent(event)
        child = event.child()
        if event.type() == QEvent.Type.ChildAdded:
            self._attach_filter(child)
        elif event.type() == QEvent.Type.ChildRemoved and child is not None:
            self._filtered_children.discard(id(child))

    def eventFilter(self, watched, event) -> bool:
        if event.type() == QEvent.Type.Wheel:
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                if not event.isAccepted():
                    delta = event.angleDelta().y()
                    if delta > 0:
                        self.window_ref.step_zoom(1)
                    elif delta < 0:
                        self.window_ref.step_zoom(-1)
                    event.accept()
                return True
        return super().eventFilter(watched, event)

    def wheelEvent(self, event) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if not event.isAccepted():
                delta = event.angleDelta().y()
                if delta > 0:
                    self.window_ref.step_zoom(1)
                elif delta < 0:
                    self.window_ref.step_zoom(-1)
                event.accept()
            return
        super().wheelEvent(event)

    def contextMenuEvent(self, event) -> None:
        menu = QMenu(self)
        tr = self.window_ref.tr
        dark = self.window_ref.is_dark_mode
        normal_color = "#f0f0f0" if dark else "#222222"
        disabled_color = "#686868" if dark else "#a8a8a8"

        def icon(name: str):
            return make_svg_icon(name, normal_color, disabled_color, size=16)

        req = self.lastContextMenuRequest()
        has_image = (
            req is not None
            and req.mediaType() == QWebEngineContextMenuRequest.MediaType.MediaTypeImage
            and req.mediaUrl().isValid()
        )

        if has_image:
            media_url = req.mediaUrl()
            act_open_img = menu.addAction(icon("new_tab"), tr("context_menu.open_image_new_tab"))
            act_open_img.triggered.connect(
                lambda checked=False, u=media_url: self.window_ref.add_new_tab(u, background=False)
            )
            act_save_img = menu.addAction(icon("save"), tr("context_menu.save_image_as"))
            act_save_img.triggered.connect(
                lambda checked=False, u=media_url: self.window_ref.download_image_url(self, u)
            )
            act_copy_img_url = menu.addAction(icon("copy"), tr("context_menu.copy_image_url"))
            act_copy_img_url.triggered.connect(
                lambda checked=False, u=media_url: QApplication.clipboard().setText(u.toString())
            )
            menu.addSeparator()

        act_back = menu.addAction(icon("back"), tr("context_menu.back"))
        act_back.setEnabled(self.history().canGoBack())
        act_back.triggered.connect(self.back)

        act_forward = menu.addAction(icon("forward"), tr("context_menu.forward"))
        act_forward.setEnabled(self.history().canGoForward())
        act_forward.triggered.connect(self.forward)

        act_reload = menu.addAction(icon("reload"), tr("context_menu.reload"))
        act_reload.triggered.connect(self.window_ref.reload_page)

        menu.addSeparator()

        if self.selectedText():
            act_copy = menu.addAction(icon("copy"), tr("context_menu.copy"))
            act_copy.triggered.connect(lambda: self.triggerPageAction(QWebEnginePage.WebAction.Copy))
            menu.addSeparator()

        act_save = menu.addAction(icon("save"), tr("context_menu.save_page_as"))
        act_save.triggered.connect(lambda: self.window_ref.save_current_page(self))

        act_source = menu.addAction(icon("source"), tr("context_menu.view_source"))
        act_source.triggered.connect(lambda: self.window_ref.view_page_source(self))

        menu.exec(event.globalPos())


class BrowserPage(QWebEnginePage):
    def __init__(self, profile, window, parent=None) -> None:
        super().__init__(profile, parent)
        self.window_ref = window
        self.is_error_page = False
        self.last_error_reason = ""
        self.last_error_code = ""
        settings = self.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.FullScreenSupportEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows, window.popups_enabled)
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, window.js_enabled)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.AutoLoadImages, window.load_images)
        settings.setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, window.webgl_enabled)
        settings.setAttribute(QWebEngineSettings.WebAttribute.DnsPrefetchEnabled, window.dns_prefetch)
        settings.setAttribute(
            QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard,
            window.clipboard_access,
        )
        self.fullScreenRequested.connect(self._on_fullscreen_request)
        self.certificateError.connect(self._on_certificate_error)

    def _on_certificate_error(self, error: QWebEngineCertificateError) -> None:
        if self.window_ref.ignore_ssl_errors:
            error.acceptCertificate()
            return
        self.last_error_reason = self.window_ref.tr(
            "errors.ssl_cert_reason", description=error.description()
        )
        self.last_error_code = self.window_ref.tr(
            "errors.ssl_cert_code", name=error.type().name
        )
        error.rejectCertificate()

    def _on_fullscreen_request(self, request) -> None:
        request.accept()
        if request.toggleOn():
            self.window_ref.enter_fullscreen()
        else:
            self.window_ref.exit_fullscreen(from_web=True)

    def createWindow(self, window_type):
        background = window_type == QWebEnginePage.WebWindowType.WebBrowserBackgroundTab
        view = self.window_ref.add_new_tab(background=background, blank=True)
        return view.page()

    def javaScriptConsoleMessage(self, level, message, line, source) -> None:
        levels = QWebEnginePage.JavaScriptConsoleMessageLevel
        if level in (levels.ErrorMessageLevel, levels.WarningMessageLevel):
            print(f"[js:{level.name}] {message} ({source}:{line})", file=sys.stderr, flush=True)
