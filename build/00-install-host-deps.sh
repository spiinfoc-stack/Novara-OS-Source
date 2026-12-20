#!/usr/bin/env bash
# Installe sur la machine de build les paquets de build/deps/host-packages.txt (Ubuntu/Debian).
source "$(dirname "$0")/lib/common.sh"
need_root
command -v apt-get >/dev/null || die "apt-get introuvable : utilisez une machine Ubuntu 24.04 ou Debian"
mapfile -t pkgs < <(read_list "${REPO_ROOT}/build/deps/host-packages.txt")
log "Installation de ${#pkgs[@]} paquets de build"
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${pkgs[@]}"
log "Terminé. Lancez maintenant ./build/01-check-host.sh"
