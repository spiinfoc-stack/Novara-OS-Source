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
  if [[ -e "${ROOTFS}/etc/resolv.conf.novara-bak" || -L "${ROOTFS}/etc/resolv.conf.novara-bak" ]]; then
    rm -f "${ROOTFS}/etc/resolv.conf"
    mv -f "${ROOTFS}/etc/resolv.conf.novara-bak" "${ROOTFS}/etc/resolv.conf"
  fi
}
trap cleanup EXIT

log "Copie de l'overlay Novara"
rsync -a --chown=root:root "${REPO_ROOT}/overlay/" "${ROOTFS}/"
log "Numéro de build Novara (comparé par Novara Update)"
if [ -n "${NOVARA_UPDATE_ENC_KEY:-}" ]; then   # clé de chiffrement des mises à jour : secret CI, jamais dans le dépôt
  (umask 077; printf '%s\n' "${NOVARA_UPDATE_ENC_KEY}" > "${ROOTFS}/usr/share/novara/update-enc.key")
  chmod 0600 "${ROOTFS}/usr/share/novara/update-enc.key"
fi
python3 "${REPO_ROOT}/tools/gen_build_info.py" "${ROOTFS}/usr/share/novara/build-info.json" || die "build-info impossible"

log "Copie du branding généré"
B="${WORK}/branding-out"
install -d "${ROOTFS}/usr/share/wallpapers/Novara/contents/images"
install -m 0644 "${B}/wallpapers/novara-1920x1080.png" "${ROOTFS}/usr/share/wallpapers/Novara/contents/images/1920x1080.png"
install -m 0644 "${B}/wallpapers/novara-3840x2160.png" "${ROOTFS}/usr/share/wallpapers/Novara/contents/images/3840x2160.png"
install -m 0644 "${B}/plymouth/"*.png "${ROOTFS}/usr/share/plymouth/themes/novara/"
install -m 0644 "${B}/plymouth/watermark.png" "${ROOTFS}/usr/share/novara/branding/plymouth-watermark.png"
install -d "${ROOTFS}/usr/share/novara/wallpapers" "${ROOTFS}/usr/share/novara/locale/fr/LC_MESSAGES"
install -m 0644 "${B}/themes/"*.png "${ROOTFS}/usr/share/novara/wallpapers/"
python3 "${REPO_ROOT}/tools/po2mo.py" "${REPO_ROOT}/po/fr.po" "${ROOTFS}/usr/share/novara/locale/fr/LC_MESSAGES/novara.mo"
install -m 0644 "${B}/sddm/background.png" "${ROOTFS}/usr/share/sddm/themes/novara/background.png"
for s in 16 22 32 48 64 128 256 512; do
  install -d "${ROOTFS}/usr/share/icons/hicolor/${s}x${s}/apps"
  install -m 0644 "${B}/icons/novara-${s}.png" "${ROOTFS}/usr/share/icons/hicolor/${s}x${s}/apps/novara-logo.png"
done

log "Installer config Calamares"
install -d "${ROOTFS}/etc/calamares"
rsync -a "${REPO_ROOT}/installer/calamares/" "${ROOTFS}/etc/calamares/"
install -m 0644 "${B}"/installer/*.png "${ROOTFS}/etc/calamares/branding/novara/"

log "Préparation du chroot"
# resolv.conf du rootfs est un lien vers /run/... : on le met de côté et on écrit un vrai fichier.
if [[ -e "${ROOTFS}/etc/resolv.conf" || -L "${ROOTFS}/etc/resolv.conf" ]]; then
  mv -f "${ROOTFS}/etc/resolv.conf" "${ROOTFS}/etc/resolv.conf.novara-bak"
fi
# Le résolveur local 127.0.0.53 n'est pas joignable depuis le chroot : on prend les vrais serveurs.
if [[ -s /run/systemd/resolve/resolv.conf ]]; then
  cp -L /run/systemd/resolve/resolv.conf "${ROOTFS}/etc/resolv.conf"
else
  cp -L /etc/resolv.conf "${ROOTFS}/etc/resolv.conf"
fi
grep -q '^nameserver' "${ROOTFS}/etc/resolv.conf" || printf 'nameserver 1.1.1.1\nnameserver 9.9.9.9\n' > "${ROOTFS}/etc/resolv.conf"
mount --bind /dev "${ROOTFS}/dev"
mount --bind /dev/pts "${ROOTFS}/dev/pts"
mount -t proc proc "${ROOTFS}/proc"
mount -t sysfs sys "${ROOTFS}/sys"
mount -t tmpfs tmpfs "${ROOTFS}/run"

install -m 0644 "${REPO_ROOT}/build/deps/iso-packages.txt" "${ROOTFS}/tmp/iso-packages.txt"
install -m 0644 "${REPO_ROOT}/build/deps/iso-remove-packages.txt" "${ROOTFS}/tmp/iso-remove-packages.txt"
if compgen -G "${REPO_ROOT}/extra-debs/*.deb" >/dev/null; then
  mkdir -p "${ROOTFS}/tmp/novara-debs" && cp "${REPO_ROOT}"/extra-debs/*.deb "${ROOTFS}/tmp/novara-debs/"
  log "Paquets Novara supplémentaires : $(ls "${ROOTFS}/tmp/novara-debs")"
else
  log "ATTENTION : aucun paquet Calamares patché (installation non plein écran)"
fi
install -m 0755 "${REPO_ROOT}/build/lib/chroot-setup.sh" "${ROOTFS}/tmp/chroot-setup.sh"
install -m 0755 "${REPO_ROOT}/build/lib/patch-panel-floating.py" "${ROOTFS}/tmp/patch-panel-floating.py"

# Version du noyau réellement utilisé au démarrage live (celui de casper/vmlinuz).
KVER="$(file -b "${WORK}/iso/casper/vmlinuz" 2>/dev/null | grep -oE 'version [^ ,]+' | head -1 | cut -d' ' -f2 || true)"
if [[ -z "${KVER}" ]]; then
  KVER="$(grep -aoE 'Linux version [0-9][^ ]+' "${WORK}/iso/casper/vmlinuz" 2>/dev/null | head -1 | cut -d' ' -f3 || true)"
fi
log "Noyau de casper/vmlinuz : ${KVER:-inconnu}"
log "Modules présents dans le rootfs : $(ls "${ROOTFS}/lib/modules" 2>/dev/null | tr '\n' ' ')"

log "Exécution de chroot-setup.sh (installation des paquets : nécessite Internet)"
chroot "${ROOTFS}" /usr/bin/env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin \
  DEBIAN_FRONTEND=noninteractive NOVARA_VERSION="${NOVARA_VERSION}" NOVARA_KVER="${KVER:-}" /tmp/chroot-setup.sh \
  2>&1 | tee "${LOGS}/chroot-setup.log"
[[ ${PIPESTATUS[0]} -eq 0 ]] || die "chroot-setup.sh a échoué (voir ${LOGS}/chroot-setup.log)"

rm -rf "${ROOTFS}/tmp/novara-debs"
rm -f "${ROOTFS}/tmp/iso-packages.txt" "${ROOTFS}/tmp/iso-remove-packages.txt" "${ROOTFS}/tmp/chroot-setup.sh" "${ROOTFS}/tmp/patch-panel-floating.py"
log "Personnalisation terminée"
