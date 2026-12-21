"""État de sécurité du système : pare-feu UFW, AppArmor, mises à jour automatiques, ports en écoute, polkit."""

from __future__ import annotations

import os
from typing import Any

from .runner import run


def parse_ufw_status(text: str) -> dict[str, Any]:
    """Analyse la sortie de `ufw status` (français ou anglais)."""
    low = text.lower()
    active = ("status: active" in low) or ("état : actif" in low) or ("etat : actif" in low) or ("statut : actif" in low)
    rules = []
    in_rules = False
    for line in text.splitlines():
        if line.startswith("--"):
            in_rules = True
            continue
        if in_rules and line.strip():
            rules.append(" ".join(line.split()))
    return {"active": active, "rules": rules}


def parse_ss(text: str) -> list[dict[str, str]]:
    """Analyse `ss -H -tuln` : protocole, adresse locale, port."""
    out = []
    for line in text.splitlines():
        f = line.split()
        if len(f) >= 5 and f[0] in ("tcp", "udp"):
            addr, _, port = f[4].rpartition(":")
            out.append({"proto": f[0], "address": addr or "*", "port": port})
    return out


def read_file(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def apparmor_state() -> dict[str, Any]:
    enabled = read_file("/sys/module/apparmor/parameters/enabled").strip() == "Y"
    profiles = [l for l in read_file("/sys/kernel/security/apparmor/profiles").splitlines() if l.strip()]
    return {"enabled": enabled, "profiles": len(profiles) if profiles else None}


def auto_updates_enabled(text: str) -> bool:
    import re
    return bool(re.search(r'Unattended-Upgrade\s+"1"', text))


def collect() -> dict[str, Any]:
    ufw_conf = read_file("/etc/ufw/ufw.conf")
    ufw_enabled_conf = "ENABLED=yes" in ufw_conf
    ufw = run(["ufw", "status"], timeout=10)
    ufw_info = parse_ufw_status(ufw.stdout) if ufw.ok else {"active": ufw_enabled_conf, "rules": [], "note": "root requis pour les règles"}
    ports = parse_ss(run(["ss", "-H", "-tuln"], timeout=10).stdout)
    return {
        "ufw": ufw_info,
        "ufw_enabled_in_config": ufw_enabled_conf,
        "apparmor": apparmor_state(),
        "auto_updates": auto_updates_enabled(read_file("/etc/apt/apt.conf.d/20auto-upgrades")),
        "polkit": os.path.exists("/usr/bin/pkexec"),
        "listening": ports,
        "root_locked": _root_locked(),
    }


def _root_locked() -> bool | None:
    for line in read_file("/etc/shadow").splitlines():
        if line.startswith("root:"):
            return line.split(":")[1] in ("*", "!", "!*", "")
    return None  # /etc/shadow illisible sans privilèges
