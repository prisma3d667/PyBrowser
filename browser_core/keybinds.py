"""Загрузчик горячих клавиш из папки keybnd/ (keybinds.json)."""

from __future__ import annotations

import json
import os
from typing import Any

from PySide6.QtGui import QKeySequence

from .constants import get_keybnd_dir

DEFAULT_KEYBINDS: dict[str, str] = {
    "focus_address_bar": "Ctrl+L",
    "new_tab": "Ctrl+T",
    "close_tab": "Ctrl+W",
    "save_page": "Ctrl+S",
    "view_source": "Ctrl+U",
    "open_settings": "Ctrl+,",
    "reload": "F5",
    "toggle_fullscreen": "F11",
    "go_back": "Alt+Left",
    "go_forward": "Alt+Right",
    "zoom_reset": "Ctrl+0",
    "zoom_in_primary": "ZoomIn",
    "zoom_in_alt1": "Ctrl+=",
    "zoom_in_alt2": "Ctrl++",
    "zoom_out_primary": "ZoomOut",
    "zoom_out_alt": "Ctrl+-",
    "lang_english": "Ctrl+Shift+E",
    "lang_russian": "Ctrl+Shift+R",
}

_STANDARD_KEY_MAP: dict[str, QKeySequence.StandardKey] = {
    "zoomin": QKeySequence.StandardKey.ZoomIn,
    "zoomout": QKeySequence.StandardKey.ZoomOut,
    "copy": QKeySequence.StandardKey.Copy,
    "paste": QKeySequence.StandardKey.Paste,
    "cut": QKeySequence.StandardKey.Cut,
    "undo": QKeySequence.StandardKey.Undo,
    "redo": QKeySequence.StandardKey.Redo,
    "find": QKeySequence.StandardKey.Find,
    "refresh": QKeySequence.StandardKey.Refresh,
}


class KeybindManager:
    """Управляет загрузкой и разрешением сочетаний клавиш из keybnd/keybinds.json."""

    def __init__(self) -> None:
        self.bindings: dict[str, str] = dict(DEFAULT_KEYBINDS)
        self.reload()

    def reload(self) -> None:
        merged = dict(DEFAULT_KEYBINDS)
        path = os.path.join(get_keybnd_dir(), "keybinds.json")
        try:
            if os.path.isfile(path):
                with open(path, "r", encoding="utf-8") as fh:
                    loaded = json.load(fh)
                    if isinstance(loaded, dict):
                        for k, v in loaded.items():
                            if isinstance(k, str) and isinstance(v, str) and v.strip():
                                merged[k.strip()] = v.strip()
        except Exception:
            pass
        self.bindings = merged

    def get(self, action_key: str) -> str:
        return self.bindings.get(action_key, DEFAULT_KEYBINDS.get(action_key, ""))

    def to_qkeysequence(self, action_key: str) -> QKeySequence:
        raw = self.get(action_key)
        std = _STANDARD_KEY_MAP.get(raw.strip().lower())
        if std is not None:
            return QKeySequence(std)
        return QKeySequence(raw)
