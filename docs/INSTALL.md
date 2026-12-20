# Installation de Novara OS

1. Construire ou récupérer `Novara-OS-Belgrade-amd64.iso` et vérifier : `sha256sum -c Novara-OS-Belgrade-amd64.iso.sha256`.
2. **Tester d'abord en machine virtuelle** (voir `tests/vm/install-test.md`).
3. Clé USB : utiliser Ventoy, Rufus (mode DD) ou `sudo dd if=Novara-OS-Belgrade-amd64.iso of=/dev/sdX bs=4M status=progress conv=fsync`. **Vérifiez deux fois `/dev/sdX` : `dd` efface le disque cible.**
4. Démarrer sur la clé (UEFI recommandé), choisir « Try or Install Novara OS », puis lancer l'installateur depuis le bureau.
5. Choisir la langue, le disque de destination, l'utilisateur. **Sauvegardez vos données avant d'effacer un disque.** Pour garder Windows 11, choisissez l'installation à côté de Windows ou un disque dédié.
6. Redémarrer et retirer la clé.
