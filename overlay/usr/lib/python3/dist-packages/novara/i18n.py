"""Internationalisation gettext (français / anglais). Les chaînes sources sont en anglais ; le français est dans po/fr.po.

La langue suit la session (LANGUAGE / LANG) sauf si l'utilisateur en a choisi une dans les réglages Novara.
"""

from __future__ import annotations

import gettext
import os

DOMAIN = "novara"
LOCALEDIRS = ["/usr/share/locale", "/usr/share/novara/locale"]
SUPPORTED = ("fr", "en")

_translation: gettext.NullTranslations = gettext.NullTranslations()
_lang = "en"


def detect(env: dict[str, str] | None = None) -> str:
    """Langue effective d'après l'environnement : 'fr' si la session est française, sinon 'en'."""
    env = os.environ if env is None else env
    for key in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        for part in env.get(key, "").split(":"):
            code = part.split(".")[0].split("_")[0].lower()
            if code in SUPPORTED:
                return code
            if code and code not in ("c", "posix"):
                return "en"
    return "en"


def set_language(choice: str = "auto", localedirs: list[str] | None = None) -> str:
    """Active la langue ('auto', 'fr' ou 'en') et retourne la langue effective."""
    global _translation, _lang
    lang = detect() if choice == "auto" else (choice if choice in SUPPORTED else "en")
    _lang = lang
    _translation = gettext.NullTranslations()
    for d in (localedirs or LOCALEDIRS):
        try:
            _translation = gettext.translation(DOMAIN, localedir=d, languages=[lang])
            break
        except OSError:
            continue
    return lang


def current() -> str:
    return _lang


def _(message: str) -> str:
    return _translation.gettext(message)
