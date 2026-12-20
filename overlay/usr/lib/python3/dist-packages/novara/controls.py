"""Novara Control Center : chaque action appelle un vrai outil système (nmcli, wpctl, rfkill, kcmshell5...).

Aucun contrôle factice : si l'outil est absent ou échoue, l'erreur est renvoyée à l'interface.
Les identifiants de modules KDE (kcm_*) sont à valider en machine virtuelle (voir docs/FEATURE_STATUS.md).
"""

from __future__ import annotations

import os
from typing import Callable

from .runner import Result, run

DOCK_POSITIONS = ("bottom", "left", "right")
DOCK_HIDING = ("none", "autohide")

# nom d'action -> commande
ACTIONS: dict[str, list[str]] = {
    "wifi_on": ["nmcli", "radio", "wifi", "on"],
    "wifi_off": ["nmcli", "radio", "wifi", "off"],
    "bluetooth_on": ["rfkill", "unblock", "bluetooth"],
    "bluetooth_off": ["rfkill", "block", "bluetooth"],
    "volume_up": ["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", "5%+"],
    "volume_down": ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "5%-"],
    "volume_mute": ["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"],
    "brightness_up": ["brightnessctl", "set", "+10%"],
    "brightness_down": ["brightnessctl", "set", "10%-"],
    "open_network": ["kcmshell5", "kcm_networkmanagement"],
    "open_bluetooth": ["kcmshell5", "kcm_bluetooth"],
    "open_audio": ["kcmshell5", "kcm_pulseaudio"],
    "open_display": ["kcmshell5", "kcm_kscreen"],
    "open_theme": ["kcmshell5", "kcm_lookandfeel"],
    "open_notifications": ["kcmshell5", "kcm_notifications"],
    "open_power": ["kcmshell5", "kcm_powerdevilprofilesconfig"],
    "theme_novara": ["plasma-apply-colorscheme", "Novara"],
    "logout": ["qdbus", "org.kde.ksmserver", "/KSMServer", "logout", "0", "0", "0"],
    "reboot": ["systemctl", "reboot"],
    "poweroff": ["systemctl", "poweroff"],
}

# Actions qui ouvrent une fenêtre et ne se terminent pas immédiatement.
GUI_ACTIONS = {a for a in ACTIONS if a.startswith("open_")}


def resolve(cmd: list[str], which: Callable[[str], str | None] | None = None) -> list[str]:
    """Remplace `qdbus` par `qdbus-qt5` si seul ce dernier est installé (cas de Kubuntu)."""
    import shutil
    which = which or shutil.which
    if cmd and cmd[0] == "qdbus" and not which("qdbus") and which("qdbus-qt5"):
        return ["qdbus-qt5"] + cmd[1:]
    return cmd


def run_action(name: str) -> Result:
    if name not in ACTIONS:
        return Result(False, 2, "", f"action inconnue : {name}")
    # Les modules KCM restent ouverts : on laisse un délai long, sans bloquer l'interface appelante.
    return run(resolve(ACTIONS[name]), timeout=3600 if name in GUI_ACTIONS else 15)


def dock_conf_path() -> str:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "novara", "dock.conf")


def write_dock_conf(location: str, hiding: str, path: str | None = None) -> Result:
    """Enregistre la position/masquage du dock. Appliqué à la prochaine réinitialisation de la disposition."""
    if location not in DOCK_POSITIONS or hiding not in DOCK_HIDING:
        return Result(False, 2, "", "valeur de dock invalide")
    path = path or dock_conf_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(f"location={location}\nhiding={hiding}\n")
        # Permet de réappliquer la disposition à la prochaine session.
        flag = os.path.join(os.path.dirname(path), "first-login-done")
        if os.path.exists(flag):
            os.remove(flag)
    except OSError as exc:
        return Result(False, 1, "", str(exc))
    return Result(True, 0, "Réglage enregistré : il sera appliqué à la prochaine ouverture de session.", "")


def read_dock_conf(path: str | None = None) -> dict[str, str]:
    path = path or dock_conf_path()
    conf = {"location": "bottom", "hiding": "none"}
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                k, _, v = line.strip().partition("=")
                if k == "location" and v in DOCK_POSITIONS:
                    conf[k] = v
                elif k == "hiding" and v in DOCK_HIDING:
                    conf[k] = v
    except OSError:
        pass
    return conf


# Utilisé par l'interface pour griser les boutons dont l'outil n'est pas installé.
def available(name: str, which: Callable[[str], str | None] | None = None) -> bool:
    import shutil
    which = which or shutil.which
    return name in ACTIONS and which(resolve(ACTIONS[name], which)[0]) is not None
