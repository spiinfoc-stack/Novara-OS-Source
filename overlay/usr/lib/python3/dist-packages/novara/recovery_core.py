"""Outils de récupération. Chaque action est explicite, confirmée par l'utilisateur et passe par polkit si elle exige root."""

from __future__ import annotations

import os
import tarfile
import time
from dataclasses import dataclass

from . import settings
from .admin_core import helper
from .runner import Result, run


@dataclass(frozen=True)
class Action:
    id: str
    title: str          # chaîne source anglaise (traduite à l'affichage)
    description: str
    needs_root: bool


ACTIONS = [
    Action("fix_packages", "Repair broken packages", "Runs dpkg --configure -a and apt-get -f install.", True),
    Action("restart_network", "Restart the network service", "Restarts NetworkManager.", True),
    Action("rebuild_grub", "Rebuild the boot menu", "Regenerates the GRUB configuration (update-grub).", True),
    Action("reset_layout", "Reset desktop layout", "Re-applies the Novara top bar and dock at next login.", False),
    Action("reset_settings", "Reset Novara settings", "Restores default theme, language and profile.", False),
    Action("backup_settings", "Back up my settings", "Creates a tar.gz of your Novara and desktop settings in your home folder.", False),
    Action("failed_units", "Show failed services", "Lists systemd units in a failed state.", False),
]


def backup_settings(dest_dir: str | None = None, home: str | None = None, now: float | None = None) -> Result:
    home = home or os.path.expanduser("~")
    dest_dir = dest_dir or home
    name = time.strftime("novara-settings-%Y%m%d-%H%M%S.tar.gz", time.localtime(now))
    out = os.path.join(dest_dir, name)
    paths = [".config/novara", ".config/kdeglobals", ".config/kwinrc", ".config/plasma-org.kde.plasma.desktop-appletsrc", ".local/share/color-schemes"]
    try:
        with tarfile.open(out, "w:gz") as tar:
            n = 0
            for rel in paths:
                full = os.path.join(home, rel)
                if os.path.exists(full):
                    tar.add(full, arcname=rel)
                    n += 1
        if n == 0:
            os.remove(out)
            return Result(False, 1, "", "no settings found to back up")
    except OSError as exc:
        return Result(False, 1, "", str(exc))
    return Result(True, 0, out, "")


def reset_layout(config: str | None = None) -> Result:
    flag = os.path.join(config or settings.config_dir(), "first-login-done")
    try:
        if os.path.exists(flag):
            os.remove(flag)
    except OSError as exc:
        return Result(False, 1, "", str(exc))
    return run(["novara-first-login"], timeout=60)


def reset_settings(p: str | None = None) -> Result:
    try:
        settings.save(dict(settings.DEFAULTS), p)
    except OSError as exc:
        return Result(False, 1, "", str(exc))
    return Result(True, 0, "ok", "")


def run_action(action_id: str) -> Result:
    if action_id == "fix_packages":
        return helper("apt-fix", timeout=1800)
    if action_id == "restart_network":
        return helper("network-restart")
    if action_id == "rebuild_grub":
        return helper("grub-update", timeout=300)
    if action_id == "reset_layout":
        return reset_layout()
    if action_id == "reset_settings":
        return reset_settings()
    if action_id == "backup_settings":
        return backup_settings()
    if action_id == "failed_units":
        r = run(["systemctl", "--failed", "--no-pager", "--plain"], timeout=15)
        return Result(r.ok, r.returncode, r.stdout, r.stderr)
    return Result(False, 2, "", "unknown action")
