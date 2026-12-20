# État des fonctionnalités

Légende : ✅ vérifié par un test exécuté · 🟡 écrit, non vérifié en conditions réelles · ❌ non implémenté

**Aucun ISO n'a été construit. Aucun test de démarrage n'a été exécuté.**

| Fonctionnalité | État | Détail |
|---|---|---|
| Dépôt git, structure, documentation | ✅ | |
| Logique des applications (sysinfo, updater, store, controls) | ✅ | `tests/unit/test_core.py` |
| Contrôles statiques (syntaxe, fichiers requis, secrets, télémétrie) | ✅ | `tests/test-repo.sh` |
| Téléchargement + vérification GPG/SHA-256 de la base | 🟡 | Empreinte de clé à re-vérifier manuellement |
| Extraction, personnalisation chroot, reconstruction ISO | 🟡 | Jamais exécuté ; ISO en couches (24.04) géré mais non testé |
| Vérification de l'ISO + SHA-256 | 🟡 | |
| Thème Plymouth | 🟡 | |
| Thème SDDM | 🟡 | |
| Schéma de couleurs, kwinrc (flou), police Inter | 🟡 | |
| Barre du haut + dock flottant (panneaux Plasma) | 🟡 | Valeurs de l'API de script à valider en VM |
| Novara Welcome | 🟡 | |
| Novara Control Center | 🟡 | Identifiants `kcm_*` à valider en VM |
| Novara Updater | 🟡 | |
| Novara Store (apt + Flatpak) | 🟡 | Flatpak : remote `flathub` à ajouter si absent |
| Novara Terminal | 🟡 | Konsole + profil |
| Novara System Information | 🟡 | |
| Installateur Calamares (branding) | 🟡 | Modules d'origine Kubuntu conservés |
| UFW, mises à jour automatiques | 🟡 | |
| Support UEFI/BIOS | 🟡 | Hérité de l'ISO Kubuntu, à confirmer par test |
| Dock auto-hide / position | 🟡 | Réglage appliqué à la session suivante |
| Icônes d'applications personnalisées | ❌ | Seul le logo Novara est fourni ; les autres icônes sont celles de Breeze |
| Traductions anglaises des applications | ❌ | Interfaces en français uniquement |
| Mesure de la RAM au repos | ❌ | À mesurer en VM |

## Bugs connus

Aucun test réel n'a encore été exécuté : la liste sera remplie après les phases 7 et 8.

## Résultats de tests réels

- `python3 -m unittest discover tests/unit` : voir le dernier commit / sortie du test.
- `tests/test-repo.sh` : idem.
