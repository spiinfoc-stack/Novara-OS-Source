#!/usr/bin/env bash
# Recompresse le rootfs, met à jour les menus de démarrage et reconstruit l'ISO hybride UEFI/BIOS.
source "$(dirname "$0")/lib/common.sh"
need_root
need_cmd mksquashfs xorriso md5sum

ROOTFS="${WORK}/rootfs"
ISO_TREE="${WORK}/iso"
BASE_ISO="$(cat "${WORK}/base-iso-name.txt")"
ORIG="${WORK}/download/${BASE_ISO}"
OUT="${DIST}/${NOVARA_ISO_NAME}"
LAYOUT="$(cat "${WORK}/layout.txt")"

(( $(free_gb "${WORK}") >= 12 )) || die "moins de 12 Go libres : risque de remplir le disque, arrêt"

log "Manifest et taille"
mv -f "${ROOTFS}/filesystem.manifest.novara" "${ISO_TREE}/casper/filesystem.manifest"
du -sx --block-size=1 "${ROOTFS}" | cut -f1 > "${ISO_TREE}/casper/filesystem.size"

if [[ "${LAYOUT}" == "layered" ]]; then
  log "Suppression des couches d'origine (fusionnées dans filesystem.squashfs)"
  rm -f "${ISO_TREE}"/casper/minimal*.squashfs "${ISO_TREE}"/casper/minimal*.manifest \
        "${ISO_TREE}"/casper/minimal*.size "${ISO_TREE}"/casper/minimal*.yaml 2>/dev/null || true
  # Les menus d'origine pointent vers les couches via layerfs-path= : on retire ce paramètre.
  grep -rlE 'layerfs-path=' "${ISO_TREE}/boot" "${ISO_TREE}/isolinux" 2>/dev/null \
    | xargs -r sed -i -E 's/[[:space:]]layerfs-path=[^[:space:]]+//g'
fi

if [[ -s "${ROOTFS}/initrd.novara" ]]; then
  log "Initrd Novara (splash Plymouth) généré : utilisé pour le démarrage live"
  cp -f "${ISO_TREE}/casper/initrd" "${WORK}/initrd.kubuntu.orig"
  mv -f "${ROOTFS}/initrd.novara" "${ISO_TREE}/casper/initrd"
else
  warn "pas d'initrd régénéré : le démarrage live garde le splash de Kubuntu"
fi

log "Compression du système (zstd) : plusieurs minutes"
rm -f "${ISO_TREE}/casper/filesystem.squashfs"
mksquashfs "${ROOTFS}" "${ISO_TREE}/casper/filesystem.squashfs" -comp zstd -Xcompression-level 15 -b 1M -noappend -no-progress 2>&1 | tail -2

log "Marque Novara dans les menus de démarrage"
menu_dirs=()
for d in boot/grub isolinux; do [[ -d "${ISO_TREE}/${d}" ]] && menu_dirs+=("${ISO_TREE}/${d}"); done
if (( ${#menu_dirs[@]} > 0 )); then
  find "${menu_dirs[@]}" -type f \( -name '*.cfg' -o -name '*.txt' \) -print0 \
    | xargs -0 -r sed -i 's/Kubuntu/Novara OS/g'
fi
log "Menu GRUB Novara"
write_grub_menu() {
  cat <<'GRUBEOF'
set timeout=1
set timeout_style=hidden
set default=0
loadfont unicode
set menu_color_normal=light-magenta/black
set menu_color_highlight=white/magenta

menuentry "Installer Novara OS Belgrade / Install Novara OS Belgrade" {
	set gfxpayload=keep
	linux	/casper/vmlinuz  --- quiet splash
	initrd	/casper/initrd
}
menuentry "Essayer Novara OS (bureau live) / Try Novara OS (live desktop)" {
	set gfxpayload=keep
	linux	/casper/vmlinuz  novara.live=1 --- quiet splash
	initrd	/casper/initrd
}
menuentry "Novara OS Belgrade (graphismes sûrs / safe graphics)" {
	set gfxpayload=keep
	linux	/casper/vmlinuz nomodeset  --- quiet splash
	initrd	/casper/initrd
}
menuentry "Dépannage : bureau live en graphismes sûrs / Recovery: live desktop, safe graphics" {
	set gfxpayload=keep
	linux	/casper/vmlinuz nomodeset novara.live=1 ---
	initrd	/casper/initrd
}
GRUBEOF
}
write_grub_menu > "${ISO_TREE}/boot/grub/grub.cfg"
cat >> "${ISO_TREE}/boot/grub/grub.cfg" <<'GRUBEOF'
grub_platform
if [ "$grub_platform" = "efi" ]; then
menuentry 'UEFI Firmware Settings' {
	fwsetup
}
else
menuentry 'Test memory' {
	linux16 /boot/memtest86+x64.bin
}
fi
GRUBEOF
[[ -f "${ISO_TREE}/boot/grub/loopback.cfg" ]] && write_grub_menu > "${ISO_TREE}/boot/grub/loopback.cfg"

echo "Novara OS Belgrade ${NOVARA_VERSION} \"Belgrade\" - Release amd64 ($(date +%Y%m%d))" > "${ISO_TREE}/.disk/info"

log "Somme md5 du contenu"
( cd "${ISO_TREE}" && find . -type f ! -name md5sum.txt ! -path './isolinux/boot.cat' ! -path './boot.catalog' -print0 \
  | sort -z | xargs -0 md5sum > md5sum.txt )

log "Reconstruction de l'ISO (réutilise les paramètres de démarrage de l'ISO d'origine)"
rm -f "${OUT}" "${OUT}.sha256"
# boot-params.txt (créé par 20-extract.sh) contient les options mkisofs exactes de l'ISO d'origine
# (zone système MBR/GPT, partition EFI, entrées El Torito). Les intervalles lisent l'ISO d'origine.
[[ -s "${WORK}/boot-params.txt" ]] || die "boot-params.txt absent : relancez 20-extract.sh"
rm -f "${ISO_TREE}/boot.catalog" "${ISO_TREE}/isolinux/boot.cat"
cp -f "${WORK}/boot-params.txt" "${LOGS}/boot-params-used.log"
# shellcheck disable=SC2294
eval xorriso -as mkisofs -iso-level 3 -r "$(tr '\n' ' ' < "${WORK}/boot-params.txt")" -V "'Novara OS Belgrade'" -o "'${OUT}'" "'${ISO_TREE}'" 2>&1 | tail -15
[[ -s "${OUT}" ]] || die "l'ISO n'a pas été produite"
log "ISO créée : ${OUT} ($(du -h "${OUT}" | cut -f1))"
