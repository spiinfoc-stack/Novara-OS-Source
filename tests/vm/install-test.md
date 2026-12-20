# Test d'installation (manuel, en machine virtuelle uniquement)

Ne jamais tester l'installateur sur la machine physique.

1. Créer un disque virtuel : `qemu-img create -f qcow2 /tmp/novara-test.qcow2 30G`
2. Démarrer l'ISO avec ce disque :
   ```bash
   qemu-system-x86_64 -m 4096 -smp 2 -enable-kvm -cpu host -machine q35 \
     -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
     -drive file=/tmp/novara-test.qcow2,format=qcow2 -cdrom dist/Novara-OS-Belgrade-amd64.iso -boot d \
     -netdev user,id=n0 -device virtio-net-pci,netdev=n0 -device virtio-vga
   ```
3. Lancer « Installer Novara OS » sur le bureau live, choisir le disque virtuel, créer un utilisateur.
4. Redémarrer **sans** l'ISO (retirer `-cdrom ... -boot d`) et vérifier :
   - [ ] l'animation Plymouth Novara s'affiche
   - [ ] l'écran de connexion SDDM Novara s'affiche
   - [ ] la session Plasma démarre avec la barre du haut et le dock
   - [ ] les 6 applications Novara se lancent
   - [ ] `sudo ufw status` indique « actif »
   - [ ] mesure de RAM au repos : `free -m` (reporter la valeur dans docs/FEATURE_STATUS.md)
5. Noter chaque échec dans `docs/FEATURE_STATUS.md` (section « Bugs connus »).
