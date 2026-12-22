"""Détection matérielle et recommandation automatique d'un profil de performance (logique pure, testée)."""

from __future__ import annotations

import os
import re


def mem_total_mb(meminfo: str | None = None) -> int:
    try:
        text = meminfo if meminfo is not None else open("/proc/meminfo", encoding="utf-8").read()
        m = re.search(r"MemTotal:\s+(\d+) kB", text)
        return int(m.group(1)) // 1024 if m else 0
    except OSError:
        return 0


def has_battery(base: str = "/sys/class/power_supply") -> bool:
    try:
        return any(n.startswith("BAT") for n in os.listdir(base))
    except OSError:
        return False


def software_rendering(lspci_text: str = "", render_nodes: bool | None = None) -> bool:
    """Vrai si aucun GPU matériel exploitable (VM sans GPU, llvmpipe) : les effets doivent alors être réduits."""
    t = lspci_text.lower()
    if any(k in t for k in ("virtio", "vmware svga", "qxl", "cirrus", "bochs", "basic render")):
        return True
    if render_nodes is None:
        try:
            render_nodes = any(n.startswith("renderD") for n in os.listdir("/dev/dri"))
        except OSError:
            render_nodes = False
    return not render_nodes


def recommend(mem_mb: int, cores: int, software_gpu: bool, battery: bool = False) -> dict[str, object]:
    """Profil conseillé et effets associés. Règles simples et explicables (aucune « IA »)."""
    reasons = []
    if software_gpu:
        reasons.append("pas d'accélération graphique matérielle")
    if mem_mb and mem_mb < 4096:
        reasons.append(f"mémoire faible ({mem_mb} Mio)")
    if cores and cores <= 2:
        reasons.append(f"{cores} cœur(s) de processeur")
    if reasons:
        profile, blur, animations = "performance", False, not software_gpu and mem_mb >= 3072
    elif battery:
        profile, blur, animations = "balanced", True, True
        reasons.append("ordinateur portable : profil équilibré")
    else:
        profile, blur, animations = "balanced", True, True
        reasons.append("matériel suffisant : tous les effets")
    return {"profile": profile, "blur": blur, "animations": animations, "reasons": reasons}


def detect() -> dict[str, object]:
    from .runner import run
    lspci = run(["lspci"]).stdout if os.path.exists("/usr/bin/lspci") else ""
    mem, cores, sw, bat = mem_total_mb(), os.cpu_count() or 1, software_rendering(lspci), has_battery()
    rec = recommend(mem, cores, sw, bat)
    rec.update(mem_mb=mem, cores=cores, software_gpu=sw, battery=bat)
    return rec
