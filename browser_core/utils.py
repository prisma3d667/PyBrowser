"""Вспомогательные функции парсинга URL, доменов, цветов и ошибок сети."""

import re
from urllib.parse import quote, urlparse
from PySide6.QtCore import QUrl

from .constants import SEARCH_ENGINES

_PRIVATE_HOST_RE = re.compile(
    r"^(localhost|127\.\d+\.\d+\.\d+|\[::1\]|"
    r"10\.\d+\.\d+\.\d+|"
    r"192\.168\.\d+\.\d+|"
    r"172\.(1[6-9]|2\d|3[01])\.\d+\.\d+|"
    r"[a-z0-9\-]+\.local)"
    r"(:\d+)?([/?#]|$)",
    re.IGNORECASE,
)

_INVALID_FILENAME_CHARS = frozenset(r'<>:"/\|?*')


def build_url(text: str, search_template: str | None = None) -> QUrl | None:
    text = (text or "").strip()
    if not text:
        return None
    lowered = text.lower()
    if lowered.startswith(("about:", "file:", "data:", "view-source:")):
        return QUrl(text)
    if re.match(r"^[a-z][a-z0-9+.\-]*://", lowered):
        return QUrl(text)
    if _PRIVATE_HOST_RE.match(lowered):
        return QUrl("http://" + text)
    if " " in text or "." not in text:
        template = search_template or SEARCH_ENGINES["google"][1]
        return QUrl(template.format(query=quote(text, safe="")))
    return QUrl("https://" + text)


def extract_domain(url_or_domain: str) -> str:
    raw = (url_or_domain or "").strip().lower()
    if not raw:
        return ""
    if "://" in raw:
        parsed = urlparse(raw)
        host = parsed.hostname or ""
    else:
        host = raw.split("/")[0].split(":")[0]
    return host.lstrip(".")


def domain_matches(cookie_domain: str, target_domain: str) -> bool:
    c_dom = (cookie_domain or "").strip().lower().lstrip(".")
    t_dom = extract_domain(target_domain)
    if not c_dom or not t_dom:
        return False
    return c_dom == t_dom or t_dom.endswith("." + c_dom)


def parse_css_color(css: str) -> tuple[int, int, int] | None:
    if not css:
        return None
    match = re.search(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", css)
    if not match:
        return None
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def color_is_dark(css: str, threshold: float = 0.5) -> bool | None:
    rgb = parse_css_color(css)
    if rgb is None:
        return None
    red, green, blue = rgb
    luminance = (0.299 * red + 0.587 * green + 0.114 * blue) / 255.0
    return luminance < threshold


def sanitize_filename(name: str, fallback: str = "page.html") -> str:
    raw = (name or "").strip()
    cleaned = "".join(
        "_" if (ch in _INVALID_FILENAME_CHARS or ord(ch) < 32) else ch
        for ch in raw
    )
    return cleaned.strip(" .") or fallback


def classify_load_error(url_str: str, raw_error: str = "", tr=None) -> tuple[str, str]:
    def _t(key: str, fallback: str) -> str:
        return tr(key) if callable(tr) else fallback

    lower_url = (url_str or "").lower()
    upper_err = (raw_error or "").upper()

    if "__rr=" in lower_url or re.search(r"\b403\b", upper_err) or "FORBIDDEN" in upper_err:
        return (
            _t("errors.err_403", "Access restricted by site anti-bot protection or server (HTTP 403 / browser check)."),
            raw_error or "HTTP 403 / Anti-Bot Protection",
        )
    if "ERR_NAME_NOT_RESOLVED" in upper_err:
        return (
            _t("errors.err_dns", "Could not resolve server DNS address. Check the domain name or network connection."),
            raw_error,
        )
    if "ERR_INTERNET_DISCONNECTED" in upper_err:
        return (_t("errors.err_no_internet", "No internet connection."), raw_error)
    if "ERR_CONNECTION_TIMED_OUT" in upper_err or "ERR_TIMED_OUT" in upper_err:
        return (_t("errors.err_timeout", "Server response timeout exceeded."), raw_error)
    if "ERR_CONNECTION_REFUSED" in upper_err:
        return (_t("errors.err_refused", "Server refused the connection."), raw_error)
    if "ERR_CONNECTION_RESET" in upper_err or "ERR_CONNECTION_CLOSED" in upper_err:
        return (_t("errors.err_reset", "Connection was forcibly closed by the server or provider."), raw_error)
    if "ERR_SSL" in upper_err or "ERR_CERT" in upper_err:
        return (
            _t("errors.err_ssl", "SSL/TLS secure connection error or invalid site certificate."),
            raw_error,
        )
    if re.search(r"\b404\b", upper_err):
        return (_t("errors.err_404", "Requested page not found on server (HTTP 404)."), raw_error)
    if re.search(r"\b50[0234]\b", upper_err):
        return (
            _t("errors.err_5xx", "Internal server error or temporary site unavailability (HTTP 5xx)."),
            raw_error,
        )
    return (
        _t("errors.err_default", "Failed to connect to host or receive a response from server."),
        raw_error or "ERR_FAILED",
    )
