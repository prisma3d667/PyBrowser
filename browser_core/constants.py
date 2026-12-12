"""Константы, пути реестра, шаблоны и дефолтные параметры RPyOS Browser v1.0."""

import os
import sys

APP_NAME = "RPyOS Browser"
APP_VERSION = "1.0"
PROG_ID = "RPyOS.BrowserHTML"
CLIENT_KEY_NAME = "RPyOS Browser"

REG_USER_ROOT = r"Software\RPyOS\Browser"
REG_USER_PREFS = rf"{REG_USER_ROOT}\Preferences"
REG_USER_SESSION = rf"{REG_USER_ROOT}\Session"
REG_SYSTEM_POLICY = r"Software\Policies\RPyOS\Browser"
REG_SYSTEM_DEFAULTS = r"Software\RPyOS\Browser\Defaults"

PROFILE_STORAGE_NAME = "RPyOSBrowserProfile"

DEFAULT_HOME_URL = "https://www.google.com"
SEARCH_ENGINES = {
    "google": ("Google", "https://www.google.com/search?q={query}"),
    "duckduckgo": ("DuckDuckGo", "https://duckduckgo.com/?q={query}"),
    "bing": ("Bing", "https://www.bing.com/search?q={query}"),
}

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
ACCEPT_LANGUAGE = "en-US,en;q=0.9,ru-RU;q=0.8,ru;q=0.7"

ZOOM_STEPS = [
    0.25, 0.33, 0.50, 0.67, 0.75, 0.80, 0.90,
    1.00,
    1.10, 1.25, 1.33, 1.50, 1.75, 2.00, 2.50, 3.00,
]

CLEAR_SITE_STORAGE_JS = """
(function() {
    try { localStorage.clear(); } catch (e) {}
    try { sessionStorage.clear(); } catch (e) {}
    try {
        if (window.indexedDB && indexedDB.databases) {
            indexedDB.databases().then(function(dbs) {
                dbs.forEach(function(db) {
                    if (db.name) indexedDB.deleteDatabase(db.name);
                });
            });
        }
    } catch (e) {}
    try {
        if ('caches' in window) {
            caches.keys().then(function(names) {
                names.forEach(function(n) { caches.delete(n); });
            });
        }
    } catch (e) {}
    return true;
})()
"""


def get_app_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_svg_dir() -> str:
    return os.path.join(get_app_dir(), "svg")


def get_lang_dir() -> str:
    return os.path.join(get_app_dir(), "lang")


def get_keybnd_dir() -> str:
    return os.path.join(get_app_dir(), "keybnd")


def get_data_dirs() -> tuple[str, str]:
    app_dir = get_app_dir()
    data_root = os.path.join(app_dir, "Data")
    profile_dir = os.path.join(data_root, "Profile")
    cache_dir = os.path.join(data_root, "Cache")
    os.makedirs(profile_dir, exist_ok=True)
    os.makedirs(cache_dir, exist_ok=True)
    return profile_dir, cache_dir
