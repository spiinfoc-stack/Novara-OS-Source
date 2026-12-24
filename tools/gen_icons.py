#!/usr/bin/env python3
"""Génère les icônes SVG des applications Novara (carré arrondi dégradé + pictogramme blanc). Sortie : dossier donné."""
import os
import sys

# pictogrammes dessinés dans un carré 64x64, en blanc
GLYPHS = {
    "settings": '<g stroke="#fff" stroke-width="4" stroke-linecap="round"><path d="M14 22h36M14 32h36M14 42h36"/></g><g fill="#fff"><circle cx="24" cy="22" r="5"/><circle cx="40" cy="32" r="5"/><circle cx="28" cy="42" r="5"/></g>',
    "security": '<path d="M32 10l18 6v14c0 11-8 19-18 24-10-5-18-13-18-24V16z" fill="#fff"/><path d="M24 32l6 6 11-12" stroke="#7a1650" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>',
    "recovery": '<circle cx="32" cy="32" r="17" fill="none" stroke="#fff" stroke-width="8"/><circle cx="32" cy="32" r="6" fill="#fff"/>',
    "monitor": '<g fill="#fff"><rect x="12" y="34" width="9" height="16" rx="2"/><rect x="27" y="20" width="9" height="30" rx="2"/><rect x="42" y="28" width="9" height="22" rx="2"/></g>',
    "users": '<circle cx="32" cy="24" r="9" fill="#fff"/><path d="M14 50c2-10 9-15 18-15s16 5 18 15z" fill="#fff"/>',
    "files": '<path d="M10 20c0-3 2-5 5-5h12l5 6h17c3 0 5 2 5 5v20c0 3-2 5-5 5H15c-3 0-5-2-5-5z" fill="#fff"/>',
    "notifications": '<path d="M32 12c-8 0-13 6-13 14v8l-5 6h36l-5-6v-8c0-8-5-14-13-14z" fill="#fff"/><circle cx="32" cy="50" r="4" fill="#fff"/>',
    "debug": '<g fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="32" cy="36" rx="10" ry="13"/><path d="M26 22c0-8 12-8 12 0M22 30H12M42 30h10M22 42H13M42 42h9M24 52l-5 6M40 52l5 6"/></g>',
    "devtools": '<g fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"><path d="M24 20L12 32l12 12M40 20l12 12-12 12"/><path d="M35 16L29 48"/></g>',
    "control-center": '<g fill="#fff"><rect x="10" y="16" width="44" height="14" rx="7"/><rect x="10" y="36" width="44" height="14" rx="7" opacity="0.55"/></g><circle cx="45" cy="23" r="5" fill="#7a1650"/><circle cx="19" cy="43" r="5" fill="#7a1650"/>',
    "updater": '<circle cx="32" cy="32" r="20" fill="none" stroke="#fff" stroke-width="5"/><path d="M32 20v18M24 31l8 9 8-9" stroke="#fff" stroke-width="5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>',
    "store": '<path d="M14 24h36l-3 26H17z" fill="#fff"/><path d="M24 24c0-6 3-10 8-10s8 4 8 10" fill="none" stroke="#fff" stroke-width="4"/>',
    "sysinfo": '<circle cx="32" cy="32" r="21" fill="none" stroke="#fff" stroke-width="5"/><rect x="29" y="28" width="6" height="16" rx="2" fill="#fff"/><circle cx="32" cy="21" r="3.5" fill="#fff"/>',
    "terminal": '<rect x="10" y="14" width="44" height="36" rx="6" fill="none" stroke="#fff" stroke-width="4"/><path d="M18 26l8 6-8 6M30 40h14" stroke="#fff" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>',
    "welcome": '<circle cx="32" cy="32" r="17" fill="none" stroke="#fff" stroke-width="6" stroke-dasharray="84 23" stroke-linecap="round" transform="rotate(-50 32 32)"/><circle cx="47" cy="15" r="5" fill="#fff"/>',
}
HUES = {  # dégradé (haut, bas) par application : tous dans la famille bordeaux/violet
    "settings": ("#e0245e", "#8e2de2"), "security": ("#d81b60", "#6a1b9a"), "recovery": ("#f4511e", "#c2185b"), "monitor": ("#2f80ed", "#8e2de2"),
    "users": ("#e0245e", "#a01a63"), "files": ("#f59e0b", "#e0245e"), "notifications": ("#f57c00", "#d81b60"), "devtools": ("#7b2ff7", "#2f80ed"), "debug": ("#d81b60", "#7b2ff7"),
    "control-center": ("#e0245e", "#7a1650"), "updater": ("#27ae60", "#2f80ed"), "store": ("#e0245e", "#f57c00"), "sysinfo": ("#2f80ed", "#6a1b9a"),
    "terminal": ("#2a1420", "#0a0709"), "welcome": ("#e0245e", "#8e2de2"),
}


def svg(name: str) -> str:
    a, b = HUES[name]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">'
            f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient></defs>'
            f'<rect width="64" height="64" rx="15" fill="url(#g)"/>{GLYPHS[name]}</svg>\n')


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for n in GLYPHS:
        open(os.path.join(out, f"novara-{n}.svg"), "w", encoding="utf-8").write(svg(n))
    print(len(GLYPHS), "icônes générées")
