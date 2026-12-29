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


PANEL_BASE = "/usr/share/plasma/desktoptheme/novara"


def write_panel_theme(color_hex: str, name: str, root: str | None = None, base: str = PANEL_BASE) -> str:
    """Thème Plasma utilisateur « capsules » avec la couleur de fond explicite (déterministe, sans dépendre de la substitution
    de feuille de style de Plasma). Retourne le dossier créé."""
    root = root or os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "plasma", "desktoptheme")
    d = os.path.join(root, name)
    os.makedirs(os.path.join(d, "widgets"), exist_ok=True)
    svg = open(os.path.join(base, "widgets", "panel-background.svg"), encoding="utf-8").read()
    svg = svg.replace('class="ColorScheme-Background" fill="currentColor"', f'fill="{color_hex}"')
    with open(os.path.join(d, "widgets", "panel-background.svg"), "w", encoding="utf-8") as fh:
        fh.write(svg)
    with open(os.path.join(d, "metadata.desktop"), "w", encoding="utf-8") as fh:
        fh.write(f"[Desktop Entry]\nName={name}\nComment=Capsules teintées par le fond d'écran\nX-KDE-PluginInfo-Author=Novara Développement Team\n"
                 f"X-KDE-PluginInfo-Name={name}\nX-KDE-PluginInfo-Version=1.0\nX-KDE-PluginInfo-License=GPL\n\n[Settings]\nFallbackTheme=breeze-dark\n")
    return d


def _reload_shell() -> None:
    """Plasma ne recharge pas à chaud le SVG d'un thème ni les panneaux flottants : on arrête plasmashell PROPREMENT (la configuration est
    alors écrite sur disque), on attend sa fin, puis on le relance. `--replace` relisait la configuration avant son enregistrement."""
    import subprocess
    if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        return
    script = ("[ \"$QT_QPA_PLATFORM\" = offscreen ] && unset QT_QPA_PLATFORM; kquitapp5 plasmashell >/dev/null 2>&1; for i in $(seq 1 40); do pgrep -u \"$(id -u)\" -x plasmashell >/dev/null || break; sleep 0.5; done; "
              "pkill -u \"$(id -u)\" -x plasmashell 2>/dev/null; sleep 1; "
              "mkdir -p ~/.config/novara; (flock 9; pgrep -u \"$(id -u)\" -x plasmashell >/dev/null || { plasmashell 9>&- & sleep 2; }) 9>~/.config/novara/shell.lock")
    try:
        subprocess.Popen(["bash", "-c", script], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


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
    res = [run(["plasma-apply-colorscheme", themes.scheme_name(key)]), Result(True, 0, p, "")]
    # barre : thème Plasma teinté ; on alterne deux noms pour forcer le rechargement
    curt = run(["kreadconfig5", "--file", "plasmarc", "--group", "Theme", "--key", "name"]).stdout.strip()
    tname = "novara-tint-b" if curt == "novara-tint-a" else "novara-tint-a"
    try:
        write_panel_theme(pal["bg"], tname)
        res.append(run(["plasma-apply-desktoptheme", tname]))
        _reload_shell()
    except OSError as exc:
        res.append(Result(False, 1, "", str(exc)))
    return res
