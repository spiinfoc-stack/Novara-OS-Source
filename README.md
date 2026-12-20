# Novara OS Belgrade 1.0

Distribution Linux (x86_64) basée sur **Kubuntu 24.04 LTS** (Plasma 5.27, SDDM, Plymouth, Calamares),
personnalisée avec l'identité visuelle Novara : bordeaux, cramoisi, magenta, violet, style verre dépoli.

> **État honnête** : l'ISO est construite et démarre en UEFI dans QEMU (voir `docs/FEATURE_STATUS.md`).
> **L'installation sur disque et le premier démarrage après installation ne sont pas encore testés.**
> Feuille de route de la phase 2 : `docs/ROADMAP.md`.

## Principe

Novara OS est construite par *remastering* de l'ISO officielle Kubuntu 24.04 :
l'ISO est téléchargée, sa signature et son SHA-256 sont vérifiés, le système de fichiers
squashfs est ouvert, les composants Novara (`overlay/`) y sont intégrés dans un chroot,
puis l'ISO hybride UEFI/BIOS est reconstruite et vérifiée.

## Démarrage rapide (sur une machine Linux de build, pas sur Windows)

```bash
sudo ./build/00-install-host-deps.sh   # installe les outils de build (voir docs/BUILD_REQUIREMENTS.md)
./build/01-check-host.sh               # vérifie RAM, disque, outils
sudo ./build/build-iso.sh              # construit dist/Novara-OS-Belgrade-amd64.iso + .sha256
./tests/vm/boot-test.sh dist/Novara-OS-Belgrade-amd64.iso   # test live dans QEMU
```

## Arborescence

| Dossier | Contenu |
|---|---|
| `build/` | Pipeline de build (scripts numérotés), configuration, listes de dépendances |
| `overlay/` | Fichiers copiés tels quels dans le système (branding, thèmes, apps, config) |
| `installer/` | Configuration Calamares |
| `tests/` | Tests unitaires (Python) et tests VM (QEMU) |
| `docs/` | Audit, architecture, plan, statut, vie privée, installation, récupération |

## Licence et marques

Le code Novara est fourni sous licence GPL-3.0-or-later. Kubuntu et Ubuntu sont des marques de Canonical.
Voir `docs/ARCHITECTURE.md` pour les règles de marque à respecter avant toute redistribution publique.
