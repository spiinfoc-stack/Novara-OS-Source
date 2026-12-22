"""Photo de profil et nom d'affichage : validation et conversion côté utilisateur ; l'écriture passe par l'assistant polkit."""

from __future__ import annotations

import re

from . import admin_core
from .runner import Result

AVATAR_SIZE = 256
MAX_SOURCE_BYTES = 25_000_000
NAME_FORBIDDEN = re.compile(r"[:,\x00-\x1f\x7f]")


def valid_display_name(name: str) -> bool:
    name = (name or "").strip()
    return 1 <= len(name) <= 64 and not NAME_FORBIDDEN.search(name)


def avatar_png(path: str) -> bytes:
    """Charge n'importe quelle image lisible, la recadre au carré et la réduit à 256×256 PNG (nécessite Qt)."""
    import os
    from PyQt5.QtCore import QBuffer, QByteArray, QIODevice, Qt
    from PyQt5.QtGui import QImage
    if os.path.getsize(path) > MAX_SOURCE_BYTES:
        raise ValueError("image trop volumineuse")
    img = QImage(path)
    if img.isNull():
        raise ValueError("fichier image illisible")
    side = min(img.width(), img.height())
    img = img.copy((img.width() - side) // 2, (img.height() - side) // 2, side, side)
    img = img.scaled(AVATAR_SIZE, AVATAR_SIZE, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(ba)


def set_photo(user: str, png: bytes) -> Result:
    import subprocess
    try:
        p = subprocess.run(["pkexec", admin_core.HELPER, "user-photo", user], input=png, capture_output=True, timeout=60, check=False)
        return Result(p.returncode == 0, p.returncode, p.stdout.decode(errors="replace"), p.stderr.decode(errors="replace"))
    except (OSError, subprocess.TimeoutExpired) as exc:
        return Result(False, 1, "", str(exc))


def set_display_name(user: str, name: str) -> Result:
    if not valid_display_name(name):
        return Result(False, 2, "", "nom d'affichage invalide")
    return admin_core.helper("user-realname", user, stdin=name.strip() + "\n")
