# Ce qu'il faut installer pour construire l'ISO

## Machine de build

Votre EliteBook sous Windows 11 ne peut pas lancer ces scripts directement. Options :

1. **Machine virtuelle Ubuntu 24.04** (VirtualBox, VMware ou Hyper-V) avec **8 Go de RAM** (6 Go minimum pour la VM),
   **60 Go de disque**, 2+ cœurs. Sur 8 Go de RAM physique, donnez 5 à 6 Go à la VM et fermez les autres applications.
2. **Serveur Linux ou VM cloud** ponctuel (recommandé : 4 vCPU, 16 Go RAM, 80 Go disque) : le plus simple et rapide.
3. WSL2 n'est **pas** recommandé (chroot/montages et tests QEMU/UEFI plus fragiles).

Prévoir environ 30 Go libres (ISO de base 4 Go + rootfs 10 Go + ISO finale 4-5 Go + marge) et un accès Internet.

## Paquets (installés par `sudo ./build/00-install-host-deps.sh`)

| Paquet | Usage |
|---|---|
| squashfs-tools | `unsquashfs` / `mksquashfs` |
| xorriso | extraire et reconstruire l'ISO |
| isolinux, syslinux-utils | démarrage BIOS |
| gnupg | vérification de la signature d'Ubuntu |
| curl, ca-certificates | téléchargements |
| rsync, coreutils | copies |
| librsvg2-bin | `rsvg-convert` (SVG → PNG) |
| imagemagick | `convert` (points de chargement Plymouth) |
| python3, python3-pytest | tests |
| shellcheck | analyse des scripts shell (facultatif) |
| git | gestion du dépôt |
| qemu-system-x86, qemu-utils, ovmf | tests de démarrage et d'installation en VM |
| mtools, dosfstools | outils de support (facultatif) |

## Dépendances installées DANS l'ISO

Liste dans `build/deps/iso-packages.txt` (PyQt5, UFW, Flatpak, PipeWire, brightnessctl, Konsole, Plymouth, SDDM, Calamares, etc.) ;
elles sont téléchargées pendant l'étape 40, d'où la nécessité d'Internet.

## Commandes

```bash
git clone <ce dépôt> && cd Novara-OS-Source
sudo ./build/00-install-host-deps.sh
./build/01-check-host.sh
sudo ./build/build-iso.sh
./tests/vm/boot-test.sh dist/Novara-OS-Belgrade-amd64.iso --gui
```

Pour reprendre après une erreur : `sudo ./build/build-iso.sh --from 40`.
Les journaux sont dans `logs/`.
