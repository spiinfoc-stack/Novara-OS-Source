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
# Ubuntu/Kubuntu choisissent le thème « bgrt » (logo du fabricant + logo Kubuntu) via plymouthd.defaults : on impose Novara
mkdir -p /etc/plymouth
printf '[Daemon]\nTheme=novara\nShowDelay=0\nDeviceTimeout=8\n' > /etc/plymouth/plymouthd.conf
[[ -f /usr/share/plymouth/plymouthd.defaults ]] && sed -i 's/^Theme=.*/Theme=novara/' /usr/share/plymouth/plymouthd.defaults
# Filigrane du thème bgrt/ubuntu : logotype Novara à la place du logo Kubuntu
[[ -f /usr/share/plymouth/ubuntu-logo.png ]] && cp -f /usr/share/novara/branding/plymouth-watermark.png /usr/share/plymouth/ubuntu-logo.png 2>/dev/null || true
# Le squashfs live n'a pas de noyau dans /boot : on fabrique l'initrd depuis les modules du noyau de casper/vmlinuz.
echo "Noyaux dans /lib/modules : $(ls -1 /lib/modules | tr '\n' ' ') ; noyau de casper : ${NOVARA_KVER:-inconnu}"
kver="${NOVARA_KVER:-}"
if [[ -z "${kver}" || ! -d "/lib/modules/${kver}" ]]; then
  echo "ATTENTION : modules du noyau '${kver}' introuvables : initrd d'origine conservé (splash live Kubuntu)"
  kver=""
fi
# MODULES=most : sinon mkinitramfs (dans le chroot) n'inclut ni squashfs ni sr_mod et l'initrd live serait inutilisable
echo "MODULES=most" > /etc/initramfs-tools/conf.d/zz-novara-live.conf
if [[ -n "${kver}" ]] && mkinitramfs -o /initrd.novara "${kver}"; then
  rm -f /etc/initramfs-tools/conf.d/zz-novara-live.conf
  echo "initrd Novara généré pour ${kver} ($(du -h /initrd.novara | cut -f1))"
  lsinitramfs /initrd.novara > /tmp/initrd.list 2>/dev/null || true
  ok=1
  for needle in 'scripts/casper' 'isofs' 'squashfs' 'overlay' 'sr_mod' 'usr/share/plymouth/themes/novara'; do
    if grep -q "${needle}" /tmp/initrd.list; then echo "  initrd contient : ${needle}"
    elif [[ "${needle}" != */* ]] && grep -q -E "(^|/)${needle}\.ko" "/lib/modules/${kver}/modules.builtin" 2>/dev/null; then echo "  noyau (intégré, pas besoin dans l'initrd) : ${needle}"
    else echo "  initrd MANQUE : ${needle}"; ok=0; fi
  done
  if (( ! ok )); then
    echo "ERREUR : initrd Novara incomplet : le démarrage afficherait encore Kubuntu. Build interrompu." >&2
    rm -f /initrd.novara
    exit 1
  fi
else
  rm -f /initrd.novara /etc/initramfs-tools/conf.d/zz-novara-live.conf
  echo "ERREUR : pas d'initrd Novara : le splash live resterait celui de Kubuntu. Build interrompu." >&2
  exit 1
fi

echo "== SDDM : thème Novara via /etc/sddm.conf.d/zz-novara.conf (overlay) =="
rm -f /etc/sddm.conf.d/10-novara.conf

echo "== Calamares patché Novara (installation plein écran) =="
if compgen -G "/tmp/novara-debs/calamares_*.deb" >/dev/null; then
  dpkg -i /tmp/novara-debs/calamares_*.deb || apt-get -f install -y
  dpkg -l calamares | tail -1
else
  echo "ATTENTION : Calamares non patché" >&2
fi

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
chmod 0755 /usr/libexec/novara-admin-helper /usr/libexec/novara-debug-verify /usr/bin/novara-* /usr/bin/calamares-launch-normal
# Session live et nouveaux comptes : palette sombre Novara dès le départ (l'installateur Calamares en hérite : texte clair sur fond sombre)
echo "== Identité Novara : thème Plasma org.novara.desktop (dérivé de Breeze : verrouillage, splash, déconnexion) =="
BREEZE=/usr/share/plasma/look-and-feel/org.kde.breeze.desktop
NLAF=/usr/share/plasma/look-and-feel/org.novara.desktop
if [[ -d "${BREEZE}" ]]; then
  rm -rf "${NLAF}"; cp -a "${BREEZE}" "${NLAF}"
  python3 - <<'PYEOF'
import json, re
p = "/usr/share/plasma/look-and-feel/org.novara.desktop/metadata.json"
m = json.load(open(p, encoding="utf-8"))
k = m["KPlugin"]
for key in [x for x in k if re.match(r"(Name|Description)\[", x)]:
    del k[key]
k.update({"Id": "org.novara.desktop", "Name": "Novara", "Description": "Novara OS Belgrade", "Authors": [{"Name": "Novara Développement Team"}], "Website": "https://github.com/spiinfoc-stack/Novara-OS-Source"})
json.dump(m, open(p, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
PYEOF
  # Splash : fond noir, logo Novara OS, indicateur de chargement (plus de logo ni de texte KDE)
  rm -rf "${NLAF}/contents/splash"; mkdir -p "${NLAF}/contents/splash/images"
  cp /usr/share/novara/branding/novara-wordmark.svg "${NLAF}/contents/splash/images/novara.svg"
  cp /usr/share/novara/branding/arc.svg "${NLAF}/contents/splash/images/arc.svg"
  cat > "${NLAF}/contents/splash/Splash.qml" <<'QMLEOF'
import QtQuick 2.15

Rectangle {
    id: root
    color: "#000000"
    property int stage
    Image {
        id: logo
        anchors.centerIn: parent
        anchors.verticalCenterOffset: -root.height * 0.05
        width: Math.round(root.height * 0.36)
        height: Math.round(width * 120 / 560)
        fillMode: Image.PreserveAspectFit
        source: "images/novara.svg"
        sourceSize: Qt.size(width * 2, height * 2)
        smooth: true
    }
    // Arc qui tourne (un trait, façon Windows 11) : deux rotations de durées différentes donnent une vitesse variable
    Image {
        id: arc
        width: Math.round(root.height * 0.06)
        height: width
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: logo.bottom
        anchors.topMargin: root.height * 0.07
        source: "images/arc.svg"
        sourceSize: Qt.size(width * 2, height * 2)
        smooth: true
        RotationAnimator on rotation { from: 0; to: 360; duration: 1300; loops: Animation.Infinite; easing.type: Easing.InOutQuad }
    }
}
QMLEOF
  # Écran de verrouillage : menu Accessibilité à la place du bouton « clavier visuel » (désactivé par défaut).
  # L'agrandissement de l'horloge (--clock) n'est activé qu'après vérification par capture (variantes testées dans le test invité).
  LS="${NLAF}/contents/lockscreen/LockScreenUi.qml"
  if [[ -f "${LS}" ]]; then
    python3 /usr/share/novara/patch-lockscreen.py "${LS}" --a11y || echo "ATTENTION : patch du verrouillage non appliqué" >&2
    grep -q novaraA11yPanel "${LS}" || echo "ATTENTION : patch accessibilité absent" >&2
  fi
  # Aucune mention « KDE » visible dans le thème dérivé (le texte « Plasma made by KDE » était dans l'ancien splash, supprimé ci-dessus)
  grep -rIl 'Plasma made by KDE' "${NLAF}" && echo "ATTENTION : mention KDE restante dans org.novara.desktop" >&2 || true
  for f in /etc/xdg/kdeglobals /etc/skel/.config/kdeglobals; do :; done
else
  echo "ATTENTION : thème Breeze introuvable, thème Plasma Novara non créé" >&2
fi
mkdir -p /usr/share/sddm/faces && chmod 0755 /usr/share/sddm/faces
# Discover n'est pas l'application de logiciels de Novara (c'est Novara Store) : entrées de menu et notifieur masqués, composants conservés
for f in /usr/share/applications/org.kde.discover.desktop /usr/share/applications/org.kde.discover.urlhandler.desktop /usr/share/applications/org.kde.discover.notifier.desktop; do
  [[ -f "${f}" ]] && sed -i '/^NoDisplay=/d; /^Hidden=/d; $a NoDisplay=true' "${f}"
done
[[ -f /etc/xdg/autostart/org.kde.discover.notifier.desktop ]] && sed -i '/^Hidden=/d; $a Hidden=true' /etc/xdg/autostart/org.kde.discover.notifier.desktop

mkdir -p /etc/skel/.config
cp -f /usr/share/color-schemes/Novara.colors /etc/skel/.config/kdeglobals
# Palette sombre système (lue aussi par Calamares lancé en root via sudo) : texte clair partout
cp -f /usr/share/color-schemes/Novara.colors /etc/xdg/kdeglobals
# Thème Plasma Novara par défaut (verrouillage, splash, déconnexion) : système et nouveaux comptes
if [[ -d /usr/share/plasma/look-and-feel/org.novara.desktop ]]; then
  for f in /etc/xdg/kdeglobals /etc/skel/.config/kdeglobals; do
    kwriteconfig5 --file "${f}" --group KDE --key LookAndFeelPackage org.novara.desktop
  done
  kwriteconfig5 --file /etc/xdg/kscreenlockerrc --group Greeter --key Theme org.novara.desktop
  kwriteconfig5 --file /etc/xdg/ksplashrc --group KSplash --key Theme org.novara.desktop
  kwriteconfig5 --file /etc/xdg/ksplashrc --group KSplash --key Engine KSplashQML
fi

# Fond de l'écran de verrouillage : fond Novara (sinon Breeze affiche sa photo de montagne)
for f in /etc/xdg/kscreenlockerrc /etc/skel/.config/kscreenlockerrc; do
  kwriteconfig5 --file "${f}" --group Greeter --key WallpaperPlugin org.kde.image
  kwriteconfig5 --file "${f}" --group Greeter --group Wallpaper --group org.kde.image --group General --key Image file:///usr/share/wallpapers/Novara/contents/images/1920x1080.png
  kwriteconfig5 --file "${f}" --group Greeter --group Wallpaper --group org.kde.image --group General --key PreviewImage file:///usr/share/wallpapers/Novara/contents/images/1920x1080.png
done
# Les valeurs par défaut du thème dérivé pointaient vers le fond « Next » de Breeze
[[ -f "/usr/share/plasma/look-and-feel/org.novara.desktop/contents/defaults" ]] && sed -i 's#^Image=.*#Image=/usr/share/wallpapers/Novara#' /usr/share/plasma/look-and-feel/org.novara.desktop/contents/defaults
# Machines anciennes : indexation des fichiers limitée aux NOMS (la recherche de fichiers par nom reste disponible, pas d'indexation du contenu)
kwriteconfig5 --file /etc/xdg/baloofilerc --group General --key "only basic indexing" true
# KDE Connect (daemon kded) : désactivé, il n'est pas utile par défaut et consomme ~130 Mio
kwriteconfig5 --file /etc/xdg/kded5rc --group Module-kdeconnect --key autoload false
