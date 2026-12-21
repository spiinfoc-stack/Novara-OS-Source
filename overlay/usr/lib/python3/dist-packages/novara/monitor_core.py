"""Moniteur système : CPU, mémoire, processus (lecture de /proc), sans dépendance externe."""

from __future__ import annotations

import os
from typing import Any

PAGE = os.sysconf("SC_PAGE_SIZE") if hasattr(os, "sysconf") else 4096
HZ = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100


def parse_cpu_times(text: str) -> tuple[int, int]:
    """(total, inactif) d'après la ligne 'cpu' de /proc/stat."""
    for line in text.splitlines():
        if line.startswith("cpu "):
            v = [int(x) for x in line.split()[1:]]
            idle = v[3] + (v[4] if len(v) > 4 else 0)
            return sum(v[:8]), idle
    return 0, 0


def cpu_percent(prev: tuple[int, int], cur: tuple[int, int]) -> float:
    dt, di = cur[0] - prev[0], cur[1] - prev[1]
    return 0.0 if dt <= 0 else max(0.0, min(100.0, 100.0 * (dt - di) / dt))


def parse_meminfo(text: str) -> dict[str, int]:
    d = {}
    for line in text.splitlines():
        k, _, v = line.partition(":")
        if v.strip().endswith("kB"):
            d[k] = int(v.split()[0]) * 1024
    total, avail = d.get("MemTotal", 0), d.get("MemAvailable", d.get("MemFree", 0))
    return {"total": total, "available": avail, "used": total - avail,
            "swap_total": d.get("SwapTotal", 0), "swap_used": d.get("SwapTotal", 0) - d.get("SwapFree", 0)}


def parse_proc_stat(text: str) -> tuple[str, int] | None:
    """(nom, ticks utime+stime) d'une ligne /proc/<pid>/stat ; le nom peut contenir des espaces/parenthèses."""
    try:
        l, r = text.index("("), text.rindex(")")
        name = text[l + 1:r]
        f = text[r + 2:].split()
        return name, int(f[11]) + int(f[12])
    except (ValueError, IndexError):
        return None


def read(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def processes(proc: str = "/proc") -> dict[int, dict[str, Any]]:
    out: dict[int, dict[str, Any]] = {}
    try:
        names = os.listdir(proc)
    except OSError:
        return out
    for n in names:
        if not n.isdigit():
            continue
        st = parse_proc_stat(read(f"{proc}/{n}/stat"))
        if not st:
            continue
        statm = read(f"{proc}/{n}/statm").split()
        rss = int(statm[1]) * PAGE if len(statm) > 1 else 0
        out[int(n)] = {"pid": int(n), "name": st[0], "ticks": st[1], "rss": rss}
    return out


def process_cpu(prev: dict[int, dict[str, Any]], cur: dict[int, dict[str, Any]], interval: float, ncpu: int = 1) -> list[dict[str, Any]]:
    rows = []
    for pid, c in cur.items():
        p = prev.get(pid)
        pct = 0.0 if not p or interval <= 0 else 100.0 * (c["ticks"] - p["ticks"]) / HZ / interval
        rows.append({**c, "cpu": max(0.0, pct)})
    return rows


def top_by_memory(rows: list[dict[str, Any]], n: int = 10) -> list[dict[str, Any]]:
    return sorted(rows, key=lambda r: r["rss"], reverse=True)[:n]


def uptime_seconds() -> float:
    try:
        return float(read("/proc/uptime").split()[0])
    except (ValueError, IndexError):
        return 0.0
