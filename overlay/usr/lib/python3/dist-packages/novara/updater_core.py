"""Novara Updater : détection et application des mises à jour via apt (sans opération destructive)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .runner import Result, run

_UPGRADABLE = re.compile(
    r"^(?P<name>[^/\s]+)/(?P<suite>\S+)\s+(?P<new>\S+)\s+(?P<arch>\S+)\s+\[upgradable from: (?P<old>[^\]]+)\]"
)


@dataclass
class Update:
    name: str
    suite: str
    old_version: str
    new_version: str

    @property
    def is_security(self) -> bool:
        return "security" in self.suite


def parse_upgradable(text: str) -> list[Update]:
    out = []
    for line in text.splitlines():
        m = _UPGRADABLE.match(line.strip())
        if m:
            out.append(Update(m["name"], m["suite"], m["old"], m["new"]))
    return out


def check_updates() -> tuple[list[Update], str]:
    """Liste lecture seule des mises à jour connues. Retourne (mises à jour, message d'erreur)."""
    res = run(["apt", "list", "--upgradable"], timeout=60)
    if not res.ok:
        return [], res.error
    return parse_upgradable(res.stdout), ""


def refresh_indexes() -> Result:
    """Actualise les index apt (demande une authentification polkit)."""
    from .admin_core import helper
    return helper("apt-update", timeout=600)


def apply_updates() -> Result:
    """Installe les mises à jour. Volontairement `upgrade` (jamais dist-upgrade ni autoremove)."""
    from .admin_core import helper
    return helper("apt-upgrade", timeout=3600)
