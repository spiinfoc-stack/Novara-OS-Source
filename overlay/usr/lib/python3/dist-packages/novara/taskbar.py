"""Barre des tâches Novara (style Windows 11, identité Novara) : génération du script de disposition Plasma."""

from __future__ import annotations

import json
import os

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


def apply(tb: dict | None = None, template_path: str = LAYOUT_TEMPLATE) -> Result:
    """Applique la disposition à plasmashell en cours d'exécution (qdbus evaluateScript)."""
    from .controls import resolve
    tb = tb or settings.load()["taskbar"]
    try:
        script = render(open(template_path, encoding="utf-8").read(), tb, apps_dir="/usr/share/applications")
    except OSError as exc:
        return Result(False, 1, "", str(exc))
    return run(resolve(["qdbus", "org.kde.plasmashell", "/PlasmaShell", "evaluateScript", script]))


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
