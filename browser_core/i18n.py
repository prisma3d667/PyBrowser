"""Загрузчик локализации из папки lang/ (en_us.json, ru_ru.json) и автоопределение из реестра."""

from __future__ import annotations

import json
import os
import sys
from typing import Any

from .constants import REG_USER_PREFS, get_lang_dir

if sys.platform == "win32":
    import winreg
else:
    winreg = None  # type: ignore[assignment]

SUPPORTED_LANGUAGES = ("en_us", "ru_ru")
DEFAULT_LANGUAGE = "en_us"

PREFERRED_UI_LANGS_KEY_PATH = r"Control Panel\Desktop"
SYS_NLS_LANG_KEY_PATH = r"SYSTEM\CurrentControlSet\Control\Nls\Language"

_EN_TOKENS = {"en", "en_us", "en-us", "en_gb", "en-gb", "0409", "0809", "1033", "2057"}
_RU_TOKENS = {"ru", "ru_ru", "ru-ru", "0419", "1049"}


def normalize_language_code(raw: Any) -> str | None:
    if raw is None:
        return None
    if isinstance(raw, (list, tuple)):
        for item in raw:
            norm = normalize_language_code(item)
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


def _read_reg_value(root: int, subkey: str, name: str) -> Any:
    if winreg is None:
        return None
    try:
        with winreg.OpenKey(root, subkey, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, name)
            return val
    except OSError:
        return None


def detect_language_from_registry(pref_name: str = "language", fallback: str = DEFAULT_LANGUAGE) -> str:
    r"""
    Определяет язык по правилам:
    1. Если в своей ветке пользователя (HKCU\Software\RPyOS\Browser\Preferences) задан параметр `language`,
       подчиняемся строго ему (даже если язык системы другой).
    2. Если своя ветка/параметр не заданы, смотрим системный язык Windows в реестре
       (PreferredUILanguages / InstallLanguage / Default).
    3. Если определить не удалось — возвращаем fallback (по умолчанию en_us).
    """
    if winreg is not None:
        own_raw = _read_reg_value(winreg.HKEY_CURRENT_USER, REG_USER_PREFS, pref_name)
        own_lang = normalize_language_code(own_raw)
        if own_lang is not None:
            return own_lang

        sys_raw = _read_reg_value(winreg.HKEY_CURRENT_USER, PREFERRED_UI_LANGS_KEY_PATH, "PreferredUILanguages")
        sys_lang = normalize_language_code(sys_raw)
        if sys_lang is not None:
            return sys_lang

        for val_name in ("InstallLanguage", "Default"):
            nls_raw = _read_reg_value(winreg.HKEY_LOCAL_MACHINE, SYS_NLS_LANG_KEY_PATH, val_name)
            nls_lang = normalize_language_code(nls_raw)
            if nls_lang is not None:
                return nls_lang

    norm_fallback = normalize_language_code(fallback)
    return norm_fallback if norm_fallback is not None else DEFAULT_LANGUAGE


class LocalizationManager:
    """Управляет текущим языком и чтением строк локализации."""

    def __init__(self, lang_code: str | None = None) -> None:
        self._cache: dict[str, dict[str, Any]] = {}
        resolved = lang_code if lang_code is not None else detect_language_from_registry()
        self.lang_code: str = DEFAULT_LANGUAGE
        self.set_language(resolved)

    def _candidate_paths(self, code: str) -> list[str]:
        filename = f"{code}.json"
        paths = [
            os.path.join(get_lang_dir(), filename),
            os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lang", filename),
            os.path.join(os.getcwd(), "lang", filename),
        ]
        unique: list[str] = []
        for p in paths:
            norm = os.path.abspath(p)
            if norm not in unique:
                unique.append(norm)
        return unique

    def _load_lang_file(self, code: str) -> dict[str, Any]:
        if code in self._cache:
            return self._cache[code]
        data: dict[str, Any] = {}
        for path in self._candidate_paths(code):
            try:
                if os.path.isfile(path):
                    with open(path, "r", encoding="utf-8") as fh:
                        loaded = json.load(fh)
                        if isinstance(loaded, dict):
                            data = loaded
                            break
            except Exception:
                continue
        self._cache[code] = data
        return data

    def set_language(self, lang_code: str) -> str:
        normalized = (lang_code or "").strip().lower()
        if normalized not in SUPPORTED_LANGUAGES:
            normalized = DEFAULT_LANGUAGE
        self.lang_code = normalized
        self._load_lang_file(normalized)
        if normalized != DEFAULT_LANGUAGE:
            self._load_lang_file(DEFAULT_LANGUAGE)
        return self.lang_code

    def _lookup(self, data: dict[str, Any], key_path: str) -> Any:
        cur: Any = data
        for part in key_path.split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                return None
        return cur

    def tr(self, key_path: str, **kwargs: Any) -> str:
        primary = self._load_lang_file(self.lang_code)
        val = self._lookup(primary, key_path)
        if val is None and self.lang_code != DEFAULT_LANGUAGE:
            fallback = self._load_lang_file(DEFAULT_LANGUAGE)
            val = self._lookup(fallback, key_path)
        if val is None:
            text = key_path
        elif isinstance(val, str):
            text = val
        else:
            text = str(val)

        if kwargs:
            try:
                return text.format(**kwargs)
            except Exception:
                return text
        return text
