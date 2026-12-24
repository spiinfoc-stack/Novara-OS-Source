#!/usr/bin/env bash
# Fabrique, avec des clés JETABLES (jamais celles du produit), les lots de test de Novara Update pour la VM :
#   bundle-good.tar (signé + chiffré), bundle-tampered.tar (une octet de l'archive modifié), test-pub.pem, test-enc.key
# Usage : make_ota_fixture.sh <dossier de sortie>
set -euo pipefail
OUT="$1"; mkdir -p "$OUT"; REPO="$(cd "$(dirname "$0")/../.." && pwd)"; T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
openssl genpkey -algorithm ed25519 -out "$T/k.pem" 2>/dev/null
openssl pkey -in "$T/k.pem" -pubout -out "$OUT/test-pub.pem"
openssl rand -hex 32 > "$OUT/test-enc.key"
python3 "$REPO/tools/make_update.py" 999999 e2e-test 2026-12-24 "$T/o" --enc-key-file "$OUT/test-enc.key" --marker "ota-e2e-ok"
M="$T/o/novara-update-b999999.manifest.json"
openssl pkeyutl -sign -inkey "$T/k.pem" -rawin -in "$M" -out "$T/o/sig"
python3 - "$T/o" "$OUT" <<'PY'
import io, sys, tarfile
o, out = sys.argv[1:3]
man, sig, pay = (open(f"{o}/{n}", "rb").read() for n in ("novara-update-b999999.manifest.json", "sig", "novara-update-b999999.tar.gz"))
def bundle(payload, path):
    with tarfile.open(path, "w") as t:
        for n, d in (("manifest.json", man), ("manifest.json.sig", sig), ("payload.tar.gz", payload)):
            ti = tarfile.TarInfo(n); ti.size = len(d); t.addfile(ti, io.BytesIO(d))
bundle(pay, f"{out}/bundle-good.tar")
bad = bytearray(pay); bad[len(bad) // 2] ^= 0xFF
bundle(bytes(bad), f"{out}/bundle-tampered.tar")
PY
ls -l "$OUT"
