"""Teinte dynamique : couleurs dominantes du fond d'écran → schéma de couleurs KDE sombre teinté (barre, fenêtres, accent)."""

from __future__ import annotations

import colorsys
import os

from . import themes
from .runner import Result, run


def dominant_color(pixels: list[tuple[int, int, int]]) -> tuple[int, int, int]:
    """Couleur dominante pondérée par la saturation (ignore les gris, le noir et le blanc quasi purs)."""
    if not pixels:
        return (224, 36, 94)
    wsum = rs = gs = bs = 0.0
    for r, g, b in pixels:
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        w = s * s * (0.2 + v) * (1.0 if 0.12 < v < 0.97 else 0.1)
        wsum += w; rs += r * w; gs += g * w; bs += b * w
    if wsum < 1e-6:
        return (224, 36, 94)
    return (int(rs / wsum), int(gs / wsum), int(bs / wsum))


def palette_from(color: tuple[int, int, int]) -> dict[str, object]:
    """Palette sombre de la même teinte que `color` ; l'accent garde de la saturation et reste lisible (texte blanc)."""
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in color))
    def hexc(sat: float, val: float) -> str:
        r, g, b = colorsys.hsv_to_rgb(h, max(0.0, min(1.0, sat)), max(0.0, min(1.0, val)))
        return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))
    return dict(dark=True, bg=hexc(0.62, 0.10), surface=hexc(0.58, 0.15), surface2=hexc(0.55, 0.20),
                text="#f5eef2", muted=hexc(0.18, 0.72), accent=hexc(max(0.55, s), max(0.70, min(0.92, v + 0.2))),
                on_accent="#ffffff", border=hexc(0.5, 0.33))


def pixels_of(path: str, size: int = 48) -> list[tuple[int, int, int]]:
    """Échantillon de pixels d'une image (Qt si disponible, sinon PIL)."""
    try:
        from PyQt5.QtGui import QImage
        img = QImage(path)
        if img.isNull():
            return []
        img = img.scaled(size, size)
        return [(c.red(), c.green(), c.blue()) for y in range(size) for x in range(size) for c in [img.pixelColor(x, y)]]
    except ImportError:
        try:
            from PIL import Image
            im = Image.open(path).convert("RGB").resize((size, size))
            return list(im.getdata())
        except Exception:  # noqa: BLE001
            return []


def apply_from_wallpaper(path: str, base: str | None = None) -> list[Result]:
    """Génère le schéma « Novara-Adaptive » depuis le fond d'écran et l'applique."""
    if not os.path.exists(path):
        return [Result(False, 1, "", f"fond d'écran introuvable : {path}")]
    pal = palette_from(dominant_color(pixels_of(path)))
    # plasma-apply-colorscheme ne recharge rien si le schéma actif porte déjà ce nom : on alterne entre deux noms,
    # sinon un deuxième changement de fond d'écran ne reteinterait pas le bureau.
    cur = run(["kreadconfig5", "--file", "kdeglobals", "--group", "General", "--key", "ColorScheme"]).stdout.strip()
    key = "adaptive2" if cur == themes.scheme_name("adaptive") else "adaptive"
    themes.THEMES[key] = pal
    try:
        p = themes.write_scheme(key, base)
    except OSError as exc:
        return [Result(False, 1, "", str(exc))]
    return [run(["plasma-apply-colorscheme", themes.scheme_name(key)]), Result(True, 0, p, "")]
