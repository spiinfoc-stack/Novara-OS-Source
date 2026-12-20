# État des fonctionnalités

Légende : ✅ vérifié par un test exécuté (CI GitHub Actions) · 🟡 écrit, non vérifié en conditions réelles · ❌ non implémenté

Les builds et tests tournent à chaque push sur GitHub Actions (`.github/workflows/build-iso.yml`).
Les journaux et captures du dernier run sont publiés sur la branche `ci-logs` ; l'ISO est téléversée comme artefact du run.

## Résultats réels (dernier run complet)

| Fonctionnalité | État | Preuve |
|---|---|---|
| Téléchargement + signature GPG + SHA-256 de la base Kubuntu 24.04.5 | ✅ | `10-fetch-base.log` |
| Extraction, personnalisation en chroot, installation des paquets | ✅ | `chroot-setup.log` |
| Reconstruction de l'ISO hybride (BIOS + UEFI) de 5,3 Go | ✅ | contrôles de `60-verify.sh` (10/10) |
| SHA-256 généré | ✅ | `Novara-OS-Belgrade-amd64.iso.sha256` (change à chaque build : l'ISO n'est pas bit-à-bit reproductible) |
| Démarrage UEFI dans QEMU (GRUB, noyau, écran d'accueil) | ✅ | `docs/test-results/qemu-uefi-welcome-screen.png` |
| Bouton « Try » -> session Plasma live | ✅ | `docs/test-results/qemu-live-desktop.png` |
| Thème Novara dans la session live : fond bordeaux/violet, schéma de couleurs, icônes N, lanceur « Installer Novara OS » | ✅ | capture du bureau |
| Barre du haut + dock appliqués par `novara-first-login` | ✅ | capture du bureau (dock pleine largeur, pas flottant) |
| Logique des applications (sysinfo, updater, store, controls) | ✅ | 22 tests unitaires |
| Les 5 fenêtres Qt s'ouvrent (hors écran) | ✅ | `tests/ui-smoke.py` |
| Contrôles statiques, shellcheck (erreurs) | ✅ | CI |

## Non vérifié ou limité

| Fonctionnalité | État | Détail |
|---|---|---|
| Écran d'accueil du live (« Try/Install Kubuntu ») | ❌ | Reste aux couleurs de Kubuntu (composant de la base) |
| Splash Plymouth Novara au démarrage **live** | ❌ | Un initrd régénéré empêchait le démarrage : l'initrd d'origine est conservé. Le thème est installé pour le système **installé** (non testé) |
| Installation sur disque avec Calamares | 🟡 | Branding écrit ; installation non testée. À faire en VM (`tests/vm/install-test.md`) |
| Premier démarrage après installation | 🟡 | Non testé |
| Thème SDDM Novara | 🟡 | Non vu : la session live démarre sans écran de connexion |
| Démarrage BIOS (legacy) | 🟡 | Entrée El Torito présente, démarrage non testé |
| Novara Welcome / Control Center / Updater / Store / System Info dans une vraie session | 🟡 | Interfaces testées hors écran ; actions système (Wi-Fi, volume, apt) non testées en session |
| Identifiants `kcm_*` du Centre de contrôle | 🟡 | À valider en session |
| Dock flottant / auto-hide | 🟡 | Le dock est appliqué mais pas flottant dans Plasma 5.27 |
| Pare-feu UFW actif au premier démarrage | 🟡 | Configuré, non vérifié |
| Mesure de la RAM au repos | ❌ | Non mesurée |
| Icônes d'applications personnalisées (hors logo) | ❌ | |
| Traductions anglaises | ❌ | Interfaces en français uniquement |

## Bugs connus

- L'application d'accueil KDE s'ouvre en plus de « Bienvenue dans Novara ».
- Le dock est pleine largeur (l'option `floating` n'existe pas dans l'API de script de Plasma 5.27).

## Dernier ISO construit en CI

- Taille : 5 283 561 472 octets (5,3 Go)
- SHA-256 : `79565046e8ef51d4b6088b2f78e91c9c1ac72dd1639f60356a0c6c9748b6bc96` (run GitHub Actions 50676707580, commit 4962c39)
- Téléchargement : onglet Actions du dépôt, artefact `Novara-OS-Belgrade-amd64` (conservé 14 jours)
