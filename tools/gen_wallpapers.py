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
<g fill="none" stroke-linecap="round">
<path d="M-100 820 C 300 560, 620 1020, 1020 700 S 1620 300, 2040 520" stroke="#ffffff" stroke-opacity="0.07" stroke-width="150"/>
<path d="M-100 940 C 340 700, 700 1100, 1100 820 S 1700 440, 2040 660" stroke="#ff7a3c" stroke-opacity="0.10" stroke-width="90"/>
<path d="M-100 330 C 260 120, 640 520, 980 300 S 1500 -40, 2040 140" stroke="#e0245e" stroke-opacity="0.12" stroke-width="130"/>
<path d="M-100 700 C 360 480, 760 880, 1180 600 S 1700 280, 2040 400" stroke="#ffffff" stroke-opacity="0.05" stroke-width="40"/>
</g>

  <g font-family="DejaVu Sans, sans-serif" fill="#ffffff" text-anchor="end">
    <text x="1780" y="960" font-size="26" font-weight="600" fill-opacity="0.78">Novara OS Belgrade Beta</text>
    <text x="1780" y="992" font-size="19" fill-opacity="0.6">Version de test · Test version</text>
  </g>
</svg>
'''


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for name, t in themes.THEMES.items():
        open(os.path.join(out, f"{name}.svg"), "w", encoding="utf-8").write(svg(t, name == "glass"))
    print(len(themes.THEMES), "fonds générés")
