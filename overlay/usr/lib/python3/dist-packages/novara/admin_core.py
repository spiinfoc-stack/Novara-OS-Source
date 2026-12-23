"""Opérations d'administration : toujours via /usr/libexec/novara-admin-helper lancé par pkexec (authentification polkit).

Aucun mot de passe n'est stocké ni affiché ; les mots de passe de nouveaux comptes transitent par l'entrée standard du helper.
"""

from __future__ import annotations

import re
import subprocess

from .runner import Result, run

HELPER = "/usr/libexec/novara-admin-helper"
UNIT_RE = re.compile(r"^[A-Za-z0-9@_.:-]{1,100}\.(service|timer|socket)$")
PORT_RE = re.compile(r"^[0-9]{1,5}(/(tcp|udp))?$")
PROTECTED_UNITS = {"dbus.service", "systemd-logind.service", "systemd-journald.service", "polkit.service", "sddm.service", "systemd-udevd.service"}


def valid_unit(name: str) -> bool:
    return bool(UNIT_RE.match(name)) and name not in PROTECTED_UNITS


def valid_port_rule(rule: str) -> bool:
    if not PORT_RE.match(rule):
        return False
    return 1 <= int(rule.split("/")[0]) <= 65535


def helper(*args: str, stdin: str | None = None, timeout: int = 900) -> Result:
    """Exécute le helper via pkexec. `stdin` (ex. mot de passe) n'est jamais journalisé."""
    cmd = ["pkexec", HELPER, *args]
    try:
        p = subprocess.run(cmd, input=stdin, capture_output=True, text=isinstance(stdin, str) or stdin is None, timeout=timeout, check=False)
        if isinstance(p.stdout, bytes):
            p.stdout, p.stderr = p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")
        return Result(p.returncode == 0, p.returncode, p.stdout, p.stderr)
    except FileNotFoundError:
        return Result(False, 127, "", "pkexec introuvable")
    except subprocess.TimeoutExpired:
        return Result(False, 124, "", "délai dépassé")


def helper_raw(path: str, *args: str, stdin: str | None = None, timeout: int = 60) -> Result:
    """Comme helper() mais pour un autre exécutable privilégié déclaré dans polkit (ex. novara-debug-verify)."""
    try:
        p = subprocess.run(["pkexec", path, *args], input=stdin, capture_output=True, text=True, timeout=timeout, check=False)
        return Result(p.returncode == 0, p.returncode, p.stdout, p.stderr)
    except FileNotFoundError:
        return Result(False, 127, "", "pkexec introuvable")
    except subprocess.TimeoutExpired:
        return Result(False, 124, "", "délai dépassé")


def list_services(state: str = "running") -> list[dict[str, str]]:
    r = run(["systemctl", "list-units", "--type=service", f"--state={state}", "--no-legend", "--plain", "--no-pager"], timeout=15)
    out = []
    for line in r.stdout.splitlines():
        f = line.split(None, 4)
        if len(f) >= 4:
            out.append({"unit": f[0], "load": f[1], "active": f[2], "sub": f[3], "description": f[4] if len(f) > 4 else ""})
    return out


def failed_units() -> list[str]:
    r = run(["systemctl", "--failed", "--no-legend", "--plain", "--no-pager"], timeout=15)
    return [l.split()[0] for l in r.stdout.splitlines() if l.strip()]


def journal(lines: int = 200, priority: str = "warning") -> str:
    lines = max(10, min(2000, lines))
    prio = priority if priority in ("emerg", "alert", "crit", "err", "warning", "notice", "info", "debug") else "warning"
    r = run(["journalctl", "-b", "-p", prio, "-n", str(lines), "--no-pager"], timeout=20)
    return r.stdout if r.ok else r.error


def hardware_report() -> dict[str, str]:
    out = {}
    for key, cmd in (("cpu", ["lscpu"]), ("pci", ["lspci"]), ("usb", ["lsusb"]), ("block", ["lsblk", "-o", "NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS"])):
        r = run(cmd, timeout=15)
        out[key] = r.stdout if r.ok else r.error
    return out


def network_report() -> dict[str, str]:
    out = {}
    for key, cmd in (("addr", ["ip", "-br", "addr"]), ("route", ["ip", "route"]), ("dns", ["resolvectl", "status", "--no-pager"]), ("ports", ["ss", "-tuln"])):
        r = run(cmd, timeout=15)
        out[key] = r.stdout if r.ok else r.error
    return out
