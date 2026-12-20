#!/usr/bin/env bash
# Intègre Novara dans le rootfs : overlay, branding, paquets, hook de configuration.
source "$(dirname "$0")/lib/common.sh"
need_root
need_cmd chroot rsync

ROOTFS="${WORK}/rootfs"
[[ -d "${ROOTFS}/etc" ]] || die "rootfs absent : lancez 20-extract.sh"
[[ -d "${WORK}/branding-out" ]] || die "branding absent : lancez 30-render-branding.sh"

cleanup() {
  log "Démontage des systèmes de fichiers du chroot"
  for m in dev/pts dev proc sys run; do
    mountpoint -q "${ROOTFS}/${m}" && umount -lf "${ROOTFS}/${m}" || true
  done
  [[ -f "${ROOTFS}/etc/resolv.conf.novara-bak" ]] && mv -f "${ROOTFS}/etc/resolv.conf.novara-bak" "${ROOTFS}/etc/resolv.conf" || true
}
trap cleanup EXIT

log "Copie de l'overlay Novara"
rsync -a --chown=root:root "${REPO_ROOT}/overlay/" "${ROOTFS}/"

log "Copie du branding généré"
B="${WORK}/branding-out"
install -d "${ROOTFS}/usr/share/wallpapers/Novara/contents/images"
install -m 0644 "${B}/wallpapers/novara-1920x1080.png" "${ROOTFS}/usr/share/wallpapers/Novara/contents/images/1920x1080.png"
install -m 0644 "${B}/wallpapers/novara-3840x2160.png" "${ROOTFS}/usr/share/wallpapers/Novara/contents/images/3840x2160.png"
install -m 0644 "${B}/plymouth/"*.png "${ROOTFS}/usr/share/plymouth/themes/novara/"
install -m 0644 "${B}/sddm/background.png" "${ROOTFS}/usr/share/sddm/themes/novara/background.png"
for s in 16 22 32 48 64 128 256 512; do
  install -d "${ROOTFS}/usr/share/icons/hicolor/${s}x${s}/apps"
  install -m 0644 "${B}/icons/novara-${s}.png" "${ROOTFS}/usr/share/icons/hicolor/${s}x${s}/apps/novara-logo.png"
done

log "Installer config Calamares"
install -d "${ROOTFS}/etc/calamares"
rsync -a "${REPO_ROOT}/installer/calamares/" "${ROOTFS}/etc/calamares/"

log "Préparation du chroot"
[[ -f "${ROOTFS}/etc/resolv.conf" ]] && cp -a "${ROOTFS}/etc/resolv.conf" "${ROOTFS}/etc/resolv.conf.novara-bak"
cp -L /etc/resolv.conf "${ROOTFS}/etc/resolv.conf"
mount --bind /dev "${ROOTFS}/dev"
mount --bind /dev/pts "${ROOTFS}/dev/pts"
mount -t proc proc "${ROOTFS}/proc"
mount -t sysfs sys "${ROOTFS}/sys"
mount -t tmpfs tmpfs "${ROOTFS}/run"

install -m 0644 "${REPO_ROOT}/build/deps/iso-packages.txt" "${ROOTFS}/tmp/iso-packages.txt"
install -m 0644 "${REPO_ROOT}/build/deps/iso-remove-packages.txt" "${ROOTFS}/tmp/iso-remove-packages.txt"
install -m 0755 "${REPO_ROOT}/build/lib/chroot-setup.sh" "${ROOTFS}/tmp/chroot-setup.sh"

log "Exécution de chroot-setup.sh (installation des paquets : nécessite Internet)"
chroot "${ROOTFS}" /usr/bin/env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin \
  DEBIAN_FRONTEND=noninteractive NOVARA_VERSION="${NOVARA_VERSION}" /tmp/chroot-setup.sh \
  2>&1 | tee "${LOGS}/chroot-setup.log"
[[ ${PIPESTATUS[0]} -eq 0 ]] || die "chroot-setup.sh a échoué (voir ${LOGS}/chroot-setup.log)"

rm -f "${ROOTFS}/tmp/iso-packages.txt" "${ROOTFS}/tmp/iso-remove-packages.txt" "${ROOTFS}/tmp/chroot-setup.sh"
log "Personnalisation terminée"
