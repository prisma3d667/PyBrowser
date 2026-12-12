"""Главное окно RPyOS Browser v1.0."""

from __future__ import annotations

import base64
import html as html_module
import json
import os
import re
import sys

from PySide6.QtCore import QByteArray, QSize, Qt, QUrl
from PySide6.QtGui import QAction, QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFileDialog,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QStatusBar,
    QTabWidget,
    QToolBar,
)
from PySide6.QtWebEngineCore import (
    QWebEngineDownloadRequest,
    QWebEngineProfile,
    QWebEngineSettings,
    QWebEngineUrlRequestInterceptor,
)

from .constants import (
    ACCEPT_LANGUAGE,
    APP_NAME,
    APP_VERSION,
    CLEAR_SITE_STORAGE_JS,
    DEFAULT_HOME_URL,
    PROFILE_STORAGE_NAME,
    SEARCH_ENGINES,
    USER_AGENT,
    ZOOM_STEPS,
    get_data_dirs,
)
from .i18n import LocalizationManager, detect_language_from_registry
from .keybinds import KeybindManager
from .registry import RegistryManager
from .about_dialog import AboutDialog
from .settings_dialog import SettingsDialog
from .theme import (
    DARK_STYLE,
    ERROR_PAGE,
    LIGHT_STYLE,
    make_svg_icon,
    set_title_bar_dark,
    set_title_bar_light,
)
from .utils import (
    build_url,
    classify_load_error,
    color_is_dark,
    domain_matches,
    extract_domain,
    sanitize_filename,
)
from .widgets import BrowserPage, BrowserView, ZoomPopup


class _RequestHeaderInterceptor(QWebEngineUrlRequestInterceptor):
    """Добавляет заголовок DNT (Do Not Track), если включено в настройках."""

    def __init__(self, browser_window) -> None:
        super().__init__(browser_window)
        self.browser = browser_window

    def interceptRequest(self, info) -> None:
        if self.browser.do_not_track:
            info.setHttpHeader(b"DNT", b"1")


class BrowserWindow(QMainWindow):
    def __init__(self, entry_script_path: str, initial_urls: list[str] | None = None) -> None:
        super().__init__()
        self.entry_script_path = os.path.abspath(entry_script_path)
        self.i18n = LocalizationManager()
        self.tr = self.i18n.tr
        self.keybinds = KeybindManager()
        self.registry = RegistryManager(tr_func=self.tr)
        self.profile_dir, self.cache_dir = get_data_dirs()

        self.is_dark_mode = False
        self.was_maximized = False
        self._active_downloads: list[QWebEngineDownloadRequest] = []
        self._toolbar_actions: dict[str, QAction] = {}
        self._shortcuts: list[QShortcut] = []
        self._stored_cookies = []
        self.known_cookie_domains: set[str] = set()

        self.language = self.i18n.lang_code
        self.theme_mode = "auto"
        self.home_url = DEFAULT_HOME_URL
        self.search_engine = "google"
        self.startup_mode = "home"
        self.default_zoom = 1.0
        self.show_home_button = True
        self.show_status_bar = True
        self.compact_tabs = False
        self.open_links_in_bg = True
        self.download_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        self.ask_download_location = True

        self.js_enabled = True
        self.popups_enabled = True
        self.load_images = True
        self.webgl_enabled = True
        self.clipboard_access = False
        self.youtube_controls_fix = True

        self.custom_user_agent = USER_AGENT
        self.cache_max_mb = 512
        self.dns_prefetch = True
        self.do_not_track = False
        self.ignore_ssl_errors = False
        self.clear_on_exit = False

        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.resize(1320, 860)
        self.load_settings_from_registry()
        self.set_language(self.language)

        self.profile = self._init_persistent_profile()

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.setElideMode(Qt.TextElideMode.ElideRight)
        self.tabs.tabBar().setExpanding(False)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.setCentralWidget(self.tabs)

        self._create_toolbar()
        self._create_shortcuts()

        self.status = QStatusBar()
        self.setStatusBar(self.status)

        self.zoom_popup = ZoomPopup(self)
        self.apply_language_ui()
        self.apply_user_preferences(initial=True)

        opened_cli = False
        if initial_urls:
            for raw_u in initial_urls:
                q = build_url(raw_u)
                if q is not None:
                    self.add_new_tab(q)
                    opened_cli = True

        if not opened_cli:
            if self.startup_mode == "restore" and self._restore_session():
                pass
            else:
                self.add_new_tab(QUrl(self.home_url))

    def set_language(self, lang_code: str) -> None:
        self.language = self.i18n.set_language(lang_code)
        self.registry.set_translator(self.tr)
        self.apply_language_ui()

    def switch_language(self, lang_code: str) -> None:
        normalized = "ru_ru" if (lang_code or "").strip().lower() == "ru_ru" else "en_us"
        if self.language == normalized and self.i18n.lang_code == normalized:
            msg = self.tr("status.lang_already_active", lang=normalized)
            if msg == "status.lang_already_active":
                msg = "Язык уже выбран: RU" if normalized == "ru_ru" else "Language already active: EN"
            self.status.showMessage(msg, 2500)
            return

        self.set_language(normalized)
        self.registry.set_pref("language", self.language)
        if normalized == "ru_ru":
            msg = self.tr("status.lang_switched_ru")
            if msg == "status.lang_switched_ru":
                msg = "Язык переключен на русский (RU)"
        else:
            msg = self.tr("status.lang_switched_en")
            if msg == "status.lang_switched_en":
                msg = "Language switched to English (EN)"
        self.status.showMessage(msg, 3000)

    def apply_language_ui(self) -> None:
        if hasattr(self, "toolbar"):
            self.toolbar.setWindowTitle(self.tr("toolbar.name"))
            self.act_new_tab.setToolTip(
                self.tr("toolbar.new_tab", shortcut=self.keybinds.get("new_tab"))
            )
            self.act_back.setToolTip(
                self.tr("toolbar.back", shortcut=self.keybinds.get("go_back"))
            )
            self.act_forward.setToolTip(
                self.tr("toolbar.forward", shortcut=self.keybinds.get("go_forward"))
            )
            self.act_reload.setToolTip(
                self.tr("toolbar.reload", shortcut=self.keybinds.get("reload"))
            )
            self.act_home.setToolTip(self.tr("toolbar.home"))
            self.url_bar.setPlaceholderText(self.tr("toolbar.url_placeholder"))
            self.go_button.setText(self.tr("toolbar.go"))
            self.act_settings.setToolTip(
                self.tr("toolbar.settings", shortcut=self.keybinds.get("open_settings"))
            )
            if hasattr(self, "act_about"):
                tip_about = self.tr("toolbar.about")
                self.act_about.setToolTip("About" if tip_about == "toolbar.about" else tip_about)

        if hasattr(self, "zoom_popup"):
            self.zoom_popup.refresh_texts()

        if hasattr(self, "tabs"):
            idx = self.tabs.currentIndex()
            title = self.tabs.tabText(idx) if idx >= 0 else ""
            base_title = f"{APP_NAME} v{APP_VERSION}"
            self.setWindowTitle(f"{title} - {base_title}" if title else base_title)

    def load_settings_from_registry(self) -> None:
        geom_b64 = self.registry.get_pref("geometry_b64", "")
        if geom_b64:
            try:
                self.restoreGeometry(QByteArray(base64.b64decode(geom_b64)))
            except Exception:
                pass

        self.language = self.registry.resolve_language("language", fallback=detect_language_from_registry())

        theme = self.registry.get_pref("theme_mode", "auto")
        if theme in ("system", "auto", "light", "dark"):
            self.theme_mode = theme

        self.home_url = self.registry.get_pref("home_url", DEFAULT_HOME_URL) or DEFAULT_HOME_URL

        engine = self.registry.get_pref("search_engine", "google")
        if engine in SEARCH_ENGINES:
            self.search_engine = engine

        startup = self.registry.get_pref("startup_mode", "home")
        if startup in ("restore", "home"):
            self.startup_mode = startup

        zoom_val = float(self.registry.get_pref("default_zoom", 1.0))
        self.default_zoom = min(3.0, max(0.25, zoom_val))

        self.show_home_button = bool(self.registry.get_pref("show_home_button", True))
        self.show_status_bar = bool(self.registry.get_pref("show_status_bar", True))
        self.compact_tabs = bool(self.registry.get_pref("compact_tabs", False))
        self.open_links_in_bg = bool(self.registry.get_pref("open_links_in_bg", True))

        saved_dl = self.registry.get_pref("download_dir", "")
        if saved_dl:
            self.download_dir = saved_dl
        self.ask_download_location = bool(self.registry.get_pref("ask_download_location", True))

        self.js_enabled = bool(self.registry.get_pref("js_enabled", True))
        self.popups_enabled = bool(self.registry.get_pref("popups_enabled", True))
        self.load_images = bool(self.registry.get_pref("load_images", True))
        self.webgl_enabled = bool(self.registry.get_pref("webgl_enabled", True))
        self.clipboard_access = bool(self.registry.get_pref("clipboard_access", False))
        self.youtube_controls_fix = bool(self.registry.get_pref("youtube_controls_fix", True))

        self.custom_user_agent = self.registry.get_pref("custom_user_agent", USER_AGENT) or USER_AGENT
        self.cache_max_mb = max(64, min(4096, int(self.registry.get_pref("cache_max_mb", 512))))
        self.dns_prefetch = bool(self.registry.get_pref("dns_prefetch", True))
        self.do_not_track = bool(self.registry.get_pref("do_not_track", False))
        self.ignore_ssl_errors = bool(self.registry.get_pref("ignore_ssl_errors", False))
        self.clear_on_exit = bool(self.registry.get_pref("clear_on_exit", False))

    def save_settings_to_registry(self) -> None:
        geom_bytes = bytes(self.saveGeometry().toBase64()).decode("ascii")
        self.registry.set_pref("geometry_b64", geom_bytes)
        self.registry.set_pref("language", self.language)
        self.registry.set_pref("theme_mode", self.theme_mode)
        self.registry.set_pref("home_url", self.home_url)
        self.registry.set_pref("search_engine", self.search_engine)
        self.registry.set_pref("startup_mode", self.startup_mode)
        self.registry.set_pref("default_zoom", self.default_zoom)
        self.registry.set_pref("show_home_button", self.show_home_button)
        self.registry.set_pref("show_status_bar", self.show_status_bar)
        self.registry.set_pref("compact_tabs", self.compact_tabs)
        self.registry.set_pref("open_links_in_bg", self.open_links_in_bg)
        self.registry.set_pref("download_dir", self.download_dir)
        self.registry.set_pref("ask_download_location", self.ask_download_location)

        self.registry.set_pref("js_enabled", self.js_enabled)
        self.registry.set_pref("popups_enabled", self.popups_enabled)
        self.registry.set_pref("load_images", self.load_images)
        self.registry.set_pref("webgl_enabled", self.webgl_enabled)
        self.registry.set_pref("clipboard_access", self.clipboard_access)
        self.registry.set_pref("youtube_controls_fix", self.youtube_controls_fix)

        self.registry.set_pref("custom_user_agent", self.custom_user_agent)
        self.registry.set_pref("cache_max_mb", self.cache_max_mb)
        self.registry.set_pref("dns_prefetch", self.dns_prefetch)
        self.registry.set_pref("do_not_track", self.do_not_track)
        self.registry.set_pref("ignore_ssl_errors", self.ignore_ssl_errors)
        self.registry.set_pref("clear_on_exit", self.clear_on_exit)
        self._save_session()

    def _save_session(self) -> None:
        urls = []
        zooms = []
        for i in range(self.tabs.count()):
            view = self.tabs.widget(i)
            if view is None:
                continue
            url_str = view.url().toString()
            if url_str and url_str != "about:blank":
                urls.append(url_str)
                zooms.append(round(view.zoomFactor(), 2))
        self.registry.set_session("urls", json.dumps(urls))
        self.registry.set_session("zooms", json.dumps(zooms))
        self.registry.set_session("active_index", self.tabs.currentIndex())

    def _restore_session(self) -> bool:
        raw_urls = self.registry.get_session("urls", "")
        if not raw_urls:
            return False
        try:
            urls = json.loads(raw_urls)
        except Exception:
            return False
        if not isinstance(urls, list) or not urls:
            return False

        try:
            zooms = json.loads(self.registry.get_session("zooms", "[]") or "[]")
        except Exception:
            zooms = []
        active_index = int(self.registry.get_session("active_index", 0))

        created = 0
        self.tabs.blockSignals(True)
        try:
            for idx, url_str in enumerate(urls):
                if not isinstance(url_str, str) or not url_str.strip():
                    continue
                qurl = QUrl(url_str.strip())
                if not qurl.isValid():
                    continue
                view = self.add_new_tab(qurl, background=True)
                if idx < len(zooms) and isinstance(zooms[idx], (int, float)):
                    view.setZoomFactor(min(3.0, max(0.25, float(zooms[idx]))))
                created += 1
        finally:
            self.tabs.blockSignals(False)

        if created == 0:
            return False

        target_idx = max(0, min(active_index, self.tabs.count() - 1))
        self.tabs.setCurrentIndex(target_idx)
        self._on_tab_changed(target_idx)
        return True

    def _init_persistent_profile(self) -> QWebEngineProfile:
        profile = QWebEngineProfile(PROFILE_STORAGE_NAME, self)
        profile.setPersistentStoragePath(self.profile_dir)
        profile.setCachePath(self.cache_dir)
        profile.setPersistentCookiesPolicy(
            QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies
        )
        profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.DiskHttpCache)
        profile.setHttpCacheMaximumSize(self.cache_max_mb * 1024 * 1024)
        profile.setHttpUserAgent(self.custom_user_agent)
        profile.setHttpAcceptLanguage(ACCEPT_LANGUAGE)

        self._interceptor = _RequestHeaderInterceptor(self)
        profile.setUrlRequestInterceptor(self._interceptor)

        self._sync_web_settings(profile.settings())

        cookie_store = profile.cookieStore()
        cookie_store.cookieAdded.connect(self._on_cookie_added)
        cookie_store.cookieRemoved.connect(self._on_cookie_removed)
        cookie_store.loadAllCookies()

        profile.downloadRequested.connect(self._on_download_requested)
        return profile

    def _sync_web_settings(self, settings: QWebEngineSettings) -> None:
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.FullScreenSupportEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, self.js_enabled)
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows, self.popups_enabled)
        settings.setAttribute(QWebEngineSettings.WebAttribute.AutoLoadImages, self.load_images)
        settings.setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, self.webgl_enabled)
        settings.setAttribute(QWebEngineSettings.WebAttribute.DnsPrefetchEnabled, self.dns_prefetch)
        settings.setAttribute(
            QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard,
            self.clipboard_access,
        )

    def apply_user_preferences(self, initial: bool = False) -> None:
        self.act_home.setVisible(self.show_home_button)
        if not self.isFullScreen():
            self.status.setVisible(self.show_status_bar)

        self.profile.setHttpUserAgent(self.custom_user_agent)
        self.profile.setHttpCacheMaximumSize(self.cache_max_mb * 1024 * 1024)
        self._sync_web_settings(self.profile.settings())

        for i in range(self.tabs.count()):
            view = self.tabs.widget(i)
            if view is not None and view.page() is not None:
                self._sync_web_settings(view.page().settings())

        if self.theme_mode == "dark":
            self._set_dark_theme(True, force=initial)
        elif self.theme_mode == "light":
            self._set_dark_theme(False, force=initial)
        elif self.theme_mode == "system":
            self._set_dark_theme(self.registry.get_windows_dark_theme(), force=initial)
        else:
            if initial:
                self._set_dark_theme(False, force=True)
            view = self.current_view()
            if view is not None:
                self._analyze_theme(view)

    def reload_cookie_store(self) -> None:
        if self.profile is not None:
            self.profile.cookieStore().loadAllCookies()

    def _on_cookie_added(self, cookie) -> None:
        dom = extract_domain(cookie.domain())
        if dom:
            self.known_cookie_domains.add(dom)
        for idx, existing in enumerate(self._stored_cookies):
            if (
                existing.name() == cookie.name()
                and existing.domain() == cookie.domain()
                and existing.path() == cookie.path()
            ):
                self._stored_cookies[idx] = cookie
                return
        self._stored_cookies.append(cookie)

    def _on_cookie_removed(self, cookie) -> None:
        self._stored_cookies = [
            c for c in self._stored_cookies
            if not (
                c.name() == cookie.name()
                and c.domain() == cookie.domain()
                and c.path() == cookie.path()
            )
        ]
        self.known_cookie_domains = {
            extract_domain(c.domain())
            for c in self._stored_cookies
            if extract_domain(c.domain())
        }

    def _run_storage_cleanup_on_view(self, view, reload_after: bool = False) -> None:
        page = view.page() if view is not None else None
        if page is None:
            return
        try:
            if reload_after:
                page.runJavaScript(
                    CLEAR_SITE_STORAGE_JS,
                    0,
                    lambda _res, v=view: self._safe_reload_view(v),
                )
            else:
                page.runJavaScript(CLEAR_SITE_STORAGE_JS)
        except RuntimeError:
            if reload_after:
                self._safe_reload_view(view)

    @staticmethod
    def _safe_reload_view(view) -> None:
        try:
            if view is not None:
                view.reload()
        except RuntimeError:
            pass

    def clear_site_data(self, domain: str) -> int:
        target = extract_domain(domain)
        if not target:
            return 0
        cookie_store = self.profile.cookieStore()
        to_delete = [c for c in self._stored_cookies if domain_matches(c.domain(), target)]
        for cookie in to_delete:
            cookie_store.deleteCookie(cookie)
        self.known_cookie_domains = {
            d for d in self.known_cookie_domains if not domain_matches(d, target)
        }
        for i in range(self.tabs.count()):
            view = self.tabs.widget(i)
            if view is not None:
                tab_dom = extract_domain(view.url().toString())
                if tab_dom and domain_matches(tab_dom, target):
                    self._run_storage_cleanup_on_view(view, reload_after=True)
        self.status.showMessage(self.tr("site_data_cleared", domain=target), 5000)
        return len(to_delete)

    def clear_all_browsing_data(
        self,
        clear_cookies: bool = True,
        clear_storage: bool = True,
        clear_cache: bool = True,
        clear_history: bool = False,
    ) -> None:
        if clear_cookies:
            self.profile.cookieStore().deleteAllCookies()
            self._stored_cookies.clear()
            self.known_cookie_domains.clear()
        if clear_cache:
            self.profile.clearHttpCache()

        current = self.current_view()
        if clear_storage:
            self.profile.clearAllVisitedLinks()
            for i in range(self.tabs.count()):
                view = self.tabs.widget(i)
                if view is not None:
                    self._run_storage_cleanup_on_view(view, reload_after=(view is current))
        elif clear_cookies and current is not None:
            self._safe_reload_view(current)

        if clear_history:
            self.profile.clearAllVisitedLinks()
            self.registry.clear_session()
            for i in range(self.tabs.count()):
                view = self.tabs.widget(i)
                if view is not None:
                    view.history().clear()
            self._update_nav_buttons()

        self.status.showMessage(self.tr("all_data_cleared"), 5000)

    def _create_toolbar(self) -> None:
        self.toolbar = QToolBar(self.tr("toolbar.name"))
        self.toolbar.setMovable(False)
        self.toolbar.setIconSize(QSize(20, 20))
        self.addToolBar(self.toolbar)

        def add_action(icon_key: str, tooltip: str, handler) -> QAction:
            action = QAction(self)
            action.setToolTip(tooltip)
            action.triggered.connect(handler)
            self.toolbar.addAction(action)
            self._toolbar_actions[icon_key] = action
            return action

        self.act_new_tab = add_action(
            "new_tab", self.tr("toolbar.new_tab", shortcut=self.keybinds.get("new_tab")), lambda: self.add_new_tab()
        )
        self.toolbar.addSeparator()
        self.act_back = add_action(
            "back", self.tr("toolbar.back", shortcut=self.keybinds.get("go_back")), self.go_back
        )
        self.act_forward = add_action(
            "forward", self.tr("toolbar.forward", shortcut=self.keybinds.get("go_forward")), self.go_forward
        )
        self.act_reload = add_action(
            "reload", self.tr("toolbar.reload", shortcut=self.keybinds.get("reload")), self.reload_page
        )
        self.act_home = add_action("home", self.tr("toolbar.home"), self.go_home)
        self.toolbar.addSeparator()

        self.url_bar = QLineEdit()
        self.url_bar.setPlaceholderText(self.tr("toolbar.url_placeholder"))
        self.url_bar.returnPressed.connect(self.navigate_to_url)
        self.url_bar.setClearButtonEnabled(True)
        self.toolbar.addWidget(self.url_bar)

        self.go_button = QPushButton(self.tr("toolbar.go"))
        self.go_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.go_button.clicked.connect(self.navigate_to_url)
        self.toolbar.addWidget(self.go_button)

        self.toolbar.addSeparator()
        self.act_settings = add_action(
            "settings",
            self.tr("toolbar.settings", shortcut=self.keybinds.get("open_settings")),
            lambda: self.open_settings(0),
        )
        about_tip = self.tr("toolbar.about")
        if about_tip == "toolbar.about":
            about_tip = "About"
        self.act_about = add_action(
            "about",
            about_tip,
            self.open_about,
        )

    def open_settings(self, initial_tab: int = 0) -> None:
        dialog = SettingsDialog(self, initial_tab=initial_tab)
        dialog.exec()

    def open_about(self) -> None:
        dialog = AboutDialog(self)
        dialog.exec()

    def _update_toolbar_icons(self, dark: bool) -> None:
        normal_color = "#f0f0f0" if dark else "#222222"
        disabled_color = "#686868" if dark else "#a8a8a8"
        for key, action in self._toolbar_actions.items():
            action.setIcon(make_svg_icon(key, normal_color, disabled_color, size=20))

    def _update_nav_buttons(self) -> None:
        view = self.current_view()
        if view is None:
            self.act_back.setEnabled(False)
            self.act_forward.setEnabled(False)
            return
        history = view.history()
        self.act_back.setEnabled(history.canGoBack())
        self.act_forward.setEnabled(history.canGoForward())

    def _create_shortcuts(self) -> None:
        self.keybinds.reload()
        for sc in self._shortcuts:
            sc.setParent(None)
            sc.deleteLater()
        self._shortcuts.clear()

        def shortcut(action_key: str, handler) -> None:
            seq = self.keybinds.to_qkeysequence(action_key)
            if seq.isEmpty():
                return
            item = QShortcut(seq, self)
            item.activated.connect(handler)
            self._shortcuts.append(item)

        shortcut("focus_address_bar", self.focus_address_bar)
        shortcut("new_tab", lambda: self.add_new_tab())
        shortcut("close_tab", lambda: self.close_tab(self.tabs.currentIndex()))
        shortcut("save_page", self.save_current_page)
        shortcut("view_source", self.view_page_source)
        shortcut("open_settings", lambda: self.open_settings(0))
        shortcut("reload", self.reload_page)
        shortcut("toggle_fullscreen", self.toggle_fullscreen)
        shortcut("go_back", self.go_back)
        shortcut("go_forward", self.go_forward)
        shortcut("zoom_reset", lambda: self.set_zoom(1.0))
        shortcut("zoom_in_primary", lambda: self.step_zoom(1))
        shortcut("zoom_in_alt1", lambda: self.step_zoom(1))
        shortcut("zoom_in_alt2", lambda: self.step_zoom(1))
        shortcut("zoom_out_primary", lambda: self.step_zoom(-1))
        shortcut("zoom_out_alt", lambda: self.step_zoom(-1))
        shortcut("lang_english", lambda: self.switch_language("en_us"))
        shortcut("lang_russian", lambda: self.switch_language("ru_ru"))

    def current_view(self):
        return self.tabs.currentWidget()

    def add_new_tab(self, url=None, label: str | None = None, background: bool = False, blank: bool = False):
        if self.isFullScreen() and not background:
            self.exit_fullscreen()

        view = BrowserView(self)
        page = BrowserPage(self.profile, self, view)
        view.setPage(page)
        initial_bg = QColor(30, 30, 30) if (self.theme_mode == "auto" and self.is_dark_mode) else QColor(255, 255, 255)
        page.setBackgroundColor(initial_bg)
        view.setZoomFactor(self.default_zoom)

        if blank:
            target = QUrl("about:blank")
            label = label or self.tr("new_tab")
        else:
            target = url if isinstance(url, QUrl) else QUrl(url or self.home_url)
            label = label or self.tr("startup_loading")
        view.setUrl(target)

        index = self.tabs.addTab(view, label)
        if not background:
            self.tabs.setCurrentIndex(index)

        page.titleChanged.connect(lambda title, v=view: self._on_title(title, v))
        page.iconChanged.connect(lambda icon, v=view: self._on_icon(icon, v))
        page.urlChanged.connect(lambda qurl, v=view: self._on_url(qurl, v))
        page.loadStarted.connect(lambda v=view: self._on_load_started(v))
        page.loadProgress.connect(lambda value, v=view: self._on_progress(value, v))
        page.loadFinished.connect(lambda ok, v=view: self._on_load_finished(ok, v))
        page.linkHovered.connect(self._on_link_hovered)
        page.renderProcessTerminated.connect(
            lambda status, code, v=view: self._on_render_terminated(status, code, v)
        )
        return view

    def close_tab(self, index: int) -> None:
        if index < 0:
            return
        if self.isFullScreen():
            self.exit_fullscreen()

        if self.tabs.count() > 1:
            view = self.tabs.widget(index)
            self.tabs.removeTab(index)
            if view is not None:
                view.stop()
                view.deleteLater()
            return

        view = self.current_view()
        if view is not None:
            view.stop()
            view.history().clear()
            page = view.page()
            if page is not None:
                page.is_error_page = False
                page.last_error_reason = ""
                page.last_error_code = ""
            view.setUrl(QUrl(self.home_url))
        self.tabs.setTabText(0, self.tr("new_tab"))

    def _on_tab_changed(self, index: int) -> None:
        view = self.current_view()
        if index < 0 or view is None:
            return
        self.url_bar.setText(view.url().toString())
        self.url_bar.setCursorPosition(0)
        title = self.tabs.tabText(index)
        base_title = f"{APP_NAME} v{APP_VERSION}"
        self.setWindowTitle(f"{title} - {base_title}" if title else base_title)
        self._update_nav_buttons()
        if self.theme_mode == "auto":
            self._analyze_theme(view)
        if self.zoom_popup.isVisible():
            self.zoom_popup.show_zoom(view.zoomFactor())

    def _on_load_started(self, view) -> None:
        page = view.page()
        if page is not None:
            page.is_error_page = False
            page.last_error_reason = ""
            page.last_error_code = ""

    def _on_title(self, title: str, view) -> None:
        index = self.tabs.indexOf(view)
        if index == -1:
            return
        fallback_title = self.tr("untitled_page")
        resolved = title or fallback_title
        self.tabs.setTabText(index, resolved)
        if view is self.current_view():
            self.setWindowTitle(f"{resolved} - {APP_NAME} v{APP_VERSION}")

    def _on_icon(self, icon, view) -> None:
        index = self.tabs.indexOf(view)
        if index != -1:
            self.tabs.setTabIcon(index, icon)

    def _on_url(self, qurl: QUrl, view) -> None:
        if view is self.current_view():
            self.url_bar.setText(qurl.toString())
            self.url_bar.setCursorPosition(0)
            self._update_nav_buttons()

    def _on_progress(self, value: int, view) -> None:
        if view is self.current_view():
            if 0 < value < 100:
                self.status.showMessage(self.tr("loading_progress", value=value))
            else:
                self.status.clearMessage()

    def _on_link_hovered(self, link: str) -> None:
        if link:
            self.status.showMessage(link)
        else:
            self.status.clearMessage()

    def _on_load_finished(self, ok: bool, view) -> None:
        page = view.page()
        if page is None:
            return
        if view is self.current_view():
            self._update_nav_buttons()
            self.status.clearMessage()

        if page.is_error_page:
            return

        if not ok:
            if page.isLoading():
                return
            failed_url = view.url().toString()
            if not failed_url or failed_url == "about:blank":
                return
            if page.last_error_reason:
                self._show_error(
                    view,
                    self.tr("errors.load_failed_title"),
                    failed_url,
                    page.last_error_reason,
                    page.last_error_code,
                )
            else:
                page.toPlainText(
                    lambda text, v=view, u=failed_url: self._handle_failed_page_text(v, u, text)
                )
            return

        if view is self.current_view():
            self._analyze_theme(view)
            self._apply_youtube_fix(view)

    def _handle_failed_page_text(self, view, failed_url: str, text: str) -> None:
        raw_code = ""
        lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
        if len(lines) <= 15:
            for line in lines:
                if re.match(r"^ERR_[A-Z0-9_]+$", line) or "HTTP ERROR" in line.upper():
                    raw_code = line
                    break
        reason, code = classify_load_error(failed_url, raw_code, tr=self.tr)
        self._show_error(view, self.tr("errors.load_failed_title"), failed_url, reason, code)

    def _on_render_terminated(self, status, exit_code: int, view) -> None:
        print(f"[render] terminated: status={status} code={exit_code}", file=sys.stderr, flush=True)
        self._show_error(
            view,
            self.tr("errors.render_terminated_title"),
            view.url().toString() or self.home_url,
            self.tr("errors.render_terminated_reason"),
            self.tr("errors.render_terminated_code", code=exit_code),
        )

    def _show_error(self, view, title: str, url_str: str, reason: str, code: str) -> None:
        page = view.page()
        if page is None:
            return
        retry_url = url_str if (url_str and not url_str.startswith("about:")) else self.home_url
        page.is_error_page = True
        if view is self.current_view():
            self.url_bar.setText(retry_url)
            self.url_bar.setCursorPosition(0)
            self.status.showMessage(f"{title} [{code}]", 8000)

        page_html = ERROR_PAGE.format(
            title=html_module.escape(title),
            url=html_module.escape(retry_url),
            reason=html_module.escape(reason),
            code=html_module.escape(code),
            retry_url=html_module.escape(retry_url, quote=True),
            retry_label=html_module.escape(self.tr("errors.retry")),
        )
        view.setHtml(page_html, QUrl(retry_url))

    def navigate_to_url(self) -> None:
        search_template = SEARCH_ENGINES.get(self.search_engine, SEARCH_ENGINES["google"])[1]
        target = build_url(self.url_bar.text(), search_template=search_template)
        if target is None:
            return
        view = self.current_view()
        if view is None:
            return
        view.stop()
        self.status.clearMessage()
        if view.page() is not None:
            view.page().is_error_page = False
        view.setUrl(target)
        self.url_bar.clearFocus()

    def go_back(self) -> None:
        view = self.current_view()
        if view is not None:
            view.back()

    def go_forward(self) -> None:
        view = self.current_view()
        if view is not None:
            view.forward()

    def reload_page(self) -> None:
        view = self.current_view()
        if view is None:
            return
        page = view.page()
        if page is not None and page.is_error_page:
            page.is_error_page = False
            view.setUrl(view.url())
        else:
            view.reload()

    def go_home(self) -> None:
        view = self.current_view()
        if view is not None:
            view.stop()
            if view.page() is not None:
                view.page().is_error_page = False
            view.setUrl(QUrl(self.home_url))

    def focus_address_bar(self) -> None:
        self.url_bar.setFocus()
        self.url_bar.selectAll()

    def zoom_factor(self) -> float:
        view = self.current_view()
        return view.zoomFactor() if view is not None else 1.0

    def step_zoom(self, direction: int) -> None:
        current = round(self.zoom_factor(), 2)
        if direction > 0:
            for step in ZOOM_STEPS:
                if step > current + 0.001:
                    self.set_zoom(step)
                    return
            self.set_zoom(ZOOM_STEPS[-1])
        else:
            for step in reversed(ZOOM_STEPS):
                if step < current - 0.001:
                    self.set_zoom(step)
                    return
            self.set_zoom(ZOOM_STEPS[0])

    def set_zoom(self, factor: float) -> None:
        view = self.current_view()
        if view is not None:
            clamped = min(3.0, max(0.25, round(factor, 2)))
            view.setZoomFactor(clamped)
            self.zoom_popup.show_zoom(clamped)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "zoom_popup") and self.zoom_popup.isVisible():
            self.zoom_popup.reposition()

    def download_image_url(self, view, media_url: QUrl) -> None:
        if view is not None and view.page() is not None and media_url.isValid():
            view.page().download(media_url)

    def save_current_page(self, view=None) -> None:
        view = view or self.current_view()
        if view is None or view.page() is None:
            return
        default_dir = self.download_dir or os.path.join(os.path.expanduser("~"), "Downloads")
        os.makedirs(default_dir, exist_ok=True)
        suggested_name = sanitize_filename(view.title(), fallback="page") + ".html"
        default_path = os.path.join(default_dir, suggested_name)

        file_path, selected_filter = QFileDialog.getSaveFileName(
            self,
            self.tr("dialogs.save_page_title"),
            default_path,
            self.tr("dialogs.save_page_filters"),
        )
        if not file_path:
            return
        fmt = (
            QWebEngineDownloadRequest.SavePageFormat.MimeHtmlSaveFormat
            if (file_path.lower().endswith(".mhtml") or "mhtml" in selected_filter.lower())
            else QWebEngineDownloadRequest.SavePageFormat.SingleHtmlSaveFormat
        )
        view.page().save(file_path, fmt)

    def view_page_source(self, view=None) -> None:
        view = view or self.current_view()
        if view is None:
            return
        current_url = view.url().toString()
        if current_url and not current_url.startswith("view-source:"):
            self.add_new_tab(QUrl("view-source:" + current_url), self.tr("source_viewer_title"))

    def _background_color(self) -> QColor:
        if self.is_dark_mode:
            return QColor(30, 30, 30)
        return QColor(255, 255, 255)

    def _analyze_theme(self, view) -> None:
        if self.theme_mode == "dark":
            self._set_dark_theme(True)
            return
        if self.theme_mode == "light":
            self._set_dark_theme(False)
            return
        if self.theme_mode == "system":
            self._set_dark_theme(self.registry.get_windows_dark_theme())
            return

        page = view.page()
        url_str = view.url().toString()
        if page is None or page.isLoading() or not url_str or url_str == "about:blank":
            return

        script = """
        (function() {
            function transparent(value) {
                return !value || value === 'transparent' || value === 'rgba(0, 0, 0, 0)';
            }
            var candidates = [
                document.body,
                document.documentElement,
                document.querySelector('#app, #root, main')
            ];
            for (var i = 0; i < candidates.length; i++) {
                var el = candidates[i];
                if (!el) continue;
                var color = getComputedStyle(el).backgroundColor;
                if (!transparent(color)) return color;
            }
            return 'rgb(255, 255, 255)';
        })()
        """
        try:
            page.runJavaScript(script, 0, lambda result, v=view: self._apply_theme(result, v))
        except RuntimeError:
            pass

    def _apply_theme(self, css_color: str, view) -> None:
        try:
            if self.theme_mode != "auto" or view is not self.current_view():
                return
            dark = color_is_dark(css_color)
            if dark is not None:
                self._set_dark_theme(dark)
        except RuntimeError:
            pass

    def _set_dark_theme(self, dark: bool, force: bool = False) -> None:
        if not force and dark == self.is_dark_mode:
            return
        self.is_dark_mode = dark
        base_qss = DARK_STYLE if dark else LIGHT_STYLE
        if self.compact_tabs:
            base_qss += "\nQTabBar::tab { padding: 3px 10px; }\n"
        self.setStyleSheet(base_qss)
        self._update_toolbar_icons(dark=dark)
        self.zoom_popup.apply_theme(dark=dark)
        if dark:
            set_title_bar_dark(self)
        else:
            set_title_bar_light(self)

        for widget in (
            self,
            self.toolbar,
            self.url_bar,
            self.go_button,
            self.tabs,
            self.tabs.tabBar(),
            self.status,
        ):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
            widget.update()

        self._sync_page_backgrounds()

    def _sync_page_backgrounds(self) -> None:
        # Красим в цвет темы только при режиме автоопределения ("auto"), чтобы не перекрашивать
        # обычные сайты в черный при принудительной темной теме ("dark").
        color = QColor(30, 30, 30) if (self.theme_mode == "auto" and self.is_dark_mode) else QColor(255, 255, 255)
        for index in range(self.tabs.count()):
            widget = self.tabs.widget(index)
            if widget is not None and widget.page() is not None:
                widget.page().setBackgroundColor(color)

    def _apply_youtube_fix(self, view) -> None:
        if not self.youtube_controls_fix or "youtube.com" not in view.url().toString():
            return
        page = view.page()
        if page is None:
            return
        script = """
        (function() {
            var old = document.getElementById('qt-yt-fix');
            if (old) old.remove();
            var style = document.createElement('style');
            style.id = 'qt-yt-fix';
            style.textContent = `
                .html5-video-player .ytp-chrome-bottom { bottom: 0px !important; z-index: 60 !important; }
                .html5-video-player .ytp-chrome-top { top: 0px !important; z-index: 50 !important; }
            `;
            document.head.appendChild(style);
        })()
        """
        try:
            page.runJavaScript(script)
        except RuntimeError:
            pass

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.exit_fullscreen()
        else:
            self.enter_fullscreen()

    def enter_fullscreen(self) -> None:
        if self.isFullScreen():
            return
        self.was_maximized = self.isMaximized()
        self.toolbar.hide()
        self.tabs.tabBar().hide()
        self.status.hide()
        self.showFullScreen()
        if hasattr(self, "zoom_popup") and self.zoom_popup.isVisible():
            self.zoom_popup.reposition()

    def exit_fullscreen(self, from_web: bool = False) -> None:
        if not self.isFullScreen():
            return
        if not from_web:
            view = self.current_view()
            if view is not None and view.page() is not None:
                try:
                    view.page().runJavaScript(
                        "if (document.fullscreenElement) { document.exitFullscreen(); }"
                    )
                except RuntimeError:
                    pass

        self.toolbar.show()
        self.tabs.tabBar().show()
        if self.show_status_bar:
            self.status.show()
        if self.was_maximized:
            self.showMaximized()
        else:
            self.showNormal()
        if hasattr(self, "zoom_popup") and self.zoom_popup.isVisible():
            self.zoom_popup.reposition()

    def _on_download_requested(self, item: QWebEngineDownloadRequest) -> None:
        if item.isSavePageDownload() and item.downloadDirectory() and item.downloadFileName():
            name = item.downloadFileName()
            self._active_downloads.append(item)
            item.stateChanged.connect(
                lambda state, d=item, fn=name: self._on_download_state(state, d, fn)
            )
            item.accept()
            self.status.showMessage(self.tr("downloading_page", name=name), 5000)
            return

        default_dir = self.download_dir or os.path.join(os.path.expanduser("~"), "Downloads")
        os.makedirs(default_dir, exist_ok=True)
        suggested_name = sanitize_filename(item.downloadFileName(), fallback="download")

        if self.ask_download_location:
            default_path = os.path.join(default_dir, suggested_name)
            file_path, _ = QFileDialog.getSaveFileName(
                self,
                self.tr("dialogs.save_file_title"),
                default_path,
                self.tr("dialogs.all_files_filter"),
            )
            if not file_path:
                item.cancel()
                self.status.showMessage(self.tr("download_canceled"), 3000)
                return
            folder = os.path.dirname(file_path)
            name = os.path.basename(file_path)
        else:
            folder = default_dir
            name = suggested_name
            base, ext = os.path.splitext(name)
            counter = 1
            while os.path.exists(os.path.join(folder, name)):
                name = f"{base} ({counter}){ext}"
                counter += 1

        item.setDownloadDirectory(folder)
        item.setDownloadFileName(name)
        self._active_downloads.append(item)
        item.stateChanged.connect(
            lambda state, d=item, fn=name: self._on_download_state(state, d, fn)
        )
        item.accept()
        self.status.showMessage(self.tr("downloading_file", name=name), 5000)

    def _on_download_state(self, state, item, name: str) -> None:
        states = QWebEngineDownloadRequest.DownloadState
        if state == states.DownloadCompleted:
            self.status.showMessage(self.tr("download_completed", name=name), 6000)
        elif state == states.DownloadInterrupted:
            self.status.showMessage(
                self.tr("download_interrupted", name=name, reason=item.interruptReasonString()), 8000
            )
        elif state == states.DownloadCancelled:
            self.status.showMessage(self.tr("save_canceled", name=name), 5000)

        if state != states.DownloadInProgress and item in self._active_downloads:
            self._active_downloads.remove(item)

    def closeEvent(self, event) -> None:
        if self.clear_on_exit:
            self.clear_all_browsing_data(
                clear_cookies=True,
                clear_storage=True,
                clear_cache=True,
                clear_history=False,
            )
        self.save_settings_to_registry()

        for item in list(self._active_downloads):
            try:
                item.cancel()
            except Exception:
                pass
        self._active_downloads.clear()

        for i in range(self.tabs.count() - 1, -1, -1):
            view = self.tabs.widget(i)
            self.tabs.removeTab(i)
            if view is not None:
                view.stop()
                view.deleteLater()
        if hasattr(self, "profile") and self.profile is not None:
            self.profile.deleteLater()
            self.profile = None
        event.accept()
