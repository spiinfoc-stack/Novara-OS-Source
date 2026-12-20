#!/usr/bin/env bash
# Orchestrateur : enchaîne toutes les étapes et journalise dans logs/.
# Usage : sudo ./build/build-iso.sh [--from N]   (N = 10, 20, 30, 40, 50, 60)
source "$(dirname "$0")/lib/common.sh"
need_root

from=10
if [[ "${1:-}" == "--from" ]]; then from="${2:?numéro de l étape manquant}"; fi

"${REPO_ROOT}/build/01-check-host.sh"

steps=(10-fetch-base 20-extract 30-render-branding 40-customize 50-repack 60-verify)
stamp="$(date +%Y%m%d-%H%M%S)"
for s in "${steps[@]}"; do
  n="${s%%-*}"
  (( n >= from )) || continue
  log "=== Étape ${s} ==="
  if ! "${REPO_ROOT}/build/${s}.sh" 2>&1 | tee "${LOGS}/${stamp}-${s}.log"; then
    die "étape ${s} en échec : voir ${LOGS}/${stamp}-${s}.log (aucun ISO validé)"
  fi
done
log "Build terminé : ${DIST}/${NOVARA_ISO_NAME}"
