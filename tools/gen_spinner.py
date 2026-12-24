#!/usr/bin/env python3
"""Génère l'arc de chargement Novara (trait qui tourne, façon indicateur Windows 11 : un arc, pas des points).
Usage : gen_spinner.py <sortie.svg> [taille]"""
import math
import sys

out = sys.argv[1]
size = int(sys.argv[2]) if len(sys.argv) > 2 else 64
c, r, sw = size / 2, size / 2 - size * 0.08, size * 0.085


def pt(a):
    return c + r * math.cos(math.radians(a)), c + r * math.sin(math.radians(a))


segs = []
# 120° au total, la queue s'estompe (3 tronçons d'opacité croissante vers la tête)
for i, (a0, a1, op) in enumerate(((-90, -50, 0.30), (-50, -10, 0.62), (-10, 30, 1.0))):
    (x0, y0), (x1, y1) = pt(a0), pt(a1)
    segs.append(f'<path d="M{x0:.2f} {y0:.2f} A{r:.2f} {r:.2f} 0 0 1 {x1:.2f} {y1:.2f}" fill="none" stroke="#ffffff" '
                f'stroke-opacity="{op}" stroke-width="{sw:.2f}" stroke-linecap="round"/>')
open(out, "w", encoding="utf-8").write(
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" width="{size}" height="{size}">\n' + "\n".join(segs) + "\n</svg>\n")
