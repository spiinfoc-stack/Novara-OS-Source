"""Gestionnaire de fichiers Novara : opérations de base sûres (aucune suppression définitive : corbeille uniquement)."""

from __future__ import annotations

import os
import shutil
import time
from typing import Any

from .runner import Result, run
from .sysinfo import human_size


def list_dir(path: str, show_hidden: bool = False) -> tuple[list[dict[str, Any]], str]:
    """(entrées triées dossiers d'abord, erreur)."""
    try:
        names = os.listdir(path)
    except OSError as exc:
        return [], str(exc)
    out = []
    for n in names:
        if n.startswith(".") and not show_hidden:
            continue
        full = os.path.join(path, n)
        try:
            st = os.lstat(full)
        except OSError:
            continue
        is_dir = os.path.isdir(full)
        out.append({"name": n, "path": full, "dir": is_dir, "size": 0 if is_dir else st.st_size,
                    "size_h": "" if is_dir else human_size(st.st_size), "mtime": time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime))})
    out.sort(key=lambda e: (not e["dir"], e["name"].lower()))
    return out, ""


def safe_name(name: str) -> bool:
    return bool(name) and name not in (".", "..") and "/" not in name and "\0" not in name


def make_dir(parent: str, name: str) -> Result:
    if not safe_name(name):
        return Result(False, 2, "", "invalid name")
    try:
        os.mkdir(os.path.join(parent, name))
    except OSError as exc:
        return Result(False, 1, "", str(exc))
    return Result(True, 0, "", "")


def rename(path: str, new_name: str) -> Result:
    if not safe_name(new_name):
        return Result(False, 2, "", "invalid name")
    dst = os.path.join(os.path.dirname(path), new_name)
    if os.path.exists(dst):
        return Result(False, 1, "", "destination exists")
    try:
        os.rename(path, dst)
    except OSError as exc:
        return Result(False, 1, "", str(exc))
    return Result(True, 0, "", "")


def copy(src: str, dst_dir: str) -> Result:
    dst = os.path.join(dst_dir, os.path.basename(src))
    if os.path.exists(dst):
        return Result(False, 1, "", "destination exists")
    try:
        shutil.copytree(src, dst, symlinks=True) if os.path.isdir(src) else shutil.copy2(src, dst)
    except (OSError, shutil.Error) as exc:
        return Result(False, 1, "", str(exc))
    return Result(True, 0, "", "")


def trash(path: str) -> Result:
    """Envoie à la corbeille (gio trash) ; jamais de suppression définitive."""
    return run(["gio", "trash", "--", path], timeout=30)


def open_path(path: str) -> Result:
    return run(["xdg-open", path], timeout=15)
