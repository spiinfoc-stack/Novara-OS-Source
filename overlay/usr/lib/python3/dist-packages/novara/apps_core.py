"""Menu Démarrer Novara : liste des applications installées (fichiers .desktop), filtrage de marque et recherche.

Logique pure et testable : aucune interface ici."""

from __future__ import annotations

import configparser
import glob
import os
import re

APP_DIRS = ("/usr/share/applications", "/var/lib/snapd/desktop/applications", os.path.expanduser("~/.local/share/applications"))

# Entrées techniques ou d'une autre marque que l'on ne montre pas dans le menu Novara (les remplaçants Novara existent).
HIDDEN_IDS = {
    "org.kde.discover.desktop", "org.kde.discover.urlhandler.desktop", "org.kde.discover.notifier.desktop", "org.kde.discover.snap.desktop",
    "systemsettings.desktop", "kdesystemsettings.desktop", "org.kde.kinfocenter.desktop", "org.kde.plasma.emojier.desktop",
    "org.kde.kdeconnect.app.desktop", "org.kde.kdeconnect.sms.desktop", "org.kde.kdeconnect.daemon.desktop",
    "org.kde.kdeconnect.nonplasma.desktop", "org.kde.kdeconnect-settings.desktop", "kubuntu-calamares.desktop",
    "calamares.desktop", "ubuntu-advantage-desktop-daemon.desktop", "org.kde.plasma.themeexplorer.desktop",
    "org.kde.plasmashell.desktop", "org.fcitx.fcitx5-migrator.desktop", "org.kde.drkonqi.coredump.gui.desktop", "org.kde.drkonqi.desktop",
    "org.kde.khelpcenter.desktop", "org.kde.plasma-welcome.desktop", "org.kde.plasma.welcome.desktop", "org.kde.kuserfeedback-console.desktop", "org.kde.klipper.desktop", "kcm_kwin_effects.desktop",
}
BRAND_RE = re.compile(r"\b(kde|kubuntu|plasma)\b", re.I)


def parse_desktop(path: str, lang: str = "fr") -> dict | None:
    """Retourne {id, name, comment, icon, exec, categories, path} ou None si l'entrée ne doit pas apparaître."""
    cp = configparser.RawConfigParser(strict=False, interpolation=None)
    cp.optionxform = str  # type: ignore[assignment,method-assign]
    try:
        cp.read(path, encoding="utf-8")
        e = cp["Desktop Entry"]
    except (configparser.Error, KeyError, OSError, UnicodeDecodeError):
        return None
    if e.get("Type", "Application") != "Application" or e.get("NoDisplay", "false").lower() == "true" or e.get("Hidden", "false").lower() == "true":
        return None
    only = e.get("OnlyShowIn")
    if only and "KDE" not in only.split(";") and "Novara" not in only.split(";"):
        return None
    if "KDE" in e.get("NotShowIn", "").split(";"):
        return None
    name = e.get(f"Name[{lang}]") or e.get("Name", "")
    if not name or not e.get("Exec"):
        return None
    ident = os.path.basename(path)
    if ident in HIDDEN_IDS:
        return None
    return {"id": ident, "name": name, "comment": e.get(f"Comment[{lang}]") or e.get("Comment", ""), "icon": e.get("Icon", "application-x-executable"),
            "exec": e["Exec"], "categories": [c for c in e.get("Categories", "").split(";") if c], "path": path, "terminal": e.get("Terminal", "false").lower() == "true"}


def brand_clean(name: str) -> str:
    """Retire les préfixes de marque visibles (« KDE Partition Manager » -> « Partition Manager »)."""
    out = re.sub(r"^\s*(kde|kubuntu)\s+", "", name, flags=re.I)
    out = re.sub(r"\s+(de|of|for|pour)\s+(kde|kubuntu)\b", "", out, flags=re.I)
    return out.strip() or name


def load_apps(dirs=APP_DIRS, lang: str = "fr") -> list[dict]:
    seen: dict[str, dict] = {}
    for d in dirs:
        for p in sorted(glob.glob(os.path.join(d, "**", "*.desktop"), recursive=True)):
            a = parse_desktop(p, lang)
            if a and a["id"] not in seen:
                a["name"] = brand_clean(a["name"])
                seen[a["id"]] = a
    return sorted(seen.values(), key=lambda a: a["name"].casefold())


def exec_argv(exec_line: str) -> list[str]:
    """Exec= sans les codes de champ (%U, %f…). Découpage shell sûr."""
    import shlex
    cleaned = re.sub(r"%[a-zA-Z%]", "", exec_line.replace("%%", "%"))
    try:
        return shlex.split(cleaned)
    except ValueError:
        return cleaned.split()


def search(apps: list[dict], query: str, limit: int = 40) -> list[dict]:
    """Recherche insensible à la casse et aux accents : début de mot > contient > commentaire."""
    import unicodedata

    def norm(s: str) -> str:
        return "".join(c for c in unicodedata.normalize("NFD", s.casefold()) if unicodedata.category(c) != "Mn")

    q = norm(query.strip())
    if not q:
        return apps[:limit]
    scored = []
    for a in apps:
        n = norm(a["name"])
        if n.startswith(q):
            s = 0
        elif any(w.startswith(q) for w in re.split(r"[\s\-_.]+", n)):
            s = 1
        elif q in n:
            s = 2
        elif q in norm(a["comment"]):
            s = 3
        else:
            continue
        scored.append((s, n, a))
    scored.sort(key=lambda t: (t[0], t[1]))
    return [a for _s, _n, a in scored[:limit]]


def find_files(query: str, root: str | None = None, limit: int = 8, max_depth: int = 4) -> list[str]:
    """Recherche de fichiers par nom dans le dossier personnel (profondeur limitée, dossiers cachés ignorés)."""
    root = root or os.path.expanduser("~")
    q = query.strip().casefold()
    if len(q) < 3:
        return []
    out: list[str] = []
    base_depth = root.rstrip(os.sep).count(os.sep)
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if not x.startswith(".") and x not in ("node_modules", "__pycache__")]
        if d.count(os.sep) - base_depth >= max_depth:
            dirs[:] = []
        for f in files:
            if not f.startswith(".") and q in f.casefold():
                out.append(os.path.join(d, f))
                if len(out) >= limit:
                    return out
    return out


# Pages de réglages que la recherche du menu propose (libellé, mot-clé de page pour `novara-settings --page`)
SETTINGS_ENTRIES = (
    ("Wi-Fi et réseau", "network", "wifi réseau internet"), ("Bluetooth", "bluetooth", "bluetooth"),
    ("Apparence", "appearance", "thème couleurs fond écran transparence"), ("Barre des tâches", "taskbar", "taskbar barre"),
    ("Performances", "performance", "profil performance économie"), ("Affichage", "display", "écran résolution luminosité"),
    ("Son", "sound", "audio volume"), ("Alimentation", "power", "batterie énergie veille"), ("Notifications", "notifications", "notifications ne pas déranger"),
    ("Comptes", "accounts", "utilisateur photo mot de passe"), ("Langue et heure", "language", "langue clavier heure"),
    ("Accessibilité", "accessibility", "clavier visuel texte contraste"), ("Mises à jour", "update", "mise à jour update"),
    ("Sécurité", "security", "pare-feu sécurité"), ("À propos", "about", "informations système ordinateur"),
)


def search_settings(query: str) -> list[tuple[str, str]]:
    q = query.strip().casefold()
    if not q:
        return []
    return [(label, page) for label, page, kw in SETTINGS_ENTRIES if q in label.casefold() or q in kw]
