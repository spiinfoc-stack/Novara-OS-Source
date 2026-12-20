"""Exécution de commandes externes : jamais de shell, toujours un délai maximal."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass


@dataclass
class Result:
    ok: bool
    returncode: int
    stdout: str
    stderr: str

    @property
    def error(self) -> str:
        if self.ok:
            return ""
        return self.stderr.strip() or f"code de retour {self.returncode}"


def run(cmd: list[str], timeout: int = 20) -> Result:
    """Lance `cmd` (liste, sans shell). Ne lève jamais : les échecs sont dans Result."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        return Result(p.returncode == 0, p.returncode, p.stdout, p.stderr)
    except FileNotFoundError:
        return Result(False, 127, "", f"commande introuvable : {cmd[0]}")
    except subprocess.TimeoutExpired:
        return Result(False, 124, "", f"délai dépassé ({timeout} s) : {' '.join(cmd)}")
    except OSError as exc:
        return Result(False, 126, "", str(exc))
