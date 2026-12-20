#!/usr/bin/env bash
# Extrait l'ISO de base et décompresse le système de fichiers live dans work/rootfs.
source "$(dirname "$0")/lib/common.sh"
need_root
need_cmd xorriso unsquashfs

BASE_ISO="$(cat "${WORK}/base-iso-name.txt")"
ISO_PATH="${WORK}/download/${BASE_ISO}"
[[ -f "${ISO_PATH}" ]] || die "ISO de base absente : lancez d'abord 10-fetch-base.sh"

(( $(free_gb "${WORK}") >= MIN_DISK_GB )) || die "moins de ${MIN_DISK_GB} Go libres dans ${WORK}"

safe_rm_work "${WORK}/iso"
safe_rm_work "${WORK}/rootfs"
mkdir -p "${WORK}/iso"

log "Extraction du contenu de l'ISO"
xorriso -osirrox on -indev "${ISO_PATH}" -extract / "${WORK}/iso" 2>&1 | tail -3
chmod -R u+w "${WORK}/iso"

log "Mémorisation des paramètres de démarrage (El Torito, MBR, GPT)"
xorriso -indev "${ISO_PATH}" -report_el_torito as_mkisofs > "${WORK}/boot-params.txt" 2>/dev/null
[[ -s "${WORK}/boot-params.txt" ]] || die "paramètres de démarrage introuvables"
# Image MBR hybride (premiers 432 octets) pour la reconstruction BIOS.
dd if="${ISO_PATH}" bs=1 count=432 of="${WORK}/boot_hybrid.img" status=none

CASPER="${WORK}/iso/casper"
[[ -d "${CASPER}" ]] || die "dossier casper/ absent : structure d'ISO inattendue"
ls -1 "${CASPER}" > "${WORK}/casper-listing.txt"

mkdir -p "${WORK}/rootfs"
if [[ -f "${CASPER}/filesystem.squashfs" ]]; then
  log "Système unique : filesystem.squashfs"
  unsquashfs -f -d "${WORK}/rootfs" "${CASPER}/filesystem.squashfs" >/dev/null
  echo "single" > "${WORK}/layout.txt"
else
  # ISO en couches (minimal, minimal.standard, ...) : on les fusionne dans l'ordre.
  log "Système en couches détecté : fusion dans l'ordre minimal -> live"
  # Chaîne officielle Ubuntu/Kubuntu : minimal -> minimal.standard -> minimal.standard.live.
  # Les couches de langue (minimal.*.en, .de, ...) sont ignorées : le français est ajouté par chroot-setup.sh.
  layers=()
  for l in minimal.squashfs minimal.standard.squashfs minimal.standard.live.squashfs; do
    [[ -f "${CASPER}/${l}" ]] && layers+=("${l}")
  done
  (( ${#layers[@]} > 0 )) || die "aucune couche squashfs reconnue dans casper/ ($(tr '\n' ' ' < "${WORK}/casper-listing.txt")) : adapter build/20-extract.sh"
  for l in "${layers[@]}"; do
    log "  couche ${l}"
    unsquashfs -f -d "${WORK}/rootfs" "${CASPER}/${l}" >/dev/null
  done
  echo "layered" > "${WORK}/layout.txt"
fi
log "rootfs prêt : $(du -sh "${WORK}/rootfs" | cut -f1)"
