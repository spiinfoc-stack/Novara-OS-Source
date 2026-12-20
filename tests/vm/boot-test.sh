#!/usr/bin/env bash
# Test de démarrage de l'ISO dans QEMU (UEFI), 100 % isolé : aucun disque réel n'est touché.
# Usage : tests/vm/boot-test.sh dist/Novara-OS-1.0-amd64.iso [--gui]
# Sans --gui : démarre sans écran et cherche des marqueurs sur la console série pendant 5 minutes.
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

LOG="$(dirname "$0")/../../logs/boot-test-$(date +%Y%m%d-%H%M%S).log"
mkdir -p "$(dirname "$LOG")"
ACCEL=""; [[ -w /dev/kvm ]] && ACCEL="-enable-kvm -cpu host" || echo "KVM indisponible : le test sera très lent"

COMMON=(-m 4096 -smp 2 $ACCEL -machine q35 -drive "if=pflash,format=raw,readonly=on,file=${OVMF}"
        -cdrom "$ISO" -boot d -netdev user,id=n0 -device virtio-net-pci,netdev=n0 -device virtio-vga)

if [[ "$MODE" == "--gui" ]]; then
  exec qemu-system-x86_64 "${COMMON[@]}"
fi

echo "Démarrage sans écran (journal : $LOG)"
timeout 300 qemu-system-x86_64 "${COMMON[@]}" -display none -serial "file:${LOG}" -no-reboot || true
# Le live Kubuntu écrit des messages systemd sur la console si 'console=ttyS0' est passé au noyau.
# Sans cela, ce test ne prouve que le démarrage du chargeur : utilisez --gui pour valider visuellement.
if grep -qiE "Reached target|casper|Novara" "$LOG" 2>/dev/null; then
  echo "Indices de démarrage trouvés dans le journal."
else
  echo "Aucun indice sur la console série : test non concluant. Relancez avec --gui et vérifiez à l'écran."
  exit 1
fi
