"""Centre de contrôle (Paramètres rapides) : état réel et actions réelles (nmcli, rfkill, wpctl, brightness, kwriteconfig5).

Chaque lecture retourne None quand l'outil ou le matériel est absent : l'interface désactive alors le contrôle (rien de factice)."""

from __future__ import annotations

import glob
import os
import re

from . import controls, settings
from .runner import Result, run


def wifi_enabled() -> bool | None:
    r = run(["nmcli", "radio", "wifi"], timeout=4)
    if not r.ok:
        return None
    return r.stdout.strip().lower() == "enabled"


def set_wifi(on: bool) -> Result:
    return run(["nmcli", "radio", "wifi", "on" if on else "off"], timeout=10)


def wifi_ssid() -> str:
    r = run(["nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi"], timeout=5)
    for line in r.stdout.splitlines() if r.ok else []:
        if line.startswith("yes:"):
            return line[4:]
    return ""


def parse_rfkill_blocked(text: str) -> bool | None:
    """Sortie de `rfkill list bluetooth` : True si bloqué (soft ou hard)."""
    if "Bluetooth" not in text:
        return None
    return bool(re.search(r"(Soft|Hard) blocked: yes", text))


def bluetooth_enabled() -> bool | None:
    r = run(["rfkill", "list", "bluetooth"], timeout=4)
    if not r.ok:
        return None
    b = parse_rfkill_blocked(r.stdout)
    return None if b is None else not b


def set_bluetooth(on: bool) -> Result:
    return run(["rfkill", "unblock" if on else "block", "bluetooth"], timeout=6)


def parse_wpctl_volume(text: str) -> tuple[int, bool] | None:
    """« Volume: 0.45 [MUTED] » -> (45, True)."""
    m = re.search(r"Volume:\s*([0-9.]+)", text)
    if not m:
        return None
    return int(round(float(m.group(1)) * 100)), "[MUTED]" in text


def volume() -> tuple[int, bool] | None:
    r = run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], timeout=4)
    return parse_wpctl_volume(r.stdout) if r.ok else None


def set_volume(pct: int) -> Result:
    pct = max(0, min(100, int(pct)))
    return run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{pct}%"], timeout=4)


def toggle_mute() -> Result:
    return run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"], timeout=4)


def brightness() -> int | None:
    """Pourcentage de rétroéclairage via /sys/class/backlight (None s'il n'y en a pas : machine de bureau, VM)."""
    for d in sorted(glob.glob("/sys/class/backlight/*")):
        try:
            cur, mx = int(open(os.path.join(d, "brightness")).read()), int(open(os.path.join(d, "max_brightness")).read())
            if mx > 0:
                return int(round(cur * 100 / mx))
        except (OSError, ValueError):
            continue
    return None


def set_brightness(pct: int) -> Result:
    pct = max(5, min(100, int(pct)))
    return run(["brightnessctl", "set", f"{pct}%"], timeout=5)


def battery() -> tuple[int, str] | None:
    """(pourcentage, état) de la première batterie, None si aucune."""
    for d in sorted(glob.glob("/sys/class/power_supply/BAT*")):
        try:
            return int(open(os.path.join(d, "capacity")).read()), open(os.path.join(d, "status")).read().strip()
        except (OSError, ValueError):
            continue
    return None


def dnd_enabled() -> bool:
    return bool(settings.load().get("dnd"))


def set_dnd(on: bool) -> None:
    conf = settings.load()
    conf["dnd"] = bool(on)
    settings.save(conf)


def night_light_enabled() -> bool:
    r = run(["kreadconfig5", "--file", "kwinrc", "--group", "NightColor", "--key", "Active"], timeout=4)
    return r.ok and r.stdout.strip().lower() == "true"


def set_night_light(on: bool) -> Result:
    r = run(["kwriteconfig5", "--file", "kwinrc", "--group", "NightColor", "--key", "Active", "true" if on else "false"], timeout=4)
    if not r.ok:
        return r
    return run(controls.resolve(["qdbus", "org.kde.KWin", "/KWin", "reconfigure"]), timeout=5)


PROFILE_ORDER = ("economy", "balanced", "performance")


def next_profile(current: str) -> str:
    i = PROFILE_ORDER.index(current) if current in PROFILE_ORDER else 1
    return PROFILE_ORDER[(i + 1) % len(PROFILE_ORDER)]
