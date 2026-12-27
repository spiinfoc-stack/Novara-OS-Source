"""Barre des tâches Novara (style Windows 11, identité Novara) : génération du script de disposition Plasma."""

from __future__ import annotations

import json
import os
import re

from . import settings
from .runner import Result, run

LAYOUT_TEMPLATE = "/usr/share/novara/layout/novara-layout.js"
LAUNCHER_APPLET = "org.novara.launcher"


def desktop_exists(name: str, apps_dir: str | None = "/usr/share/applications") -> bool:
    """Une application épinglée absente (ex. Firefox non installé) donnerait une icône vide : on l'ignore."""
    return apps_dir is None or os.path.exists(os.path.join(apps_dir, name))


def render(template: str, tb: dict, location: str | None = None, apps_dir: str | None = None) -> str:
    """Remplace les marqueurs @…@ du modèle par les réglages validés."""
    tb = settings.validate({"taskbar": tb})["taskbar"]
    launchers = [f"applications:{d}" for d in tb["pinned"] if desktop_exists(d, apps_dir)]
    rep = {
        "@LOCATION@": location if location in ("bottom", "top") else tb["position"],
        "@HEIGHT@": str(tb["height"]),
        "@HIDING@": "autohide" if tb["hiding"] == "autohide" else "none",
        "@ALIGN@": tb["align"],
        "@LAYOUT@": tb["layout"],
        "@SLOTS@": str(tb["slots"]),
        "@SEARCH@": "true" if tb["search_label"] else "false",
        "@DATE@": "true" if tb["show_date"] else "false",
        "@OPACITY@": tb["opacity"],
        "@LAUNCHERS@": json.dumps(launchers),
    }
    for k, v in rep.items():
        template = template.replace(k, v)
    return template


def panel_ids(appletsrc_text: str) -> list[int]:
    """Identifiants des conteneurs « panneau » d'un fichier plasma-org.kde.plasma.desktop-appletsrc."""
    ids, cur = [], None
    for line in appletsrc_text.splitlines():
        m = re.match(r"^\[Containments\]\[(\d+)\]$", line.strip())
        if m:
            cur = int(m.group(1))
        elif line.startswith("["):
            cur = None
        elif cur is not None and line.strip() == "plugin=org.kde.panel" and cur not in ids:
            ids.append(cur)
    return ids


def floating_commands(ids: list[int]) -> list[list[str]]:
    """Commandes kwriteconfig5 activant le mode flottant natif de Plasma 5.27 (plasmashellrc, [PlasmaViews][Panel <id>] floating=1)."""
    return [["kwriteconfig5", "--file", "plasmashellrc", "--group", "PlasmaViews", "--group", f"Panel {i}", "--key", "floating", "1"] for i in ids]


def enable_floating(expected: int = 4, appletsrc: str | None = None, wait_s: float = 25.0) -> list[int]:
    """Attend que plasmashell ait écrit les panneaux, puis les passe en flottant et relance le shell pour qu'il les relise."""
    import time
    from . import tint
    appletsrc = appletsrc or os.path.expanduser("~/.config/plasma-org.kde.plasma.desktop-appletsrc")
    ids: list[int] = []
    end = time.time() + wait_s
    while time.time() < end:
        try:
            ids = panel_ids(open(appletsrc, encoding="utf-8").read())
        except OSError:
            ids = []
        if len(ids) >= expected:
            break
        time.sleep(1)
    ids = sorted(ids)[-expected:]
    for cmd in floating_commands(ids):
        run(cmd)
    if ids:
        tint._reload_shell()
    return ids


def apply(tb: dict | None = None, template_path: str = LAYOUT_TEMPLATE) -> Result:
    """Applique la disposition à plasmashell en cours d'exécution (qdbus evaluateScript)."""
    from .controls import resolve
    tb = tb or settings.load()["taskbar"]
    try:
        script = render(open(template_path, encoding="utf-8").read(), tb, apps_dir="/usr/share/applications")
    except OSError as exc:
        return Result(False, 1, "", str(exc))
    res = run(resolve(["qdbus", "org.kde.plasmashell", "/PlasmaShell", "evaluateScript", script]))
    if res.ok and tb.get("layout") != "bar" and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        enable_floating(expected=1 if tb.get("layout") == "single" else 4)
    return res


def installed_apps(app_dir: str = "/usr/share/applications") -> list[str]:
    """Identifiants .desktop proposés à l'épinglage (entrées visibles uniquement)."""
    out = []
    try:
        for name in sorted(os.listdir(app_dir)):
            if not name.endswith(".desktop"):
                continue
            try:
                txt = open(os.path.join(app_dir, name), encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            if "NoDisplay=true" in txt or "Hidden=true" in txt or "Type=Application" not in txt:
                continue
            out.append(name)
    except OSError:
        pass
    return out
