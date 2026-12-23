#!/usr/bin/env python3
"""Écrit build-info.json : numéro de build = nombre de commits qui ont modifié le système (build/, overlay/, installer/, po/),
donc identique pour une même version du système (compatible avec le cache d'ISO). Usage : gen_build_info.py <sortie.json>"""
import json
import subprocess
import sys


def git(*a):
    try:
        return subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout.strip()
    except Exception:  # noqa: BLE001
        return ""


paths = ["build", "overlay", "installer", "po"]
n = git("rev-list", "--count", "HEAD", "--", *paths)
info = {"os": "Novara OS Belgrade", "version": "1.0", "channel": "beta", "build": int(n) if n.isdigit() else 0,
        "commit": git("log", "-1", "--format=%H", "--", *paths), "date": git("log", "-1", "--format=%cI", "--", *paths)}
open(sys.argv[1], "w", encoding="utf-8").write(json.dumps(info, indent=2) + "\n")
print(info)
