#!/usr/bin/env python3
"""Construit la mise à jour OTA Novara à partir de l'arbre `overlay/` : archive, manifeste (la signature est faite par la CI).

Usage : make_update.py <build> <commit> <date> <sortie> [--base <min_base_build>] [--enc-key-file <fichier>] [--marker <texte>]
Avec --enc-key-file, l'archive est chiffrée en AES-256-GCM (la signature porte sur le manifeste qui contient la somme de l'archive chiffrée).
Écrit <sortie>/novara-update-b<build>.tar.gz et .manifest.json, et le build-info.json embarqué."""
import gzip
import io
import json
import os
import subprocess
import sys
import tarfile

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(REPO, "overlay/usr/lib/python3/dist-packages"))
from novara import ota_core  # noqa: E402


def main() -> int:
    build, commit, date, out = int(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
    base = int(sys.argv[sys.argv.index("--base") + 1]) if "--base" in sys.argv else 0
    enc_file = sys.argv[sys.argv.index("--enc-key-file") + 1] if "--enc-key-file" in sys.argv else None
    marker = sys.argv[sys.argv.index("--marker") + 1] if "--marker" in sys.argv else None
    os.makedirs(out, exist_ok=True)
    files: dict[str, bytes] = {}
    modes: dict[str, int] = {}
    root = os.path.join(REPO, "overlay")
    for d, _dn, fs in os.walk(root):
        if "__pycache__" in d:
            continue
        for f in fs:
            full = os.path.join(d, f)
            rel = os.path.relpath(full, root)
            if os.path.islink(full) or not ota_core.safe_path(rel):
                continue
            files[rel] = open(full, "rb").read()
            modes[rel] = os.stat(full).st_mode & 0o777
    # catalogue de traduction compilé (non versionné dans overlay/)
    mo = os.path.join(out, "novara.mo")
    subprocess.run([sys.executable, os.path.join(REPO, "tools/po2mo.py"), os.path.join(REPO, "po/fr.po"), mo], check=True)
    files["usr/share/novara/locale/fr/LC_MESSAGES/novara.mo"] = open(mo, "rb").read()
    modes["usr/share/novara/locale/fr/LC_MESSAGES/novara.mo"] = 0o644
    os.remove(mo)
    info = {"os": "Novara OS Belgrade", "version": "1.0", "channel": "beta", "build": build, "commit": commit, "date": date}
    files["usr/share/novara/build-info.json"] = (json.dumps(info, indent=2) + "\n").encode()
    modes["usr/share/novara/build-info.json"] = 0o644
    if marker is not None:                                    # fichier témoin, utilisé uniquement par les tests
        files["usr/share/novara/ota-test-marker.txt"] = marker.encode()
        modes["usr/share/novara/ota-test-marker.txt"] = 0o644
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz, tarfile.open(fileobj=gz, mode="w") as t:
        for name in sorted(files):
            ti = tarfile.TarInfo(name)
            ti.size, ti.mode, ti.mtime, ti.uid, ti.gid, ti.uname, ti.gname = len(files[name]), modes[name], 0, 0, 0, "root", "root"
            t.addfile(ti, io.BytesIO(files[name]))
    payload = buf.getvalue()
    if enc_file:
        payload = ota_core.encrypt_payload(payload, bytes.fromhex(open(enc_file).read().strip()))
    man = {"build": build, "commit": commit, "date": date, "min_base_build": base, "archive_sha256": ota_core.sha256(payload),
           "files": {n: ota_core.sha256(d) for n, d in sorted(files.items())}, "removed": [], "encrypted": bool(enc_file)}
    open(os.path.join(out, f"novara-update-b{build}.tar.gz"), "wb").write(payload)
    open(os.path.join(out, f"novara-update-b{build}.manifest.json"), "w", encoding="utf-8").write(json.dumps(man, indent=1, sort_keys=True))
    print(f"mise à jour b{build} : {len(files)} fichiers, {len(payload)} octets")
    return 0


if __name__ == "__main__":
    sys.exit(main())
