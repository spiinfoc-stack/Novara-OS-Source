#!/usr/bin/env bash
# Exécuté À L'INTÉRIEUR du chroot du système live. Ne jamais lancer sur la machine hôte.
set -euo pipefail
# Garde-fou : refuse de tourner hors d'un chroot de build (NOVARA_VERSION est fourni par 40-customize.sh).
: "${NOVARA_VERSION:?ce script ne doit être lancé que par build/40-customize.sh}"

echo "== Branding système =="
cat > /etc/os-release <<EOF
PRETTY_NAME="Novara OS Belgrade ${NOVARA_VERSION}"
NAME="Novara OS Belgrade"
VERSION_ID="${NOVARA_VERSION}"
VERSION="${NOVARA_VERSION}"
ID=novara
ID_LIKE="ubuntu debian"
HOME_URL="https://novara.invalid"
SUPPORT_URL="https://novara.invalid/support"
BUG_REPORT_URL="https://novara.invalid/bugs"
UBUNTU_CODENAME=noble
EOF
printf 'Novara OS Belgrade %s \\n \\l\n' "${NOVARA_VERSION}" > /etc/issue

echo "== Mise à jour des index et installation des paquets =="
apt-get update
mapfile -t add < <(grep -vE '^\s*(#|$)' /tmp/iso-packages.txt)
apt-get install -y --no-install-recommends "${add[@]}"
mapfile -t del < <(grep -vE '^\s*(#|$)' /tmp/iso-remove-packages.txt || true)
if (( ${#del[@]} > 0 )); then apt-get remove -y "${del[@]}"; fi

echo "== Python : compilation du paquet novara =="
python3 -m compileall -q /usr/lib/python3/dist-packages/novara
chmod 0755 /usr/bin/novara-* 2>/dev/null || true

echo "== Plymouth =="
update-alternatives --install /usr/share/plymouth/themes/default.plymouth default.plymouth \
  /usr/share/plymouth/themes/novara/novara.plymouth 200
update-alternatives --set default.plymouth /usr/share/plymouth/themes/novara/novara.plymouth
# Le squashfs live n'a pas de noyau dans /boot : on fabrique l'initrd depuis les modules du noyau de casper/vmlinuz.
echo "Noyaux dans /lib/modules : $(ls -1 /lib/modules | tr '\n' ' ') ; noyau de casper : ${NOVARA_KVER:-inconnu}"
kver="${NOVARA_KVER:-}"
if [[ -z "${kver}" || ! -d "/lib/modules/${kver}" ]]; then
  echo "ATTENTION : modules du noyau '${kver}' introuvables : initrd d'origine conservé (splash live Kubuntu)"
  kver=""
fi
if [[ -n "${kver}" ]] && mkinitramfs -o /initrd.novara "${kver}"; then
  echo "initrd Novara généré pour ${kver} ($(du -h /initrd.novara | cut -f1))"
  lsinitramfs /initrd.novara > /tmp/initrd.list 2>/dev/null || true
  ok=1
  for needle in 'scripts/casper' 'isofs' 'squashfs' 'overlay' 'sr_mod' 'usr/share/plymouth/themes/novara'; do
    if grep -q "${needle}" /tmp/initrd.list; then echo "  initrd contient : ${needle}"; else echo "  initrd MANQUE : ${needle}"; ok=0; fi
  done
  if (( ! ok )); then
    echo "ATTENTION : initrd Novara incomplet : abandonné (l'initrd d'origine sera conservé)"
    rm -f /initrd.novara
  fi
else
  rm -f /initrd.novara
  echo "ATTENTION : pas d'initrd Novara : le splash live restera celui de Kubuntu"
fi

echo "== SDDM : thème Novara via /etc/sddm.conf.d/zz-novara.conf (overlay) =="
rm -f /etc/sddm.conf.d/10-novara.conf

echo "== Calamares : branding Novara (les autres modules de Kubuntu sont conservés) =="
if [[ -f /etc/calamares/settings.conf ]]; then
  sed -i -E 's/^branding:.*/branding: novara/' /etc/calamares/settings.conf
  # Page « Customize » (pkgselect) de Kubuntu : non traduite, opérations réseau/snap propres à Kubuntu -> retirée.
  sed -i -E '/^\s*- pkgselect\s*$/d; /contextualprocess@pkgselect_action/d; /contextualprocess@pkgselect_snap_action/d' /etc/calamares/settings.conf
  if grep -q pkgselect /etc/calamares/settings.conf; then echo "ERREUR : pkgselect encore présent" >&2; grep -n pkgselect /etc/calamares/settings.conf >&2; fi
  # NB : unpackfs.conf pointe déjà vers /cdrom/casper/filesystem.squashfs (point de montage de casper) : à ne pas modifier.
  grep -n 'source' /etc/calamares/modules/unpackfs.conf || true
else
  echo "ERREUR : /etc/calamares/settings.conf absent, la base n'est pas celle attendue" >&2; exit 1
fi

echo "== Marque Novara sur les lanceurs d'installation (icône du bureau live) =="
find /usr/share/applications /etc/skel /usr/share/calamares /etc/calamares -type f -name '*.desktop' 2>/dev/null \
  | xargs -r grep -l 'Kubuntu' | xargs -r sed -i 's/Kubuntu/Novara OS/g' || true

echo "== GRUB du système installé : entrée « Novara OS » =="
sed -i -E 's/^GRUB_DISTRIBUTOR=.*/GRUB_DISTRIBUTOR="Novara OS"/' /etc/default/grub

echo "== Pare-feu UFW (activé au premier démarrage du système installé, règles par défaut sûres) =="
ufw --force default deny incoming || true
ufw --force default allow outgoing || true
sed -i 's/^ENABLED=.*/ENABLED=yes/' /etc/ufw/ufw.conf || true
systemctl enable ufw || true

echo "== Mises à jour de sécurité automatiques =="
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF

echo "== Langue par défaut : français =="
apt-get install -y --no-install-recommends language-pack-fr language-pack-kde-fr || true
update-locale LANG=fr_FR.UTF-8 || true

echo "== Manifest des paquets =="
dpkg-query -W --showformat='${Package}\t${Version}\n' > /filesystem.manifest.novara

echo "== Nettoyage =="
apt-get clean
rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/* /root/.cache 2>/dev/null || true
: > /etc/machine-id


echo "== Performances et vie privée (machines anciennes) =="
# Services inutiles au quotidien : désactivés (restent installés, réactivables avec systemctl enable).
for u in cups-browsed.service avahi-daemon.service avahi-daemon.socket whoopsie.service apport.service ModemManager.service; do
  systemctl disable "${u}" 2>/dev/null || true
done
systemctl mask whoopsie.service apport.service 2>/dev/null || true   # pas de rapports d'erreur envoyés
cat > /etc/sysctl.d/99-novara.conf <<'EOF2'
# Novara OS : réglages mémoire pour machines à 4-8 Go
vm.swappiness=20
vm.vfs_cache_pressure=50
EOF2
# Autostarts KDE superflus
for f in org.kde.kdeconnect.daemon.desktop org.kde.kdeconnect.nonplasma.desktop; do
  [[ -f /etc/xdg/autostart/${f} ]] && sed -i 's/^Hidden=.*//; $a Hidden=true' /etc/xdg/autostart/${f}
done
# Langues : français et anglais disponibles
sed -i 's/^# *fr_FR.UTF-8/fr_FR.UTF-8/; s/^# *en_US.UTF-8/en_US.UTF-8/' /etc/locale.gen 2>/dev/null || true
locale-gen fr_FR.UTF-8 en_US.UTF-8 2>/dev/null || true
gtk-update-icon-cache -f /usr/share/icons/hicolor 2>/dev/null || true
chmod 0755 /usr/libexec/novara-admin-helper /usr/bin/novara-* /usr/bin/calamares-launch-normal
# Session live et nouveaux comptes : palette sombre Novara dès le départ (l'installateur Calamares en hérite : texte clair sur fond sombre)
mkdir -p /etc/skel/.config
cp -f /usr/share/color-schemes/Novara.colors /etc/skel/.config/kdeglobals
# Palette sombre système (lue aussi par Calamares lancé en root via sudo) : texte clair partout
cp -f /usr/share/color-schemes/Novara.colors /etc/xdg/kdeglobals
