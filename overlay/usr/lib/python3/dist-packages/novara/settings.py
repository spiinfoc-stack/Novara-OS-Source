"""Réglages Novara de l'utilisateur (~/.config/novara/settings.json) : lecture/écriture validées."""

from __future__ import annotations

import json
import os
from typing import Any

THEMES = ("burgundy", "red", "orange", "purple", "blue", "green", "light", "dark", "glass")
PROFILES = ("balanced", "performance")
LANGUAGES = ("auto", "fr", "en")
LEVELS = ("urgent", "important", "normal", "info")

DEFAULTS: dict[str, Any] = {
    "theme": "burgundy",
    "transparency": 85,       # 0-100 : opacité des fenêtres Novara (100 = opaque)
    "animations": True,
    "blur": True,
    "profile": "balanced",
    "language": "auto",
    "dnd": False,             # ne pas déranger
    "notify_levels": {"urgent": True, "important": True, "normal": True, "info": True},
}


def config_dir() -> str:
    return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "novara")


def path() -> str:
    return os.path.join(config_dir(), "settings.json")


def validate(data: dict[str, Any]) -> dict[str, Any]:
    out = json.loads(json.dumps(DEFAULTS))
    if data.get("theme") in THEMES:
        out["theme"] = data["theme"]
    if data.get("profile") in PROFILES:
        out["profile"] = data["profile"]
    if data.get("language") in LANGUAGES:
        out["language"] = data["language"]
    t = data.get("transparency")
    if isinstance(t, int) and not isinstance(t, bool):
        out["transparency"] = max(30, min(100, t))
    for k in ("animations", "blur", "dnd"):
        if isinstance(data.get(k), bool):
            out[k] = data[k]
    nl = data.get("notify_levels")
    if isinstance(nl, dict):
        for lv in LEVELS:
            if isinstance(nl.get(lv), bool):
                out["notify_levels"][lv] = nl[lv]
    return out


def load(p: str | None = None) -> dict[str, Any]:
    try:
        with open(p or path(), encoding="utf-8") as fh:
            return validate(json.load(fh))
    except (OSError, ValueError):
        return validate({})


def save(data: dict[str, Any], p: str | None = None) -> dict[str, Any]:
    data = validate(data)
    p = p or path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
    os.replace(tmp, p)
    return data
