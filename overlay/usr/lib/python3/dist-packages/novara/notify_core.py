"""Notifications Novara : 4 niveaux, historique persistant, mode Ne pas déranger. Logique sans interface (testée unitairement)."""

from __future__ import annotations

import json
import os
import time
from typing import Any

from . import settings

LEVELS: dict[str, dict[str, Any]] = {
    "critical": {"color": "#b71c1c", "timeout_ms": 0,     "rank": 0},   # erreur critique : reste affichée
    "urgent":   {"color": "#d32f2f", "timeout_ms": 0,     "rank": 1},   # urgence : reste affichée jusqu'à fermeture
    "warning":  {"color": "#f57c00", "timeout_ms": 15000, "rank": 2},   # avertissement
    "success":  {"color": "#2e9e5b", "timeout_ms": 6000,  "rank": 3},
    "normal":   {"color": "#2f80ed", "timeout_ms": 8000,  "rank": 4},
    "info":     {"color": "#7a8aa0", "timeout_ms": 5000,  "rank": 5},
}
MAX_HISTORY = 500
DBUS_SERVICE = "org.novara.Notifications"
DBUS_PATH = "/org/novara/Notifications"


def history_path() -> str:
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "novara", "notifications.jsonl")


def normalize_level(level: str) -> str:
    level = settings.LEVEL_ALIASES.get(level, level)
    return level if level in LEVELS else "normal"


def should_show(level: str, conf: dict[str, Any]) -> bool:
    """Un niveau désactivé n'est pas affiché ; « Ne pas déranger » masque tout sauf les urgentes."""
    level = normalize_level(level)
    if not conf.get("notify_levels", {}).get(level, True):
        return False
    if conf.get("dnd") and level not in ("urgent", "critical"):
        return False
    return True


def record(level: str, title: str, body: str = "", app: str = "novara", p: str | None = None, now: float | None = None) -> dict[str, Any]:
    """Ajoute une entrée à l'historique (toujours, même si l'affichage est masqué) et le tronque à MAX_HISTORY."""
    entry = {"ts": now if now is not None else time.time(), "level": normalize_level(level),
             "title": str(title)[:200], "body": str(body)[:2000], "app": str(app)[:60]}
    p = p or history_path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    entries = load_history(p=p, limit=None)
    if len(entries) > MAX_HISTORY:
        with open(p, "w", encoding="utf-8") as fh:
            for e in entries[-MAX_HISTORY:]:
                fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    return entry


def load_history(p: str | None = None, limit: int | None = 100) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    try:
        with open(p or history_path(), encoding="utf-8") as fh:
            for line in fh:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict) and "title" in e:
                    out.append(e)
    except OSError:
        pass
    return out if limit is None else out[-limit:]


def clear_history(p: str | None = None) -> None:
    try:
        os.remove(p or history_path())
    except OSError:
        pass


def send(level: str, title: str, body: str = "", app: str = "novara") -> bool:
    """Envoie via D-Bus au démon Novara. Retourne False si le démon est absent (l'entrée est alors seulement enregistrée)."""
    from .runner import run
    r = run(["gdbus", "call", "--session", "--dest", DBUS_SERVICE, "--object-path", DBUS_PATH,
             "--method", f"{DBUS_SERVICE}.Send", normalize_level(level), title, body, app], timeout=10)
    if not r.ok:
        record(level, title, body, app)
    return r.ok


def send_timed(level: str, title: str, body: str = "", app: str = "novara", timeout_ms: int = 6000) -> bool:
    """Comme send() avec une durée d'affichage (ms ; 0 = jusqu'à fermeture)."""
    from .runner import run
    timeout_ms = max(0, min(600000, int(timeout_ms)))
    r = run(["gdbus", "call", "--session", "--dest", DBUS_SERVICE, "--object-path", DBUS_PATH,
             "--method", f"{DBUS_SERVICE}.SendTimed", normalize_level(level), title, body, app, str(timeout_ms)], timeout=10)
    if not r.ok:
        record(level, title, body, app)
    return r.ok


def format_entry(e: dict[str, Any]) -> str:
    t = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(e.get("ts", 0)))
    return f"[{t}] ({e.get('level', 'normal')}) {e.get('app', '')}: {e.get('title', '')} — {e.get('body', '')}"
