"""Réglages Novara de l'utilisateur (~/.config/novara/settings.json) : lecture/écriture validées."""

from __future__ import annotations

import json
import os
from typing import Any

THEMES = ("burgundy", "red", "orange", "purple", "blue", "green", "light", "dark", "glass")
PROFILES = ("balanced", "performance", "economy")
LANGUAGES = ("auto", "fr", "en")
LEVELS = ("critical", "urgent", "warning", "success", "normal", "info")
LEVEL_ALIASES = {"important": "warning"}   # ancien nom du niveau « avertissement »
TASKBAR_ALIGN = ("center", "left")      # ancien réglage (une seule barre) : conservé pour la compatibilité
TASKBAR_LAYOUT = ("spread", "center", "single", "bar")   # capsules réparties sur la largeur ou groupées au centre
TASKBAR_POSITION = ("bottom", "top")
TASKBAR_HIDING = ("none", "autohide")
TASKBAR_OPACITY = ("adaptive", "translucent", "opaque")
DEFAULT_PINNED = ("novara-files.desktop", "novara-store.desktop", "novara-terminal.desktop", "novara-settings.desktop", "novara-debug.desktop")

DEFAULTS: dict[str, Any] = {
    "theme": "burgundy",
    "transparency": 85,       # 0-100 : opacité des fenêtres Novara (100 = opaque)
    "animations": True,
    "blur": True,
    "profile": "balanced",
    "language": "auto",
    "dnd": False,             # ne pas déranger
    "antispam": True,         # protection anti-spam des notifications (désactivable dans Novara Security)
    "notify_sound": True,     # son discret à l'affichage d'une notification (coupé en « Ne pas déranger » sauf urgences)
    "auto_profile": True,     # au premier démarrage, choisit le profil selon le matériel détecté
    "update_channel": "beta",  # beta (tout), stable (versions validées + sécurité) ou security (correctifs de sécurité seuls)
    "auto_check_novara_updates": True,   # une requête GET vers l'API GitHub Releases à l'ouverture de session (aucune donnée envoyée)
    "adaptive_tint": True,    # teinte du bureau dérivée des couleurs dominantes du fond d'écran
    "notify_levels": {lv: True for lv in LEVELS},
    "taskbar": {"align": "center", "hiding": "none", "height": 48, "opacity": "adaptive", "pinned": list(DEFAULT_PINNED),
                "layout": "spread", "position": "bottom", "slots": 8, "search_label": True, "show_date": True},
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
    for k in ("animations", "blur", "dnd", "notify_sound", "antispam"):
        if isinstance(data.get(k), bool):
            out[k] = data[k]
    if data.get("update_channel") in ("beta", "stable", "security"):
        out["update_channel"] = data["update_channel"]
    for k in ("auto_profile", "adaptive_tint", "auto_check_novara_updates"):
        if isinstance(data.get(k), bool):
            out[k] = data[k]
    tb = data.get("taskbar")
    if isinstance(tb, dict):
        for key, allowed in (("align", TASKBAR_ALIGN), ("hiding", TASKBAR_HIDING), ("opacity", TASKBAR_OPACITY),
                             ("layout", TASKBAR_LAYOUT), ("position", TASKBAR_POSITION)):
            if tb.get(key) in allowed:
                out["taskbar"][key] = tb[key]
        h = tb.get("height")
        if isinstance(h, int) and not isinstance(h, bool):
            out["taskbar"]["height"] = max(32, min(64, h))
        sl = tb.get("slots")
        if isinstance(sl, int) and not isinstance(sl, bool):
            out["taskbar"]["slots"] = max(3, min(14, sl))
        for key in ("search_label", "show_date"):
            if isinstance(tb.get(key), bool):
                out["taskbar"][key] = tb[key]
        pin = tb.get("pinned")
        if isinstance(pin, list):
            out["taskbar"]["pinned"] = [p for p in pin if isinstance(p, str) and p.endswith(".desktop") and "/" not in p and len(p) < 120][:30]
    nl = data.get("notify_levels")
    if isinstance(nl, dict):
        for lv in LEVELS:
            if isinstance(nl.get(lv), bool):
                out["notify_levels"][lv] = nl[lv]
        if isinstance(nl.get("important"), bool):          # ancien réglage
            out["notify_levels"]["warning"] = nl["important"]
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
