"""Novara System Information : lit l'état réel du système (aucune valeur inventée)."""

from __future__ import annotations

import platform
import shutil

from .runner import run


def parse_os_release(text: str) -> dict[str, str]:
    data: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        data[key] = value.strip().strip('"').strip("'")
    return data


def os_release(path: str = "/etc/os-release") -> dict[str, str]:
    try:
        with open(path, encoding="utf-8") as fh:
            return parse_os_release(fh.read())
    except OSError:
        return {}


def parse_cpu(text: str) -> tuple[str, int]:
    """Retourne (modèle, nombre de threads logiques) depuis le contenu de /proc/cpuinfo."""
    model, count = "inconnu", 0
    for line in text.splitlines():
        if line.startswith("processor"):
            count += 1
        elif line.startswith("model name") and model == "inconnu":
            model = line.partition(":")[2].strip()
    return model, count


def parse_meminfo(text: str) -> dict[str, int]:
    """Retourne les valeurs de /proc/meminfo en Kio."""
    out: dict[str, int] = {}
    for line in text.splitlines():
        key, _, rest = line.partition(":")
        parts = rest.split()
        if parts and parts[0].isdigit():
            out[key] = int(parts[0])
    return out


def parse_lspci_gpu(text: str) -> list[str]:
    gpus = []
    for line in text.splitlines():
        low = line.lower()
        if any(k in low for k in ("vga compatible", "3d controller", "display controller")):
            gpus.append(line.partition(": ")[2].strip() or line.strip())
    return gpus


def parse_nmcli_devices(text: str) -> list[dict[str, str]]:
    """Format attendu : nmcli -t -f DEVICE,TYPE,STATE,CONNECTION device"""
    devices = []
    for line in text.splitlines():
        parts = line.split(":")
        if len(parts) >= 4 and parts[0] != "lo":
            devices.append({"device": parts[0], "type": parts[1], "state": parts[2], "connection": parts[3]})
    return devices


def human_size(n: float) -> str:
    for unit in ("o", "Kio", "Mio", "Gio", "Tio"):
        if n < 1024 or unit == "Tio":
            return f"{n:.0f} {unit}" if unit == "o" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} Tio"


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def collect() -> dict:
    rel = os_release()
    cpu_model, threads = parse_cpu(_read("/proc/cpuinfo"))
    mem = parse_meminfo(_read("/proc/meminfo"))
    usage = shutil.disk_usage("/")
    lspci = run(["lspci"], timeout=5)
    nm = run(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device"], timeout=5)
    return {
        "os": rel.get("PRETTY_NAME", "inconnu"),
        "kernel": platform.release(),
        "arch": platform.machine(),
        "cpu": cpu_model,
        "threads": threads,
        "ram_total": mem.get("MemTotal", 0) * 1024,
        "ram_available": mem.get("MemAvailable", 0) * 1024,
        "disk_total": usage.total,
        "disk_used": usage.used,
        "graphics": parse_lspci_gpu(lspci.stdout) if lspci.ok else [],
        "network": parse_nmcli_devices(nm.stdout) if nm.ok else [],
        "network_error": "" if nm.ok else nm.error,
    }


def format_report(info: dict) -> str:
    gpus = ", ".join(info["graphics"]) or "non détecté"
    if info["network"]:
        net = "\n".join(
            f"  - {d['device']} ({d['type']}) : {d['state']}" + (f" → {d['connection']}" if d["connection"] else "")
            for d in info["network"]
        )
    else:
        net = f"  indisponible ({info['network_error']})" if info["network_error"] else "  aucune interface"
    return (
        f"Système : {info['os']}\n"
        f"Noyau : {info['kernel']} ({info['arch']})\n"
        f"Processeur : {info['cpu']} ({info['threads']} threads)\n"
        f"Mémoire : {human_size(info['ram_total'] - info['ram_available'])} utilisés sur {human_size(info['ram_total'])}\n"
        f"Stockage : {human_size(info['disk_used'])} utilisés sur {human_size(info['disk_total'])}\n"
        f"Graphique : {gpus}\n"
        f"Réseau :\n{net}\n"
    )
