"""Novara Debug : code d'accès (empreinte scrypt, jamais en clair), limitation des essais, journal des actions, rapport de diagnostic.

Le code est une barrière d'usage ; la sécurité réelle repose sur polkit (actions sensibles = authentification administrateur).
Aucun code par défaut n'est livré : le premier lancement demande d'en définir un (action administrateur).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import time
from typing import Any

PIN_FILE = "/etc/novara/debug-pin"
STATE_FILE = "/var/lib/novara/debug-attempts.json"
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2 ** 14, 8, 1
MIN_LEN, MAX_LEN = 6, 32
MAX_FAILS = 5
PIN_RE = re.compile(r"^[0-9]{6,32}$")


def valid_pin(pin: str) -> bool:
    return bool(PIN_RE.match(pin or ""))


def hash_pin(pin: str, salt: bytes | None = None) -> str:
    salt = salt if salt is not None else os.urandom(16)
    dk = hashlib.scrypt(pin.encode(), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=32)
    return "scrypt${}${}${}${}${}".format(SCRYPT_N, SCRYPT_R, SCRYPT_P, base64.b64encode(salt).decode(), base64.b64encode(dk).decode())


def check_pin(pin: str, stored: str) -> bool:
    try:
        algo, n, r, p, salt, dk = stored.strip().split("$")
        if algo != "scrypt":
            return False
        calc = hashlib.scrypt(pin.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(calc, base64.b64decode(dk))
    except (ValueError, TypeError):
        return False


def lock_delay(fails: int) -> int:
    """Secondes de blocage après `fails` échecs consécutifs (0 avant MAX_FAILS, puis 30 s doublées, plafonnées à 1 h)."""
    if fails < MAX_FAILS:
        return 0
    return min(3600, 30 * 2 ** (fails - MAX_FAILS))


def verify(pin: str, pin_file: str = PIN_FILE, state_file: str = STATE_FILE, now: float | None = None) -> str:
    """Retourne 'ok', 'wrong', 'locked' ou 'unset'. Met à jour le compteur d'échecs."""
    now = now if now is not None else time.time()
    try:
        stored = open(pin_file, encoding="utf-8").read()
    except OSError:
        return "unset"
    try:
        state = json.load(open(state_file, encoding="utf-8"))
    except (OSError, ValueError):
        state = {"fails": 0, "locked_until": 0}
    if state.get("locked_until", 0) > now:
        return "locked"
    if valid_pin(pin) and check_pin(pin, stored):
        state = {"fails": 0, "locked_until": 0}
        result = "ok"
    else:
        fails = int(state.get("fails", 0)) + 1
        state = {"fails": fails, "locked_until": now + lock_delay(fails)}
        result = "wrong"
    try:
        os.makedirs(os.path.dirname(state_file), exist_ok=True)
        with open(state_file, "w", encoding="utf-8") as fh:
            json.dump(state, fh)
        os.chmod(state_file, 0o600)
    except OSError:
        pass
    return result


def write_pin(pin: str, pin_file: str = PIN_FILE) -> None:
    if not valid_pin(pin):
        raise ValueError("code invalide : 6 chiffres minimum")
    os.makedirs(os.path.dirname(pin_file), exist_ok=True)
    tmp = pin_file + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(hash_pin(pin))
    os.replace(tmp, pin_file)


def is_set(pin_file: str = PIN_FILE) -> bool:
    return os.path.exists(pin_file)


def action_log_path() -> str:
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "novara", "debug-actions.log")


def log_action(action: str, detail: str = "", p: str | None = None, now: float | None = None) -> str:
    """Journalise une action de Novara Debug (horodatage, action, détail ; jamais de code ni de mot de passe)."""
    p = p or action_log_path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    line = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now if now is not None else time.time())) + f"\t{action[:80]}\t{detail[:300]}\n"
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(line)
    return line


def build_report(extra: dict[str, str] | None = None) -> str:
    """Rapport de diagnostic complet en lecture seule (aucune modification du système)."""
    from . import admin_core, monitor_core, sysinfo
    parts: list[str] = [f"# Novara OS — rapport de diagnostic ({time.strftime('%Y-%m-%d %H:%M:%S')})\n"]
    try:
        parts.append("## Système\n" + sysinfo.format_report() + "\n")
    except Exception as exc:  # noqa: BLE001
        parts.append(f"## Système\nindisponible : {exc}\n")
    parts.append("## Unités en échec\n" + ("\n".join(admin_core.failed_units()) or "aucune") + "\n")
    for k, v in admin_core.hardware_report().items():
        parts.append(f"## Matériel : {k}\n{v}\n")
    for k, v in admin_core.network_report().items():
        parts.append(f"## Réseau : {k}\n{v}\n")
    parts.append("## Journal (avertissements, boot courant)\n" + admin_core.journal(150) + "\n")
    for k, v in (extra or {}).items():
        parts.append(f"## {k}\n{v}\n")
    return "\n".join(parts)
