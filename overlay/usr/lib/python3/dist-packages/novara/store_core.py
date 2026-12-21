"""Novara Store : recherche et gestion de paquets apt et Flatpak, avec source clairement indiquée."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .runner import Result, run

APT_NAME = re.compile(r"^[a-z0-9][a-z0-9+.\-]{0,99}$")
FLATPAK_ID = re.compile(r"^[A-Za-z0-9_\-]+(\.[A-Za-z0-9_\-]+){2,}$")
FLATHUB = "flathub"


@dataclass
class Package:
    name: str
    description: str
    source: str  # "apt (archive Ubuntu)" ou "Flatpak (flathub)"
    kind: str    # "apt" ou "flatpak"


def valid_apt_name(name: str) -> bool:
    return bool(APT_NAME.match(name))


def valid_flatpak_id(app_id: str) -> bool:
    return bool(FLATPAK_ID.match(app_id))


def parse_apt_search(text: str) -> list[Package]:
    pkgs = []
    for line in text.splitlines():
        name, sep, desc = line.partition(" - ")
        name = name.strip()
        if sep and valid_apt_name(name):
            pkgs.append(Package(name, desc.strip(), "apt (archive Ubuntu)", "apt"))
    return pkgs


def parse_flatpak_search(text: str) -> list[Package]:
    """Format : flatpak search --columns=application,name,description <terme> (séparé par tabulations)."""
    pkgs = []
    for line in text.splitlines():
        cols = line.split("\t")
        if len(cols) >= 2 and valid_flatpak_id(cols[0].strip()):
            desc = cols[2].strip() if len(cols) > 2 else ""
            pkgs.append(Package(cols[0].strip(), f"{cols[1].strip()} — {desc}".strip(" —"),
                                f"Flatpak ({FLATHUB})", "flatpak"))
    return pkgs


def search(term: str, limit: int = 50) -> tuple[list[Package], list[str]]:
    """Retourne (résultats, avertissements). Un terme vide ou dangereux est rejeté."""
    term = term.strip()
    if len(term) < 2 or term.startswith("-"):
        return [], ["terme de recherche invalide (2 caractères minimum, sans tiret initial)"]
    warnings: list[str] = []
    results: list[Package] = []
    apt = run(["apt-cache", "search", "--names-only", term], timeout=30)
    if apt.ok:
        results += parse_apt_search(apt.stdout)
    else:
        warnings.append(f"apt : {apt.error}")
    fp = run(["flatpak", "search", "--columns=application,name,description", term], timeout=30)
    if fp.ok:
        results += parse_flatpak_search(fp.stdout)
    else:
        warnings.append(f"flatpak : {fp.error}")
    return results[:limit], warnings


def install(pkg: Package) -> Result:
    if pkg.kind == "apt":
        if not valid_apt_name(pkg.name):
            return Result(False, 2, "", "nom de paquet invalide")
        from .admin_core import helper
        return helper("apt-install", pkg.name, timeout=3600)
    if not valid_flatpak_id(pkg.name):
        return Result(False, 2, "", "identifiant Flatpak invalide")
    return run(["flatpak", "install", "-y", "--noninteractive", FLATHUB, pkg.name], timeout=3600)


def remove(pkg: Package) -> Result:
    """Désinstalle sans purge ni autoremove (aucune suppression automatique en cascade)."""
    if pkg.kind == "apt":
        if not valid_apt_name(pkg.name):
            return Result(False, 2, "", "nom de paquet invalide")
        from .admin_core import helper
        return helper("apt-remove", pkg.name, timeout=3600)
    if not valid_flatpak_id(pkg.name):
        return Result(False, 2, "", "identifiant Flatpak invalide")
    return run(["flatpak", "uninstall", "-y", "--noninteractive", pkg.name], timeout=3600)
