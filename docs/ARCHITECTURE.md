# Architecture de Novara OS Belgrade 1.0

## Base

Kubuntu 24.04 LTS (amd64) : noyau Ubuntu, systemd, NetworkManager, PipeWire, Mesa, Plasma 5.27, SDDM, Plymouth,
Calamares, démarrage UEFI + BIOS (hybride). Novara est un *remaster* : on ne recompile rien du système de base.

## Pipeline de build (`build/`)

| Étape | Script | Rôle |
|---|---|---|
| 0 | `00-install-host-deps.sh`, `01-check-host.sh` | Dépendances de la machine de build, RAM/disque |
| 10 | `10-fetch-base.sh` | Télécharge SHA256SUMS + signature GPG, vérifie l'empreinte de la clé Ubuntu, vérifie le SHA-256 de l'ISO |
| 20 | `20-extract.sh` | Extrait l'ISO (xorriso) et le squashfs (unsquashfs), gère les ISO en couches |
| 30 | `30-render-branding.sh` | SVG → PNG (logo, fonds, Plymouth) |
| 40 | `40-customize.sh` + `lib/chroot-setup.sh` | Overlay, paquets (`deps/iso-packages.txt`), os-release, Plymouth, SDDM, UFW, Calamares |
| 50 | `50-repack.sh` | squashfs zstd, menus de démarrage, md5sum, ISO hybride (`xorriso -boot_image any replay`) |
| 60 | `60-verify.sh` | Contrôles structurels + SHA-256 |

## Composants Novara (`overlay/`)

- **Identité** : logo N (dégradé rouge→magenta→violet), fonds bordeaux/violet, schéma de couleurs `Novara.colors`.
- **Démarrage** : thème Plymouth `novara` (script), thème SDDM `novara` (QML Qt5).
- **Bureau** : `novara-first-login` applique le thème, le fond et la disposition (barre du haut + dock flottant) via l'API de script de plasmashell. Position/masquage du dock dans `~/.config/novara/dock.conf`.
- **Applications** (Python 3 + PyQt5, logique séparée dans `*_core.py` pour les tests) : Welcome, Control Center, Updater, Store, System Information, Terminal (lanceur Konsole).

## Sécurité et vie privée

UFW activé (entrant refusé), mises à jour de sécurité automatiques (unattended-upgrades), aucune télémétrie,
aucun mot de passe codé en dur, opérations apt limitées à `upgrade`/`install`/`remove` (jamais purge/autoremove/dist-upgrade),
validation stricte des noms de paquets, élévation par polkit (`pkexec`) au moment de l'action.

## Marques

Kubuntu/Ubuntu sont des marques de Canonical. Les règles de redistribution des images modifiées exigent de retirer ou
de licencier les marques et logos Canonical : le build remplace les noms visibles, mais **vérifiez la politique
de propriété intellectuelle de Canonical avant toute publication**.
