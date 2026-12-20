#!/usr/bin/env bash
# Vérifie que la machine de build a assez de RAM, de disque et les outils nécessaires.
source "$(dirname "$0")/lib/common.sh"

fail=0
[[ "$(uname -s)" == "Linux" ]] || { warn "système non Linux : utilisez une VM Linux (pas Windows directement)"; fail=1; }
[[ "$(uname -m)" == "x86_64" ]] || { warn "architecture $(uname -m) : x86_64 requis"; fail=1; }

disk="$(free_gb "${REPO_ROOT}")"
ram="$(free_ram_mb)"
log "Disque libre : ${disk} Go (minimum ${MIN_DISK_GB})"
log "RAM disponible : ${ram} Mo (minimum ${MIN_RAM_MB})"
(( disk >= MIN_DISK_GB )) || { warn "espace disque insuffisant"; fail=1; }
(( ram >= MIN_RAM_MB )) || { warn "RAM insuffisante (fermez des applications ou ajoutez du swap)"; fail=1; }

for c in unsquashfs mksquashfs xorriso gpg curl sha256sum rsync rsvg-convert convert chroot; do
  if command -v "$c" >/dev/null 2>&1; then log "ok  $c"; else warn "manque $c"; fail=1; fi
done

if (( fail )); then die "la machine n'est pas prête (voir docs/BUILD_REQUIREMENTS.md)"; fi
log "Machine de build OK."
