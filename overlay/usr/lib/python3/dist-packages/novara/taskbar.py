"""Barre des tâches Novara (style Windows 11, identité Novara) : génération du script de disposition Plasma."""

from __future__ import annotations

import json
import os

from . import settings
from .runner import Result, run

LAYOUT_TEMPLATE = "/usr/share/novara/layout/novara-layout.js"
SEARCH_APPLET = "org.novara.searchbar"


def render(template: str, tb: dict, location: str = "bottom") -> str:
    """Remplace les marqueurs @…@ du modèle par les réglages validés."""
    tb = settings.validate({"taskbar": tb})["taskbar"]
    launchers = [f"applications:{d}" for d in tb["pinned"]]
    rep = {
        "@LOCATION@": location if location in ("bottom", "top") else "bottom",
        "@HEIGHT@": str(tb["height"]),
        "@HIDING@": "autohide" if tb["hiding"] == "autohide" else "none",
        "@ALIGN@": tb["align"],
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
        script = render(open(template_path, encoding="utf-8").read(), tb)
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
