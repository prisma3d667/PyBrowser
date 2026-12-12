"""Полноценное окно настроек RPyOS Browser v1.0 с интеграцией реестра Windows."""

from __future__ import annotations

import os
import re
import subprocess
import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .constants import (
    DEFAULT_HOME_URL,
    REG_SYSTEM_DEFAULTS,
    REG_SYSTEM_POLICY,
    REG_USER_ROOT,
    SEARCH_ENGINES,
    USER_AGENT,
    ZOOM_STEPS,
)
from .theme import (
    apply_list_view_palette,
    build_dialog_stylesheet,
    set_title_bar_dark,
    set_title_bar_light,
)
from .utils import extract_domain
from .widgets import IconSpinBox, make_combo


class SettingsDialog(QDialog):
    """Окно настроек браузера: 5 тематических вкладок."""

    def __init__(self, browser_window, initial_tab: int = 0) -> None:
        super().__init__(browser_window)
        self.browser = browser_window
        self.tr = browser_window.tr
        self.reg = browser_window.registry
        self.setWindowTitle(self.tr("settings.window_title"))
        self.setMinimumSize(760, 620)
        self.resize(820, 660)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(12)

        self.tabs = QTabWidget()
        root.addWidget(self.tabs)

        self._build_general_tab()
        self._build_personalization_tab()
        self._build_content_network_tab()
        self._build_privacy_tab()
        self._build_system_registry_tab()

        bottom_bar = QHBoxLayout()
        self.lbl_policy_hint = QLabel("")
        bottom_bar.addWidget(self.lbl_policy_hint)
        bottom_bar.addStretch()

        self.btn_cancel = QPushButton(self.tr("settings.cancel"))
        self.btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cancel.clicked.connect(self.reject)
        bottom_bar.addWidget(self.btn_cancel)

        self.btn_save = QPushButton(self.tr("settings.save"))
        self.btn_save.setObjectName("primaryBtn")
        self.btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_save.clicked.connect(self._save_and_close)
        bottom_bar.addWidget(self.btn_save)

        root.addLayout(bottom_bar)

        self._apply_dialog_theme()
        self._load_current_values()
        if 0 <= initial_tab < self.tabs.count():
            self.tabs.setCurrentIndex(initial_tab)

    @staticmethod
    def _wrap_scroll(inner: QWidget) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(inner)
        return scroll

    def _apply_dialog_theme(self) -> None:
        dark = self.browser.is_dark_mode
        self.setStyleSheet(build_dialog_stylesheet(dark))
        for combo in self.findChildren(QComboBox):
            if hasattr(combo, "set_dark_mode"):
                combo.set_dark_mode(dark)
            if combo.view() is not None:
                apply_list_view_palette(combo.view(), dark)
        for spin in self.findChildren(QSpinBox):
            if hasattr(spin, "set_dark_mode"):
                spin.set_dark_mode(dark)
        for lst in self.findChildren(QListWidget):
            apply_list_view_palette(lst, dark)
        if dark:
            set_title_bar_dark(self)
        else:
            set_title_bar_light(self)

    # --- 1. General ---

    def _build_general_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)
        dark = self.browser.is_dark_mode

        startup_group = QGroupBox(self.tr("settings.general.startup_group"))
        startup_form = QFormLayout(startup_group)
        startup_form.setSpacing(10)

        self.combo_startup = make_combo(dark)
        self.combo_startup.addItem(self.tr("settings.general.startup_home"), "home")
        self.combo_startup.addItem(self.tr("settings.general.startup_restore"), "restore")
        startup_form.addRow(self.tr("settings.general.startup_mode_label"), self.combo_startup)

        self.edit_home_url = QLineEdit()
        self.edit_home_url.setPlaceholderText(self.tr("settings.general.home_url_placeholder"))
        startup_form.addRow(self.tr("settings.general.home_url_label"), self.edit_home_url)

        self.chk_open_bg_links = QCheckBox(self.tr("settings.general.open_bg_links"))
        startup_form.addRow("", self.chk_open_bg_links)

        layout.addWidget(startup_group)

        search_group = QGroupBox(self.tr("settings.general.search_group"))
        search_form = QFormLayout(search_group)
        search_form.setSpacing(10)

        self.combo_search = make_combo(dark)
        for key, (default_label, _) in SEARCH_ENGINES.items():
            label = self.tr(f"search_engines.{key}")
            if label == f"search_engines.{key}":
                label = default_label
            self.combo_search.addItem(label, key)
        search_form.addRow(self.tr("settings.general.search_engine_label"), self.combo_search)

        dl_row = QHBoxLayout()
        self.edit_download_dir = QLineEdit()
        self.btn_browse_dl = QPushButton(self.tr("settings.general.browse"))
        self.btn_browse_dl.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_browse_dl.clicked.connect(self._choose_download_dir)
        dl_row.addWidget(self.edit_download_dir)
        dl_row.addWidget(self.btn_browse_dl)
        search_form.addRow(self.tr("settings.general.download_dir_label"), dl_row)

        self.chk_ask_download = QCheckBox(self.tr("settings.general.ask_download"))
        search_form.addRow("", self.chk_ask_download)

        layout.addWidget(search_group)
        layout.addStretch()
        self.tabs.addTab(self._wrap_scroll(page), self.tr("settings.tabs.general"))

    # --- 2. Appearance ---

    def _build_personalization_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)
        dark = self.browser.is_dark_mode

        theme_group = QGroupBox(self.tr("settings.personalization.theme_group"))
        theme_form = QFormLayout(theme_group)
        theme_form.setSpacing(10)

        self.combo_theme = make_combo(dark)
        self.combo_theme.addItem(self.tr("settings.personalization.theme_system"), "system")
        self.combo_theme.addItem(self.tr("settings.personalization.theme_auto"), "auto")
        self.combo_theme.addItem(self.tr("settings.personalization.theme_light"), "light")
        self.combo_theme.addItem(self.tr("settings.personalization.theme_dark"), "dark")
        theme_form.addRow(self.tr("settings.personalization.theme_mode_label"), self.combo_theme)

        self.combo_language = make_combo(dark)
        self.combo_language.addItem(self.tr("settings.personalization.lang_en_us"), "en_us")
        self.combo_language.addItem(self.tr("settings.personalization.lang_ru_ru"), "ru_ru")
        theme_form.addRow(self.tr("settings.personalization.language_label"), self.combo_language)

        self.chk_show_home_btn = QCheckBox(self.tr("settings.personalization.show_home_btn"))
        theme_form.addRow("", self.chk_show_home_btn)

        self.chk_show_status_bar = QCheckBox(self.tr("settings.personalization.show_status_bar"))
        theme_form.addRow("", self.chk_show_status_bar)

        self.chk_compact_tabs = QCheckBox(self.tr("settings.personalization.compact_tabs"))
        theme_form.addRow("", self.chk_compact_tabs)

        layout.addWidget(theme_group)

        scale_group = QGroupBox(self.tr("settings.personalization.scale_group"))
        scale_form = QFormLayout(scale_group)
        scale_form.setSpacing(10)

        self.combo_default_zoom = make_combo(dark)
        for step in ZOOM_STEPS:
            pct = int(round(step * 100))
            self.combo_default_zoom.addItem(f"{pct}%", step)
        scale_form.addRow(self.tr("settings.personalization.default_zoom_label"), self.combo_default_zoom)

        layout.addWidget(scale_group)
        layout.addStretch()
        self.tabs.addTab(self._wrap_scroll(page), self.tr("settings.tabs.personalization"))

    # --- 3. Content & Network ---

    def _build_content_network_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)
        dark = self.browser.is_dark_mode

        content_group = QGroupBox(self.tr("settings.content.permissions_group"))
        content_layout = QVBoxLayout(content_group)
        content_layout.setSpacing(8)

        self.chk_javascript = QCheckBox(self.tr("settings.content.javascript"))
        content_layout.addWidget(self.chk_javascript)

        self.chk_popups = QCheckBox(self.tr("settings.content.popups"))
        content_layout.addWidget(self.chk_popups)

        self.chk_load_images = QCheckBox(self.tr("settings.content.load_images"))
        content_layout.addWidget(self.chk_load_images)

        self.chk_webgl = QCheckBox(self.tr("settings.content.webgl"))
        content_layout.addWidget(self.chk_webgl)

        self.chk_clipboard = QCheckBox(self.tr("settings.content.clipboard"))
        content_layout.addWidget(self.chk_clipboard)

        self.chk_yt_fix = QCheckBox(self.tr("settings.content.yt_fix"))
        content_layout.addWidget(self.chk_yt_fix)

        layout.addWidget(content_group)

        net_group = QGroupBox(self.tr("settings.content.network_group"))
        net_form = QFormLayout(net_group)
        net_form.setSpacing(10)

        self.edit_user_agent = QLineEdit()
        self.edit_user_agent.setPlaceholderText(USER_AGENT)
        ua_row = QHBoxLayout()
        ua_row.addWidget(self.edit_user_agent)
        btn_reset_ua = QPushButton(self.tr("settings.content.reset_ua"))
        btn_reset_ua.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_reset_ua.clicked.connect(lambda: self.edit_user_agent.setText(USER_AGENT))
        ua_row.addWidget(btn_reset_ua)
        net_form.addRow(self.tr("settings.content.user_agent_label"), ua_row)

        self.spin_cache_mb = IconSpinBox(dark=dark)
        self.spin_cache_mb.setRange(64, 4096)
        self.spin_cache_mb.setSingleStep(64)
        self.spin_cache_mb.setSuffix(self.tr("settings.content.cache_suffix"))
        net_form.addRow(self.tr("settings.content.cache_mb_label"), self.spin_cache_mb)

        self.chk_dns_prefetch = QCheckBox(self.tr("settings.content.dns_prefetch"))
        net_form.addRow("", self.chk_dns_prefetch)

        self.chk_do_not_track = QCheckBox(self.tr("settings.content.do_not_track"))
        net_form.addRow("", self.chk_do_not_track)

        self.chk_ignore_ssl = QCheckBox(self.tr("settings.content.ignore_ssl"))
        net_form.addRow("", self.chk_ignore_ssl)

        layout.addWidget(net_group)
        layout.addStretch()
        self.tabs.addTab(self._wrap_scroll(page), self.tr("settings.tabs.content"))

    # --- 4. Privacy ---

    def _build_privacy_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        site_group = QGroupBox(self.tr("settings.privacy.site_group"))
        site_layout = QVBoxLayout(site_group)
        site_layout.setSpacing(8)

        hint = QLabel(self.tr("settings.privacy.site_hint"))
        hint.setWordWrap(True)
        site_layout.addWidget(hint)

        domain_row = QHBoxLayout()
        self.edit_site_domain = QLineEdit()
        self.edit_site_domain.setPlaceholderText(self.tr("settings.privacy.site_placeholder"))
        domain_row.addWidget(self.edit_site_domain)

        self.btn_refresh_domains = QPushButton(self.tr("settings.privacy.refresh_list"))
        self.btn_refresh_domains.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh_domains.clicked.connect(self._refresh_domains_from_store)
        domain_row.addWidget(self.btn_refresh_domains)
        site_layout.addLayout(domain_row)

        self.list_domains = QListWidget()
        self.list_domains.setMinimumHeight(100)
        self.list_domains.itemClicked.connect(self._on_domain_item_clicked)
        site_layout.addWidget(self.list_domains)

        site_btn_row = QHBoxLayout()
        self.btn_select_all_domains = QPushButton(self.tr("settings.privacy.select_all"))
        self.btn_select_all_domains.clicked.connect(self._select_all_domains)
        site_btn_row.addWidget(self.btn_select_all_domains)
        site_btn_row.addStretch()

        self.btn_clear_site = QPushButton(self.tr("settings.privacy.clear_site"))
        self.btn_clear_site.setObjectName("dangerBtn")
        self.btn_clear_site.clicked.connect(self._clear_single_site)
        site_btn_row.addWidget(self.btn_clear_site)
        site_layout.addLayout(site_btn_row)
        layout.addWidget(site_group)

        all_group = QGroupBox(self.tr("settings.privacy.all_group"))
        all_layout = QVBoxLayout(all_group)
        all_layout.setSpacing(6)

        self.chk_clear_cookies = QCheckBox(self.tr("settings.privacy.clear_cookies"))
        self.chk_clear_cookies.setChecked(True)
        all_layout.addWidget(self.chk_clear_cookies)

        self.chk_clear_storage = QCheckBox(self.tr("settings.privacy.clear_storage"))
        self.chk_clear_storage.setChecked(True)
        all_layout.addWidget(self.chk_clear_storage)

        self.chk_clear_cache = QCheckBox(self.tr("settings.privacy.clear_cache"))
        self.chk_clear_cache.setChecked(True)
        all_layout.addWidget(self.chk_clear_cache)

        self.chk_clear_history = QCheckBox(self.tr("settings.privacy.clear_history"))
        self.chk_clear_history.setChecked(False)
        all_layout.addWidget(self.chk_clear_history)

        self.chk_clear_on_exit = QCheckBox(self.tr("settings.privacy.clear_on_exit"))
        all_layout.addWidget(self.chk_clear_on_exit)

        all_btn_row = QHBoxLayout()
        self.lbl_clear_status = QLabel("")
        all_btn_row.addWidget(self.lbl_clear_status)
        all_btn_row.addStretch()

        self.btn_clear_all = QPushButton(self.tr("settings.privacy.clear_all_btn"))
        self.btn_clear_all.setObjectName("dangerBtn")
        self.btn_clear_all.clicked.connect(self._clear_all_data)
        all_btn_row.addWidget(self.btn_clear_all)
        all_layout.addLayout(all_btn_row)

        layout.addWidget(all_group)
        self.tabs.addTab(self._wrap_scroll(page), self.tr("settings.tabs.privacy"))

    # --- 5. System & Registry ---

    def _build_system_registry_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        info_group = QGroupBox(self.tr("settings.system.reg_group"))
        info_form = QFormLayout(info_group)
        info_form.setSpacing(8)

        info_form.addRow(self.tr("settings.system.user_branch_label"), QLabel(rf"HKEY_CURRENT_USER\{REG_USER_ROOT}"))
        info_form.addRow(self.tr("settings.system.sys_policies_label"), QLabel(rf"HKEY_LOCAL_MACHINE\{REG_SYSTEM_POLICY}"))
        info_form.addRow(self.tr("settings.system.sys_defaults_label"), QLabel(rf"HKEY_LOCAL_MACHINE\{REG_SYSTEM_DEFAULTS}"))

        self.lbl_reg_status = QLabel("")
        self.lbl_reg_status.setWordWrap(True)
        info_form.addRow(self.tr("settings.system.reg_status_label"), self.lbl_reg_status)

        layout.addWidget(info_group)

        win_group = QGroupBox(self.tr("settings.system.win_group"))
        win_layout = QVBoxLayout(win_group)
        win_layout.setSpacing(10)

        self.chk_autostart = QCheckBox(self.tr("settings.system.autostart_chk"))
        win_layout.addWidget(self.chk_autostart)

        reg_btn_row = QHBoxLayout()
        self.btn_reg_browser = QPushButton(self.tr("settings.system.register_btn"))
        self.btn_reg_browser.setObjectName("primaryBtn")
        self.btn_reg_browser.clicked.connect(self._register_in_windows)
        reg_btn_row.addWidget(self.btn_reg_browser)

        self.btn_unreg_browser = QPushButton(self.tr("settings.system.unregister_btn"))
        self.btn_unreg_browser.clicked.connect(self._unregister_from_windows)
        reg_btn_row.addWidget(self.btn_unreg_browser)
        win_layout.addLayout(reg_btn_row)

        tools_row = QHBoxLayout()
        self.btn_open_data_dir = QPushButton(self.tr("settings.system.open_data_dir"))
        self.btn_open_data_dir.clicked.connect(self._open_data_folder)
        tools_row.addWidget(self.btn_open_data_dir)

        tools_row.addStretch()

        self.btn_reset_registry = QPushButton(self.tr("settings.system.reset_reg_btn"))
        self.btn_reset_registry.setObjectName("dangerBtn")
        self.btn_reset_registry.clicked.connect(self._reset_user_registry)
        tools_row.addWidget(self.btn_reset_registry)

        win_layout.addLayout(tools_row)
        layout.addWidget(win_group)
        layout.addStretch()
        self.tabs.addTab(self._wrap_scroll(page), self.tr("settings.tabs.system"))

    # --- Load current values & HKLM policy locks ---

    def _load_current_values(self) -> None:
        b = self.browser

        idx_startup = self.combo_startup.findData(b.startup_mode)
        if idx_startup >= 0:
            self.combo_startup.setCurrentIndex(idx_startup)
        self.edit_home_url.setText(b.home_url)
        self.chk_open_bg_links.setChecked(b.open_links_in_bg)

        idx_search = self.combo_search.findData(b.search_engine)
        if idx_search >= 0:
            self.combo_search.setCurrentIndex(idx_search)
        self.edit_download_dir.setText(b.download_dir)
        self.chk_ask_download.setChecked(b.ask_download_location)

        idx_theme = self.combo_theme.findData(b.theme_mode)
        if idx_theme >= 0:
            self.combo_theme.setCurrentIndex(idx_theme)

        idx_lang = self.combo_language.findData(b.language)
        if idx_lang >= 0:
            self.combo_language.setCurrentIndex(idx_lang)

        self.chk_show_home_btn.setChecked(b.show_home_button)
        self.chk_show_status_bar.setChecked(b.show_status_bar)
        self.chk_compact_tabs.setChecked(b.compact_tabs)

        best_zoom_idx = 0
        best_diff = 999.0
        for i in range(self.combo_default_zoom.count()):
            val = self.combo_default_zoom.itemData(i)
            if abs(val - b.default_zoom) < best_diff:
                best_diff = abs(val - b.default_zoom)
                best_zoom_idx = i
        self.combo_default_zoom.setCurrentIndex(best_zoom_idx)

        self.chk_javascript.setChecked(b.js_enabled)
        self.chk_popups.setChecked(b.popups_enabled)
        self.chk_load_images.setChecked(b.load_images)
        self.chk_webgl.setChecked(b.webgl_enabled)
        self.chk_clipboard.setChecked(b.clipboard_access)
        self.chk_yt_fix.setChecked(b.youtube_controls_fix)

        self.edit_user_agent.setText(b.custom_user_agent)
        self.spin_cache_mb.setValue(b.cache_max_mb)
        self.chk_dns_prefetch.setChecked(b.dns_prefetch)
        self.chk_do_not_track.setChecked(b.do_not_track)
        self.chk_ignore_ssl.setChecked(b.ignore_ssl_errors)

        self.chk_clear_on_exit.setChecked(b.clear_on_exit)
        self.chk_autostart.setChecked(self.reg.is_autostart_enabled())

        self._apply_policy_locks()
        self._refresh_domains_from_store()
        self._refresh_registry_status()

    def _apply_policy_locks(self) -> None:
        policy_map = {
            "home_url": self.edit_home_url,
            "search_engine": self.combo_search,
            "js_enabled": self.chk_javascript,
            "popups_enabled": self.chk_popups,
            "ignore_ssl_errors": self.chk_ignore_ssl,
            "custom_user_agent": self.edit_user_agent,
        }
        locked_any = False
        for key, widget in policy_map.items():
            if self.reg.is_policy_enforced(key):
                widget.setEnabled(False)
                widget.setToolTip(self.tr("settings.policy_locked_tooltip"))
                locked_any = True
        if locked_any:
            self.lbl_policy_hint.setText(self.tr("settings.policy_locked_hint"))

    # --- Handlers ---

    def _choose_download_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self,
            self.tr("dialogs.choose_download_dir_title"),
            self.edit_download_dir.text() or os.path.expanduser("~"),
        )
        if folder:
            self.edit_download_dir.setText(folder)

    def _on_domain_item_clicked(self, item) -> None:
        if item is not None:
            self.edit_site_domain.setText(item.text())

    def _select_all_domains(self) -> None:
        count = self.list_domains.count()
        if count <= 0:
            return
        self.list_domains.selectAll()
        names = [self.list_domains.item(i).text() for i in range(count)]
        self.edit_site_domain.setText(", ".join(names))

    def _refresh_domains_from_store(self) -> None:
        self.browser.reload_cookie_store()
        self._populate_domains()
        QTimer.singleShot(250, self._populate_domains)

    def _populate_domains(self) -> None:
        self.list_domains.clear()
        for dom in sorted(self.browser.known_cookie_domains):
            self.list_domains.addItem(dom)

    def _clear_single_site(self) -> None:
        raw = self.edit_site_domain.text().strip()
        parts = [p.strip() for p in re.split(r"[,;\s]+", raw) if p.strip()]
        domains = []
        for part in parts:
            dom = extract_domain(part)
            if dom and dom not in domains:
                domains.append(dom)
        if not domains:
            QMessageBox.warning(
                self,
                self.tr("settings.privacy.clear_site_warn_title"),
                self.tr("settings.privacy.clear_site_warn_msg"),
            )
            return
        total_removed = sum(self.browser.clear_site_data(dom) for dom in domains)
        self.edit_site_domain.clear()
        self._populate_domains()
        self.lbl_clear_status.setText(
            self.tr("settings.privacy.clear_site_status", count=len(domains), cookies=total_removed)
        )

    def _clear_all_data(self) -> None:
        cookies = self.chk_clear_cookies.isChecked()
        storage = self.chk_clear_storage.isChecked()
        cache = self.chk_clear_cache.isChecked()
        history = self.chk_clear_history.isChecked()
        if not any((cookies, storage, cache, history)):
            QMessageBox.information(
                self,
                self.tr("settings.privacy.clear_all_warn_title"),
                self.tr("settings.privacy.clear_all_warn_msg"),
            )
            return
        reply = QMessageBox.question(
            self,
            self.tr("settings.privacy.confirm_title"),
            self.tr("settings.privacy.confirm_msg"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.browser.clear_all_browsing_data(
            clear_cookies=cookies,
            clear_storage=storage,
            clear_cache=cache,
            clear_history=history,
        )
        self.edit_site_domain.clear()
        self._populate_domains()
        self.lbl_clear_status.setText(self.tr("settings.privacy.clear_all_status"))

    def _refresh_registry_status(self) -> None:
        if not self.reg.available:
            self.lbl_reg_status.setText(self.tr("settings.system.reg_unavailable"))
            return
        registered = (
            self.tr("settings.system.reg_registered")
            if self.reg.is_browser_registered()
            else self.tr("settings.system.reg_not_registered")
        )
        autostart = (
            self.tr("settings.system.autostart_on")
            if self.reg.is_autostart_enabled()
            else self.tr("settings.system.autostart_off")
        )
        self.lbl_reg_status.setText(
            self.tr("settings.system.reg_status_text", registered=registered, autostart=autostart)
        )

    def _register_in_windows(self) -> None:
        ok, msg = self.reg.register_browser_in_windows(self.browser.entry_script_path)
        self._refresh_registry_status()
        if ok:
            QMessageBox.information(self, self.tr("settings.system.reg_dialog_title"), msg)
        else:
            QMessageBox.warning(self, self.tr("settings.system.reg_err_title"), msg)

    def _unregister_from_windows(self) -> None:
        ok, msg = self.reg.unregister_browser_from_windows()
        self._refresh_registry_status()
        if ok:
            QMessageBox.information(self, self.tr("settings.system.reg_dialog_title"), msg)
        else:
            QMessageBox.warning(self, self.tr("settings.system.err_title"), msg)

    def _open_data_folder(self) -> None:
        folder = os.path.dirname(self.browser.profile_dir)
        if os.path.isdir(folder):
            if sys.platform == "win32":
                os.startfile(folder)  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["xdg-open", folder])

    def _reset_user_registry(self) -> None:
        reply = QMessageBox.question(
            self,
            self.tr("settings.system.reset_confirm_title"),
            self.tr("settings.system.reset_confirm_msg", root=REG_USER_ROOT),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.reg.reset_user_branch()
        self.browser.load_settings_from_registry()
        self.browser.apply_user_preferences(initial=True)
        self._load_current_values()
        QMessageBox.information(
            self,
            self.tr("settings.system.reset_done_title"),
            self.tr("settings.system.reset_done_msg"),
        )

    def _save_and_close(self) -> None:
        b = self.browser
        b.startup_mode = self.combo_startup.currentData()

        home_text = self.edit_home_url.text().strip() or DEFAULT_HOME_URL
        lowered_home = home_text.lower()
        if not lowered_home.startswith(("about:", "file:", "data:", "view-source:")) and "://" not in home_text:
            home_text = "https://" + home_text
        b.home_url = home_text
        b.open_links_in_bg = self.chk_open_bg_links.isChecked()

        b.search_engine = self.combo_search.currentData()
        dl_dir = self.edit_download_dir.text().strip()
        if dl_dir:
            b.download_dir = dl_dir
        b.ask_download_location = self.chk_ask_download.isChecked()

        b.theme_mode = self.combo_theme.currentData()
        new_lang = self.combo_language.currentData() or "en_us"
        b.set_language(new_lang)

        b.show_home_button = self.chk_show_home_btn.isChecked()
        b.show_status_bar = self.chk_show_status_bar.isChecked()
        b.compact_tabs = self.chk_compact_tabs.isChecked()
        b.default_zoom = float(self.combo_default_zoom.currentData())

        b.js_enabled = self.chk_javascript.isChecked()
        b.popups_enabled = self.chk_popups.isChecked()
        b.load_images = self.chk_load_images.isChecked()
        b.webgl_enabled = self.chk_webgl.isChecked()
        b.clipboard_access = self.chk_clipboard.isChecked()
        b.youtube_controls_fix = self.chk_yt_fix.isChecked()

        b.custom_user_agent = self.edit_user_agent.text().strip() or USER_AGENT
        b.cache_max_mb = int(self.spin_cache_mb.value())
        b.dns_prefetch = self.chk_dns_prefetch.isChecked()
        b.do_not_track = self.chk_do_not_track.isChecked()
        b.ignore_ssl_errors = self.chk_ignore_ssl.isChecked()

        b.clear_on_exit = self.chk_clear_on_exit.isChecked()
        self.reg.set_autostart(self.chk_autostart.isChecked(), b.entry_script_path)

        b.apply_user_preferences()
        b.save_settings_to_registry()
        self.accept()
