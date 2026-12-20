#!/usr/bin/env bash
# Test de démarrage de l'ISO dans QEMU (UEFI), 100 % isolé : aucun disque réel n'est touché.
# Usage : tests/vm/boot-test.sh dist/Novara-OS-1.0-amd64.iso [--gui]
# Sans --gui : démarre sans écran, prend des captures d'écran (monitor QEMU) à 60 s, 150 s et 240 s,
# puis vérifie qu'elles ne sont pas vides/noires. Les captures sont gardées dans logs/boot-*.png.
set -euo pipefail
ISO="${1:?usage: boot-test.sh <iso> [--gui]}"
MODE="${2:-}"
[[ -f "$ISO" ]] || { echo "ISO introuvable : $ISO"; exit 2; }
command -v qemu-system-x86_64 >/dev/null || { echo "qemu-system-x86_64 manquant"; exit 2; }

OVMF=""
for c in /usr/share/OVMF/OVMF_CODE_4M.fd /usr/share/OVMF/OVMF_CODE.fd /usr/share/ovmf/OVMF.fd; do
  [[ -f "$c" ]] && { OVMF="$c"; break; }
done
[[ -n "$OVMF" ]] || { echo "firmware UEFI (paquet ovmf) introuvable"; exit 2; }

HERE="$(cd "$(dirname "$0")" && pwd)"
LOGS="${HERE}/../../logs"; mkdir -p "$LOGS"
STAMP="$(date +%Y%m%d-%H%M%S)"
ACCEL=()
if [[ -w /dev/kvm ]]; then ACCEL=(-enable-kvm -cpu host); else echo "KVM indisponible : test lent (émulation)"; fi

COMMON=(-m 4096 -smp 2 "${ACCEL[@]}" -machine q35 -drive "if=pflash,format=raw,readonly=on,file=${OVMF}"
        -cdrom "$ISO" -boot d -netdev user,id=n0 -device virtio-net-pci,netdev=n0 -device virtio-vga)

if [[ "$MODE" == "--gui" ]]; then
  exec qemu-system-x86_64 "${COMMON[@]}"
fi

SOCK="$(mktemp -u /tmp/novara-qmon.XXXXXX)"
qemu-system-x86_64 "${COMMON[@]}" -display none -monitor "unix:${SOCK},server,nowait" -no-reboot \
  -serial "file:${LOGS}/boot-serial-${STAMP}.log" &
QPID=$!
trap 'kill "$QPID" 2>/dev/null || true; rm -f "$SOCK"' EXIT

python3 -I - "$SOCK" "$LOGS" "$STAMP" "$QPID" <<'PY'
import os, socket, sys, time
sock_path, logs, stamp, qpid = sys.argv[1:5]
for _ in range(60):
    if os.path.exists(sock_path): break
    time.sleep(1)
else:
    sys.exit("monitor QEMU introuvable")
s = socket.socket(socket.AF_UNIX); s.connect(sock_path); s.settimeout(5)
def cmd(c):
    s.sendall((c + "\n").encode()); time.sleep(1)
    try: s.recv(65536)
    except Exception: pass
t0 = time.time()
for i, at in enumerate((60, 150, 240), start=1):
    while time.time() - t0 < at:
        try: os.kill(int(qpid), 0)
        except OSError: sys.exit("QEMU s'est arrêté avant la capture %d" % i)
        time.sleep(2)
    cmd("screendump %s/boot-%s-%d.ppm" % (logs, stamp, i))
    print("capture", i, "à", at, "s")
PY

fails=0
for i in 1 2 3; do
  f="${LOGS}/boot-${STAMP}-${i}.ppm"
  [[ -s "$f" ]] || { echo "ECHEC capture $i absente"; fails=$((fails+1)); continue; }
  if python3 -I - "$f" <<'PY'
import sys
data = open(sys.argv[1], "rb").read()
# PPM P6 : en-tête "P6\nW H\n255\n" puis pixels RGB
parts = data.split(b"\n", 3)
pix = parts[3]
sample = pix[::97]
colors = len(set(sample[i:i+3] for i in range(0, len(sample) - 3, 3)))
lit = sum(1 for b in sample if b > 24) / max(1, len(sample))
print("couleurs distinctes (échantillon): %d, pixels non noirs: %.0f%%" % (colors, lit * 100))
sys.exit(0 if colors > 20 and lit > 0.05 else 1)
PY
  then echo "OK    capture $i non vide"; else echo "ECHEC capture $i vide ou noire"; fails=$((fails+1)); fi
  command -v convert >/dev/null && convert "$f" "${f%.ppm}.png" 2>/dev/null && rm -f "$f"
done
(( fails == 0 )) && echo "Démarrage : l'écran affiche du contenu à 60/150/240 s (à confirmer visuellement sur les PNG)." || { echo "${fails} capture(s) en échec"; exit 1; }
