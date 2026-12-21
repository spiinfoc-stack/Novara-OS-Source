"""Gestion des comptes : lecture de /etc/passwd et validation. Les écritures passent par l'assistant polkit (admin_core)."""

from __future__ import annotations

import re
from typing import Any

USERNAME_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
MIN_PASSWORD = 8
RESERVED = {"root", "daemon", "bin", "sys", "sync", "games", "man", "lp", "mail", "news", "uucp", "proxy", "www-data", "nobody", "sudo", "admin"}


def valid_username(name: str) -> bool:
    return bool(USERNAME_RE.match(name)) and name not in RESERVED


def valid_password(pw: str) -> tuple[bool, str]:
    if len(pw) < MIN_PASSWORD:
        return False, "too_short"
    if pw.lower() == pw or pw.upper() == pw or not any(c.isdigit() for c in pw):
        return False, "too_weak"
    return True, ""


def parse_passwd(passwd: str, group: str = "") -> list[dict[str, Any]]:
    """Comptes humains (UID 1000-59999, shell de connexion)."""
    sudoers: set[str] = set()
    for line in group.splitlines():
        f = line.split(":")
        if len(f) >= 4 and f[0] in ("sudo", "admin"):
            sudoers.update(m for m in f[3].split(",") if m)
    users = []
    for line in passwd.splitlines():
        f = line.split(":")
        if len(f) < 7:
            continue
        try:
            uid = int(f[2])
        except ValueError:
            continue
        if 1000 <= uid < 60000 and not f[6].endswith(("nologin", "false")):
            users.append({"name": f[0], "uid": uid, "gecos": f[4].split(",")[0], "home": f[5], "shell": f[6], "admin": f[0] in sudoers})
    return users
