"""Notifications Novara : 4 niveaux, historique persistant, mode Ne pas déranger. Logique sans interface (testée unitairement)."""

from __future__ import annotations

import collections
import contextlib
import fcntl
import json
import os
import shutil
import subprocess
import time
from typing import Any

from . import settings

DEFAULT_TIMEOUT_MS = 20000      # durée d'affichage à l'écran avant de passer dans l'historique
LEVELS: dict[str, dict[str, Any]] = {
    "critical": {"color": "#b71c1c", "timeout_ms": 0,     "rank": 0, "sound": "dialog-error"},        # erreur critique : reste jusqu'à action
    "urgent":   {"color": "#d32f2f", "timeout_ms": 60000, "rank": 1, "sound": "bell"},                 # urgence : visible plus longtemps (60 s)
    "warning":  {"color": "#f57c00", "timeout_ms": DEFAULT_TIMEOUT_MS, "rank": 2, "sound": "dialog-warning"},
    "success":  {"color": "#2e9e5b", "timeout_ms": DEFAULT_TIMEOUT_MS, "rank": 3, "sound": "complete"},
    "normal":   {"color": "#2f80ed", "timeout_ms": DEFAULT_TIMEOUT_MS, "rank": 4, "sound": "message"},
    "info":     {"color": "#7a8aa0", "timeout_ms": DEFAULT_TIMEOUT_MS, "rank": 5, "sound": "dialog-information"},
}
MAX_HISTORY = 500
DBUS_SERVICE = "org.novara.Notifications"
DBUS_PATH = "/org/novara/Notifications"
SOUND_DIR = "/usr/share/sounds/freedesktop/stereo"
SOUND_PLAYERS = ("pw-play", "paplay")
# applications Novara qu'une notification peut ouvrir au clic (commande novara-<nom>)
OPENABLE = ("updater", "store", "settings", "security", "monitor", "files", "notifications", "devtools", "debug", "users",
            "recovery", "sysinfo", "control-center", "publisher")


ANTISPAM_LIMIT = 5          # notifications affichées par application ...
ANTISPAM_WINDOW = 10.0      # ... sur cette fenêtre (secondes) ; au-delà : historique seulement


class AntiSpam:
    """Protection anti-spam : une application qui dépasse ANTISPAM_LIMIT notifications en ANTISPAM_WINDOW s n'est plus
    affichée (ni sonore) ; tout reste enregistré dans l'historique. Un seul résumé est affiché par salve. Le niveau
    critique n'est jamais limité. Désactivable (réglage « antispam », Novara Security)."""

    def __init__(self, limit: int = ANTISPAM_LIMIT, window: float = ANTISPAM_WINDOW):
        self.limit, self.window = limit, window
        self.shown: dict[str, collections.deque] = {}
        self.summarised: set[str] = set()

    def check(self, app: str, level: str, enabled: bool = True, now: float | None = None) -> str:
        """Retourne « show », « summary » (afficher le résumé de la salve) ou « mute » (historique seulement)."""
        if not enabled or level == "critical":
            return "show"
        now = time.monotonic() if now is None else now
        q = self.shown.setdefault(app, collections.deque())
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) < self.limit:
            q.append(now)
            self.summarised.discard(app)
            return "show"
        if app in self.summarised:
            return "mute"
        self.summarised.add(app)
        return "summary"


def history_path() -> str:
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "novara", "notifications.jsonl")


def state_dir() -> str:
    """Dossier d'état en mémoire (tmpfs) surveillé par la pastille de la barre : un fichier « n<k> » = k notifications."""
    return os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "novara-notif")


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


def sound_command(level: str, conf: dict[str, Any], which=shutil.which, exists=os.path.exists) -> list[str] | None:
    """Commande de lecture du son du niveau, ou None (sons coupés, fichier ou lecteur absent). N'est appelée que si la notification est affichée."""
    if not conf.get("notify_sound", True):
        return None
    f = os.path.join(SOUND_DIR, LEVELS[normalize_level(level)]["sound"] + ".oga")
    if not exists(f):
        return None
    for player in SOUND_PLAYERS:
        path = which(player)
        if path:
            return [path, f]
    return None


def play_sound(level: str, conf: dict[str, Any], popen=subprocess.Popen) -> list[str] | None:
    cmd = sound_command(level, conf)
    if cmd:
        try:
            popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            return None
    return cmd


def open_command(app: str) -> list[str] | None:
    """Commande ouvrant l'application d'une notification (liste blanche Novara, sinon le lanceur de son .desktop)."""
    app = str(app)
    if app in OPENABLE:
        return [f"novara-{app}"]
    if app and all(c.isalnum() or c in "-._" for c in app) and any(
            os.path.exists(os.path.join(d, app + ".desktop")) for d in ("/usr/share/applications", os.path.expanduser("~/.local/share/applications"))):
        return ["gtk-launch", app]
    return None


def open_app(app: str, popen=subprocess.Popen) -> bool:
    cmd = open_command(app)
    if not cmd:
        return False
    try:
        popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        return True
    except OSError:
        return False


# ------------------------------------------------------------------ historique persistant
@contextlib.contextmanager
def _locked(p: str):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)


def _write(entries: list[dict[str, Any]], p: str) -> None:
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        for e in entries:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    os.replace(tmp, p)
    if p == history_path():
        publish_count(len(entries))


def publish_count(n: int, d: str | None = None) -> None:
    """Met à jour l'état lu par la pastille de la barre (renommage = changement détecté instantanément par le shell)."""
    d = d or state_dir()
    try:
        os.makedirs(d, exist_ok=True)
        keep = f"n{n}"
        for f in os.listdir(d):
            if f.startswith("n") and f != keep:
                os.unlink(os.path.join(d, f))
        open(os.path.join(d, keep), "w").close()
        with open(os.path.join(d, "count.tmp"), "w") as fh:
            fh.write(str(n))
        os.replace(os.path.join(d, "count.tmp"), os.path.join(d, "count"))
    except OSError:
        pass


def record(level: str, title: str, body: str = "", app: str = "novara", p: str | None = None, now: float | None = None) -> dict[str, Any]:
    """Ajoute une entrée à l'historique (toujours, même si l'affichage est masqué). Une notification identique (même niveau, titre,
    texte, application) ne crée pas de doublon : l'entrée existante est remontée, avec un compteur (count) et une nouvelle heure."""
    level, title, body, app = normalize_level(level), str(title)[:200], str(body)[:2000], str(app)[:60]
    ts = now if now is not None else time.time()
    p = p or history_path()
    with _locked(p):
        entries = load_history(p=p, limit=None)
        found = next((e for e in entries if (e["level"], e["title"], e["body"], e["app"]) == (level, title, body, app)), None)
        if found:
            entries.remove(found)
            found["count"], found["ts"] = int(found.get("count", 1)) + 1, ts
            entry = found
        else:
            entry = {"id": max([e["id"] for e in entries] + [0]) + 1, "ts": ts, "level": level, "title": title, "body": body,
                     "app": app, "count": 1}
        entries.append(entry)
        _write(entries[-MAX_HISTORY:], p)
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
                    e.setdefault("level", "normal"); e.setdefault("body", ""); e.setdefault("app", "novara"); e.setdefault("count", 1)
                    e["level"] = normalize_level(e["level"])
                    out.append(e)
    except OSError:
        pass
    seen = 0
    for e in out:                       # anciens historiques sans identifiant : on en attribue
        if "id" not in e or not isinstance(e["id"], int):
            seen += 1
            e["id"] = -seen
    return out if limit is None else out[-limit:]


def count(p: str | None = None) -> int:
    return len(load_history(p=p, limit=None))


def delete(entry_id: int, p: str | None = None) -> bool:
    """Suppression définitive d'une notification de l'historique."""
    p = p or history_path()
    with _locked(p):
        entries = load_history(p=p, limit=None)
        kept = [e for e in entries if e["id"] != entry_id]
        if len(kept) == len(entries):
            return False
        _write(kept, p)
    return True


def clear_history(p: str | None = None) -> None:
    """« Tout effacer » : vide l'historique (l'interface demande confirmation avant d'appeler cette fonction)."""
    p = p or history_path()
    with _locked(p):
        _write([], p)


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
    n = int(e.get("count", 1))
    return f"[{t}] ({e.get('level', 'normal')}) {e.get('app', '')}: {e.get('title', '')} — {e.get('body', '')}" + (f"  ×{n}" if n > 1 else "")
