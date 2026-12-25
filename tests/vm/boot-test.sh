#!/usr/bin/env bash
# Test de démarrage de l'ISO dans QEMU (UEFI), 100 % isolé : aucun disque réel n'est touché.
# Usage : tests/vm/boot-test.sh dist/Novara-OS-Belgrade-amd64.iso [--gui]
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
        -cdrom "$ISO" -boot d -netdev user,id=n0 -device virtio-net-pci,netdev=n0 -device virtio-vga -device qemu-xhci -device usb-tablet)

if [[ "$MODE" == "--gui" ]]; then
  exec qemu-system-x86_64 "${COMMON[@]}"
fi

SOCK="$(mktemp -u /tmp/novara-qmon.XXXXXX)"
qemu-system-x86_64 "${COMMON[@]}" -display none -monitor "unix:${SOCK},server,nowait" -qmp "unix:${SOCK}.qmp,server,nowait" -no-reboot \
  -serial "file:${LOGS}/boot-serial-${STAMP}.log" &
QPID=$!
trap 'kill "$QPID" 2>/dev/null || true; rm -f "$SOCK" "$SOCK.qmp"' EXIT

python3 -I - "$SOCK" "$LOGS" "$STAMP" "$QPID" <<'PY'
import json, os, socket, sys, time
sock_path, logs, stamp, qpid = sys.argv[1:5]
for _ in range(60):
    if os.path.exists(sock_path) and os.path.exists(sock_path + ".qmp"): break
    time.sleep(1)
else:
    sys.exit("sockets QEMU introuvables")
s = socket.socket(socket.AF_UNIX); s.connect(sock_path); s.settimeout(5)
q = socket.socket(socket.AF_UNIX); q.connect(sock_path + ".qmp"); q.settimeout(5)
def hmp(c):
    s.sendall((c + "\n").encode()); time.sleep(1)
    try: s.recv(65536)
    except Exception: pass
def qmp(obj):
    q.sendall((json.dumps(obj) + "\n").encode()); time.sleep(0.3)
    try: q.recv(65536)
    except Exception: pass
try: q.recv(65536)
except Exception: pass
qmp({"execute": "qmp_capabilities"})
def click(px, py, w=1280, h=800):
    x, y = int(px / w * 32767), int(py / h * 32767)
    qmp({"execute": "input-send-event", "arguments": {"events": [
        {"type": "abs", "data": {"axis": "x", "value": x}}, {"type": "abs", "data": {"axis": "y", "value": y}}]}})
    qmp({"execute": "input-send-event", "arguments": {"events": [{"type": "btn", "data": {"down": True, "button": "left"}}]}})
    qmp({"execute": "input-send-event", "arguments": {"events": [{"type": "btn", "data": {"down": False, "button": "left"}}]}})
t0 = time.time()
plan = [(4, "early"), (8, "early"), (12, "early"), (16, "early"), (22, "early"), (30, "early"), (45, "early"), (60, "early"), (90, "shot"), (200, "shot")]
n = 0
for at, what in plan:
    while time.time() - t0 < at:
        try: os.kill(int(qpid), 0)
        except OSError: sys.exit("QEMU s'est arrêté avant l'étape %s" % what)
        time.sleep(2)
    if what == "early":
        hmp("screendump %s/boot-early-%03d.ppm" % (logs, at))   # démarrage : GRUB, splash Plymouth (aucune mention Kubuntu attendue)
        print("capture précoce à", at, "s")
    elif what == "shot":
        n += 1
        hmp("screendump %s/boot-%s-%d.ppm" % (logs, stamp, n))
        print("capture", n, "à", at, "s")
    else:
        click(363, 612)   # bouton « Try » de l'écran d'accueil (1280x800)
        print("clic sur Try à", at, "s")

# Diagnostic : si l'écran final est un écran texte (shell « (initramfs) »), on y tape des commandes dont la sortie va sur le port série
def typeline(text):
    m = {" ": "spc", "-": "minus", ".": "dot", "/": "slash", ">": "shift-dot", "|": "shift-backslash", "_": "shift-minus", ":": "shift-semicolon", "\"": "shift-apostrophe", "'": "apostrophe", "=": "equal", "*": "shift-8"}
    for ch in text:
        k = m.get(ch, ch.lower() if ch.isdigit() or ch.islower() else ("shift-" + ch.lower() if ch.isupper() else None))
        if k: hmp("sendkey " + k)
    hmp("sendkey ret")
try:
    d = open("%s/boot-%s-2.ppm" % (logs, stamp), "rb").read().split(b"\n", 3)[3]
    smp = d[::97]
    ncol = len(set(smp[i:i+3] for i in range(0, len(smp) - 3, 3)))
except Exception:
    ncol = 99
if ncol <= 12:
    print("écran texte détecté : diagnostic initramfs vers le port série")
    for c in ("echo ===DIAG-BEGIN=== > /dev/ttyS0", "cat /proc/cmdline > /dev/ttyS0", "dmesg > /dev/ttyS0", "cat /proc/modules > /dev/ttyS0",
              "ls /dev > /dev/ttyS0", "ls /sys/block > /dev/ttyS0", "blkid > /dev/ttyS0", "ls -la /run > /dev/ttyS0", "cat /run/casper.log > /dev/ttyS0",
              "cat /proc/filesystems > /dev/ttyS0", "echo ===DIAG-END=== > /dev/ttyS0"):
        typeline(c)
        time.sleep(3)
    time.sleep(5)
PY

fails=0
for i in 1 2; do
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
sys.exit(0 if colors > 20 and lit > 0.02 else 1)
PY
  then echo "OK    capture $i non vide"; else echo "ECHEC capture $i vide ou noire"; fails=$((fails+1)); fi
  command -v convert >/dev/null && convert "$f" "${f%.ppm}.png" 2>/dev/null && rm -f "$f"
done
(( fails == 0 )) && echo "Démarrage : l'écran affiche du contenu à 90 et 200 s (à confirmer visuellement sur les PNG)." || { echo "${fails} capture(s) en échec"; exit 1; }
