"""Moteur de thèmes Novara : 9 thèmes, génération de feuille de style Qt et de schéma de couleurs KDE, profils de performance."""

from __future__ import annotations

import os
from typing import Any

from .runner import Result, run

# Palette de chaque thème : fond, surface, surface 2, texte, texte atténué, accent, texte sur accent, bordure.
THEMES: dict[str, dict[str, Any]] = {
    "burgundy": dict(dark=True, bg="#1e0914", surface="#2a0e1c", surface2="#341022", text="#f5eef2", muted="#b89aa9", accent="#e0245e", on_accent="#ffffff", border="#5a1a3a"),
    "red":      dict(dark=True, bg="#1a0a0b", surface="#26100f", surface2="#331614", text="#f7eeee", muted="#b99a98", accent="#e53935", on_accent="#ffffff", border="#5c2220"),
    "orange":   dict(dark=True, bg="#1c1008", surface="#28170b", surface2="#331e0f", text="#f8f1ea", muted="#bda58f", accent="#f57c00", on_accent="#1c1008", border="#5e3813"),
    "purple":   dict(dark=True, bg="#160b24", surface="#20112f", surface2="#2a173c", text="#f3eef8", muted="#ab9bc0", accent="#8e44ec", on_accent="#ffffff", border="#4b2a72"),
    "blue":     dict(dark=True, bg="#08142a", surface="#0d1d38", surface2="#13274a", text="#edf2fa", muted="#92a6c4", accent="#2f80ed", on_accent="#ffffff", border="#24427a"),
    "green":    dict(dark=True, bg="#08190f", surface="#0d2316", surface2="#122f1e", text="#eef7f1", muted="#93b5a0", accent="#27ae60", on_accent="#08190f", border="#1f5a38"),
    "light":    dict(dark=False, bg="#f6f2f4", surface="#ffffff", surface2="#ece6ea", text="#24121b", muted="#6e5963", accent="#d81b60", on_accent="#ffffff", border="#d6c8cf"),
    "dark":     dict(dark=True, bg="#121214", surface="#1b1b1f", surface2="#25252b", text="#ececf1", muted="#9a9aa6", accent="#e0245e", on_accent="#ffffff", border="#3a3a44"),
    "glass":    dict(dark=True, bg="#1b1020", surface="#2a1a30", surface2="#36223e", text="#faf6fb", muted="#c2aecb", accent="#ff4d8d", on_accent="#ffffff", border="#6a4a7a"),
}

SCHEME_PREFIX = "Novara-"


def scheme_name(theme: str) -> str:
    return SCHEME_PREFIX + theme.capitalize()


def _rgb(hexcolor: str) -> str:
    h = hexcolor.lstrip("#")
    return f"{int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)}"


def kde_colors(theme: str) -> str:
    """Contenu d'un fichier .colors (schéma de couleurs KDE) pour le thème."""
    t = THEMES[theme]
    def sect(name: str, bg: str, alt: str, fg: str) -> str:
        return (f"[Colors:{name}]\nBackgroundNormal={_rgb(bg)}\nBackgroundAlternate={_rgb(alt)}\nForegroundNormal={_rgb(fg)}\n"
                f"ForegroundInactive={_rgb(t['muted'])}\nForegroundActive={_rgb(t['accent'])}\nForegroundLink={_rgb(t['accent'])}\n"
                f"ForegroundVisited={_rgb(t['muted'])}\nForegroundNegative=218,68,83\nForegroundNeutral=246,116,0\nForegroundPositive=39,174,96\n"
                f"DecorationFocus={_rgb(t['accent'])}\nDecorationHover={_rgb(t['accent'])}\n"
                f"BackgroundActive={_rgb(t['accent'])}\nBackgroundInactive={_rgb(t['surface2'])}\nBackgroundLink={_rgb(t['accent'])}\n"
                f"BackgroundNegative=218,68,83\nBackgroundNeutral=246,116,0\nBackgroundPositive=39,174,96\nBackgroundVisited={_rgb(t['surface2'])}\n\n")
    out = sect("Window", t["bg"], t["surface"], t["text"])
    out += sect("View", t["surface"], t["surface2"], t["text"])
    out += sect("Button", t["surface2"], t["surface"], t["text"])
    out += sect("Tooltip", t["surface"], t["surface2"], t["text"])
    out += sect("Complementary", t["surface"], t["surface2"], t["text"])
    out += sect("Header", t["surface"], t["surface2"], t["text"])
    sel = sect("Selection", t["accent"], t["accent"], t["on_accent"])
    out += sel
    out += (f"[General]\nColorScheme={scheme_name(theme)}\nName={scheme_name(theme)}\n\n"
            f"[WM]\nactiveBackground={_rgb(t['surface'])}\nactiveForeground={_rgb(t['text'])}\n"
            f"inactiveBackground={_rgb(t['bg'])}\ninactiveForeground={_rgb(t['muted'])}\n")
    return out


def stylesheet(theme: str, transparency: int = 100, animations: bool = True) -> str:
    """Feuille de style Qt des applications Novara. `transparency` est l'opacité en % (fenêtres mates, sans flou logiciel)."""
    t = THEMES[theme]
    alpha = max(30, min(100, transparency)) / 100.0
    def rgba(c: str, a: float = alpha) -> str:
        return f"rgba({_rgb(c)},{a:.2f})"
    return f"""
QWidget {{ background: transparent; color: {t['text']}; font-size: 14px; }}
QMainWindow, QDialog, QWidget#root {{ background: {rgba(t['bg'])}; }}
QPushButton {{ background: {rgba(t['surface2'])}; border: 1px solid {t['border']}; border-radius: 10px; padding: 8px 14px; }}
QPushButton:hover {{ background: {t['accent']}; color: {t['on_accent']}; }}
QPushButton:checked {{ background: {t['accent']}; color: {t['on_accent']}; }}
QPushButton:disabled {{ color: {t['muted']}; background: {rgba(t['surface'])}; }}
QLineEdit, QPlainTextEdit, QListWidget, QTreeView, QTableWidget, QComboBox, QSpinBox, QTextEdit {{
    background: {rgba(t['surface'])}; border: 1px solid {t['border']}; border-radius: 8px; padding: 6px; selection-background-color: {t['accent']}; selection-color: {t['on_accent']}; }}
QHeaderView::section {{ background: {rgba(t['surface2'])}; border: none; padding: 4px; }}
QTabWidget::pane {{ border: 1px solid {t['border']}; border-radius: 8px; }}
QTabBar::tab {{ background: {rgba(t['surface'])}; padding: 8px 14px; border-top-left-radius: 8px; border-top-right-radius: 8px; }}
QTabBar::tab:selected {{ background: {t['accent']}; color: {t['on_accent']}; }}
QSlider::groove:horizontal {{ height: 6px; background: {t['border']}; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: {t['accent']}; width: 16px; margin: -6px 0; border-radius: 8px; }}
QProgressBar {{ border: 1px solid {t['border']}; border-radius: 6px; text-align: center; background: {rgba(t['surface'])}; }}
QProgressBar::chunk {{ background: {t['accent']}; border-radius: 6px; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 5px; border: 1px solid {t['border']}; background: {rgba(t['surface'])}; }}
QCheckBox::indicator:checked {{ background: {t['accent']}; }}
QLabel#title {{ font-size: 22px; font-weight: 600; }}
QLabel#muted {{ color: {t['muted']}; }}
"""


def kde_commands(theme: str) -> list[list[str]]:
    return [["plasma-apply-colorscheme", scheme_name(theme)]]


def write_scheme(theme: str, base: str | None = None) -> str:
    base = base or os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "color-schemes")
    os.makedirs(base, exist_ok=True)
    p = os.path.join(base, scheme_name(theme) + ".colors")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(kde_colors(theme))
    return p


def wallpaper_path(theme: str) -> str:
    return f"/usr/share/novara/wallpapers/{theme}.png"


def apply_theme(theme: str) -> list[Result]:
    """Applique le thème au bureau KDE (schéma de couleurs + fond d'écran). Retourne les résultats de chaque étape."""
    if theme not in THEMES:
        return [Result(False, 2, "", f"thème inconnu : {theme}")]
    results = []
    try:
        write_scheme(theme)
    except OSError as exc:
        return [Result(False, 1, "", str(exc))]
    for cmd in kde_commands(theme):
        results.append(run(cmd))
    results.append(run(["kwriteconfig5", "--file", "plasmarc", "--group", "Theme", "--key", "name", "novara"]))  # barre non teintée
    if os.path.exists(wallpaper_path(theme)):
        results.append(run(["plasma-apply-wallpaperimage", wallpaper_path(theme)]))
    return results


def _kwrite(file: str, group: str, key: str, value: str, extra_group: str | None = None) -> list[str]:
    cmd = ["kwriteconfig5", "--file", file, "--group", group]
    if extra_group:
        cmd += ["--group", extra_group]
    return cmd + ["--key", key, value]


def profile_commands(profile: str, animations: bool = True, blur: bool = True) -> list[list[str]]:
    """Commandes kwriteconfig5 d'un profil. 'performance' : animations et flou coupés ; 'balanced' : selon les options."""
    perf = profile in ("performance", "economy")
    anim = animations and not perf
    use_blur = blur and not perf
    return [
        _kwrite("kdeglobals", "KDE", "AnimationDurationFactor", "0.6" if anim else "0"),
        _kwrite("kwinrc", "Plugins", "blurEnabled", "true" if use_blur else "false"),
        _kwrite("kwinrc", "Plugins", "slidingpopupsEnabled", "true" if anim else "false"),
        _kwrite("kwinrc", "Plugins", "kwin4_effect_fadeEnabled", "true" if anim else "false"),
        # animations « à la Windows » mais légères (GPU simple, durées courtes) : ouverture/fermeture, réduction, bureaux, connexion
        _kwrite("kwinrc", "Plugins", "fadingpopupsEnabled", "true" if anim else "false"),
        _kwrite("kwinrc", "Plugins", "kwin4_effect_scaleEnabled", "true" if anim else "false"),
        _kwrite("kwinrc", "Plugins", "kwin4_effect_squashEnabled", "true" if anim else "false"),
        _kwrite("kwinrc", "Plugins", "slideEnabled", "true" if anim else "false"),
        _kwrite("kwinrc", "Plugins", "loginEnabled", "true" if anim else "false"),
        _kwrite("kwinrc", "Plugins", "logoutEnabled", "true" if anim else "false"),
        _kwrite("kwinrc", "Plugins", "maximizeEnabled", "true" if anim else "false"),
        _kwrite("kwinrc", "Plugins", "kwin4_effect_translucencyEnabled", "true" if anim else "false"),
        _kwrite("kwinrc", "Compositing", "LatencyPolicy", "Low" if perf else "Medium"),
        ["powerprofilesctl", "set", {"performance": "performance", "economy": "power-saver"}.get(profile, "balanced")],
    ]


def apply_profile(profile: str, animations: bool = True, blur: bool = True) -> list[Result]:
    results = [run(c) for c in profile_commands(profile, animations, blur)]
    reconf = ["qdbus-qt5", "org.kde.KWin", "/KWin", "reconfigure"]
    from .controls import resolve
    results.append(run(resolve(["qdbus", *reconf[1:]])))
    return results
