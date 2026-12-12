"""Интеграция с системным реестром Windows для RPyOS Browser v1.0."""

from __future__ import annotations

import os
import sys
from typing import Any

from .constants import (
    APP_NAME,
    CLIENT_KEY_NAME,
    PROG_ID,
    REG_SYSTEM_DEFAULTS,
    REG_SYSTEM_POLICY,
    REG_USER_PREFS,
    REG_USER_ROOT,
    REG_USER_SESSION,
)

if sys.platform == "win32":
    import winreg
else:
    winreg = None  # type: ignore[assignment]

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
PERSONALIZE_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
PREFERRED_UI_LANGS_KEY_PATH = r"Control Panel\Desktop"
SYS_NLS_LANG_KEY_PATH = r"SYSTEM\CurrentControlSet\Control\Nls\Language"

_EN_TOKENS = {"en", "en_us", "en-us", "en_gb", "en-gb", "0409", "0809", "1033", "2057"}
_RU_TOKENS = {"ru", "ru_ru", "ru-ru", "0419", "1049"}


class RegistryManager:
    """Менеджер чтения/записи реестра Windows с поддержкой политик HKLM и настроек HKCU."""

    def __init__(self, tr_func=None) -> None:
        self._tr = tr_func
        self.available = winreg is not None
        if self.available:
            self._ensure_base_keys()

    def set_translator(self, tr_func) -> None:
        self._tr = tr_func

    def _t(self, key: str, default: str, **kwargs: Any) -> str:
        if callable(self._tr):
            return self._tr(key, **kwargs)
        return default.format(**kwargs) if kwargs else default

    def _ensure_base_keys(self) -> None:
        for subkey in (REG_USER_ROOT, REG_USER_PREFS, REG_USER_SESSION):
            try:
                with winreg.CreateKeyEx(
                    winreg.HKEY_CURRENT_USER, subkey, 0, winreg.KEY_WRITE
                ):
                    pass
            except OSError:
                pass

    def _read_raw(self, root: int, subkey: str, name: str) -> tuple[Any, int] | None:
        if not self.available:
            return None
        try:
            with winreg.OpenKey(root, subkey, 0, winreg.KEY_READ) as key:
                return winreg.QueryValueEx(key, name)
        except OSError:
            return None

    def get_policy(self, name: str) -> Any:
        if not self.available:
            return None
        for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            res = self._read_raw(root, REG_SYSTEM_POLICY, name)
            if res is not None:
                return res[0]
        return None

    def is_policy_enforced(self, name: str) -> bool:
        return self.get_policy(name) is not None

    def get_system_default(self, name: str) -> Any:
        if not self.available:
            return None
        res = self._read_raw(winreg.HKEY_LOCAL_MACHINE, REG_SYSTEM_DEFAULTS, name)
        return res[0] if res is not None else None

    @staticmethod
    def normalize_language_code(raw: Any) -> str | None:
        if raw is None:
            return None
        if isinstance(raw, (list, tuple)):
            for item in raw:
                norm = RegistryManager.normalize_language_code(item)
                if norm:
                    return norm
            return None

        text = str(raw).strip().lower().replace("-", "_")
        if not text:
            return None
        if text in _EN_TOKENS or text.startswith("en_"):
            return "en_us"
        if text in _RU_TOKENS or text.startswith("ru_"):
            return "ru_ru"
        return None

    def get_system_ui_language(self) -> str | None:
        if not self.available:
            return None

        res = self._read_raw(
            winreg.HKEY_CURRENT_USER, PREFERRED_UI_LANGS_KEY_PATH, "PreferredUILanguages"
        )
        if res is not None:
            norm = self.normalize_language_code(res[0])
            if norm:
                return norm

        for value_name in ("InstallLanguage", "Default"):
            sys_res = self._read_raw(
                winreg.HKEY_LOCAL_MACHINE, SYS_NLS_LANG_KEY_PATH, value_name
            )
            if sys_res is not None:
                norm = self.normalize_language_code(sys_res[0])
                if norm:
                    return norm

        return None

    def has_user_pref(self, subkey: str, name: str) -> bool:
        return self._read_raw(winreg.HKEY_CURRENT_USER, subkey, name) is not None

    def resolve_language(self, pref_name: str = "language", fallback: str = "en_us") -> str:
        if self.has_user_pref(REG_USER_PREFS, pref_name):
            app_lang_raw = self.read_value(REG_USER_PREFS, pref_name, default=None, check_policy=True)
            app_lang = self.normalize_language_code(app_lang_raw)
            if app_lang is not None:
                return app_lang

        pol_or_def = self.read_value(REG_USER_PREFS, pref_name, default=None, check_policy=True)
        pol_lang = self.normalize_language_code(pol_or_def)
        if pol_lang is not None:
            return pol_lang

        sys_lang = self.get_system_ui_language()
        if sys_lang is not None:
            return sys_lang

        return fallback

    def read_value(self, subkey: str, name: str, default: Any = None, check_policy: bool = True) -> Any:
        if not self.available:
            return default

        if check_policy:
            pol = self.get_policy(name)
            if pol is not None:
                return self._cast_like(pol, default)

        res = self._read_raw(winreg.HKEY_CURRENT_USER, subkey, name)
        if res is not None:
            return self._cast_like(res[0], default)

        sys_def = self.get_system_default(name)
        if sys_def is not None:
            return self._cast_like(sys_def, default)

        return default

    @staticmethod
    def _cast_like(value: Any, template: Any) -> Any:
        if template is None:
            return value
        if isinstance(template, bool):
            if isinstance(value, int):
                return bool(value)
            return str(value).strip().lower() in ("1", "true", "yes", "on")
        if isinstance(template, int):
            try:
                return int(value)
            except (TypeError, ValueError):
                return template
        if isinstance(template, float):
            try:
                return float(value)
            except (TypeError, ValueError):
                return template
        if isinstance(template, str):
            return str(value)
        return value

    def write_value(self, subkey: str, name: str, value: Any) -> bool:
        if not self.available:
            return False
        try:
            with winreg.CreateKeyEx(
                winreg.HKEY_CURRENT_USER, subkey, 0, winreg.KEY_WRITE
            ) as key:
                if isinstance(value, bool):
                    winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, int(value))
                elif isinstance(value, int):
                    winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, value)
                elif isinstance(value, float):
                    winreg.SetValueEx(key, name, 0, winreg.REG_SZ, repr(value))
                elif isinstance(value, bytes):
                    winreg.SetValueEx(key, name, 0, winreg.REG_BINARY, value)
                else:
                    winreg.SetValueEx(key, name, 0, winreg.REG_SZ, str(value))
            return True
        except OSError:
            return False

    def delete_value(self, subkey: str, name: str) -> bool:
        if not self.available:
            return False
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, subkey, 0, winreg.KEY_SET_VALUE
            ) as key:
                winreg.DeleteValue(key, name)
            return True
        except OSError:
            return False

    def get_pref(self, name: str, default: Any = None) -> Any:
        return self.read_value(REG_USER_PREFS, name, default=default, check_policy=True)

    def set_pref(self, name: str, value: Any) -> bool:
        return self.write_value(REG_USER_PREFS, name, value)

    def get_session(self, name: str, default: Any = None) -> Any:
        return self.read_value(REG_USER_SESSION, name, default=default, check_policy=False)

    def set_session(self, name: str, value: Any) -> bool:
        return self.write_value(REG_USER_SESSION, name, value)

    def clear_session(self) -> None:
        for key_name in ("urls", "zooms", "active_index"):
            self.delete_value(REG_USER_SESSION, key_name)

    def reset_user_branch(self) -> bool:
        if not self.available:
            return False

        def _delete_tree(root: int, path: str) -> None:
            try:
                with winreg.OpenKey(root, path, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
                    while True:
                        try:
                            child = winreg.EnumKey(key, 0)
                            _delete_tree(root, rf"{path}\{child}")
                        except OSError:
                            break
                winreg.DeleteKey(root, path)
            except OSError:
                pass

        _delete_tree(winreg.HKEY_CURRENT_USER, REG_USER_ROOT)
        self._ensure_base_keys()
        return True

    def get_windows_dark_theme(self) -> bool:
        res = self._read_raw(winreg.HKEY_CURRENT_USER, PERSONALIZE_KEY_PATH, "AppsUseLightTheme") if self.available else None
        if res is None:
            return False
        return int(res[0]) == 0

    @staticmethod
    def build_launch_command(script_or_exe: str) -> str:
        target = os.path.abspath(script_or_exe)
        if target.lower().endswith(".pyw") or target.lower().endswith(".py"):
            py_exe = sys.executable
            pyw_exe = py_exe[:-4] + "w.exe" if py_exe.lower().endswith("python.exe") else py_exe
            if not os.path.exists(pyw_exe):
                pyw_exe = py_exe
            return f'"{pyw_exe}" "{target}"'
        return f'"{target}"'

    def is_autostart_enabled(self) -> bool:
        if not self.available:
            return False
        return self._read_raw(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, APP_NAME) is not None

    def set_autostart(self, enabled: bool, launch_target: str) -> bool:
        if not self.available:
            return False
        if enabled:
            cmd = self.build_launch_command(launch_target)
            return self.write_value(RUN_KEY_PATH, APP_NAME, cmd)
        return self.delete_value(RUN_KEY_PATH, APP_NAME)

    def is_browser_registered(self) -> bool:
        if not self.available:
            return False
        res = self._read_raw(
            winreg.HKEY_CURRENT_USER,
            r"Software\RegisteredApplications",
            CLIENT_KEY_NAME,
        )
        return res is not None

    def register_browser_in_windows(self, launch_target: str) -> tuple[bool, str]:
        if not self.available:
            return False, self._t(
                "registry.not_available_short",
                "Реестр Windows недоступен на текущей платформе.",
            )

        cmd_base = self.build_launch_command(launch_target)
        open_cmd = f'{cmd_base} "%1"'
        icon_target = os.path.abspath(launch_target)

        cap_path = rf"Software\Clients\StartMenuInternet\{CLIENT_KEY_NAME}\Capabilities"
        client_path = rf"Software\Clients\StartMenuInternet\{CLIENT_KEY_NAME}"
        prog_path = rf"Software\Classes\{PROG_ID}"

        try:
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, prog_path, 0, winreg.KEY_WRITE) as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, f"{APP_NAME} Document")
                winreg.SetValueEx(k, "URL Protocol", 0, winreg.REG_SZ, "")
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, rf"{prog_path}\DefaultIcon", 0, winreg.KEY_WRITE) as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, f"{icon_target},0")
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, rf"{prog_path}\shell\open\command", 0, winreg.KEY_WRITE) as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, open_cmd)

            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, client_path, 0, winreg.KEY_WRITE) as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, APP_NAME)
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, rf"{client_path}\DefaultIcon", 0, winreg.KEY_WRITE) as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, f"{icon_target},0")
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, rf"{client_path}\shell\open\command", 0, winreg.KEY_WRITE) as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, cmd_base)

            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, cap_path, 0, winreg.KEY_WRITE) as k:
                winreg.SetValueEx(k, "ApplicationName", 0, winreg.REG_SZ, APP_NAME)
                winreg.SetValueEx(
                    k,
                    "ApplicationDescription",
                    0,
                    winreg.REG_SZ,
                    "Веб-браузер экосистемы RPyOS на базе Qt WebEngine",
                )
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, rf"{cap_path}\URLAssociations", 0, winreg.KEY_WRITE) as k:
                winreg.SetValueEx(k, "http", 0, winreg.REG_SZ, PROG_ID)
                winreg.SetValueEx(k, "https", 0, winreg.REG_SZ, PROG_ID)
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, rf"{cap_path}\FileAssociations", 0, winreg.KEY_WRITE) as k:
                winreg.SetValueEx(k, ".html", 0, winreg.REG_SZ, PROG_ID)
                winreg.SetValueEx(k, ".htm", 0, winreg.REG_SZ, PROG_ID)

            with winreg.CreateKeyEx(
                winreg.HKEY_CURRENT_USER, r"Software\RegisteredApplications", 0, winreg.KEY_WRITE
            ) as k:
                winreg.SetValueEx(k, CLIENT_KEY_NAME, 0, winreg.REG_SZ, cap_path)

            return True, self._t(
                "registry.registered_ok",
                "Браузер зарегистрирован в реестре Windows (HKCU). Теперь его можно выбрать в «Параметры Windows -> Приложения по умолчанию».",
            )
        except OSError as exc:
            return False, self._t("registry.register_err", "Ошибка записи в реестр: {exc}", exc=exc)

    def unregister_browser_from_windows(self) -> tuple[bool, str]:
        if not self.available:
            return False, self._t("registry.not_available_short_2", "Реестр Windows недоступен.")

        def _del_tree(path: str) -> None:
            try:
                with winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_READ | winreg.KEY_WRITE
                ) as key:
                    while True:
                        try:
                            sub = winreg.EnumKey(key, 0)
                            _del_tree(rf"{path}\{sub}")
                        except OSError:
                            break
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
            except OSError:
                pass

        self.delete_value(r"Software\RegisteredApplications", CLIENT_KEY_NAME)
        _del_tree(rf"Software\Clients\StartMenuInternet\{CLIENT_KEY_NAME}")
        _del_tree(rf"Software\Classes\{PROG_ID}")
        return True, self._t(
            "registry.unregistered_ok",
            "Регистрация браузера и ассоциации удалены из реестра Windows.",
        )
