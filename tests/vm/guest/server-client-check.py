"""Vérifie, avec le code CLIENT de Novara, une publication faite par l'édition Server (dossier simulant GitHub).
Usage : server-client-check.py <dossier-publication> <build> <clé-publique-server> <clé-publique-produit>"""
import io
import json
import os
import shutil
import sys
import tarfile
import tempfile

from novara import ota_core

d, build, serverpub, productpub = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]


def bundle(tamper=False):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as t:
        for n, f in (("manifest.json", f"novara-update-b{build}.manifest.json"), ("manifest.json.sig", f"novara-update-b{build}.manifest.json.sig"),
                     ("payload.tar.gz", f"novara-update-b{build}.tar.gz")):
            data = open(os.path.join(d, f), "rb").read()
            if tamper and n == "payload.tar.gz":
                data = data[:-1] + bytes([data[-1] ^ 1])
            ti = tarfile.TarInfo(n)
            ti.size = len(data)
            t.addfile(ti, io.BytesIO(data))
    return out.getvalue()


def attempt(raw, pub, channel, edition_name="desktop"):
    root, state = tempfile.mkdtemp(), tempfile.mkdtemp()
    try:
        return ota_core.apply_bundle(raw, root, pub, state, build - 1, "/nonexistent", channel=channel, edition_name=edition_name), root, state
    except ValueError as exc:
        shutil.rmtree(root, True), shutil.rmtree(state, True)
        return str(exc), None, None


ok, root, state = attempt(bundle(), serverpub, "stable")
assert isinstance(ok, dict) and ok["build"] == build and ok["channel"] == "stable", ok
assert open(os.path.join(root, "usr/share/novara/server-e2e-marker.txt")).read() == "server-e2e-ok"
ota_core.rollback(root, state)
assert not os.path.exists(os.path.join(root, "usr/share/novara/server-e2e-marker.txt"))
print("CLIENT : appliqué puis annulé")
for label, args in (("falsifié", (bundle(True), serverpub, "stable")), ("clé produit", (bundle(), productpub, "stable")),
                    ("canal security", (bundle(), serverpub, "security"))):
    res, _r, _s = attempt(*args)
    assert isinstance(res, str), f"{label} aurait dû être refusé"
    print(f"CLIENT : {label} refusé : {res}")
print("OK")
