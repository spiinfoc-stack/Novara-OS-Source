#!/usr/bin/env bash
# Vérifie l'ISO finale et génère le SHA-256. Échoue si un contrôle ne passe pas.
source "$(dirname "$0")/lib/common.sh"
need_cmd xorriso sha256sum unsquashfs

ISO="${DIST}/${NOVARA_ISO_NAME}"
[[ -s "${ISO}" ]] || die "ISO absente : ${ISO}"
fails=0
check() { if eval "$2"; then log "OK   $1"; else warn "ECHEC $1"; fails=$((fails+1)); fi; }

TMP="$(mktemp -d "${WORK}/verify.XXXXXX")"
trap 'rm -rf "${TMP}"' EXIT

xorriso -indev "${ISO}" -report_el_torito plain > "${TMP}/eltorito.txt" 2>/dev/null || true
xorriso -indev "${ISO}" -find / -type f > "${TMP}/files.txt" 2>/dev/null || true

check "entrée de démarrage BIOS (El Torito)" "grep -qi 'BIOS' '${TMP}/eltorito.txt'"
check "entrée de démarrage UEFI"              "grep -qi 'UEFI' '${TMP}/eltorito.txt'"
check "casper/filesystem.squashfs présent"    "grep -q \"'/casper/filesystem.squashfs'\" '${TMP}/files.txt'"
check "noyau et initrd présents"              "grep -q '/casper/vmlinuz' '${TMP}/files.txt' && grep -q '/casper/initrd' '${TMP}/files.txt'"
check "taille raisonnable (< 6 Go)"           "(( \$(stat -c %s '${ISO}') < 6*1024*1024*1024 ))"

log "Inspection du système de fichiers live"
xorriso -osirrox on -indev "${ISO}" -extract /casper/filesystem.squashfs "${TMP}/fs.squashfs" >/dev/null 2>&1 || true
if [[ -s "${TMP}/fs.squashfs" ]]; then
  unsquashfs -ll "${TMP}/fs.squashfs" > "${TMP}/fs.list" 2>/dev/null || true
  check "os-release Novara"           "unsquashfs -cat '${TMP}/fs.squashfs' etc/os-release 2>/dev/null | grep -q 'Novara OS'"
  check "paquet Python novara"        "grep -q 'dist-packages/novara/__init__.py' '${TMP}/fs.list'"
  check "thème Plymouth novara"       "grep -q 'plymouth/themes/novara/novara.plymouth' '${TMP}/fs.list'"
  check "thème SDDM novara"           "grep -q 'sddm/themes/novara/Main.qml' '${TMP}/fs.list'"
  check "config Calamares"            "grep -q 'etc/calamares/settings.conf' '${TMP}/fs.list'"
else
  warn "extraction du squashfs impossible"; fails=$((fails+1))
fi

(( fails == 0 )) || die "${fails} contrôle(s) en échec : l'ISO n'est PAS validée"

( cd "${DIST}" && sha256sum "${NOVARA_ISO_NAME}" > "${NOVARA_ISO_NAME}.sha256" )
log "SHA-256 : $(cut -d' ' -f1 "${DIST}/${NOVARA_ISO_NAME}.sha256")"
log "Taille  : $(du -h "${ISO}" | cut -f1)"
log "Vérification de l'ISO terminée avec succès (structure seulement : le test de démarrage QEMU reste à faire)"
