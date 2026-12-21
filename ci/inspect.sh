#!/usr/bin/env bash
# Inspection de l'ISO de base (rootfs extrait dans work/rootfs, arbre ISO dans work/iso).
# Exécuté par .github/workflows/inspect.yml ; la sortie est publiée sur la branche ci-inspect.
set -u
R=work/rootfs; I=work/iso
sec() { echo; echo "################ $*"; }
sec "casper"; ls -la $I/casper | head -30
sec "grub.cfg"; sed -n '1,80p' $I/boot/grub/grub.cfg
sec "loopback.cfg"; cat $I/boot/grub/loopback.cfg 2>/dev/null | head -20
sec "paquets utiles"; chroot $R dpkg -l 2>/dev/null | awk '{print $2" "$3}' | grep -iE 'calamares|kubuntu|xdotool|ubiquity|installer|casper|sddm|plymouth|wmctrl|ydotool|kwin|plasma-desktop |grub|os-prober|cryptsetup|lvm2|parted' | head -60
sec "calamares /etc"; find $R/etc/calamares -maxdepth 2 | sort
sec "settings.conf"; cat $R/etc/calamares/settings.conf
sec "modules (liste)"; ls $R/etc/calamares/modules $R/usr/lib/calamares/modules 2>/dev/null
sec "branding"; find $R/etc/calamares/branding $R/usr/share/calamares/branding -maxdepth 2 2>/dev/null | head -40
sec "branding.desc kubuntu"; cat $R/etc/calamares/branding/*/branding.desc 2>/dev/null | head -60
for m in welcome partition users unpackfs bootloader finished packages locale keyboard netinstall shellprocess displaymanager initcpio mount removeuser umount; do
  f=$R/etc/calamares/modules/$m.conf; [[ -f $f ]] && { sec "modules/$m.conf"; grep -vE '^\s*(#|$)' $f | head -60; }
done
sec "autostart"; ls -la $R/etc/xdg/autostart | head -80
sec "chaînes 'Try Kubuntu'"; grep -rIl "Try Kubuntu" $R/usr $R/etc $R/opt 2>/dev/null | head
sec "binaire de bienvenue"; grep -rIl "Install Kubuntu" $R/usr/bin $R/usr/share/applications $R/usr/lib 2>/dev/null | head
sec "applications installeur"; ls $R/usr/share/applications | grep -iE 'calam|install|ubiquity|kubuntu'; ls $R/usr/share/applications | wc -l
sec "SDDM"; cat $R/etc/sddm.conf 2>/dev/null; ls $R/etc/sddm.conf.d 2>/dev/null; cat $R/etc/sddm.conf.d/* 2>/dev/null | head -30
sec "casper.conf"; cat $R/etc/casper.conf 2>/dev/null
sec "skel"; find $R/etc/skel -maxdepth 3 | head -30
sec "Desktop live"; find $R/home -maxdepth 3 2>/dev/null | head
sec "initramfs conf"; cat $R/etc/initramfs-tools/initramfs.conf | grep -vE '^\s*(#|$)'
sec "locales"; ls $R/usr/share/locale | head -5; ls $R/usr/share/locale | wc -l
sec "dpkg langpacks"; chroot $R dpkg -l 2>/dev/null | grep -iE 'language-pack|hunspell|kde-l10n|plasma-.*l10n' | head
sec "taille rootfs"; du -sh $R
sec "kernel cmdline grub (extrait)"; grep -n "linux\s" $I/boot/grub/grub.cfg | head
sec "kubuntu-installer-prompt fichiers"; chroot $R dpkg -L kubuntu-installer-prompt 2>/dev/null
sec "README prompt"; cat $R/usr/share/doc/kubuntu-installer-prompt/README.md 2>/dev/null | head -40
sec "références installer-prompt"; grep -rIl "installer-prompt" $R/etc $R/usr/lib $R/usr/share $R/usr/bin $R/opt 2>/dev/null | grep -v '/doc/' | head
sec "kubuntu-calamares.desktop"; cat $R/usr/share/applications/kubuntu-calamares.desktop
sec "calamares.desktop"; cat $R/usr/share/applications/calamares.desktop | head -30
sec "sddm conf.d"; for f in $R/etc/sddm.conf.d/*; do echo "--- $f"; cat "$f"; done; echo "--- /etc/sddm.conf"; cat $R/etc/sddm.conf 2>/dev/null
sec "shellprocess"; for f in $R/etc/calamares/modules/shellprocess_*.conf $R/etc/calamares/modules/*context.conf $R/etc/calamares/modules/grubcfg.conf $R/etc/calamares/modules/oemid.conf; do echo "--- $f"; grep -vE '^\s*(#|$)' "$f"; done
sec "calamares modules installés"; ls $R/usr/lib/x86_64-linux-gnu/calamares/modules 2>/dev/null; ls $R/usr/lib/calamares/modules 2>/dev/null
sec "lsb-release / default grub"; cat $R/etc/lsb-release; grep -vE '^\s*(#|$)' $R/etc/default/grub
sec "plymouth"; cat $R/etc/plymouth/plymouthd.conf 2>/dev/null; chroot $R update-alternatives --display default.plymouth 2>&1 | head
sec "casper scripts / live autologin"; ls $R/usr/share/initramfs-tools/scripts/casper-bottom 2>/dev/null; grep -rn "sddm\|Autologin" $R/usr/share/initramfs-tools/scripts/casper-bottom 2>/dev/null | head
sec "kcm / kwin live user config"; ls -la $R/usr/share/kubuntu-settings* 2>/dev/null | head; ls $R/usr/lib/kubuntu* 2>/dev/null
sec "xdotool/qemu-guest-agent dispo"; chroot $R apt-cache policy xdotool qemu-guest-agent spice-vdagent 2>/dev/null | head -12
sec "keyboard/locale conf"; grep -vE '^\s*(#|$)' $R/etc/calamares/modules/locale.conf; ls $R/usr/share/calamares 2>/dev/null
sec "start-kubuntu-live-env"; cat $R/usr/libexec/start-kubuntu-live-env
sec "xsession live"; cat $R/usr/share/xsessions/kubuntu-live-environment.desktop
sec "calamares-launch-normal"; cat $R/usr/bin/calamares-launch-normal 2>/dev/null; file $R/usr/bin/kubuntu-installer-prompt $R/usr/libexec/start-kubuntu-live-env
sec "change-system-language"; head -30 $R/usr/libexec/change-system-language
sec "sudoers live"; cat $R/etc/sudoers.d/* 2>/dev/null | head -20
sec "calamares-logs-helper + fixconkeys"; head -20 $R/usr/libexec/fixconkeys-part2 2>/dev/null
sec "pool dans l'ISO"; ls $I; ls $I/pool 2>/dev/null | head; du -sh $I/pool 2>/dev/null
