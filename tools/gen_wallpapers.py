#!/usr/bin/env python3
"""Génère un fond d'écran SVG par thème Novara (dégradés doux, halos d'accent). Usage : gen_wallpapers.py <dossier>"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "overlay", "usr", "lib", "python3", "dist-packages"))
from novara import themes  # noqa: E402


def svg(t: dict, glass: bool) -> str:
    glow = 0.45 if glass else 0.30
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1080" width="1920" height="1080">
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{t['bg']}"/><stop offset="1" stop-color="{t['surface2']}"/></linearGradient>
<radialGradient id="g1" cx="0.18" cy="0.25" r="0.55"><stop offset="0" stop-color="{t['accent']}" stop-opacity="{glow}"/><stop offset="1" stop-color="{t['accent']}" stop-opacity="0"/></radialGradient>
<radialGradient id="g2" cx="0.85" cy="0.85" r="0.6"><stop offset="0" stop-color="{t['accent']}" stop-opacity="{glow * 0.6}"/><stop offset="1" stop-color="{t['accent']}" stop-opacity="0"/></radialGradient>
</defs>
<rect width="1920" height="1080" fill="url(#bg)"/><rect width="1920" height="1080" fill="url(#g1)"/><rect width="1920" height="1080" fill="url(#g2)"/>
{'<g fill="#ffffff" fill-opacity="0.05"><circle cx="1500" cy="300" r="260"/><circle cx="1750" cy="520" r="140"/><circle cx="420" cy="820" r="200"/></g>' if glass else ''}
</svg>
'''


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for name, t in themes.THEMES.items():
        open(os.path.join(out, f"{name}.svg"), "w", encoding="utf-8").write(svg(t, name == "glass"))
    print(len(themes.THEMES), "fonds générés")
