#!/usr/bin/env python3
"""Extrait les chaînes traduisibles (_("...") et libellés de tables) des sources Python de Novara."""
import ast
import glob
import sys

ROOT = "overlay/usr/lib/python3/dist-packages/novara"
SERVER_ROOT = "server/usr/lib/python3/dist-packages/novara"


def extract() -> set[str]:
    found: set[str] = set()
    for f in glob.glob(f"{ROOT}/*.py") + glob.glob(f"{SERVER_ROOT}/*.py"):
        tree = ast.parse(open(f, encoding="utf-8").read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_" and node.args:
                a = node.args[0]
                if isinstance(a, ast.Constant) and isinstance(a.value, str):
                    found.add(a.value)
        # constantes traduites dynamiquement via _(variable) : listes de libellés
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in ("THEME_LABELS", "LEVEL_LABELS") for t in node.targets):
                for v in node.value.values:
                    if isinstance(v, ast.Constant):
                        found.add(v.value)
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in ("GROUPS",) for t in node.targets):
                for sub in ast.walk(node.value):
                    if isinstance(sub, ast.Constant) and isinstance(sub.value, str) and sub.value not in ("wifi_on",) and not sub.value.startswith(("wifi_", "open_", "volume_", "bluetooth_", "brightness_", "theme_", "logout", "reboot", "poweroff")):
                        found.add(sub.value)
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "Action":
                for a in node.args[1:3]:
                    if isinstance(a, ast.Constant) and isinstance(a.value, str):
                        found.add(a.value)
    # chaînes de la fenêtre Dock (dictionnaire inline)
    found.update({"Bottom", "Left", "Right"})
    return found


if __name__ == "__main__":
    for s in sorted(extract()):
        print(s)
