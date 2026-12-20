#!/usr/bin/env bash
# Fonctions communes aux scripts de build.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
# shellcheck source=../config.env
source "${REPO_ROOT}/build/config.env"

WORK="${REPO_ROOT}/${WORK_DIR}"
DIST="${REPO_ROOT}/${DIST_DIR}"
LOGS="${REPO_ROOT}/${LOG_DIR}"
mkdir -p "${WORK}" "${DIST}" "${LOGS}"

log()  { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }
warn() { printf '[%s] ATTENTION: %s\n' "$(date +%H:%M:%S)" "$*" >&2; }
die()  { printf '[%s] ERREUR: %s\n' "$(date +%H:%M:%S)" "$*" >&2; exit 1; }

need_cmd() {
  for c in "$@"; do
    command -v "$c" >/dev/null 2>&1 || die "commande manquante : $c (voir docs/BUILD_REQUIREMENTS.md)"
  done
}

need_root() { [[ $EUID -eq 0 ]] || die "ce script doit être lancé avec sudo/root (chroot et squashfs)"; }

free_gb() { df -P --output=avail -BG "$1" | tail -1 | tr -dc '0-9'; }
free_ram_mb() { awk '/MemAvailable/ {printf "%d", $2/1024}' /proc/meminfo; }

# Lit une liste de paquets en ignorant commentaires et lignes vides.
read_list() { grep -vE '^\s*(#|$)' "$1"; }

# Protection : ne jamais travailler en dehors du dossier work/ pour les suppressions.
safe_rm_work() {
  local target="$1"
  case "$target" in
    "${WORK}"/*) rm -rf --one-file-system "$target" ;;
    *) die "refus de supprimer hors de ${WORK} : $target" ;;
  esac
}
